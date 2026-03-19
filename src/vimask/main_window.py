"""
vimask.main_window
------------------
MainWindow – the top-level QMainWindow for VIMask.

Responsibilities
----------------
* Host the central splitter (ImageCanvas + CoordinatePanel)
* Build and own the full menu bar (File / View / Tools / Settings)
* Build and own the VIMaskToolbar
* Set up the status bar with a permanent coordinate panel
* Own and wire all sub-components:
    - ImageCanvas       (pyqtgraph image + mask display)
    - DisplayController (scaling / colormap pipeline)
    - MaskManager       (mask data model + I/O)
    - ToolManager       (active drawing tool dispatch)
    - CoordinatePanel   (real-time pixel / sky readout)
    - ContrastPanel     (vmin/vmax dock widget)
* Handle the full FITS loading pipeline
* Implement export/import for FITS and NumPy masks
* Apply and persist application settings via QSettings
"""

from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt, QSize, QSettings
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
    QComboBox,
    QDoubleSpinBox,
)
from PySide6.QtCore import Qt


# ---------------------------------------------------------------------------
# Settings keys
# ---------------------------------------------------------------------------

_S_SCALING   = "display/scaling_mode"
_S_COLORMAP  = "display/colormap"
_S_OPACITY   = "mask/opacity"
_S_OVERLAY_R = "mask/overlay_r"
_S_OVERLAY_G = "mask/overlay_g"
_S_OVERLAY_B = "mask/overlay_b"
_S_BRUSH     = "brush/default_size"


