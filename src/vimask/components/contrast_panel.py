"""
vimask.components.contrast_panel
---------------------------------
Contrast / stretch control panel widget (stub for Phase 3).

Provides a QWidget with controls for:
  - Manual vmin / vmax entry (QDoubleSpinBox)
  - Auto-reset to computed scaling limits (QPushButton)
  - A simple histogram display area (placeholder label, replaced in Phase 3)
  - Opacity slider for the mask overlay

The panel emits signals so that MainWindow / DisplayController can react
without any direct coupling to this widget's internals.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class ContrastPanel(QWidget):
    """
    Side-panel widget for contrast / stretch / opacity controls.

    Signals
    -------
    vmin_changed(float)
        Emitted when the user edits the vmin spin-box and commits.
    vmax_changed(float)
        Emitted when the user edits the vmax spin-box and commits.
    auto_scale_requested()
        Emitted when the "Auto" button is pressed.
    opacity_changed(float)
        Emitted when the mask-opacity slider moves; value in [0.0, 1.0].
    """

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    vmin_changed: Signal = Signal(float)
    vmax_changed: Signal = Signal(float)
    auto_scale_requested: Signal = Signal()
    opacity_changed: Signal = Signal(float)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setMinimumWidth(200)
        self.setMaximumWidth(320)
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(6, 6, 6, 6)
        root_layout.setSpacing(8)

        root_layout.addWidget(self._build_histogram_group())
        root_layout.addWidget(self._build_levels_group())
        root_layout.addWidget(self._build_opacity_group())
        root_layout.addStretch()

        self.setLayout(root_layout)

    # ------------------------------------------------------------------
    # Private builders
    # ------------------------------------------------------------------

    def _build_histogram_group(self) -> QGroupBox:
        """Placeholder for the pixel-value histogram (Phase 3)."""
        group = QGroupBox("Histogram")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(6, 6, 6, 6)

        self._histogram_placeholder = QLabel("(histogram — Phase 3)")
        self._histogram_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._histogram_placeholder.setMinimumHeight(80)
        self._histogram_placeholder.setStyleSheet(
            "color: #888; border: 1px dashed #555; border-radius: 3px;"
        )

        layout.addWidget(self._histogram_placeholder)
        return group

    def _build_levels_group(self) -> QGroupBox:
        """vmin / vmax spin-boxes and Auto button."""
        group = QGroupBox("Levels")
        form = QFormLayout(group)
        form.setContentsMargins(6, 6, 6, 6)
        form.setSpacing(6)

        # vmin
        self._vmin_spin = QDoubleSpinBox()
        self._vmin_spin.setDecimals(4)
        self._vmin_spin.setRange(-1e15, 1e15)
        self._vmin_spin.setValue(0.0)
        self._vmin_spin.setSingleStep(1.0)
        self._vmin_spin.setToolTip("Minimum display value (black point)")
        self._vmin_spin.editingFinished.connect(self._on_vmin_edited)
        form.addRow("Min:", self._vmin_spin)

        # vmax
        self._vmax_spin = QDoubleSpinBox()
        self._vmax_spin.setDecimals(4)
        self._vmax_spin.setRange(-1e15, 1e15)
        self._vmax_spin.setValue(1000.0)
        self._vmax_spin.setSingleStep(1.0)
        self._vmax_spin.setToolTip("Maximum display value (white point)")
        self._vmax_spin.editingFinished.connect(self._on_vmax_edited)
        form.addRow("Max:", self._vmax_spin)

        # Auto button
        btn_row = QHBoxLayout()
        self._auto_btn = QPushButton("Auto")
        self._auto_btn.setToolTip(
            "Automatically set min/max from the current scaling mode"
        )
        self._auto_btn.clicked.connect(self._on_auto_clicked)
        btn_row.addStretch()
        btn_row.addWidget(self._auto_btn)
        form.addRow(btn_row)

        return group

    def _build_opacity_group(self) -> QGroupBox:
        """Mask overlay opacity slider."""
        group = QGroupBox("Mask Opacity")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        slider_row = QHBoxLayout()

        lbl_lo = QLabel("0")
        lbl_lo.setFixedWidth(14)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(50)          # default 0.5
        self._opacity_slider.setTickInterval(10)
        self._opacity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._opacity_slider.setToolTip("Mask overlay opacity (0 – 100 %)")
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)

        self._opacity_value_lbl = QLabel("50 %")
        self._opacity_value_lbl.setFixedWidth(40)
        self._opacity_value_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        lbl_hi = QLabel("100")
        lbl_hi.setFixedWidth(24)

        slider_row.addWidget(lbl_lo)
        slider_row.addWidget(self._opacity_slider)
        slider_row.addWidget(lbl_hi)
        slider_row.addWidget(self._opacity_value_lbl)

        layout.addLayout(slider_row)
        return group

    # ------------------------------------------------------------------
    # Internal slots
    # ------------------------------------------------------------------

    def _on_vmin_edited(self) -> None:
        self.vmin_changed.emit(self._vmin_spin.value())

    def _on_vmax_edited(self) -> None:
        self.vmax_changed.emit(self._vmax_spin.value())

    def _on_auto_clicked(self) -> None:
        self.auto_scale_requested.emit()

    def _on_opacity_changed(self, value: int) -> None:
        self._opacity_value_lbl.setText(f"{value} %")
        self.opacity_changed.emit(value / 100.0)

    # ------------------------------------------------------------------
    # Public API (called from MainWindow / DisplayController)
    # ------------------------------------------------------------------

    def set_levels(self, vmin: float, vmax: float) -> None:
        """
        Programmatically update the displayed vmin / vmax values.

        Does **not** emit ``vmin_changed`` / ``vmax_changed``; intended for
        use when the display controller pushes computed limits back to the UI.

        Parameters
        ----------
        vmin:
            New minimum display value.
        vmax:
            New maximum display value.
        """
        # Block signals so we don't trigger a feedback loop.
        self._vmin_spin.blockSignals(True)
        self._vmax_spin.blockSignals(True)
        try:
            self._vmin_spin.setValue(float(vmin))
            self._vmax_spin.setValue(float(vmax))
        finally:
            self._vmin_spin.blockSignals(False)
            self._vmax_spin.blockSignals(False)

    def set_opacity(self, opacity: float) -> None:
        """
        Programmatically set the mask opacity slider.

        Parameters
        ----------
        opacity:
            Value in [0.0, 1.0].
        """
        value = int(round(max(0.0, min(1.0, opacity)) * 100))
        self._opacity_slider.blockSignals(True)
        try:
            self._opacity_slider.setValue(value)
            self._opacity_value_lbl.setText(f"{value} %")
        finally:
            self._opacity_slider.blockSignals(False)

    @property
    def vmin(self) -> float:
        """Current minimum display value from the spin-box."""
        return self._vmin_spin.value()

    @property
    def vmax(self) -> float:
        """Current maximum display value from the spin-box."""
        return self._vmax_spin.value()

    @property
    def opacity(self) -> float:
        """Current mask opacity as a float in [0.0, 1.0]."""
        return self._opacity_slider.value() / 100.0
