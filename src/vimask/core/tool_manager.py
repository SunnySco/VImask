"""
vimask.core.tool_manager
------------------------
ToolManager – registry and lifecycle manager for drawing tools.

Responsibilities
----------------
- Register available tool classes by name key.
- Instantiate and cache tool objects on demand.
- Track the currently active tool and delegate activation / deactivation.
- Provide the ImageCanvas with the right tool instance when the user
  switches tools via the toolbar or menu.

Phase 1 stub: the full public interface is defined here so the rest of
the application can import and wire up the manager without errors.
All drawing logic is implemented in the individual tool modules
(Phase 4).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vimask.components.image_canvas import ImageCanvas
    from vimask.tools.base_tool import BaseTool


# ---------------------------------------------------------------------------
# ToolManager
# ---------------------------------------------------------------------------

class ToolManager:
    """
    Central registry and lifecycle manager for VIMask drawing tools.

    Usage
    -----
    Instantiate once in ``MainWindow.__init__``, passing the canvas::

        self._tool_manager = ToolManager(self._canvas)
        self._tool_manager.set_active_tool("brush")

    The manager keeps a dict of ``{tool_key: BaseTool_instance}`` and
    calls ``tool.activate()`` / ``tool.deactivate()`` when switching.

    Parameters
    ----------
    canvas:
        The :class:`~vimask.components.image_canvas.ImageCanvas` instance
        that receives mouse events and holds the mask array.
    """

    # Keys that the UI knows about (must match toolbar / menu definitions)
    TOOL_KEYS: tuple[str, ...] = ("brush", "rect", "circle", "ellipse", "polygon")

    def __init__(self, canvas: ImageCanvas | None = None) -> None:
        self._canvas: ImageCanvas | None = canvas
        self._tools: dict[str, BaseTool] = {}        # lazily populated
        self._active_key: str | None = None
        self._add_mode: bool = True                  # True = add, False = remove
        self._brush_size: int = 3

        # Register built-in tools (imports deferred to avoid circular imports
        # and to keep startup fast when tools are not yet used).
        self._register_builtin_tools()

    # ------------------------------------------------------------------
    # Tool registration
    # ------------------------------------------------------------------

    def _register_builtin_tools(self) -> None:
        """
        Import and register all built-in tool classes.

        Each tool is registered lazily – the class is imported here but
        an instance is only created on first use via :meth:`get_tool`.
        """
        # Deferred imports so that tool modules can safely import from core
        # without creating circular-import problems at module load time.
        try:
            from vimask.tools.brush_tool import BrushTool
            self._tool_classes: dict[str, type[BaseTool]] = {
                "brush": BrushTool,
            }
        except ImportError:
            self._tool_classes = {}

        try:
            from vimask.tools.rectangle_tool import RectangleTool
            self._tool_classes["rect"] = RectangleTool
        except ImportError:
            pass

        try:
            from vimask.tools.circle_tool import CircleTool
            self._tool_classes["circle"] = CircleTool
        except ImportError:
            pass

        try:
            from vimask.tools.ellipse_tool import EllipseTool
            self._tool_classes["ellipse"] = EllipseTool
        except ImportError:
            pass

        try:
            from vimask.tools.polygon_tool import PolygonTool
            self._tool_classes["polygon"] = PolygonTool
        except ImportError:
            pass

    def register_tool(self, key: str, tool_class: type[BaseTool]) -> None:
        """
        Register a custom tool class under *key*.

        Replaces any existing registration for *key*.  If a cached instance
        exists for *key* it is discarded so the new class is used on next
        activation.

        Parameters
        ----------
        key:
            Short identifier string, e.g. ``"brush"``.
        tool_class:
            A class (not instance) that is a subclass of
            :class:`~vimask.tools.base_tool.BaseTool`.
        """
        self._tool_classes[key] = tool_class
        # Invalidate any cached instance so the new class is used next time.
        self._tools.pop(key, None)

    # ------------------------------------------------------------------
    # Tool access & activation
    # ------------------------------------------------------------------

    def get_tool(self, key: str) -> BaseTool | None:
        """
        Return the tool instance for *key*, creating it if necessary.

        Returns *None* if *key* is not registered.

        Parameters
        ----------
        key:
            Tool identifier (see :attr:`TOOL_KEYS`).
        """
        if key not in self._tool_classes:
            return None

        if key not in self._tools:
            tool_class = self._tool_classes[key]
            self._tools[key] = tool_class(canvas=self._canvas)
            # Apply current shared state to the freshly created tool.
            self._apply_state_to_tool(self._tools[key])

        return self._tools[key]

    def set_active_tool(self, key: str) -> None:
        """
        Switch the active drawing tool to *key*.

        Calls ``deactivate()`` on the previously active tool (if any) and
        ``activate()`` on the new one.  Also updates the canvas so it
        receives events from the correct tool instance.

        Parameters
        ----------
        key:
            Tool identifier.  If *key* is not registered this is a no-op
            and a warning is printed.
        """
        if key == self._active_key:
            return

        # Deactivate current tool
        if self._active_key is not None:
            old_tool = self._tools.get(self._active_key)
            if old_tool is not None:
                old_tool.deactivate()

        new_tool = self.get_tool(key)
        if new_tool is None:
            print(f"[ToolManager] Warning: unknown tool key '{key}' – ignoring.")
            return

        self._active_key = key
        new_tool.activate()

        # Hand the tool to the canvas so it receives mouse events.
        if self._canvas is not None:
            self._canvas.set_active_tool(new_tool)

    @property
    def active_tool_key(self) -> str | None:
        """Key of the currently active tool, or *None* if none is active."""
        return self._active_key

    @property
    def active_tool(self) -> BaseTool | None:
        """Currently active :class:`~vimask.tools.base_tool.BaseTool` instance."""
        if self._active_key is None:
            return None
        return self._tools.get(self._active_key)

    # ------------------------------------------------------------------
    # Shared tool state
    # ------------------------------------------------------------------

    def set_add_mode(self, add: bool) -> None:
        """
        Set Add (``True``) or Remove (``False``) mask mode for all tools.

        Parameters
        ----------
        add:
            ``True`` → painting adds pixels to the mask.
            ``False`` → painting removes pixels from the mask.
        """
        self._add_mode = add
        for tool in self._tools.values():
            tool.set_add_mode(add)

    @property
    def is_add_mode(self) -> bool:
        """``True`` when in Add mode, ``False`` when in Remove mode."""
        return self._add_mode

    def set_brush_size(self, size: int) -> None:
        """
        Update the brush radius for all tools that support it.

        Parameters
        ----------
        size:
            Brush radius in pixels (1–50).
        """
        self._brush_size = max(1, min(50, int(size)))
        for tool in self._tools.values():
            if hasattr(tool, "set_brush_size"):
                tool.set_brush_size(self._brush_size)

    @property
    def brush_size(self) -> int:
        """Current brush size in pixels."""
        return self._brush_size

    # ------------------------------------------------------------------
    # Canvas reference
    # ------------------------------------------------------------------

    def set_canvas(self, canvas: ImageCanvas) -> None:
        """
        Attach (or replace) the canvas reference.

        Also propagates the canvas to all already-instantiated tools and
        updates the active-tool pointer on the canvas.

        Parameters
        ----------
        canvas:
            The :class:`~vimask.components.image_canvas.ImageCanvas` to use.
        """
        self._canvas = canvas
        for tool in self._tools.values():
            tool.canvas = canvas
        if self._active_key is not None:
            active = self._tools.get(self._active_key)
            if active is not None:
                canvas.set_active_tool(active)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _apply_state_to_tool(self, tool: BaseTool) -> None:
        """Push current shared state onto a freshly created tool instance."""
        tool.set_add_mode(self._add_mode)
        if hasattr(tool, "set_brush_size"):
            tool.set_brush_size(self._brush_size)