class MainWindow(QMainWindow):
    """
    Top-level application window for VIMask.

    Layout
    ------
    ::

        ┌─────────────────────────────────────────────────┐
        │  VIMaskToolbar                                  │ (top)
        ├────────────┬────────────────────────────────────┤
        │ Contrast   │                                    │
        │ Panel      │    ImageCanvas (pyqtgraph)         │ (centre)
        │ (dock)     │                                    │
        ├────────────┴────────────────────────────────────┤
        │  CoordinatePanel  (status bar, permanent right) │
        └─────────────────────────────────────────────────┘
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # ---------------------------------------------------------------- #
        # Application state                                                 #
        # ---------------------------------------------------------------- #
        self._fits_data = None     # FITSData | None
        self._wcs       = None     # astropy.wcs.WCS | None
        self._mask_opacity: float  = 0.5
        self._overlay_rgb: tuple[int, int, int] = (255, 0, 0)

        # Kept in sync with toolbar + menu (defaults match toolbar/menu defaults)
        self._active_tool_key: str = "brush"
        self._is_add_mode: bool    = True
        self._scaling_mode: str    = "ZScale"
        self._colormap_name: str   = "Gray"
        self._mask_visible: bool   = True

        # ---------------------------------------------------------------- #
        # Window geometry                                                   #
        # ---------------------------------------------------------------- #
        self.setWindowTitle("VIMask")
        self.resize(1280, 800)
        self.setMinimumSize(QSize(900, 600))

        # ---------------------------------------------------------------- #
        # Instantiate sub-components (order matters for wiring)             #
        # ---------------------------------------------------------------- #
        self._init_display_controller()
        self._init_mask_manager()
        self._init_canvas()
        self._init_tool_manager()
        self._init_coordinate_panel()
        self._init_contrast_panel()

        # ---------------------------------------------------------------- #
        # Build UI chrome                                                   #
        # ---------------------------------------------------------------- #
        self._build_central_widget()
        self._build_menu_bar()
        self._build_toolbar()
        self._build_status_bar()
        self._build_contrast_dock()

        # ---------------------------------------------------------------- #
        # Cross-wire signals ↔ slots                                        #
        # ---------------------------------------------------------------- #
        self._wire_signals()

        # ---------------------------------------------------------------- #
        # Apply saved / default settings                                   #
        # ---------------------------------------------------------------- #
        self._apply_settings()

        self.show_status("Ready")

    # ------------------------------------------------------------------
    # Sub-component initialisation
    # ------------------------------------------------------------------

    def _init_display_controller(self) -> None:
        from vimask.core.display_controller import DisplayController
        self._display_controller = DisplayController()

    def _init_mask_manager(self) -> None:
        from vimask.core.mask_manager import MaskManager
        self._mask_manager = MaskManager()

    def _init_canvas(self) -> None:
        from vimask.components.image_canvas import ImageCanvas
        self.canvas = ImageCanvas(parent=self)
        self.canvas.set_display_controller(self._display_controller)
        self.canvas.set_mask_manager(self._mask_manager)

    def _init_tool_manager(self) -> None:
        from vimask.core.tool_manager import ToolManager
        self._tool_manager = ToolManager(canvas=self.canvas)
        # Start with Brush as the default active tool
        self._tool_manager.set_active_tool("brush")

    def _init_coordinate_panel(self) -> None:
        from vimask.components.coordinate_panel import CoordinatePanel
        self._coord_panel = CoordinatePanel(parent=self)

    def _init_contrast_panel(self) -> None:
        from vimask.components.contrast_panel import ContrastPanel
        self._contrast_panel = ContrastPanel(parent=self)

    # ------------------------------------------------------------------
    # Central widget
    # ------------------------------------------------------------------

    def _build_central_widget(self) -> None:
        """Canvas fills the central area directly (no splitter needed)."""
        self.setCentralWidget(self.canvas)

    # ------------------------------------------------------------------
    # Menu bar
    # ------------------------------------------------------------------

    def _build_menu_bar(self) -> None:
        menubar = self.menuBar()
        self._build_file_menu(menubar)
        self._build_view_menu(menubar)
        self._build_tools_menu(menubar)
        self._build_settings_menu(menubar)

    # ---- File -------------------------------------------------------

    def _build_file_menu(self, menubar) -> None:
        file_menu = menubar.addMenu("&File")

        self._act_open = QAction("&Open FITS…", self)
        self._act_open.setShortcut(QKeySequence("Ctrl+O"))
        self._act_open.setStatusTip("Open a FITS image file")
        self._act_open.triggered.connect(self._on_open_file)
        file_menu.addAction(self._act_open)

        self._act_import_mask = QAction("&Import Mask…", self)
        self._act_import_mask.setShortcut(QKeySequence("Ctrl+I"))
        self._act_import_mask.setStatusTip("Import an existing FITS mask")
        self._act_import_mask.triggered.connect(self._on_import_mask)
        file_menu.addAction(self._act_import_mask)

        file_menu.addSeparator()

        self._act_export_fits = QAction("Export as &FITS…", self)
        self._act_export_fits.setShortcut(QKeySequence("Ctrl+S"))
        self._act_export_fits.setStatusTip("Export the current mask as a FITS file")
        self._act_export_fits.triggered.connect(self._on_export_fits)
        file_menu.addAction(self._act_export_fits)

        self._act_export_npy = QAction("Export as &NumPy…", self)
        self._act_export_npy.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self._act_export_npy.setStatusTip("Export the current mask as a .npy file")
        self._act_export_npy.triggered.connect(self._on_export_numpy)
        file_menu.addAction(self._act_export_npy)

        file_menu.addSeparator()

        self._act_exit = QAction("E&xit", self)
        self._act_exit.setShortcut(QKeySequence("Ctrl+Q"))
        self._act_exit.triggered.connect(self.close)
        file_menu.addAction(self._act_exit)

    # ---- View -------------------------------------------------------

    def _build_view_menu(self, menubar) -> None:
        view_menu = menubar.addMenu("&View")

        self._act_toggle_mask = QAction("Toggle &Mask Overlay", self)
        self._act_toggle_mask.setShortcut(QKeySequence("M"))
        self._act_toggle_mask.setCheckable(True)
        self._act_toggle_mask.setChecked(True)
        self._act_toggle_mask.setStatusTip("Show or hide the mask overlay")
        self._act_toggle_mask.toggled.connect(self._on_toggle_mask_visibility)
        view_menu.addAction(self._act_toggle_mask)

        self._act_fit_window = QAction("&Fit to Window", self)
        self._act_fit_window.setShortcut(QKeySequence("Ctrl+0"))
        self._act_fit_window.triggered.connect(self._on_fit_to_window)
        view_menu.addAction(self._act_fit_window)

        view_menu.addSeparator()

        # Scaling Mode submenu
        scaling_menu = view_menu.addMenu("Scaling &Mode")
        self._scaling_group = QActionGroup(self)
        self._scaling_group.setExclusive(True)
        _scaling_modes = [
            ("&ZScale",       "ZScale"),
            ("&Linear",       "Linear"),
            ("L&og",          "Log"),
            ("S&quare Root",  "Square Root"),
            ("S&quared",      "Squared"),
            ("&MinMax",       "MinMax"),
        ]
        self._scaling_actions: dict[str, QAction] = {}
        for label, key in _scaling_modes:
            act = QAction(label, self)
            act.setCheckable(True)
            act.setData(key)
            if key == "ZScale":
                act.setChecked(True)
            self._scaling_group.addAction(act)
            scaling_menu.addAction(act)
            self._scaling_actions[key] = act
        self._scaling_group.triggered.connect(self._on_scaling_changed_menu)

        # Colormap submenu
        colormap_menu = view_menu.addMenu("&Colormap")
        self._colormap_group = QActionGroup(self)
        self._colormap_group.setExclusive(True)
        _colormaps = [
            ("&Gray",    "Gray"),
            ("&Heat",    "Heat"),
            ("&Cool",    "Cool"),
            ("&Rainbow", "Rainbow"),
            ("&Viridis", "Viridis"),
        ]
        self._colormap_actions: dict[str, QAction] = {}
        for label, key in _colormaps:
            act = QAction(label, self)
            act.setCheckable(True)
            act.setData(key)
            if key == "Gray":
                act.setChecked(True)
            self._colormap_group.addAction(act)
            colormap_menu.addAction(act)
            self._colormap_actions[key] = act
        self._colormap_group.triggered.connect(self._on_colormap_changed_menu)

    # ---- Tools ------------------------------------------------------

    def _build_tools_menu(self, menubar) -> None:
        tools_menu = menubar.addMenu("&Tools")

        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)
        _tools = [
            ("&Brush",     "B", "brush"),
            ("&Rectangle", "R", "rect"),
            ("&Circle",    "C", "circle"),
            ("&Ellipse",   "E", "ellipse"),
            ("&Polygon",   "P", "polygon"),
        ]
        self._tool_actions: dict[str, QAction] = {}
        for label, shortcut, key in _tools:
            act = QAction(label, self)
            act.setCheckable(True)
            act.setShortcut(QKeySequence(shortcut))
            act.setData(key)
            if key == "brush":
                act.setChecked(True)
            self._tool_group.addAction(act)
            tools_menu.addAction(act)
            self._tool_actions[key] = act
        self._tool_group.triggered.connect(self._on_tool_changed_menu)

        tools_menu.addSeparator()

        self._act_add_mode = QAction("&Add Mode", self)
        self._act_add_mode.setCheckable(True)
        self._act_add_mode.setChecked(True)
        self._act_add_mode.setShortcut(QKeySequence("A"))
        self._act_add_mode.setStatusTip("Toggle Add / Remove mask mode")
        self._act_add_mode.toggled.connect(self._on_add_mode_toggled)
        tools_menu.addAction(self._act_add_mode)

        tools_menu.addSeparator()

        self._act_clear_mask = QAction("&Clear All Mask", self)
        self._act_clear_mask.setShortcut(QKeySequence(Qt.Key.Key_Delete))
        self._act_clear_mask.setStatusTip("Clear the entire mask")
        self._act_clear_mask.triggered.connect(self._on_clear_all_mask)
        tools_menu.addAction(self._act_clear_mask)

    # ---- Settings ---------------------------------------------------

    def _build_settings_menu(self, menubar) -> None:
        settings_menu = menubar.addMenu("&Settings")
        self._act_preferences = QAction("&Preferences…", self)
        self._act_preferences.setStatusTip("Open the Preferences dialog")
        self._act_preferences.triggered.connect(self._on_preferences)
        settings_menu.addAction(self._act_preferences)

    # ------------------------------------------------------------------
    # Toolbar
    # ------------------------------------------------------------------

    def _build_toolbar(self) -> None:
        from vimask.components.toolbar import VIMaskToolbar
        self._toolbar = VIMaskToolbar(self)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self._toolbar.open_requested.connect(self._on_open_file)
        self._toolbar.export_fits_requested.connect(self._on_export_fits)
        self._toolbar.export_numpy_requested.connect(self._on_export_numpy)
        self._toolbar.tool_changed.connect(self._on_tool_changed_toolbar)
        self._toolbar.mode_changed.connect(self._on_add_mode_changed_toolbar)
        self._toolbar.scaling_changed.connect(self._on_scaling_changed_toolbar)
        self._toolbar.colormap_changed.connect(self._on_colormap_changed_toolbar)
        self._toolbar.mask_visibility_changed.connect(self._on_mask_visibility_toolbar)
        self._toolbar.clear_all_requested.connect(self._on_clear_all_mask)
        self._toolbar.brush_size_changed.connect(self._on_brush_size_changed)

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------

    def _build_status_bar(self) -> None:
        sb: QStatusBar = self.statusBar()
        sb.addPermanentWidget(self._coord_panel)

    def show_status(self, message: str, timeout_ms: int = 3000) -> None:
        """Display a transient message on the left side of the status bar."""
        self.statusBar().showMessage(message, timeout_ms)

    # ------------------------------------------------------------------
    # Contrast panel dock
    # ------------------------------------------------------------------

    def _build_contrast_dock(self) -> None:
        dock = QDockWidget("Contrast / Stretch", self)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea
            | Qt.DockWidgetArea.RightDockWidgetArea
        )
        dock.setWidget(self._contrast_panel)
        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self._contrast_dock = dock

    # ------------------------------------------------------------------
    # Signal wiring
    # ------------------------------------------------------------------

    def _wire_signals(self) -> None:
        """Connect all inter-component signals."""
        # Canvas → coordinate panel
        self.canvas.pixel_hovered.connect(self._on_cursor_moved)

        # Canvas → mask overlay refresh
        self.canvas.tool_applied.connect(self._on_tool_applied)

        # Contrast panel → display controller + canvas
        self._contrast_panel.vmin_changed.connect(self._on_vmin_changed)
        self._contrast_panel.vmax_changed.connect(self._on_vmax_changed)
        self._contrast_panel.auto_scale_requested.connect(self._on_auto_scale)
        self._contrast_panel.opacity_changed.connect(self._on_opacity_changed)

    # ------------------------------------------------------------------
    # FITS loading pipeline
    # ------------------------------------------------------------------

    def _on_open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open FITS Image",
            os.path.expanduser("~"),
            "FITS Files (*.fits *.fit *.fts);;All Files (*)",
        )
        if not path:
            return
        try:
            self._load_fits_from_path(path)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Error opening file",
                f"Could not open '{os.path.basename(path)}':\n\n{exc}",
            )

    def _load_fits_from_path(self, path: str) -> None:
        from vimask.core.fits_loader import FITSLoader
        from vimask.dialogs.extension_selector import ExtensionSelectorDialog

        self.show_status(f"Reading {os.path.basename(path)}…", 0)
        extensions = FITSLoader.list_extensions(path)

        if not extensions:
            raise ValueError(
                "No 2-D image extensions found in this FITS file.\n"
                "The file may contain only table data or an unsupported format."
            )

        if len(extensions) == 1:
            ext_index = extensions[0]["index"]
        else:
            ext_index = ExtensionSelectorDialog.pick(extensions, parent=self)
            if ext_index is None:
                self.show_status("Open cancelled.")
                return

        fits_data = FITSLoader.load(path, extension=ext_index)

        self._fits_data = fits_data
        self._wcs       = fits_data.wcs

        fname = os.path.basename(path)
        ext_label = ""
        for e in extensions:
            if e["index"] == ext_index:
                ext_label = e.get("name", "") or f"ext {ext_index}"
                break
        self.setWindowTitle(f"VIMask — {fname}  [{ext_label}]")

        self._on_fits_loaded(fits_data)

    def _on_fits_loaded(self, fits_data) -> None:
        """Initialise all components after a successful FITS load."""
        # 1. Feed data to DisplayController
        self._display_controller.set_data(fits_data.data)
        vmin, vmax = self._display_controller.compute_limits()

        # 2. Update ContrastPanel spinboxes
        self._contrast_panel.set_levels(vmin, vmax)

        # 3. Re-apply current scaling + colormap
        self._display_controller.set_scaling(self._scaling_mode)
        self._display_controller.set_colormap(self._colormap_name)
        vmin, vmax = self._display_controller.compute_limits()
        self._contrast_panel.set_levels(vmin, vmax)

        # 4. Tell canvas to display the image
        self.canvas.load_fits(fits_data)

        # 5. Initialise MaskManager
        self._mask_manager.reset(fits_data.data.shape)
        self.canvas.set_mask(self._mask_manager.mask)

        # 6. Wire DisplayController to canvas for this image
        self.canvas.set_display_controller(self._display_controller)
        self.canvas._refresh_display()

        # 7. Update CoordinatePanel data reference
        self._coord_panel.set_fits_data(fits_data)

        wcs_info = "WCS OK" if fits_data.wcs is not None else "no WCS"
        shape = fits_data.data.shape
        self.show_status(
            f"Loaded {os.path.basename(fits_data.source_path)}  "
            f"{shape[1]}×{shape[0]}  {wcs_info}"
        )

    # ------------------------------------------------------------------
    # Cursor / coordinate handling
    # ------------------------------------------------------------------

    def _on_cursor_moved(self, col: float, row: float) -> None:
        """Slot connected to canvas.pixel_hovered."""
        # Sentinel: canvas emits (-1, -1) when cursor leaves
        if col < 0 or row < 0:
            self._coord_panel.clear()
            return
        self._coord_panel.update_position(col, row)

    # ------------------------------------------------------------------
    # Tool application → mask overlay refresh
    # ------------------------------------------------------------------

    def _on_tool_applied(self) -> None:
        """Refresh the mask overlay after any drawing operation."""
        if self._mask_manager.mask is not None:
            self.canvas.update_mask_overlay(
                mask=self._mask_manager.mask,
                color=self._overlay_rgb,
                opacity=self._mask_opacity,
            )

    # ------------------------------------------------------------------
    # Contrast / levels callbacks
    # ------------------------------------------------------------------

    def _on_vmin_changed(self, vmin: float) -> None:
        vmax = self._contrast_panel.vmax
        if vmin < vmax:
            self._display_controller.set_limits(vmin, vmax)
            self.canvas._refresh_display()

    def _on_vmax_changed(self, vmax: float) -> None:
        vmin = self._contrast_panel.vmin
        if vmin < vmax:
            self._display_controller.set_limits(vmin, vmax)
            self.canvas._refresh_display()

    def _on_auto_scale(self) -> None:
        """Reset limits using the current scaling algorithm."""
        self._display_controller.reset_limits()
        vmin, vmax = self._display_controller.compute_limits()
        self._contrast_panel.set_levels(vmin, vmax)
        self.canvas._refresh_display()

    def _on_opacity_changed(self, opacity: float) -> None:
        self._mask_opacity = opacity
        self._on_tool_applied()   # triggers overlay refresh

    # ------------------------------------------------------------------
    # Import / Export
    # ------------------------------------------------------------------

    def _on_import_mask(self) -> None:
        """T32 — Load a FITS mask file onto the current image."""
        if self._fits_data is None:
            QMessageBox.information(
                self,
                "No image loaded",
                "Please open a FITS image before importing a mask.",
            )
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import FITS Mask",
            os.path.expanduser("~"),
            "FITS Files (*.fits *.fit *.fts);;All Files (*)",
        )
        if not path:
            return

        try:
            from astropy.io import fits as _fits
            import numpy as _np

            with _fits.open(path) as hdul:
                # Find the first HDU with 2-D data
                data = None
                for hdu in hdul:
                    if hdu.data is not None:
                        arr = _np.squeeze(hdu.data)
                        if arr.ndim == 2:
                            data = arr
                            break

            if data is None:
                raise ValueError("No 2-D image data found in the mask file.")

            expected = self._fits_data.data.shape
            if data.shape != expected:
                raise ValueError(
                    f"Mask shape {data.shape} does not match "
                    f"image shape {expected}."
                )

            self._mask_manager.import_from_array(data)
            self.canvas.set_mask(self._mask_manager.mask)
            self._on_tool_applied()
            self.show_status(f"Mask imported: {os.path.basename(path)}")

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Import failed",
                f"Could not import mask:\n\n{exc}",
            )

    def _on_export_fits(self) -> None:
        """T30 — Export mask as a FITS file with source image header/WCS."""
        if self._fits_data is None or self._mask_manager.mask is None:
            QMessageBox.warning(
                self,
                "Nothing to export",
                "Please open a FITS image and create a mask before exporting.",
            )
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Mask as FITS",
            os.path.expanduser("~"),
            "FITS Files (*.fits);;All Files (*)",
        )
        if not path:
            return
        if not path.lower().endswith((".fits", ".fit", ".fts")):
            path += ".fits"

        try:
            self._mask_manager.save_fits(
                path,
                reference_header=self._fits_data.header,
            )
            self.show_status(f"Mask exported: {os.path.basename(path)}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", f"Could not export mask:\n\n{exc}")

    def _on_export_numpy(self) -> None:
        """T31 — Export mask as a NumPy .npy file."""
        if self._fits_data is None or self._mask_manager.mask is None:
            QMessageBox.warning(
                self,
                "Nothing to export",
                "Please open a FITS image and create a mask before exporting.",
            )
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Mask as NumPy",
            os.path.expanduser("~"),
            "NumPy Files (*.npy);;All Files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".npy"):
            path += ".npy"

        try:
            self._mask_manager.save_numpy(path)
            self.show_status(f"NumPy mask exported: {os.path.basename(path)}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", f"Could not export mask:\n\n{exc}")

    # ------------------------------------------------------------------
    # View actions
    # ------------------------------------------------------------------

    def _on_toggle_mask_visibility(self, checked: bool) -> None:
        self._mask_visible = checked
        self.canvas.set_mask_visible(checked)
        label = "visible" if checked else "hidden"
        self.show_status(f"Mask overlay {label}.")
        if hasattr(self, "_toolbar"):
            self._toolbar._act_toggle_mask.blockSignals(True)
            self._toolbar._act_toggle_mask.setChecked(checked)
            self._toolbar._act_toggle_mask.blockSignals(False)

    def _on_fit_to_window(self) -> None:
        self.canvas.fit_to_window()

    def _on_scaling_changed_menu(self, action: QAction) -> None:
        self._set_scaling_mode(action.data(), source="menu")

    def _on_colormap_changed_menu(self, action: QAction) -> None:
        self._set_colormap(action.data(), source="menu")

    def _set_scaling_mode(self, key: str, source: str = "") -> None:
        if key == self._scaling_mode and source:
            pass  # allow forced refresh even if same key
        self._scaling_mode = key
        self._display_controller.set_scaling(key)
        # Only auto-reset limits when not manually overridden
        if not self._display_controller.limits_locked:
            vmin, vmax = self._display_controller.compute_limits()
            self._contrast_panel.set_levels(vmin, vmax)
        self.canvas._refresh_display()
        self.show_status(f"Scaling: {key}")

        if source != "menu" and key in self._scaling_actions:
            self._scaling_actions[key].blockSignals(True)
            self._scaling_actions[key].setChecked(True)
            self._scaling_actions[key].blockSignals(False)

        if source != "toolbar" and hasattr(self, "_toolbar"):
            self._toolbar.set_scaling(key)

    def _set_colormap(self, key: str, source: str = "") -> None:
        self._colormap_name = key
        self._display_controller.set_colormap(key)
        self.canvas.set_colormap(key)
        self.show_status(f"Colormap: {key}")

        if source != "menu" and key in self._colormap_actions:
            self._colormap_actions[key].blockSignals(True)
            self._colormap_actions[key].setChecked(True)
            self._colormap_actions[key].blockSignals(False)

        if source != "toolbar" and hasattr(self, "_toolbar"):
            self._toolbar.set_colormap(key)

    # ------------------------------------------------------------------
    # Tool actions
    # ------------------------------------------------------------------

    def _on_tool_changed_menu(self, action: QAction) -> None:
        self._set_active_tool(action.data(), source="menu")

    def _on_tool_changed_toolbar(self, key: str) -> None:
        self._set_active_tool(key, source="toolbar")

    def _set_active_tool(self, key: str, source: str = "") -> None:
        self._active_tool_key = key
        self._tool_manager.set_active_tool(key)
        self.show_status(f"Tool: {key.capitalize()}")

        if source != "menu" and key in self._tool_actions:
            self._tool_actions[key].blockSignals(True)
            self._tool_actions[key].setChecked(True)
            self._tool_actions[key].blockSignals(False)

        if source != "toolbar" and hasattr(self, "_toolbar"):
            self._toolbar.set_tool(key)

    def _on_add_mode_toggled(self, checked: bool) -> None:
        self._set_add_mode(checked, source="menu")

    def _on_add_mode_changed_toolbar(self, add: bool) -> None:
        self._set_add_mode(add, source="toolbar")

    def _set_add_mode(self, add: bool, source: str = "") -> None:
        self._is_add_mode = add
        self._tool_manager.set_add_mode(add)
        mode_label = "Add" if add else "Remove"
        self.show_status(f"Mask mode: {mode_label}")

        if source != "menu":
            self._act_add_mode.blockSignals(True)
            self._act_add_mode.setChecked(add)
            self._act_add_mode.blockSignals(False)

        if source != "toolbar" and hasattr(self, "_toolbar"):
            self._toolbar.set_add_mode(add)

    def _on_clear_all_mask(self) -> None:
        if self._fits_data is None:
            return
        reply = QMessageBox.question(
            self,
            "Clear Mask",
            "Are you sure you want to clear the entire mask?\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._mask_manager.clear()
            self.canvas.clear_mask()
            self._on_tool_applied()
            self.show_status("Mask cleared.")

    # ------------------------------------------------------------------
    # Toolbar-only slots
    # ------------------------------------------------------------------

    def _on_mask_visibility_toolbar(self, visible: bool) -> None:
        self._mask_visible = visible
        self.canvas.set_mask_visible(visible)
        label = "visible" if visible else "hidden"
        self.show_status(f"Mask overlay {label}.")
        self._act_toggle_mask.blockSignals(True)
        self._act_toggle_mask.setChecked(visible)
        self._act_toggle_mask.blockSignals(False)

    def _on_scaling_changed_toolbar(self, name: str) -> None:
        self._set_scaling_mode(name, source="toolbar")

    def _on_colormap_changed_toolbar(self, name: str) -> None:
        self._set_colormap(name, source="toolbar")

    def _on_brush_size_changed(self, size: int) -> None:
        self._tool_manager.set_brush_size(size)
        self.show_status(f"Brush size: {size} px")

    # ------------------------------------------------------------------
    # Settings (T33 / T34)
    # ------------------------------------------------------------------

    def _on_preferences(self) -> None:
        """Open the Preferences dialog (T33)."""
        from vimask.components.settings_panel import SettingsDialog
        dlg = SettingsDialog(parent=self)
        # Pre-populate from current state
        dlg.set_scaling(self._scaling_mode)
        dlg.set_colormap(self._colormap_name)
        dlg.set_opacity(self._mask_opacity)
        dlg.set_overlay_color(self._overlay_rgb)
        dlg.set_brush_size(self._tool_manager.brush_size)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._apply_settings_from_dialog(dlg)

    def _apply_settings_from_dialog(self, dlg) -> None:
        """Apply values from the SettingsDialog and persist them."""
        settings = QSettings("VIMask", "VIMask")

        scaling = dlg.scaling()
        colormap = dlg.colormap()
        opacity = dlg.opacity()
        rgb = dlg.overlay_color()
        brush = dlg.brush_size()

        # Persist
        settings.setValue(_S_SCALING, scaling)
        settings.setValue(_S_COLORMAP, colormap)
        settings.setValue(_S_OPACITY, opacity)
        settings.setValue(_S_OVERLAY_R, rgb[0])
        settings.setValue(_S_OVERLAY_G, rgb[1])
        settings.setValue(_S_OVERLAY_B, rgb[2])
        settings.setValue(_S_BRUSH, brush)

        # Apply
        self._set_scaling_mode(scaling)
        self._set_colormap(colormap)
        self._mask_opacity = opacity
        self._overlay_rgb = rgb
        self._tool_manager.set_brush_size(brush)
        if hasattr(self, "_toolbar"):
            self._toolbar.set_brush_size(brush)
        self._on_tool_applied()

    def _apply_settings(self) -> None:
        """Load persisted QSettings and apply them on startup (T34)."""
        settings = QSettings("VIMask", "VIMask")

        scaling = settings.value(_S_SCALING, "ZScale")
        colormap = settings.value(_S_COLORMAP, "Gray")
        opacity = float(settings.value(_S_OPACITY, 0.5))
        r = int(settings.value(_S_OVERLAY_R, 255))
        g = int(settings.value(_S_OVERLAY_G, 0))
        b = int(settings.value(_S_OVERLAY_B, 0))
        brush = int(settings.value(_S_BRUSH, 3))

        self._scaling_mode = scaling
        self._colormap_name = colormap
        self._mask_opacity = opacity
        self._overlay_rgb = (r, g, b)

        self._display_controller.set_scaling(scaling)
        self._display_controller.set_colormap(colormap)
        self._tool_manager.set_brush_size(brush)

        # Sync toolbar / menu
        if hasattr(self, "_toolbar"):
            self._toolbar.set_scaling(scaling)
            self._toolbar.set_colormap(colormap)
            self._toolbar.set_brush_size(brush)
        if scaling in self._scaling_actions:
            self._scaling_actions[scaling].setChecked(True)
        if colormap in self._colormap_actions:
            self._colormap_actions[colormap].setChecked(True)

    def set_mask_opacity(self, opacity: float) -> None:
        """Public setter used by settings wiring."""
        self._mask_opacity = float(opacity)
        self._on_tool_applied()

    # ------------------------------------------------------------------
    # Qt overrides
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        """Ask about unsaved mask before quitting."""
        if self._fits_data is not None and not self._mask_manager.is_empty:
            reply = QMessageBox.question(
                self,
                "Unsaved Mask",
                "You have an unsaved mask. Quit anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
        event.accept()
