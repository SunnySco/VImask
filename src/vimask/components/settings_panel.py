"""
vimask.components.settings_panel
---------------------------------
SettingsPanel – a lightweight side-panel widget (kept for backwards
compatibility) and SettingsDialog – a full QDialog for application
preferences, persisted via QSettings.

SettingsDialog exposes controls for:
  • Default scaling mode and colormap
  • Mask overlay colour (via QColorDialog) and opacity (QSlider)
  • Default brush size (QSpinBox)

Values are read from QSettings on open and written back on OK.
A "Reset to Defaults" button restores hardcoded defaults without saving.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QSettings, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

_DEFAULTS: dict = {
    "scaling":   "ZScale",
    "colormap":  "Gray",
    "opacity":   0.5,
    "overlay_r": 255,
    "overlay_g": 0,
    "overlay_b": 0,
    "brush":     3,
}

_SCALING_MODES = ["ZScale", "Linear", "Log", "Square Root", "Squared", "MinMax"]
_COLORMAPS     = ["Gray", "Heat", "Cool", "Rainbow", "Viridis"]


# ---------------------------------------------------------------------------
# SettingsDialog  (T33)
# ---------------------------------------------------------------------------

class SettingsDialog(QDialog):
    """
    Full-featured Preferences dialog backed by QSettings.

    Usage
    -----
    ::

        dlg = SettingsDialog(parent=self)
        dlg.set_scaling(current_scaling)
        dlg.set_colormap(current_colormap)
        dlg.set_opacity(current_opacity)
        dlg.set_overlay_color(current_rgb)
        dlg.set_brush_size(current_brush)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            scaling = dlg.scaling()
            colormap = dlg.colormap()
            opacity  = dlg.opacity()
            rgb      = dlg.overlay_color()
            brush    = dlg.brush_size()
    """

    _QSETTINGS_ORG = "VIMask"
    _QSETTINGS_APP = "VIMask"

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Preferences")
        self.setMinimumWidth(380)
        self.setModal(True)

        # Internal overlay colour (RGB tuple)
        self._overlay_rgb: tuple[int, int, int] = (
            _DEFAULTS["overlay_r"],
            _DEFAULTS["overlay_g"],
            _DEFAULTS["overlay_b"],
        )

        self._build_ui()
        self._load_settings()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        root.addWidget(self._build_display_group())
        root.addWidget(self._build_mask_group())
        root.addWidget(self._build_brush_group())
        root.addStretch(1)
        root.addWidget(self._build_button_box())

    def _build_display_group(self) -> QGroupBox:
        grp = QGroupBox("Display")
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._scaling_combo = QComboBox()
        self._scaling_combo.addItems(_SCALING_MODES)
        form.addRow("Default scaling:", self._scaling_combo)

        self._colormap_combo = QComboBox()
        self._colormap_combo.addItems(_COLORMAPS)
        form.addRow("Default colormap:", self._colormap_combo)

        return grp

    def _build_mask_group(self) -> QGroupBox:
        grp = QGroupBox("Mask Overlay")
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Colour picker button with swatch
        colour_row = QHBoxLayout()
        self._colour_swatch = QLabel()
        self._colour_swatch.setFixedSize(24, 24)
        self._colour_swatch.setStyleSheet(
            f"background: rgb({self._overlay_rgb[0]},{self._overlay_rgb[1]},{self._overlay_rgb[2]});"
            " border: 1px solid #888;"
        )
        self._colour_btn = QPushButton("Choose colour…")
        self._colour_btn.clicked.connect(self._on_pick_colour)
        colour_row.addWidget(self._colour_swatch)
        colour_row.addWidget(self._colour_btn)
        colour_row.addStretch()
        form.addRow("Overlay colour:", colour_row)

        # Opacity slider + label
        opacity_row = QHBoxLayout()
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(50)
        self._opacity_slider.setTickInterval(10)
        self._opacity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._opacity_slider.setToolTip("Mask overlay opacity (0–100 %)")
        self._opacity_pct_lbl = QLabel("50 %")
        self._opacity_pct_lbl.setFixedWidth(40)
        self._opacity_pct_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._opacity_slider.valueChanged.connect(
            lambda v: self._opacity_pct_lbl.setText(f"{v} %")
        )
        opacity_row.addWidget(self._opacity_slider)
        opacity_row.addWidget(self._opacity_pct_lbl)
        form.addRow("Opacity:", opacity_row)

        return grp

    def _build_brush_group(self) -> QGroupBox:
        grp = QGroupBox("Drawing")
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._brush_spin = QSpinBox()
        self._brush_spin.setRange(1, 50)
        self._brush_spin.setValue(3)
        self._brush_spin.setSuffix(" px")
        self._brush_spin.setToolTip("Default brush radius in pixels")
        form.addRow("Default brush size:", self._brush_spin)

        return grp

    def _build_button_box(self) -> QDialogButtonBox:
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults,
        )
        box.accepted.connect(self._on_ok)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
            self._reset_defaults
        )
        return box

    # ------------------------------------------------------------------
    # QSettings persistence
    # ------------------------------------------------------------------

    def _load_settings(self) -> None:
        s = QSettings(self._QSETTINGS_ORG, self._QSETTINGS_APP)
        self.set_scaling(str(s.value("display/scaling_mode", _DEFAULTS["scaling"])))
        self.set_colormap(str(s.value("display/colormap", _DEFAULTS["colormap"])))
        self.set_opacity(float(s.value("mask/opacity", _DEFAULTS["opacity"])))
        r = int(s.value("mask/overlay_r", _DEFAULTS["overlay_r"]))
        g = int(s.value("mask/overlay_g", _DEFAULTS["overlay_g"]))
        b = int(s.value("mask/overlay_b", _DEFAULTS["overlay_b"]))
        self.set_overlay_color((r, g, b))
        self.set_brush_size(int(s.value("brush/default_size", _DEFAULTS["brush"])))

    def _on_ok(self) -> None:
        s = QSettings(self._QSETTINGS_ORG, self._QSETTINGS_APP)
        s.setValue("display/scaling_mode", self.scaling())
        s.setValue("display/colormap",     self.colormap())
        s.setValue("mask/opacity",         self.opacity())
        s.setValue("mask/overlay_r",       self._overlay_rgb[0])
        s.setValue("mask/overlay_g",       self._overlay_rgb[1])
        s.setValue("mask/overlay_b",       self._overlay_rgb[2])
        s.setValue("brush/default_size",   self.brush_size())
        self.accept()

    def _reset_defaults(self) -> None:
        """Restore widgets to hardcoded defaults (does NOT save)."""
        self.set_scaling(_DEFAULTS["scaling"])
        self.set_colormap(_DEFAULTS["colormap"])
        self.set_opacity(_DEFAULTS["opacity"])
        self.set_overlay_color(
            (_DEFAULTS["overlay_r"], _DEFAULTS["overlay_g"], _DEFAULTS["overlay_b"])
        )
        self.set_brush_size(_DEFAULTS["brush"])

    # ------------------------------------------------------------------
    # Internal slots
    # ------------------------------------------------------------------

    def _on_pick_colour(self) -> None:
        initial = QColor(*self._overlay_rgb)
        colour = QColorDialog.getColor(initial, self, "Choose overlay colour")
        if colour.isValid():
            self.set_overlay_color((colour.red(), colour.green(), colour.blue()))

    # ------------------------------------------------------------------
    # Public getters / setters
    # ------------------------------------------------------------------

    def scaling(self) -> str:
        return self._scaling_combo.currentText()

    def set_scaling(self, name: str) -> None:
        idx = self._scaling_combo.findText(name)
        if idx >= 0:
            self._scaling_combo.setCurrentIndex(idx)

    def colormap(self) -> str:
        return self._colormap_combo.currentText()

    def set_colormap(self, name: str) -> None:
        idx = self._colormap_combo.findText(name)
        if idx >= 0:
            self._colormap_combo.setCurrentIndex(idx)

    def opacity(self) -> float:
        return self._opacity_slider.value() / 100.0

    def set_opacity(self, opacity: float) -> None:
        val = int(round(max(0.0, min(1.0, opacity)) * 100))
        self._opacity_slider.setValue(val)
        self._opacity_pct_lbl.setText(f"{val} %")

    def overlay_color(self) -> tuple[int, int, int]:
        return self._overlay_rgb

    def set_overlay_color(self, rgb: tuple[int, int, int]) -> None:
        self._overlay_rgb = (rgb[0], rgb[1], rgb[2])
        self._colour_swatch.setStyleSheet(
            f"background: rgb({rgb[0]},{rgb[1]},{rgb[2]});"
            " border: 1px solid #888;"
        )

    def brush_size(self) -> int:
        return self._brush_spin.value()

    def set_brush_size(self, size: int) -> None:
        self._brush_spin.setValue(max(1, min(50, size)))


# ---------------------------------------------------------------------------
# SettingsPanel – lightweight side-panel widget (backwards-compatible stub)
# ---------------------------------------------------------------------------

class SettingsPanel(QWidget):
    """
    Compact side-panel widget for inline settings.

    Kept for backwards compatibility.  For the full preferences experience,
    use :class:`SettingsDialog` instead.

    Signals
    -------
    mask_opacity_changed(float)
        Emitted when the opacity slider moves; value in [0.0, 1.0].
    default_brush_size_changed(int)
        Emitted when the brush spinbox changes.
    """

    mask_opacity_changed: Signal = Signal(float)
    default_brush_size_changed: Signal = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(220)
        self._build_ui()

    @property
    def mask_opacity(self) -> float:
        return self._opacity_slider.value() / 100.0

    def set_mask_opacity(self, opacity: float) -> None:
        value = int(round(max(0.0, min(1.0, opacity)) * 100))
        self._opacity_slider.blockSignals(True)
        self._opacity_slider.setValue(value)
        self._opacity_slider.blockSignals(False)
        self._opacity_pct_label.setText(f"{value} %")

    @property
    def default_brush_size(self) -> int:
        return self._brush_spinbox.value()

    def set_default_brush_size(self, size: int) -> None:
        self._brush_spinbox.blockSignals(True)
        self._brush_spinbox.setValue(max(1, min(50, size)))
        self._brush_spinbox.blockSignals(False)

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(12)

        mask_group = QGroupBox("Mask Overlay", self)
        mask_form = QFormLayout(mask_group)
        mask_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal, self)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(50)
        self._opacity_slider.setTickInterval(10)
        self._opacity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._opacity_pct_label = QLabel("50 %", self)
        self._opacity_pct_label.setFixedWidth(38)
        self._opacity_pct_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)
        mask_form.addRow("Opacity:", self._opacity_slider)
        mask_form.addRow("", self._opacity_pct_label)
        root_layout.addWidget(mask_group)

        brush_group = QGroupBox("Drawing", self)
        brush_form = QFormLayout(brush_group)
        brush_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._brush_spinbox = QSpinBox(self)
        self._brush_spinbox.setRange(1, 50)
        self._brush_spinbox.setValue(3)
        self._brush_spinbox.setSuffix(" px")
        self._brush_spinbox.valueChanged.connect(self.default_brush_size_changed)
        brush_form.addRow("Default brush:", self._brush_spinbox)
        root_layout.addWidget(brush_group)
        root_layout.addStretch(1)

    def _on_opacity_changed(self, value: int) -> None:
        self._opacity_pct_label.setText(f"{value} %")
        self.mask_opacity_changed.emit(value / 100.0)
