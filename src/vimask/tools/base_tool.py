"""
vimask.tools.base_tool
----------------------
BaseTool – abstract base class for all VIMask drawing tools.

Every concrete drawing tool (Brush, Rectangle, Circle, Ellipse, Polygon)
must subclass :class:`BaseTool` and implement the abstract mouse-event
methods.  The base class provides:

  - A reference to the :class:`~vimask.components.image_canvas.ImageCanvas`
    and (optionally) the :class:`~vimask.core.mask_manager.MaskManager`.
  - Shared state: ``add_mode`` (True = add pixels, False = remove pixels)
    and ``brush_size``.
  - Lifecycle hooks: ``activate()`` / ``deactivate()``.
  - Abstract mouse-event interface: ``on_mouse_press``, ``on_mouse_move``,
    ``on_mouse_release``.
  - A ``cursor`` property that subclasses can override to supply a custom
    Qt cursor for the canvas while the tool is active.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

if TYPE_CHECKING:
    from PySide6.QtGui import QMouseEvent
    from vimask.components.image_canvas import ImageCanvas
    from vimask.core.mask_manager import MaskManager


class BaseTool(ABC):
    """
    Abstract base class for VIMask drawing tools.

    Subclasses must implement :meth:`on_mouse_press`, :meth:`on_mouse_move`,
    and :meth:`on_mouse_release`.  They may override :meth:`activate`,
    :meth:`deactivate`, and :attr:`cursor` as needed.

    Parameters
    ----------
    canvas:
        The :class:`~vimask.components.image_canvas.ImageCanvas` this tool
        operates on.  May be ``None`` during unit tests.
    mask_manager:
        Optional :class:`~vimask.core.mask_manager.MaskManager` instance.
        When provided, drawing operations should call its ``paint_*`` helpers.
        When ``None`` the tool should operate directly on the canvas mask
        array (for backwards compatibility during early integration phases).
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(
        self,
        canvas: Optional[ImageCanvas] = None,
        mask_manager: Optional[MaskManager] = None,
    ) -> None:
        self._canvas: Optional[ImageCanvas] = canvas
        self._mask_manager: Optional[MaskManager] = mask_manager

        # Shared drawing state
        self._add_mode: bool = True       # True = add pixels to mask
        self._brush_size: int = 3         # radius in pixels
        self._active: bool = False        # True while tool is the active tool

        # Drag tracking helpers (used by concrete subclasses)
        self._drag_start_x: Optional[float] = None
        self._drag_start_y: Optional[float] = None
        self._is_dragging: bool = False

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def canvas(self) -> Optional[ImageCanvas]:
        """The canvas this tool is attached to."""
        return self._canvas

    @canvas.setter
    def canvas(self, value: Optional[ImageCanvas]) -> None:
        self._canvas = value

    @property
    def mask_manager(self) -> Optional[MaskManager]:
        """The mask manager this tool writes to, or *None*."""
        return self._mask_manager

    @mask_manager.setter
    def mask_manager(self, value: Optional[MaskManager]) -> None:
        self._mask_manager = value

    @property
    def add_mode(self) -> bool:
        """
        ``True`` when painting **adds** pixels to the mask;
        ``False`` when painting **removes** pixels from the mask.
        """
        return self._add_mode

    @property
    def brush_size(self) -> int:
        """Current brush radius in pixels (1–50)."""
        return self._brush_size

    @property
    def is_active(self) -> bool:
        """``True`` while this tool is the currently active tool."""
        return self._active

    @property
    def cursor(self) -> QCursor:
        """
        Qt cursor to display on the canvas while this tool is active.

        Subclasses may override this to return a custom cursor (e.g. a
        circular cursor whose size tracks the brush radius).

        Default: crosshair cursor.
        """
        return QCursor(Qt.CursorShape.CrossCursor)

    @property
    def name(self) -> str:
        """
        Human-readable tool name.

        Derived from the class name by default (e.g. ``"BrushTool"``).
        Override in subclasses to return a shorter label like ``"Brush"``.
        """
        return type(self).__name__

    @property
    def key(self) -> str:
        """
        Short identifier key as used in :class:`~vimask.core.tool_manager.ToolManager`.

        Derived from the class name by default (e.g. ``"brushtool"``).
        Concrete subclasses should override this to match the key they are
        registered under (e.g. ``"brush"``).
        """
        return type(self).__name__.lower().replace("tool", "")

    # ------------------------------------------------------------------
    # State setters (called by ToolManager to synchronise shared state)
    # ------------------------------------------------------------------

    def set_add_mode(self, add: bool) -> None:
        """
        Set Add (``True``) or Remove (``False``) mask mode.

        Parameters
        ----------
        add:
            ``True`` → painting adds pixels to the mask.
            ``False`` → painting removes pixels from the mask.
        """
        self._add_mode = bool(add)

    def set_brush_size(self, size: int) -> None:
        """
        Set the brush radius.

        Parameters
        ----------
        size:
            Radius in pixels; clamped to [1, 50].
        """
        self._brush_size = max(1, min(50, int(size)))

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def activate(self) -> None:
        """
        Called by :class:`~vimask.core.tool_manager.ToolManager` when this
        tool becomes the active tool.

        The default implementation sets :attr:`is_active` to ``True`` and,
        if a canvas is attached, applies the tool's cursor.  Override to add
        tool-specific setup (e.g. showing a rubber-band overlay).

        Always call ``super().activate()`` when overriding.
        """
        self._active = True
        self._reset_drag_state()
        if self._canvas is not None:
            self._canvas.setCursor(self.cursor)

    def deactivate(self) -> None:
        """
        Called by :class:`~vimask.core.tool_manager.ToolManager` when this
        tool is no longer the active tool.

        The default implementation sets :attr:`is_active` to ``False``,
        resets the drag state, and restores the default canvas cursor.
        Override to clean up tool-specific overlays / rubber bands.

        Always call ``super().deactivate()`` when overriding.
        """
        self._active = False
        self._reset_drag_state()
        if self._canvas is not None:
            self._canvas.setCursor(QCursor(Qt.CursorShape.ArrowCursor))

    # ------------------------------------------------------------------
    # Abstract mouse-event interface
    # ------------------------------------------------------------------

    @abstractmethod
    def on_mouse_press(
        self,
        img_x: float,
        img_y: float,
        event: QMouseEvent,
    ) -> None:
        """
        Handle a mouse-button press over the image canvas.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in 0-based image-pixel coordinates (float).
        event:
            The original :class:`~PySide6.QtGui.QMouseEvent`.
        """
        ...

    @abstractmethod
    def on_mouse_move(
        self,
        img_x: float,
        img_y: float,
        event: QMouseEvent,
    ) -> None:
        """
        Handle a mouse-move event over the image canvas.

        This is called for *all* moves (with and without a button held down).
        Subclasses should check ``event.buttons()`` to distinguish dragging
        from simple hovering.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in 0-based image-pixel coordinates (float).
        event:
            The original :class:`~PySide6.QtGui.QMouseEvent`.
        """
        ...

    @abstractmethod
    def on_mouse_release(
        self,
        img_x: float,
        img_y: float,
        event: QMouseEvent,
    ) -> None:
        """
        Handle a mouse-button release over the image canvas.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in 0-based image-pixel coordinates (float).
        event:
            The original :class:`~PySide6.QtGui.QMouseEvent`.
        """
        ...

    # ------------------------------------------------------------------
    # Protected helpers for subclasses
    # ------------------------------------------------------------------

    def _begin_drag(self, img_x: float, img_y: float) -> None:
        """Record the drag start position and set the dragging flag."""
        self._drag_start_x = img_x
        self._drag_start_y = img_y
        self._is_dragging = True

    def _end_drag(self) -> None:
        """Clear the drag state."""
        self._reset_drag_state()

    def _reset_drag_state(self) -> None:
        """Reset all drag-tracking fields to their default (idle) state."""
        self._drag_start_x = None
        self._drag_start_y = None
        self._is_dragging = False

    def _notify_canvas(self) -> None:
        """
        Emit the ``tool_applied`` signal on the canvas (if attached) to
        request a repaint after a drawing operation.
        """
        if self._canvas is not None and hasattr(self._canvas, "tool_applied"):
            self._canvas.tool_applied.emit()

    @staticmethod
    def _is_left_button(event) -> bool:
        """Return ``True`` when *event* was triggered by the primary (left) mouse button."""
        from PySide6.QtCore import Qt

        return event.button() == Qt.MouseButton.LeftButton

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        mode = "add" if self._add_mode else "remove"
        return (
            f"{type(self).__name__}("
            f"active={self._active}, "
            f"mode={mode}, "
            f"brush_size={self._brush_size})"
        )
