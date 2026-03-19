"""
vimask.tools.ellipse_tool
--------------------------
EllipseTool – draw filled ellipses on the mask by click-drag.

Phase 4 will implement the full interactive rubber-band preview and
rasterisation via MaskManager.paint_ellipse().  For now this module
provides the complete public interface as stubs so the rest of the
application can import and instantiate the tool without errors.
"""

from __future__ import annotations

from vimask.tools.base_tool import BaseTool


class EllipseTool(BaseTool):
    """
    Ellipse drawing tool.

    Interaction model (Phase 4)
    ---------------------------
    1. Press    – record the anchor corner (x0, y0).
    2. Drag     – show a rubber-band ellipse preview inscribed in the
                  bounding box defined by (x0, y0) and the current cursor.
    3. Release  – commit the ellipse to the mask via
                  MaskManager.paint_ellipse(cx, cy, rx, ry, add=self._add_mode).

    The semi-axes are computed as half the width and height of the
    bounding box:
        cx = (x0 + x1) / 2,  cy = (y0 + y1) / 2
        rx = abs(x1 - x0) / 2,  ry = abs(y1 - y0) / 2
    """

    # Human-readable name used in tooltips / undo descriptions
    DISPLAY_NAME: str = "Ellipse"

    def __init__(self, canvas=None) -> None:
        super().__init__(canvas=canvas)

        # Anchor point recorded on mouse-press
        self._x0: float | None = None
        self._y0: float | None = None

        # Whether a drag is in progress
        self._dragging: bool = False

    # ------------------------------------------------------------------
    # BaseTool interface
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """Called when the user selects the Ellipse tool."""
        super().activate()
        self._reset_state()

    def deactivate(self) -> None:
        """Called when the user switches away from the Ellipse tool."""
        self._reset_state()
        super().deactivate()

    def on_mouse_press(self, img_x: float, img_y: float, event) -> None:
        """Record the anchor corner and begin a drag."""
        self._x0 = img_x
        self._y0 = img_y
        self._dragging = True

    def on_mouse_move(self, img_x: float, img_y: float, event) -> None:
        """
        Update the rubber-band ellipse preview while dragging.

        Phase 4: push an overlay ellipse to the canvas for live preview.
        """
        if not self._dragging or self._x0 is None:
            return
        # Stub: preview rendering deferred to Phase 4.

    def on_mouse_release(self, img_x: float, img_y: float, event) -> None:
        """Commit the ellipse to the mask on button release."""
        if not self._dragging or self._x0 is None or self._y0 is None:
            self._reset_state()
            return

        x0, y0 = self._x0, self._y0
        x1, y1 = img_x, img_y

        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = abs(x1 - x0) / 2.0
        ry = abs(y1 - y0) / 2.0

        # Only apply if the ellipse has non-zero area
        if rx > 0.0 and ry > 0.0:
            self._apply_ellipse(cx, cy, rx, ry)

        self._reset_state()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _apply_ellipse(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
    ) -> None:
        """Paint the ellipse onto the mask via MaskManager."""
        if self._canvas is None:
            return
        mask_manager = getattr(self._canvas, "_mask_manager", None)
        if mask_manager is not None:
            mask_manager.paint_ellipse(cx, cy, rx=rx, ry=ry, add=self._add_mode)
            self._canvas.tool_applied.emit()

    def _reset_state(self) -> None:
        """Clear drag state."""
        self._x0 = None
        self._y0 = None
        self._dragging = False
