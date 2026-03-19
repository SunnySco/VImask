"""
vimask.components.image_canvas
-------------------------------
ImageCanvas – the central interactive image display widget.

Built on top of pyqtgraph so we get:
  • Hardware-accelerated OpenGL / QPainter image rendering
  • A ViewBox that handles zoom (scroll-wheel) and pan (left-click drag) natively
  • ImageItem that accepts arbitrary NumPy arrays + LUT tables

Two ImageItems are stacked inside the same ViewBox:
  1. ``_image_item``  – renders the scaled / colormapped FITS data
  2. ``_mask_item``   – renders the semi-transparent mask overlay (RGBA)

Mouse events are captured from the pyqtgraph scene and converted to image-pixel
coordinates before being forwarded to the active drawing tool and to the
CoordinatePanel via the ``pixel_hovered`` signal.

Coordinate convention
---------------------
pyqtgraph defaults to column-major (x, y) image ordering.  FITS / NumPy data
is stored in row-major (row, col) = (y, x) order.  Throughout this module the
convention is:

    image_item.setImage(data.T)   # (W, H) for pyqtgraph

Cursor position in ViewBox coordinates: (vx, vy)
  → col  = int(vx)
  → row  = int(vy)
  → pixel value = data[row, col]
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import numpy as np
import pyqtgraph as pg

from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QCursor, QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy

if TYPE_CHECKING:
    from vimask.core.fits_loader import FITSData
    from vimask.tools.base_tool import BaseTool
    from vimask.core.mask_manager import MaskManager


# ---------------------------------------------------------------------------
# Module-level pyqtgraph configuration
# ---------------------------------------------------------------------------

# Use row-major image axis order so that image[row, col] is displayed correctly
# without manual transposing in display logic.  We set this at import time so
# that all ImageItems in this module behave consistently.
# NOTE: We STILL transpose when calling setImage because ViewBox x-axis = col
# and y-axis = row, and we want (0,0) to be the top-left of the image.
pg.setConfigOption("imageAxisOrder", "col-major")   # explicit default


class ImageCanvas(QWidget):
    """
    Central image + mask display canvas backed by pyqtgraph.

    Signals
    -------
    pixel_hovered(float, float)
        Emitted on every mouse-move over the image area.
        Carries (col, row) in 0-based image pixel coordinates.
    tool_applied()
        Emitted after a drawing operation has modified the mask.
        Connected by MainWindow to trigger a mask-overlay refresh.
    """

    pixel_hovered: Signal = Signal(float, float)
    tool_applied: Signal = Signal()

    # Default overlay colour (RGBA) and opacity
    _DEFAULT_OVERLAY_RGB: tuple[int, int, int] = (255, 0, 0)
    _DEFAULT_OPACITY: float = 0.5

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # ---------------------------------------------------------------- #
        # Internal state                                                     #
        # ---------------------------------------------------------------- #
        self._fits_data: Optional[FITSData] = None
        self._raw_data: Optional[np.ndarray] = None      # (H, W) float/int
        self._display_array: Optional[np.ndarray] = None  # (H, W, 4) uint8

        # Mask
        self._mask: Optional[np.ndarray] = None          # (H, W) bool
        self._mask_manager: Optional[MaskManager] = None
        self._mask_visible: bool = True
        self._mask_opacity: float = self._DEFAULT_OPACITY
        self._overlay_rgb: tuple[int, int, int] = self._DEFAULT_OVERLAY_RGB

        # Active tool
        self._active_tool: Optional[BaseTool] = None

        # ---------------------------------------------------------------- #
        # pyqtgraph widget tree                                             #
        # ---------------------------------------------------------------- #
        self._graphics_widget = pg.GraphicsLayoutWidget(parent=self)
        self._graphics_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._graphics_widget.setBackground("#1a1a2e")

        # PlotItem acts as a container with a ViewBox inside
        self._plot_item: pg.PlotItem = self._graphics_widget.addPlot(row=0, col=0)
        self._plot_item.setMenuEnabled(False)
        self._plot_item.showAxes(False)
        self._plot_item.setAspectLocked(True)

        # ViewBox — configure pan mode (left-click drag) and scroll-wheel zoom
        self._view_box: pg.ViewBox = self._plot_item.vb
        self._view_box.setMouseMode(pg.ViewBox.PanMode)
        self._view_box.invertY(True)   # image y=0 at top, matching FITS convention

        # ImageItem — FITS image data
        self._image_item = pg.ImageItem()
        self._plot_item.addItem(self._image_item)

        # ImageItem — mask overlay (stacked above image)
        self._mask_item = pg.ImageItem()
        self._mask_item.setZValue(10)
        self._plot_item.addItem(self._mask_item)

        # ---------------------------------------------------------------- #
        # Mouse event wiring                                                #
        # ---------------------------------------------------------------- #
        # pyqtgraph emits sigMouseMoved from the scene; we intercept it here
        self._graphics_widget.scene().sigMouseMoved.connect(self._on_scene_mouse_moved)

        # ---------------------------------------------------------------- #
        # Override the ViewBox's mouse-press / release to route to tools   #
        # ---------------------------------------------------------------- #
        self._view_box.mousePressEvent = self._vb_mouse_press      # type: ignore[method-assign]
        self._view_box.mouseReleaseEvent = self._vb_mouse_release  # type: ignore[method-assign]

        # ---------------------------------------------------------------- #
        # Qt layout                                                         #
        # ---------------------------------------------------------------- #
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._graphics_widget)
        self.setLayout(layout)

        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

    # ------------------------------------------------------------------
    # Image loading / clearing
    # ------------------------------------------------------------------

    def load_fits(self, fits_data: FITSData) -> None:
        """
        Load and display *fits_data* on the canvas.

        Initialises a blank mask to match the image shape.

        Parameters
        ----------
        fits_data:
            Populated :class:`~vimask.core.fits_loader.FITSData` instance.
        """
        self._fits_data = fits_data
        self._raw_data = fits_data.data
        h, w = self._raw_data.shape
        self._mask = np.zeros((h, w), dtype=np.bool_)
        self._refresh_display()
        self.fit_to_window()

    def display_image(
        self,
        data: np.ndarray,
        lut: Optional[np.ndarray] = None,
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
    ) -> None:
        """
        Render *data* directly onto the canvas.

        Parameters
        ----------
        data:
            2-D array of any numeric dtype.
        lut:
            Optional ``(256, 3)`` uint8 lookup table.  When provided the
            image is rendered in colour; otherwise pyqtgraph's default
            grey LUT is used.
        vmin, vmax:
            Display range.  When ``None`` the array's full range is used.
        """
        self._raw_data = data
        levels = None
        if vmin is not None and vmax is not None:
            levels = (vmin, vmax)

        # pyqtgraph expects (W, H) for col-major ordering, so transpose
        self._image_item.setImage(
            data.T.astype(np.float32),
            autoLevels=(levels is None),
            levels=levels,
        )
        if lut is not None:
            self._image_item.setLookupTable(lut)

    def clear_image(self) -> None:
        """Remove the displayed image and reset internal state."""
        self._fits_data = None
        self._raw_data = None
        self._mask = None
        self._image_item.clear()
        self._mask_item.clear()

    # ------------------------------------------------------------------
    # Full display refresh (used internally after scaling/colormap change)
    # ------------------------------------------------------------------

    def _refresh_display(self) -> None:
        """
        Recompute the scaled / colormapped image and push it to the ImageItem.

        Called whenever the raw data, scaling mode, or colormap changes.
        Delegates to the ``DisplayController`` if one is wired in via
        :attr:`display_controller`; otherwise falls back to a simple
        linear/grey render.
        """
        if self._raw_data is None:
            return

        dc = getattr(self, "_display_controller", None)
        if dc is not None:
            vmin, vmax = dc.compute_limits()
            lut = self._get_lut_from_controller(dc)
            self.display_image(self._raw_data, lut=lut, vmin=vmin, vmax=vmax)
        else:
            # Fallback: grey linear render
            finite = self._raw_data[np.isfinite(self._raw_data)]
            if finite.size > 0:
                vmin_f = float(finite.min())
                vmax_f = float(finite.max())
            else:
                vmin_f, vmax_f = 0.0, 1.0
            self.display_image(self._raw_data, vmin=vmin_f, vmax=vmax_f)

    @staticmethod
    def _get_lut_from_controller(dc) -> Optional[np.ndarray]:
        """Extract a (256, 3) uint8 LUT from a DisplayController."""
        try:
            from vimask.core.colormaps import ColormapRegistry
            return ColormapRegistry.get_lut(dc.colormap.value)
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Mask overlay
    # ------------------------------------------------------------------

    def update_mask_overlay(
        self,
        mask: Optional[np.ndarray] = None,
        color: Optional[tuple[int, int, int]] = None,
        opacity: Optional[float] = None,
    ) -> None:
        """
        Refresh the mask overlay ImageItem from *mask*.

        Parameters
        ----------
        mask:
            2-D boolean/uint8 array.  When ``None``, uses ``self._mask``.
        color:
            RGB tuple for masked pixels.  When ``None``, uses the stored
            overlay colour.
        opacity:
            Alpha in [0.0, 1.0].  When ``None``, uses ``self._mask_opacity``.
        """
        if mask is not None:
            self._mask = mask

        if color is not None:
            self._overlay_rgb = color[:3]

        if opacity is not None:
            self._mask_opacity = float(np.clip(opacity, 0.0, 1.0))

        if self._mask is None:
            return

        self._push_mask_to_item()

    def _push_mask_to_item(self) -> None:
        """Build the RGBA overlay array and push it to ``_mask_item``."""
        if self._mask is None:
            return

        h, w = self._mask.shape
        rgba = np.zeros((h, w, 4), dtype=np.uint8)

        if self._mask_visible and self._mask.any():
            alpha = int(self._mask_opacity * 255)
            r, g, b = self._overlay_rgb
            rgba[self._mask, 0] = r
            rgba[self._mask, 1] = g
            rgba[self._mask, 2] = b
            rgba[self._mask, 3] = alpha

        # pyqtgraph col-major: transpose spatial dims but keep channel last
        # rgba shape (H, W, 4) → (W, H, 4) for display
        self._mask_item.setImage(rgba.transpose(1, 0, 2))

    def set_mask(self, mask: np.ndarray) -> None:
        """
        Replace the current mask array.

        Parameters
        ----------
        mask:
            2-D array that will be cast to bool.
        """
        if self._raw_data is None:
            return
        expected = self._raw_data.shape
        if mask.shape != expected:
            raise ValueError(
                f"Mask shape {mask.shape} does not match image shape {expected}."
            )
        self._mask = mask.astype(np.bool_)
        self._push_mask_to_item()

    def clear_mask(self) -> None:
        """Reset every pixel in the mask to False and refresh overlay."""
        if self._mask is not None:
            self._mask[:] = False
            self._push_mask_to_item()

    # ------------------------------------------------------------------
    # Mask visibility / opacity
    # ------------------------------------------------------------------

    def set_mask_visible(self, visible: bool) -> None:
        """Show or hide the mask overlay without clearing mask data."""
        self._mask_visible = visible
        self._push_mask_to_item()

    def set_mask_opacity(self, opacity: float) -> None:
        """
        Set mask overlay opacity.

        Parameters
        ----------
        opacity:
            Value in [0.0, 1.0].
        """
        self._mask_opacity = float(np.clip(opacity, 0.0, 1.0))
        self._push_mask_to_item()

    def set_overlay_color(self, rgb: tuple[int, int, int]) -> None:
        """
        Change the mask overlay colour.

        Parameters
        ----------
        rgb:
            (R, G, B) tuple in 0–255 range.
        """
        self._overlay_rgb = rgb[:3]
        self._push_mask_to_item()

    # ------------------------------------------------------------------
    # Scaling / colormap delegation
    # ------------------------------------------------------------------

    def set_scaling_mode(self, mode: str) -> None:
        """
        Change the intensity scaling algorithm.

        Delegates to the wired :class:`~vimask.core.display_controller.DisplayController`
        (if available) and triggers a redraw.
        """
        dc = getattr(self, "_display_controller", None)
        if dc is not None:
            dc.set_scaling(mode)
        self._refresh_display()

    def set_colormap(self, name: str) -> None:
        """
        Change the display colormap.

        Delegates to the wired :class:`~vimask.core.display_controller.DisplayController`
        (if available) and applies the LUT immediately.
        """
        dc = getattr(self, "_display_controller", None)
        if dc is not None:
            dc.set_colormap(name)
            lut = self._get_lut_from_controller(dc)
            if lut is not None:
                self._image_item.setLookupTable(lut)

    def set_display_controller(self, dc) -> None:
        """
        Wire a :class:`~vimask.core.display_controller.DisplayController` to
        this canvas.  If *dc* already has data, an immediate refresh is
        triggered.
        """
        self._display_controller = dc
        if dc is not None and dc._data is not None:
            self._refresh_display()

    def set_contrast_limits(self, vmin: float, vmax: float) -> None:
        """
        Update the display black/white points without changing the scaling mode.

        Parameters
        ----------
        vmin:
            Black point.
        vmax:
            White point.
        """
        dc = getattr(self, "_display_controller", None)
        if dc is not None:
            dc.set_limits(vmin, vmax)
        self._image_item.setLevels([vmin, vmax])

    # ------------------------------------------------------------------
    # Zoom / pan
    # ------------------------------------------------------------------

    def fit_to_window(self) -> None:
        """Reset zoom and pan so the full image fills the canvas."""
        self._view_box.autoRange()

    def zoom_to(self, rect: QRectF) -> None:
        """Zoom to *rect* in image pixel coordinates."""
        self._view_box.setRange(rect, padding=0.0)

    # ------------------------------------------------------------------
    # Active tool management
    # ------------------------------------------------------------------

    def set_active_tool(self, tool: Optional[BaseTool]) -> None:
        """
        Set the drawing tool that receives mouse events.

        Parameters
        ----------
        tool:
            A :class:`~vimask.tools.base_tool.BaseTool` instance, or ``None``
            to disable drawing.
        """
        self._active_tool = tool
        if tool is not None:
            self.setCursor(tool.cursor)
        else:
            self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

    def set_mask_manager(self, mask_manager: Optional[MaskManager]) -> None:
        """
        Attach a :class:`~vimask.core.mask_manager.MaskManager` to the canvas.

        Tools read ``canvas._mask_manager`` to apply paint operations.
        """
        self._mask_manager = mask_manager

    # ------------------------------------------------------------------
    # Mouse event helpers
    # ------------------------------------------------------------------

    def _scene_pos_to_image(
        self, scene_pos: QPointF
    ) -> tuple[float, float] | tuple[None, None]:
        """
        Convert a scene-level mouse position to image-pixel coordinates.

        Returns
        -------
        (col, row)
            0-based float coordinates, or (None, None) when the cursor is
            outside the loaded image.
        """
        if self._raw_data is None:
            return None, None

        # Map scene → ViewBox coordinates
        vb_pos: QPointF = self._view_box.mapSceneToView(scene_pos)
        col = vb_pos.x()
        row = vb_pos.y()

        h, w = self._raw_data.shape

        # Clamp check: only return valid coordinates within image bounds
        if col < 0 or col >= w or row < 0 or row >= h:
            return None, None

        return col, row

    # ------------------------------------------------------------------
    # pyqtgraph scene signal handlers
    # ------------------------------------------------------------------

    def _on_scene_mouse_moved(self, scene_pos: QPointF) -> None:
        """Slot connected to ``scene.sigMouseMoved``."""
        col, row = self._scene_pos_to_image(scene_pos)
        if col is None:
            return

        # Emit for CoordinatePanel
        self.pixel_hovered.emit(col, row)

        # Forward to active tool (hover preview, etc.)
        if self._active_tool is not None:
            try:
                # Tools expect a QMouseEvent; we synthesise a lightweight proxy
                # using a simple namespace object so tools don't crash.
                from PySide6.QtCore import Qt as _Qt
                class _MockEvent:
                    def buttons(self_):
                        from PySide6.QtCore import Qt as _Qt2
                        from PySide6.QtWidgets import QApplication
                        return QApplication.mouseButtons()
                    def button(self_):
                        return _Qt.MouseButton.NoButton
                    def type(self_):
                        from PySide6.QtCore import QEvent
                        return QEvent.Type.MouseMove
                self._active_tool.on_mouse_move(col, row, _MockEvent())
            except Exception:
                pass

    def _vb_mouse_press(self, event) -> None:
        """
        Intercept ViewBox mouse-press to route left-button events to the
        active drawing tool; let pyqtgraph handle everything else (pan).
        """
        from PySide6.QtCore import Qt as _Qt

        # Only intercept left-button presses when a tool is active
        if (
            self._active_tool is not None
            and event.button() == _Qt.MouseButton.LeftButton
        ):
            scene_pos = event.scenePos()
            col, row = self._scene_pos_to_image(scene_pos)
            if col is not None:
                self._active_tool.on_mouse_press(col, row, event)
                # Notify canvas so overlay repaints
                self.tool_applied.emit()
                event.accept()
                return

        # Fall through to default ViewBox behaviour (pan / zoom)
        pg.ViewBox.mousePressEvent(self._view_box, event)

    def _vb_mouse_release(self, event) -> None:
        """
        Intercept ViewBox mouse-release to route left-button events to the
        active drawing tool.
        """
        from PySide6.QtCore import Qt as _Qt

        if (
            self._active_tool is not None
            and event.button() == _Qt.MouseButton.LeftButton
        ):
            scene_pos = event.scenePos()
            col, row = self._scene_pos_to_image(scene_pos)
            if col is not None:
                self._active_tool.on_mouse_release(col, row, event)
                self.tool_applied.emit()
                event.accept()
                return

        pg.ViewBox.mouseReleaseEvent(self._view_box, event)

    # ------------------------------------------------------------------
    # Qt event overrides (keyboard forwarding)
    # ------------------------------------------------------------------

    def keyPressEvent(self, event) -> None:
        """Forward key presses to the active tool (e.g. Enter closes polygon)."""
        if self._active_tool is not None and hasattr(self._active_tool, "on_key_press"):
            self._active_tool.on_key_press(event)
        super().keyPressEvent(event)

    def leaveEvent(self, event) -> None:
        """Emitting a sentinel when the cursor leaves clears the coord panel."""
        # We emit with out-of-range values; CoordinatePanel.update_position
        # will detect the out-of-range and call clear().
        if self._raw_data is not None:
            self.pixel_hovered.emit(-1.0, -1.0)
        super().leaveEvent(event)

    # ------------------------------------------------------------------
    # Properties / accessors
    # ------------------------------------------------------------------

    @property
    def mask(self) -> Optional[np.ndarray]:
        """Current boolean mask array, or ``None``."""
        return self._mask

    @property
    def raw_data(self) -> Optional[np.ndarray]:
        """The currently displayed raw FITS data array, or ``None``."""
        return self._raw_data

    @property
    def image_shape(self) -> Optional[tuple[int, int]]:
        """``(H, W)`` of the current image, or ``None``."""
        if self._raw_data is None:
            return None
        return self._raw_data.shape  # type: ignore[return-value]

    @property
    def view_box(self) -> pg.ViewBox:
        """The underlying pyqtgraph ViewBox."""
        return self._view_box

    @property
    def image_item(self) -> pg.ImageItem:
        """The pyqtgraph ImageItem used for FITS data."""
        return self._image_item

    @property
    def mask_item(self) -> pg.ImageItem:
        """The pyqtgraph ImageItem used for the mask overlay."""
        return self._mask_item

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        shape = self._raw_data.shape if self._raw_data is not None else None
        return f"ImageCanvas(shape={shape}, mask_visible={self._mask_visible})"
