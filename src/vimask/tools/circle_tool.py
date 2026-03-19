"""
vimask.tools.circle_tool
------------------------
CircleTool – draws a filled circle mask region.

The user clicks and drags to define a circle:
  • Press:   anchor the centre point
  • Drag:    preview a circle whose radius = distance from centre to cursor
  • Release: commit the circle to the mask via MaskManager.paint_disk()

Phase 1 stub: full public interface defined; drawing logic wired in Phase 4.
"""

from __future__ import annotations

from vimask.tools.base_tool import BaseTool


class CircleTool(BaseTool):
    """
    Circle drawing tool.

    Interaction model
    -----------------
    1. Mouse press   → record centre (cx, cy)
    2. Mouse drag    → compute radius = distance(cursor, centre);
                       show live preview overlay on canvas
    3. Mouse release → call MaskManager.paint_disk(cx, cy, radius, add=…)
                       and clear the preview

    Attributes
    ----------
    _cx, _cy : float | None
        Centre of the circle being drawn (set on press, cleared on release).
    _preview_radius : float
        Current preview radius (updated on drag).
    """

    TOOL_KEY: str = "circle"
    DISPLAY_NAME: str = "Circle"
    CURSOR_SHAPE: str = "cross"

    def __init__(self, canvas=None) -> None:
        super().__init__(canvas=canvas)

        self._cx: float | None = None
        self._cy: float | None = None
        self._drawing: bool = False
        self._preview_radius: float = 0.0

    # ------------------------------------------------------------------
    # BaseTool interface
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """Called when this tool becomes the active tool."""
        super().activate()
        self._reset_state()

    def deactivate(self) -> None:
        """Called when another tool is selected; cancel any in-progress draw."""
        self._reset_state()
        super().deactivate()

    def on_mouse_press(self, img_x: float, img_y: float, event) -> None:
        """Record the circle centre on left-button press."""
        if not self._is_left_button(event):
            return
        self._cx = img_x
        self._cy = img_y
        self._preview_radius = 0.0
        self._drawing = True

    def on_mouse_move(self, img_x: float, img_y: float, event) -> None:
        """Update the preview radius while the button is held."""
        if not self._drawing or self._cx is None:
            return
        self._preview_radius = self._distance(self._cx, self._cy, img_x, img_y)
        self._request_preview_update()

    def on_mouse_release(self, img_x: float, img_y: float, event) -> None:
        """Commit the circle to the mask on button release."""
        if not self._drawing or self._cx is None:
            return

        radius = self._distance(self._cx, self._cy, img_x, img_y)

        # Only paint if the radius is at least 1 pixel
        if radius >= 1.0:
            self._paint_circle(self._cx, self._cy, radius)

        self._reset_state()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _paint_circle(self, cx: float, cy: float, radius: float) -> None:
        """Delegate the actual pixel painting to MaskManager."""
        if self._canvas is None:
            return
        mask_manager = getattr(self._canvas, "_mask_manager", None)
        if mask_manager is not None:
            mask_manager.paint_disk(cx, cy, radius=radius, add=self._add_mode)
            self._canvas.tool_applied.emit()

    def _reset_state(self) -> None:
        """Clear all in-progress drawing state."""
        self._cx = None
        self._cy = None
        self._drawing = False
        self._preview_radius = 0.0

    def _request_preview_update(self) -> None:
        """
        Ask the canvas to repaint the live preview overlay.

        Phase 4: push (cx, cy, radius) to the canvas preview layer.
        """
        # Stub — no-op until canvas preview layer exists.
        pass

    @staticmethod
    def _distance(x0: float, y0: float, x1: float, y1: float) -> float:
        """Euclidean distance between two image-pixel points."""
        return ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
