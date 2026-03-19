"""
vimask.components.toolbar
~~~~~~~~~~~~~~~~~~~~~~~~~
VIMaskToolbar – the main application toolbar.

Provides:
  - File operations  : Open, Export FITS, Export NumPy
  - Drawing tools    : Brush / Rect / Circle / Ellipse / Polygon  (exclusive)
  - Mask mode toggle : Add / Remove
  - Scaling mode     : QComboBox
  - Colormap         : QComboBox
  - Mask visibility  : checkable toggle
  - Clear All        : one-shot action
  - Brush size       : QSpinBox (1–50, default 3)
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QActionGroup, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QSizePolicy,
    QSpinBox,
    QToolBar,
    QWidget,
)


class VIMaskToolbar(QToolBar):
    """Main toolbar for VIMask.

    Emits high-level signals that ``MainWindow`` connects to its own slots so
    that the toolbar itself stays free of business-logic.
    """

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    # File ops
    open_requested = Signal()
    export_fits_requested = Signal()
    export_numpy_requested = Signal()

    # Tool selection  (tool name: "brush" | "rect" | "circle" | "ellipse" | "polygon")
    tool_changed = Signal(str)

    # Add/Remove mask mode  (True = Add, False = Remove)
    mode_changed = Signal(bool)

    # Scaling / colormap
    scaling_changed = Signal(str)
    colormap_changed = Signal(str)

    # Mask visibility
    mask_visibility_changed = Signal(bool)

    # Clear all
    clear_all_requested = Signal()

    # Brush size
    brush_size_changed = Signal(int)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    SCALING_MODES: list[str] = ["ZScale", "Linear", "Log", "Square Root", "Squared", "MinMax"]
    COLORMAPS: list[str] = ["Gray", "Heat", "Cool", "Rainbow", "Viridis"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Main Toolbar", parent)
        self.setMovable(False)

        self._build_file_ops()
        self._add_separator()
        self._build_tool_buttons()
        self._add_separator()
        self._build_mode_toggle()
        self._add_separator()
        self._build_scaling_combo()
        self._add_separator()
        self._build_colormap_combo()
        self._add_separator()
        self._build_mask_controls()
        self._add_separator()
        self._build_brush_spinbox()

    # ------------------------------------------------------------------
    # Private builders
    # ------------------------------------------------------------------

    def _add_separator(self) -> None:
        self.addSeparator()

    def _build_file_ops(self) -> None:
        """Open / Export FITS / Export NumPy buttons."""
        self._act_open = QAction("Open", self)
        self._act_open.setToolTip("Open FITS file  (Ctrl+O)")
        self._act_open.triggered.connect(self.open_requested)
        self.addAction(self._act_open)

        self._act_export_fits = QAction("Export FITS", self)
        self._act_export_fits.setToolTip("Export mask as FITS  (Ctrl+S)")
        self._act_export_fits.triggered.connect(self.export_fits_requested)
        self.addAction(self._act_export_fits)

        self._act_export_npy = QAction("Export NumPy", self)
        self._act_export_npy.setToolTip("Export mask as NumPy .npy  (Ctrl+Shift+S)")
        self._act_export_npy.triggered.connect(self.export_numpy_requested)
        self.addAction(self._act_export_npy)

    def _build_tool_buttons(self) -> None:
        """Exclusive drawing-tool action group."""
        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)

        tool_defs: list[tuple[str, str, str]] = [
            ("Brush",   "B",  "brush"),
            ("Rect",    "R",  "rect"),
            ("Circle",  "C",  "circle"),
            ("Ellipse", "E",  "ellipse"),
            ("Polygon", "P",  "polygon"),
        ]

        self._tool_actions: dict[str, QAction] = {}

        for label, shortcut, key in tool_defs:
            act = QAction(label, self)
            act.setCheckable(True)
            act.setToolTip(f"{label} tool  ({shortcut})")
            act.setData(key)
            self._tool_group.addAction(act)
            self.addAction(act)
            self._tool_actions[key] = act

        # Default: Brush selected
        self._tool_actions["brush"].setChecked(True)

        self._tool_group.triggered.connect(self._on_tool_triggered)

    def _build_mode_toggle(self) -> None:
        """Add / Remove mask mode toggle button."""
        self._act_add_mode = QAction("Add Mode", self)
        self._act_add_mode.setCheckable(True)
        self._act_add_mode.setChecked(True)
        self._act_add_mode.setToolTip(
            "Toggle Add / Remove mask mode  (A)\n"
            "Checked = Add pixels to mask\n"
            "Unchecked = Remove pixels from mask"
        )
        self._act_add_mode.toggled.connect(self._on_mode_toggled)
        self.addAction(self._act_add_mode)

    def _build_scaling_combo(self) -> None:
        """Scaling mode label + QComboBox."""
        lbl = QLabel("Scale:")
        lbl.setContentsMargins(4, 0, 2, 0)
        self.addWidget(lbl)

        self._scaling_combo = QComboBox(self)
        self._scaling_combo.addItems(self.SCALING_MODES)
        self._scaling_combo.setToolTip("Image scaling / stretch mode")
        # Default: ZScale (index 0 in our list)
        self._scaling_combo.setCurrentIndex(0)
        self._scaling_combo.currentTextChanged.connect(self.scaling_changed)
        self.addWidget(self._scaling_combo)

    def _build_colormap_combo(self) -> None:
        """Colormap label + QComboBox."""
        lbl = QLabel("Cmap:")
        lbl.setContentsMargins(4, 0, 2, 0)
        self.addWidget(lbl)

        self._colormap_combo = QComboBox(self)
        self._colormap_combo.addItems(self.COLORMAPS)
        self._colormap_combo.setToolTip("Image colormap")
        # Default: Gray (index 0)
        self._colormap_combo.setCurrentIndex(0)
        self._colormap_combo.currentTextChanged.connect(self.colormap_changed)
        self.addWidget(self._colormap_combo)

    def _build_mask_controls(self) -> None:
        """Toggle mask visibility + Clear All."""
        self._act_toggle_mask = QAction("Mask On", self)
        self._act_toggle_mask.setCheckable(True)
        self._act_toggle_mask.setChecked(True)
        self._act_toggle_mask.setToolTip("Toggle mask overlay visibility  (M)")
        self._act_toggle_mask.toggled.connect(self._on_mask_visibility_toggled)
        self.addAction(self._act_toggle_mask)

        self._act_clear = QAction("Clear All", self)
        self._act_clear.setToolTip("Clear entire mask  (Delete)")
        self._act_clear.triggered.connect(self.clear_all_requested)
        self.addAction(self._act_clear)

    def _build_brush_spinbox(self) -> None:
        """Brush size label + QSpinBox."""
        lbl = QLabel("Brush:")
        lbl.setContentsMargins(4, 0, 2, 0)
        self.addWidget(lbl)

        self._brush_spinbox = QSpinBox(self)
        self._brush_spinbox.setRange(1, 50)
        self._brush_spinbox.setValue(3)
        self._brush_spinbox.setSuffix(" px")
        self._brush_spinbox.setToolTip("Brush radius in pixels (1–50)")
        self._brush_spinbox.setFixedWidth(72)
        self._brush_spinbox.valueChanged.connect(self.brush_size_changed)
        self.addWidget(self._brush_spinbox)

    # ------------------------------------------------------------------
    # Internal slots
    # ------------------------------------------------------------------

    def _on_tool_triggered(self, action: QAction) -> None:
        key: str = action.data()
        self.tool_changed.emit(key)

    def _on_mode_toggled(self, checked: bool) -> None:
        # Update the button text to reflect current mode
        self._act_add_mode.setText("Add Mode" if checked else "Remove Mode")
        self.mode_changed.emit(checked)

    def _on_mask_visibility_toggled(self, checked: bool) -> None:
        self._act_toggle_mask.setText("Mask On" if checked else "Mask Off")
        self.mask_visibility_changed.emit(checked)

    # ------------------------------------------------------------------
    # Public helpers (called from MainWindow to keep state in sync)
    # ------------------------------------------------------------------

    def set_tool(self, key: str) -> None:
        """Programmatically select a tool by its key string."""
        act = self._tool_actions.get(key)
        if act is not None:
            act.setChecked(True)

    def set_add_mode(self, add: bool) -> None:
        """Programmatically set Add (True) or Remove (False) mode."""
        self._act_add_mode.setChecked(add)

    def set_scaling(self, name: str) -> None:
        """Programmatically set the scaling combo value."""
        idx = self._scaling_combo.findText(name)
        if idx >= 0:
            self._scaling_combo.setCurrentIndex(idx)

    def set_colormap(self, name: str) -> None:
        """Programmatically set the colormap combo value."""
        idx = self._colormap_combo.findText(name)
        if idx >= 0:
            self._colormap_combo.setCurrentIndex(idx)

    def set_mask_visible(self, visible: bool) -> None:
        """Programmatically toggle mask visibility."""
        self._act_toggle_mask.setChecked(visible)

    def set_brush_size(self, size: int) -> None:
        """Programmatically set the brush size spinbox."""
        self._brush_spinbox.setValue(size)

    # ------------------------------------------------------------------
    # Read-only properties
    # ------------------------------------------------------------------

    @property
    def current_tool(self) -> str:
        """Currently selected tool key."""
        act = self._tool_group.checkedAction()
        return act.data() if act is not None else "brush"

    @property
    def is_add_mode(self) -> bool:
        """True when in Add mode, False for Remove mode."""
        return self._act_add_mode.isChecked()

    @property
    def current_scaling(self) -> str:
        return self._scaling_combo.currentText()

    @property
    def current_colormap(self) -> str:
        return self._colormap_combo.currentText()

    @property
    def brush_size(self) -> int:
        return self._brush_spinbox.value()
