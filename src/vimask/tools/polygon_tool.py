"""
vimask.tools.polygon_tool
--------------------------
PolygonTool – click-to-place vertex polygon drawing tool (stub).

The user clicks to add vertices one at a time; double-clicking (or pressing
Enter) closes the polygon and fills the interior.  Right-click or Escape
cancels the in-progress polygon without modifying the mask.

Phase 4 will implement the full scanline rasterisation logic.
For now every method is a fully-typed stub so that the rest of the
application can import and wire up the tool without errors.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vimask.tools.base_tool import BaseTool

if TYPE_CHECKING:
    from vimask.components.image_canvas import ImageCanvas


class PolygonTool(BaseTool):
    """
    Click-to-place polygon drawing tool.

    Interaction model
    -----------------
    * **Left-click** — add a vertex to the in-progress polygon.
    * **Double left-click** — add the final vertex and close / fill the polygon.
    * **Right-click / Escape** — cancel the in-progress polygon (no mask change).

    The in-progress polygon is displayed as a thin overlay line connecting
    the placed vertices back to the cursor position (rubber-band preview).
    Full overlay rendering is wired in Phase 3 / 4.

    Parameters
    ----------
    canvas:
        The :class:`~vimask.components.image_canvas.ImageCanvas` instance
        that this tool operates on.
    """

    def __init__(self, canvas: ImageCanvas | None = None) -> None:
        super().__init__(canvas=canvas)

        # Ordered list of (x, y) vertex positions in image pixel coordinates.
        self._vertices: list[tuple[float, float]] = []

        # Whether a polygon is currently being drawn (at least one vertex placed).
        self._in_progress: bool = False

        # Current cursor position — used for the rubber-band preview.
        self._cursor_pos: tuple[float, float] | None = None

    # ------------------------------------------------------------------
    # BaseTool interface
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """Called by ToolManager when this tool becomes the active tool."""
        super().activate()
        self._reset()

    def deactivate(self) -> None:
        """Called by ToolManager when another tool takes over."""
        self._reset()
        super().deactivate()

    # ------------------------------------------------------------------
    # Mouse event handlers
    # ------------------------------------------------------------------

    def on_mouse_press(self, img_x: float, img_y: float, event) -> None:
        """
        Handle a mouse press event.

        A single left-click adds a vertex.  A double-click closes the polygon.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in image pixel coordinates.
        event:
            The originating Qt mouse event (used to check button / modifiers).
        """
        from PySide6.QtCore import Qt

        if event.button() != Qt.MouseButton.LeftButton:
            return

        # Check for double-click: Qt fires a press event before the
        # doubleClick event; we detect it via the event type.
        from PySide6.QtCore import QEvent
        is_double = (event.type() == QEvent.Type.MouseButtonDblClick)

        self._vertices.append((img_x, img_y))
        self._in_progress = True

        if is_double and len(self._vertices) >= 3:
            self._commit()
        else:
            self._update_preview()

    def on_mouse_move(self, img_x: float, img_y: float, event) -> None:
        """
        Track the cursor position for the rubber-band preview line.

        Parameters
        ----------
        img_x, img_y:
            Current cursor position in image pixel coordinates.
        event:
            The originating Qt mouse event.
        """
        self._cursor_pos = (img_x, img_y)
        if self._in_progress:
            self._update_preview()

    def on_mouse_release(self, img_x: float, img_y: float, event) -> None:
        """
        Handle mouse release.

        Right-click cancels the in-progress polygon.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in image pixel coordinates.
        event:
            The originating Qt mouse event.
        """
        from PySide6.QtCore import Qt

        if event.button() == Qt.MouseButton.RightButton:
            self._cancel()

    def on_key_press(self, event) -> None:
        """
        Handle key press events forwarded from the canvas.

        * **Enter / Return** — close and commit the polygon (if >= 3 vertices).
        * **Escape** — cancel the in-progress polygon.
        * **Backspace / Delete** — remove the last placed vertex.

        Parameters
        ----------
        event:
            The originating Qt key event.
        """
        from PySide6.QtCore import Qt

        key = event.key()

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._in_progress and len(self._vertices) >= 3:
                self._commit()
        elif key == Qt.Key.Key_Escape:
            self._cancel()
        elif key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            if self._vertices:
                self._vertices.pop()
                if not self._vertices:
                    self._in_progress = False
                self._update_preview()

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def vertices(self) -> list[tuple[float, float]]:
        """
        Ordered list of placed vertex positions in image pixel coordinates.

        Each element is an ``(x, y)`` / ``(column, row)`` tuple.
        Returns an empty list when no polygon is in progress.
        """
        return list(self._vertices)

    @property
    def is_in_progress(self) -> bool:
        """``True`` when at least one vertex has been placed."""
        return self._in_progress

    @property
    def vertex_count(self) -> int:
        """Number of vertices placed so far."""
        return len(self._vertices)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _commit(self) -> None:
        """
        Close the polygon, fill the interior via matplotlib.path.Path, and reset.

        Uses ``matplotlib.path.Path.contains_points()`` to determine which image
        pixels fall inside the polygon — this correctly handles concave polygons.
        Requires at least 3 vertices; discards silently if fewer are present.
        """
        if len(self._vertices) < 3:
            self._reset()
            return

        if self._canvas is None:
            self._reset()
            return

        mask_manager = getattr(self._canvas, "_mask_manager", None)
        if mask_manager is None or mask_manager.mask is None:
            self._reset()
            return

        import numpy as np
        try:
            from matplotlib.path import Path as MplPath
        except ImportError:
            # Fallback: use bounding-box paint if matplotlib is unavailable
            mask_manager.paint_polygon(self._vertices, add=self._add_mode)
            if hasattr(self._canvas, "tool_applied"):
                self._canvas.tool_applied.emit()
            self._reset()
            return

        nrows, ncols = mask_manager.mask.shape

        # Build a grid of pixel-centre coordinates in (col, row) = (x, y) order,
        # matching the (x, y) convention used by the vertices.
        rows, cols = np.mgrid[0:nrows, 0:ncols]
        # points shape: (nrows*ncols, 2)  — each row is (col, row) = (x, y)
        points = np.column_stack([cols.ravel().astype(np.float64),
                                   rows.ravel().astype(np.float64)])

        # Create the path and test all pixel centres
        path = MplPath(self._vertices)
        inside = path.contains_points(points)          # bool array, length N
        inside_2d = inside.reshape(nrows, ncols)       # (H, W) bool mask

        if self._add_mode:
            mask_manager.mask[inside_2d] = True
        else:
            mask_manager.mask[inside_2d] = False

        if hasattr(self._canvas, "tool_applied"):
            self._canvas.tool_applied.emit()

        self._reset()

    def _cancel(self) -> None:
        """Discard the in-progress polygon without touching the mask."""
        self._reset()

    def _reset(self) -> None:
        """Clear all polygon state and remove the rubber-band preview."""
        self._vertices = []
        self._in_progress = False
        self._cursor_pos = None
        self._clear_preview()

    def _update_preview(self) -> None:
        """
        Redraw the rubber-band polygon preview overlay.

        Stub — full preview rendering (using pyqtgraph overlay items) is
        implemented in Phase 3/4.
        """
        # Phase 4: update a QGraphicsPolygonItem or pyqtgraph PlotDataItem
        # on the canvas with the current vertices + cursor position.
        pass

    def _clear_preview(self) -> None:
        """
        Remove the rubber-band polygon preview overlay from the canvas.

        Stub — full implementation in Phase 3/4.
        """
        pass
