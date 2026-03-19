"""
vimask.tools.brush_tool
-----------------------
BrushTool – paints / erases a circular disk on every mouse-drag event.

This is the default and simplest drawing tool: as long as the mouse button
is held down the tool repeatedly calls ``MaskManager.paint_disk()`` centred
on the current cursor position, creating a continuous painted stroke.

Phase 1 stub: the full public interface is defined and the mouse-event
handlers contain minimal working logic (they delegate to MaskManager when
one is available).  Full cursor-preview and undo/redo integration will be
added in Phase 4.
"""

from __future__ import annotations

from vimask.tools.base_tool import BaseTool


class BrushTool(BaseTool):
    """
    Circular-brush drawing tool.

    Paints (or erases) a disk of radius ``brush_size`` pixels at every
    position reported while the primary mouse button is held down.

    Parameters
    ----------
    canvas:
        The :class:`~vimask.components.image_canvas.ImageCanvas` that owns
        the mask and forwards mouse events.
    """

    #: Human-readable name shown in tool-tips / status bar.
    NAME = "Brush"
    #: Short key used by ToolManager and toolbar action data.
    KEY  = "brush"

    def __init__(self, canvas=None) -> None:
        super().__init__(canvas=canvas)
        self._painting: bool = False   # True while the mouse button is down

    # ------------------------------------------------------------------
    # BaseTool interface
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """Called by ToolManager when this tool becomes active."""
        super().activate()
        self._painting = False

    def deactivate(self) -> None:
        """Called by ToolManager when another tool is selected."""
        self._painting = False
        super().deactivate()

    # ------------------------------------------------------------------
    # Mouse event handlers
    # ------------------------------------------------------------------

    def on_mouse_press(self, img_x: float, img_y: float, event) -> None:
        """Begin a paint stroke at (*img_x*, *img_y*)."""
        from PySide6.QtCore import Qt

        if event.button() != Qt.MouseButton.LeftButton:
            return

        self._painting = True
        self._apply(img_x, img_y)

    def on_mouse_move(self, img_x: float, img_y: float, event) -> None:
        """Continue the paint stroke while the button is held."""
        if not self._painting:
            return
        self._apply(img_x, img_y)

    def on_mouse_release(self, img_x: float, img_y: float, event) -> None:
        """Finish the paint stroke."""
        from PySide6.QtCore import Qt

        if event.button() == Qt.MouseButton.LeftButton:
            if self._painting:
                self._apply(img_x, img_y)
            self._painting = False

            # Notify the canvas that the mask has changed.
            if self._canvas is not None:
                self._canvas.tool_applied.emit()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _apply(self, img_x: float, img_y: float) -> None:
        """
        Paint a single disk at (*img_x*, *img_y*) using the MaskManager
        attached to the canvas (if available).
        """
        if self._canvas is None:
            return

        mask_manager = getattr(self._canvas, "_mask_manager", None)
        if mask_manager is not None:
            mask_manager.paint_disk(
                img_x,
                img_y,
                radius=float(self._brush_size),
                add=self._add_mode,
            )
            return

        # Fallback: directly modify the canvas mask array when MaskManager
        # has not yet been wired up (Phase 1 / Phase 2 compatibility).
        mask = getattr(self._canvas, "_mask", None)
        if mask is None:
            return

        import numpy as np

        nrows, ncols = mask.shape
        r = float(self._brush_size)
        col_min = max(0, int(np.floor(img_x - r)))
        col_max = min(ncols - 1, int(np.ceil(img_x + r)))
        row_min = max(0, int(np.floor(img_y - r)))
        row_max = min(nrows - 1, int(np.ceil(img_y + r)))

        cols = np.arange(col_min, col_max + 1)
        rows = np.arange(row_min, row_max + 1)
        cc, rr = np.meshgrid(cols, rows)
        inside = (cc - img_x) ** 2 + (rr - img_y) ** 2 <= r ** 2
        mask[row_min : row_max + 1, col_min : col_max + 1][inside] = self._add_mode
