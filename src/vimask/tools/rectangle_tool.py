"""
vimask.tools.rectangle_tool
----------------------------
RectangleTool – draws an axis-aligned filled rectangle mask region.

Interaction model
-----------------
Press   → record anchor corner (x0, y0)
Drag    → update live preview overlay
Release → commit the filled rectangle to the mask via MaskManager

Phase 4 will wire the live-preview rubber-band overlay into the
ImageCanvas pyqtgraph scene.  For now the class provides the full
public interface as stubs so the rest of the application can import
and instantiate it without errors.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from vimask.tools.base_tool import BaseTool

if TYPE_CHECKING:
    from vimask.components.image_canvas import ImageCanvas


class RectangleTool(BaseTool):
    """
    Draws a filled axis-aligned rectangle on the mask.

    Parameters
    ----------
    canvas:
        The :class:`~vimask.components.image_canvas.ImageCanvas` that owns
        the mask and forwards mouse events.  May be *None* during unit tests.
    """

    #: Human-readable name shown in tooltips / status-bar messages.
    name: str = "Rectangle"

    #: Short key used by :class:`~vimask.core.tool_manager.ToolManager`.
    key: str = "rect"

    def __init__(self, canvas: Optional[ImageCanvas] = None) -> None:
        super().__init__(canvas=canvas)

        # Anchor corner set on mouse-press
        self._x0: Optional[float] = None
        self._y0: Optional[float] = None

        # Current drag endpoint
        self._x1: Optional[float] = None
        self._y1: Optional[float] = None

        # True while the user is dragging (between press and release)
        self._dragging: bool = False

    # ------------------------------------------------------------------
    # BaseTool overrides
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """Called by ToolManager when this tool becomes active."""
        super().activate()
        self._reset_state()

    def deactivate(self) -> None:
        """Called by ToolManager when another tool is selected."""
        self._reset_state()
        super().deactivate()

    # ------------------------------------------------------------------
    # Mouse event handlers
    # ------------------------------------------------------------------

    def on_mouse_press(self, img_x: float, img_y: float, event) -> None:
        """
        Record the anchor corner of the rectangle.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in 0-based image pixel coordinates.
        event:
            The original :class:`PySide6.QtGui.QMouseEvent` (unused by this
            stub; available for button / modifier inspection in Phase 4).
        """
        self._x0 = img_x
        self._y0 = img_y
        self._x1 = img_x
        self._y1 = img_y
        self._dragging = True
        self._update_preview()

    def on_mouse_move(self, img_x: float, img_y: float, event) -> None:
        """
        Update the live rectangle preview while the button is held.

        Parameters
        ----------
        img_x, img_y:
            Current cursor position in image pixel coordinates.
        event:
            The original :class:`PySide6.QtGui.QMouseEvent`.
        """
        if not self._dragging:
            return
        self._x1 = img_x
        self._y1 = img_y
        self._update_preview()

    def on_mouse_release(self, img_x: float, img_y: float, event) -> None:
        """
        Commit the rectangle to the mask on button release.

        Parameters
        ----------
        img_x, img_y:
            Final cursor position in image pixel coordinates.
        event:
            The original :class:`PySide6.QtGui.QMouseEvent`.
        """
        if not self._dragging:
            return

        self._x1 = img_x
        self._y1 = img_y
        self._dragging = False
        self._clear_preview()
        self._commit()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _commit(self) -> None:
        """Write the rectangle to the mask via MaskManager."""
        if self._x0 is None or self._y0 is None:
            return

        x0, y0 = self._x0, self._y0
        x1, y1 = self._x1 or x0, self._y1 or y0

        col_min = min(x0, x1)
        col_max = max(x0, x1)
        row_min = min(y0, y1)
        row_max = max(y0, y1)

        # Route through canvas._mask_manager when available
        if self._canvas is not None:
            mask_manager = getattr(self._canvas, "_mask_manager", None)
            if mask_manager is not None:
                mask_manager.paint_rectangle(
                    col_min, row_min, col_max, row_max, add=self._add_mode
                )
                self._canvas.tool_applied.emit()

        self._reset_state()

    def _update_preview(self) -> None:
        """
        Refresh the rubber-band rectangle overlay on the canvas (stub).

        Phase 4 will push a QRectF to the canvas's overlay item so the
        user sees the live selection before releasing the mouse.
        """
        # Phase 1 stub — no-op.
        pass

    def _clear_preview(self) -> None:
        """Remove the rubber-band preview from the canvas (stub)."""
        # Phase 1 stub — no-op.
        pass

    def _reset_state(self) -> None:
        """Clear all in-progress drag state."""
        self._x0 = None
        self._y0 = None
        self._x1 = None
        self._y1 = None
        self._dragging = False

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_dragging(self) -> bool:
        """``True`` while the user is actively dragging a rectangle."""
        return self._dragging

    @property
    def current_rect(
        self,
    ) -> tuple[float, float, float, float] | None:
        """
        Return the current rectangle as ``(x_min, y_min, x_max, y_max)``
        in image pixel coordinates, or *None* if no drag is in progress.
        """
        if self._x0 is None or self._x1 is None:
            return None
        return (
            min(self._x0, self._x1),
            min(self._y0, self._y1),   # type: ignore[arg-type]
            max(self._x0, self._x1),
            max(self._y0, self._y1),   # type: ignore[arg-type]
        )
