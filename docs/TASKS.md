# VIMask — Detailed Implementation Plan & Task Breakdown

---

## Overview

This document breaks down the full implementation of VIMask into phases, tasks, and
subtasks. Each task is self-contained enough to be completed in a focused session, yet
meaningful enough to produce a concrete artifact. Tasks are numbered sequentially (T01,
T02, …) and subtasks use dot notation (T01.1, T01.2, …). Every task declares its
dependencies so the build order is always clear and no task is orphaned.

---

## Dependency Map

```
T01 ──► T02 ──► T03
         │
         ├──► T04 ──► T05 ──► T06
         │               └──► T07
         │               └──► T08
         │
         ├──► T09 ──► T10
         │        └──► T11 ──(T05, T10)
         │
         └──► T12 ──(T05, T09)──► T13 ──► T14
                                      └──► T15
                                      └──► T16 ──(T14)
                                      └──► T17

T18 ──(T05)──► T19 ──(T09)
           └──► T20 ──(T12)

T21 ──(T09)──► T22 ──(T12)──► T23
T24 ──(T21, T12)──► T25
                └──► T26
                └──► T27
                └──► T28
                └──► T29

T30 ──(T21, T09)
T31 ──(T21)
T32 ──(T21, T09, T22)

T33 ──(T05)──► T34 ──(T23, T13, T25)

T35 ──(T06, T07, T08, T11, T16, T17, T20, T23, T25, T26, T27, T28, T29, T30, T31, T32, T34)
T36 ──(T35)
T37 ──(T35)
T38 ──(T36, T37)
```

---

## Phase 0 — Project Setup & Infrastructure

---

### T01 — Initialize Project Structure

**Depends on:** None *(root task)*

**Context:**
Create the full directory layout for the project following the `src/` layout convention,
which keeps the installable package separate from tests, docs, and config. This structure
will be the backbone every other task builds upon. Use snake_case for all Python module
names. Create empty `__init__.py` files as placeholders — these will be populated in
later tasks.

**Subtasks:**
- [x] T01.1 — Create the root project directory `vimask/` with the following layout:
  ```
  vimask/
  ├── src/
  │   └── vimask/
  │       ├── __init__.py
  │       ├── __main__.py
  │       ├── main_window.py
  │       ├── components/
  │       │   ├── __init__.py
  │       │   ├── image_canvas.py
  │       │   ├── coordinate_panel.py
  │       │   ├── toolbar.py
  │       │   └── settings_panel.py
  │       ├── core/
  │       │   ├── __init__.py
  │       │   ├── fits_loader.py
  │       │   ├── display_controller.py
  │       │   ├── mask_manager.py
  │       │   └── tool_manager.py
  │       ├── tools/
  │       │   ├── __init__.py
  │       │   ├── base_tool.py
  │       │   ├── brush_tool.py
  │       │   ├── rectangle_tool.py
  │       │   ├── circle_tool.py
  │       │   ├── ellipse_tool.py
  │       │   └── polygon_tool.py
  │       └── dialogs/
  │           ├── __init__.py
  │           └── extension_selector.py
  ├── tests/
  │   ├── __init__.py
  │   ├── conftest.py
  │   └── core/
  │       └── __init__.py
  ├── assets/
  │   └── icons/
  ├── pyproject.toml
  ├── README.md
  ├── TASKS.md
  ├── PRD.md
  └── .gitignore
  ```
- [x] T01.2 — Add a stub docstring to each `__init__.py` briefly describing the package
      or module it belongs to.
- [x] T01.3 — Create `.gitignore` with standard Python ignores (`__pycache__`, `*.pyc`,
      `.venv`, `dist/`, `*.egg-info`, `.DS_Store`, `.idea/`, `.vscode/`).
- [x] T01.4 — Create `README.md` with a one-line title and a `## Status` section marked
      `Work in progress`. This will be expanded in T36.

---

### T02 — Configure Package & Dependencies

**Depends on:** T01

**Context:**
Define the project as an installable Python package using `pyproject.toml` with
`setuptools` as the build backend. Pin the core runtime dependencies and separate
development dependencies. Using `pyproject.toml` (PEP 517/518) is the modern standard
and avoids the need for a separate `setup.py`. The `[project.scripts]` entry point
allows users to launch the app with `vimask` from the terminal after installing.

**Subtasks:**
- [x] T02.1 — Create `pyproject.toml` with the following sections:
  - `[build-system]`: `setuptools >= 68`, `wheel`
  - `[project]`: name `vimask`, version `0.1.0`, `requires-python = ">=3.10"`,
    `description`, `license = {text = "MIT"}`
  - `[project.dependencies]`: `PySide6>=6.6`, `pyqtgraph>=0.13`, `astropy>=5.3`,
    `numpy>=1.24`
  - `[project.optional-dependencies]`: `dev = ["pytest>=7.4", "pytest-qt>=4.2"]`
  - `[project.scripts]`: `vimask = "vimask.__main__:main"`
  - `[tool.setuptools.packages.find]`: `where = ["src"]`
- [x] T02.2 — Create `requirements-dev.txt` as a convenience file listing the dev extras:
      `pip install -e ".[dev]"` instruction as a comment at the top.
- [x] T02.3 — Document the local install command in `README.md`:
      `pip install -e ".[dev]"`.
- [x] T02.4 — Verify the `pyproject.toml` is valid by running
      `pip install --dry-run -e .` (no actual install needed yet).

---

### T03 — Set Up Testing Framework

**Depends on:** T02

**Context:**
Configure `pytest` as the test runner. Create a `conftest.py` with shared fixtures that
will be reused across tests — most importantly, a fixture that provides a minimal valid
synthetic FITS file in memory (using `astropy`), so tests never depend on external files.
Also create a smoke test to confirm the test pipeline itself works before any real
application code is written.

**Subtasks:**
- [x] T03.1 — Install dev dependencies: `pip install -e ".[dev]"`.
- [x] T03.2 — Create `tests/conftest.py` with a `sample_fits_path` fixture that:
  - Generates a 100×100 numpy array of random floats.
  - Writes it to a temporary FITS file using `astropy.io.fits.PrimaryHDU`.
  - Yields the path and cleans up after the test.
- [x] T03.3 — Add a second fixture `sample_mef_fits_path` that creates a multi-extension
      FITS file with a PrimaryHDU (empty) and two `ImageHDU` extensions of different
      shapes, to test MEF handling later.
- [x] T03.4 — Create `tests/core/__init__.py` and `tests/core/test_smoke.py` with a
      single test `test_numpy_import()` that asserts `import numpy` succeeds — just
      to validate the test runner works.
- [x] T03.5 — Run `pytest -v` and confirm the smoke test passes.

---

## Phase 1 — Application Shell

---

### T04 — Create Application Entry Point

**Depends on:** T02

**Context:**
Create the `__main__.py` that bootstraps the Qt application. This must create a
`QApplication` instance (exactly one per process), apply any global Qt settings
(high-DPI support, app name/version), instantiate `MainWindow`, show it, and start
the event loop. The `if __name__ == "__main__"` guard ensures it also works when run
directly with `python -m vimask`.

**Subtasks:**
- [x] T04.1 — In `src/vimask/__main__.py`, implement `main()` function that:
  - Creates `QApplication(sys.argv)`.
  - Sets `QApplication.setApplicationName("VIMask")` and
    `QApplication.setApplicationVersion("0.1.0")`.
  - Enables high-DPI scaling via `Qt.AA_EnableHighDpiScaling` attribute.
  - Instantiates `MainWindow` (import will be a stub at this point).
  - Calls `window.show()` and `sys.exit(app.exec())`.
- [x] T04.2 — In `src/vimask/__init__.py` export `__version__ = "0.1.0"`.
- [x] T04.3 — Create a minimal stub `MainWindow(QMainWindow)` class in
      `main_window.py` (just `super().__init__()` and `setWindowTitle("VIMask")`)
      so the entry point can run without errors.
- [x] T04.4 — Run `python -m vimask` and confirm an empty window appears and closes
      cleanly.

---

### T05 — Build MainWindow Skeleton

**Depends on:** T04

**Context:**
Flesh out `MainWindow` into the full application shell. It will use a `QSplitter` or
`QVBoxLayout` to host the image canvas in the center and the coordinate panel at the
bottom. Dock widget areas allow for future extensibility. All sub-components
(canvas, toolbar, status bar, menus) will be wired to the `MainWindow` in subsequent
tasks. For now, use placeholder `QWidget` instances where real components will go.

**Subtasks:**
- [x] T05.1 — Set a sensible default window size (e.g., 1280×800) and minimum size
      (e.g., 900×600) in `MainWindow.__init__()`.
- [x] T05.2 — Create a `QSplitter(Qt.Vertical)` as the central widget. The top area
      will hold the `ImageCanvas` and the bottom strip will hold the
      `CoordinatePanel`. Set initial stretch ratio 9:1.
- [x] T05.3 — Add placeholder `QLabel("No image loaded")` as the temporary central
      widget in the top area of the splitter. This will be replaced by
      `ImageCanvas` in T12.
- [x] T05.4 — Add a placeholder `QWidget` at the bottom of the splitter. This will be
      replaced by `CoordinatePanel` in T18.
- [x] T05.5 — Add `QDockWidget` areas (left and right) enabled but empty, for future
      panels.
- [x] T05.6 — Store references to all placeholder widgets as instance attributes
      (`self._canvas_placeholder`, `self._coord_placeholder`) so they can be
      swapped out cleanly in later tasks.

---

### T06 — Build Menu Bar

**Depends on:** T05

**Context:**
Create the full application menu bar. Each action should be defined with a keyboard
shortcut, a tooltip, and connected to a stub slot (a method that just calls
`print("TODO: <action>")` for now). Real connections will be wired in the tasks that
implement each feature. Centralizing menu creation in `MainWindow` keeps the action
registry in one place.

**Subtasks:**
- [x] T06.1 — Create **File** menu with actions:
  - `Open FITS…` (`Ctrl+O`) → `self._on_open_file()`
  - `Import Mask…` (`Ctrl+I`) → `self._on_import_mask()`
  - Separator
  - `Export Mask as FITS…` (`Ctrl+S`) → `self._on_export_fits()`
  - `Export Mask as NumPy…` (`Ctrl+Shift+S`) → `self._on_export_npy()`
  - Separator
  - `Exit` (`Ctrl+Q`) → `QApplication.quit()`
- [x] T06.2 — Create **View** menu with actions:
  - `Toggle Mask Overlay` (`M`, checkable, default checked) → `self._on_toggle_mask()`
  - Separator
  - `Scaling Mode` submenu: `Linear`, `Log`, `Square Root`, `Squared`, `ZScale`,
    `MinMax` (radio-style action group, default `ZScale`)
  - `Colormap` submenu: `Gray`, `Heat`, `Cool`, `Rainbow`, `Viridis`
    (radio-style action group, default `Gray`)
- [x] T06.3 — Create **Tools** menu with actions:
  - `Brush` (`B`) → `self._on_select_brush()`
  - `Rectangle` (`R`) → `self._on_select_rectangle()`
  - `Circle` (`C`) → `self._on_select_circle()`
  - `Ellipse` (`E`) → `self._on_select_ellipse()`
  - `Polygon` (`P`) → `self._on_select_polygon()`
  - Separator
  - `Add Mode` / `Remove Mode` (checkable toggle, `A` shortcut)
  - Separator
  - `Clear All Mask` (`Delete`) → `self._on_clear_mask()`
- [x] T06.4 — Create **Settings** menu with:
  - `Preferences…` → `self._on_open_settings()`
- [x] T06.5 — Implement all stub slot methods (just `pass` or a `print` statement) so
      no `AttributeError` is raised when menu items are clicked.

---

### T07 — Build Toolbar

**Depends on:** T05

**Context:**
Create a `QToolBar` docked to the top of `MainWindow`. The toolbar gives one-click
access to the most common operations. Use `QAction` objects shared with the menu bar
where possible (avoids duplicating logic). Group actions visually with separators.
Add a `QComboBox` for the scaling mode and colormap selectors directly in the toolbar
since these need to be changed frequently.

**Subtasks:**
- [x] T07.1 — Create `src/vimask/components/toolbar.py` with a `VIMaskToolbar(QToolBar)`
      class. Accept a reference to `MainWindow` actions in its constructor so it can
      reuse the `QAction` objects defined in T06.
- [x] T07.2 — Add file operation buttons: **Open**, **Export FITS**, **Export NumPy**.
- [x] T07.3 — Add separator, then tool selection buttons as a `QActionGroup` (exclusive):
      **Brush**, **Rectangle**, **Circle**, **Ellipse**, **Polygon**. Each button
      should be checkable and show an icon (use Qt built-in standard icons as
      placeholders for now).
- [x] T07.4 — Add separator, then **Add/Remove mode** toggle button (checkable, label
      changes between "Add" and "Remove" depending on state).
- [x] T07.5 — Add separator, then a `QComboBox` for **Scaling Mode** (populated with
      the 6 modes) and a `QComboBox` for **Colormap** (populated with the 5
      colormaps), each with a preceding `QLabel`.
- [x] T07.6 — Add separator, then **Toggle Mask** (eye icon, checkable) and
      **Clear All** (trash icon) buttons.
- [x] T07.7 — Instantiate `VIMaskToolbar` inside `MainWindow.__init__()` and add it
      with `self.addToolBar(Qt.TopToolBarArea, self.toolbar)`.

---

### T08 — Create Status Bar

**Depends on:** T05

**Context:**
The status bar serves two purposes: (1) it will host the `CoordinatePanel` widget as a
permanent widget on the right side, showing real-time pixel/sky coordinates, and (2) it
will display transient status messages (e.g., "File loaded", "Mask exported") on the
left. Using `QStatusBar.addPermanentWidget()` pins the coordinate readout to the right
so it never gets overwritten by status messages.

**Subtasks:**
- [x] T08.1 — Access `self.statusBar()` in `MainWindow` and configure it.
- [x] T08.2 — Create a `QLabel` placeholder (`self._status_coord_label`) with fixed
      width ~320px and monospaced font, and add it as a permanent widget:
      `self.statusBar().addPermanentWidget(self._status_coord_label)`.
- [x] T08.3 — Implement a `MainWindow.show_status(message: str, timeout_ms: int = 3000)`
      helper that calls `self.statusBar().showMessage(message, timeout_ms)`.
- [x] T08.4 — Call `self.show_status("Ready")` at the end of `MainWindow.__init__()`.

---

## Phase 2 — FITS Loading

---

### T09 — Implement FITSLoader

**Depends on:** T02

**Context:**
`FITSLoader` is the gateway between the filesystem and the application's data model.
It must handle both standard single-extension FITS and multi-extension FITS (MEF) files.
It should NOT know anything about the UI — it returns plain Python/NumPy data. Use
`astropy.io.fits.open()` with `memmap=True` for large files to avoid loading the entire
file into RAM immediately. Return a dataclass so callers have named attributes instead
of a raw tuple.

**Subtasks:**
- [x] T09.1 — Create `src/vimask/core/fits_loader.py`.
- [x] T09.2 — Define a `FITSData` dataclass with fields:
  - `data: np.ndarray` — 2D image array
  - `header: astropy.io.fits.Header`
  - `wcs: astropy.wcs.WCS | None` — `None` if no valid WCS found
  - `source_path: str`
  - `extension_index: int`
- [x] T09.3 — Implement `FITSLoader.load(path: str, extension: int = 0) -> FITSData`:
  - Open with `fits.open(path, memmap=True)`.
  - Read `hdu.data` and `hdu.header` from the specified extension.
  - Attempt to build `astropy.wcs.WCS(header)` — catch `WCSError` and set
    `wcs = None` if it fails.
  - Raise `ValueError` if `hdu.data` is `None` or not 2D.
  - Return a `FITSData` instance.
- [x] T09.4 — Implement `FITSLoader.list_extensions(path: str) -> list[dict]` that
      returns a list of dicts with keys `index`, `name`, `type` (e.g., `PRIMARY`,
      `IMAGE`), and `shape` for each HDU that contains 2D image data.
- [x] T09.5 — Write unit tests in `tests/core/test_fits_loader.py`:
  - `test_load_primary_hdu` using the `sample_fits_path` fixture.
  - `test_load_mef_extension` using the `sample_mef_fits_path` fixture.
  - `test_list_extensions_mef` verifying correct extension count and shapes.
  - `test_load_invalid_extension_raises` verifying `ValueError` is raised.

---

### T10 — Implement Extension Selector Dialog

**Depends on:** T09

**Context:**
When a MEF file is opened, the user must choose which image extension to display. This
dialog presents the extensions returned by `FITSLoader.list_extensions()` in a table,
so the user can see the extension name, type, and image shape before selecting. The
dialog returns the chosen extension index, or `None` if the user cancels.

**Subtasks:**
- [x] T10.1 — Create `src/vimask/dialogs/extension_selector.py` with
      `ExtensionSelectorDialog(QDialog)`.
- [x] T10.2 — Accept a `list[dict]` (from `FITSLoader.list_extensions()`) in
      `__init__()` and populate a `QTableWidget` with columns:
      **Index**, **Name**, **Type**, **Shape**.
- [x] T10.3 — Set the table to single-row selection, read-only, and pre-select the
      first row.
- [x] T10.4 — Add **OK** and **Cancel** buttons using `QDialogButtonBox`.
- [x] T10.5 — Implement `selected_extension() -> int | None` property that returns
      the index of the selected row's extension, or `None` if dialog was rejected.
- [x] T10.6 — Handle the edge case where there is only one valid extension: skip the
      dialog entirely and return index `0` directly (no dialog needed).

---

### T11 — Wire FITSLoader to MainWindow

**Depends on:** T05, T09, T10

**Context:**
Connect the **Open FITS…** menu/toolbar action to the full file-loading pipeline:
file picker → (optional) extension selector → `FITSLoader.load()` → pass data to
`ImageCanvas` and `MaskManager`. At this stage, `ImageCanvas` is still a placeholder,
so just store the loaded `FITSData` as `self._fits_data` and call a stub
`self._on_fits_loaded(fits_data)` method. Implement proper error handling with
`QMessageBox` for user-facing errors.

**Subtasks:**
- [x] T11.1 — Implement `MainWindow._on_open_file()`:
  - Show `QFileDialog.getOpenFileName()` filtered to `*.fits *.fit *.fts`.
  - If no file selected, return early.
  - Call `FITSLoader.list_extensions(path)`.
  - If more than one valid extension exists, show `ExtensionSelectorDialog`.
  - If user cancels the extension dialog, abort loading.
  - Call `FITSLoader.load(path, extension_index)`.
  - Store result in `self._fits_data`.
  - Call `self._on_fits_loaded(self._fits_data)`.
  - Show `self.show_status(f"Loaded: {path}")`.
- [x] T11.2 — Implement `MainWindow._on_fits_loaded(fits_data: FITSData)` as a stub
      that prints the image shape and dtype to confirm loading works.
- [x] T11.3 — Wrap the entire loading pipeline in a `try/except` block that catches
      `Exception` and shows a `QMessageBox.critical()` with the error message.
- [x] T11.4 — Update window title to include the filename on successful load:
      `self.setWindowTitle(f"VIMask — {os.path.basename(path)}")`.

---

## Phase 3 — Image Display

---

### T12 — Implement ImageCanvas

**Depends on:** T05, T09

**Context:**
`ImageCanvas` is the most performance-critical component. Use `pyqtgraph.ImageView`
as the base, which provides a `ImageItem` for rendering, a built-in histogram for
level control (which we'll partially override), and a `ViewBox` that handles zoom and
pan via Qt mouse events. Subclass `ImageView` to customize behavior — disable the
default timeline/ROI widgets that pyqtgraph shows by default. The canvas receives raw
`np.ndarray` data and renders it; all scaling transforms are applied by
`DisplayController` (T13) before passing data here.

**Subtasks:**
- [x] T12.1 — Create `src/vimask/components/image_canvas.py` with
      `ImageCanvas(pg.ImageView)`.
- [x] T12.2 — In `__init__()`, initialize `pg.ImageView` with
      `view=pg.ViewBox()` and hide the default ROI, norm, and timeline buttons:
      `self.ui.roiBtn.hide()`, `self.ui.normBtn.hide()`,
      `self.ui.menuBtn.hide()`.
- [x] T12.3 — Implement `ImageCanvas.display_image(data: np.ndarray)`:
  - Call `self.setImage(data.T, autoRange=True, autoLevels=False)` — note pyqtgraph
    uses (col, row) ordering so transpose is needed.
  - Store the raw data reference as `self._raw_data`.
- [x] T12.4 — Implement `ImageCanvas.clear_image()` that calls `self.clear()` and
      resets `self._raw_data = None`.
- [x] T12.5 — Override `mouseMoveEvent` to emit a custom signal
      `mouse_moved = Signal(float, float)` with the image pixel coordinates (not
      screen coordinates). Use `self.getImageItem().mapFromScene()` for the
      coordinate conversion.
- [x] T12.6 — Replace the placeholder widget in `MainWindow` (`self._canvas_placeholder`)
      with an `ImageCanvas` instance:
  - Instantiate `self.canvas = ImageCanvas()` in `MainWindow`.
  - Replace the splitter's top widget.
- [x] T12.7 — Update `MainWindow._on_fits_loaded()` to call
      `self.canvas.display_image(fits_data.data)`.

---

### T13 — Implement DisplayController

**Depends on:** T12

**Context:**
`DisplayController` owns all image rendering state: current scaling mode, colormap,
and clip values (vmin/vmax). When any of these change, it recomputes the normalized
display array and tells the canvas to refresh. It does NOT render anything itself —
it transforms `np.ndarray → np.ndarray` and hands it to `ImageCanvas`. This separation
allows the display logic to be unit-tested without any Qt dependency.

**Subtasks:**
- [x] T13.1 — Create `src/vimask/core/display_controller.py` with `DisplayController`.
- [x] T13.2 — Define enums (or string constants):
  - `ScalingMode`: `LINEAR`, `LOG`, `SQRT`, `SQUARED`, `ZSCALE`, `MINMAX`
  - `Colormap`: `GRAY`, `HEAT`, `COOL`, `RAINBOW`, `VIRIDIS`
- [x] T13.3 — Store state: `self.scaling_mode`, `self.colormap`, `self.vmin`,
      `self.vmax`, `self._raw_data`.
- [x] T13.4 — Implement `DisplayController.set_image(data: np.ndarray)`:
  - Store raw data.
  - Auto-compute initial `vmin`/`vmax` using ZScale as the default.
  - Emit `display_changed` signal.
- [x] T13.5 — Implement `DisplayController.apply_scaling(data: np.ndarray) -> np.ndarray`
      — returns a float32 array scaled to [0, 1] according to current mode. Handle
      NaN/inf values with `np.nan_to_num`. (Actual scaling implementations in T14.)
- [x] T13.6 — Implement `DisplayController.apply_colormap(normalized: np.ndarray) -> np.ndarray`
      — converts the [0,1] array to an RGBA array using a pyqtgraph-compatible
      colormap lookup table. (Actual colormap implementations in T15.)
- [x] T13.7 — Define a `display_changed = Signal()` Qt signal. Connect it to a slot in
      `MainWindow` that calls `self.canvas.display_image(controller.get_display_array())`.

---

### T14 — Implement Scaling Modes

**Depends on:** T13

**Context:**
Each scaling mode transforms the raw pixel data into a normalized [0, 1] float array
for display. All modes clip to `[vmin, vmax]` first. Handle edge cases: `log` must
avoid `log(0)` by adding a small epsilon or clamping; `sqrt` must clamp negatives;
ZScale uses `astropy.visualization.ZScaleInterval` to automatically find good clip
limits. These are pure NumPy functions and should be fully unit-testable.

**Subtasks:**
- [x] T14.1 — Implement `_scale_linear(data, vmin, vmax) -> np.ndarray`:
      `(clip(data, vmin, vmax) - vmin) / (vmax - vmin)`.
- [x] T14.2 — Implement `_scale_log(data, vmin, vmax) -> np.ndarray`:
  - Shift data so `vmin` maps to a positive value: `offset = max(0, 1 - vmin)`.
  - Apply `log10(data + offset)`, then normalize.
- [x] T14.3 — Implement `_scale_sqrt(data, vmin, vmax) -> np.ndarray`:
      Clip, shift to non-negative, apply `sqrt`, then normalize.
- [x] T14.4 — Implement `_scale_squared(data, vmin, vmax) -> np.ndarray`:
      Clip, normalize, then square.
- [x] T14.5 — Implement `_scale_zscale(data) -> (np.ndarray, float, float)`:
  - Use `astropy.visualization.ZScaleInterval().get_limits(data)` to compute
    `vmin, vmax`.
  - Update `self.vmin` and `self.vmax` with the computed limits.
  - Apply linear scaling using the computed limits.
- [x] T14.6 — Implement `_scale_minmax(data) -> np.ndarray`:
      Use `data.min()` and `data.max()` as `vmin`/`vmax`.
- [x] T14.7 — Integrate all scaling functions into `DisplayController.apply_scaling()`
      via a dispatch dict or `match` statement.
- [x] T14.8 — Write unit tests in `tests/core/test_display_controller.py`:
  - Test each scaling mode output is in [0, 1].
  - Test `log` does not produce NaN for zero/negative input.
  - Test `zscale` returns expected clip bounds on a synthetic image.

---

### T15 — Implement Colormaps

**Depends on:** T13

**Context:**
Pyqtgraph uses colormap lookup tables (LUTs) — arrays of shape `(N, 4)` in RGBA uint8.
Map our `Colormap` enum values to pyqtgraph's built-in colormap names or manually
construct the LUT. For standard colormaps (`viridis`, `plasma`), pyqtgraph can load
them from matplotlib if available, or use its own. Apply the LUT to the `ImageItem`
directly via `setLookupTable()` rather than re-rendering the full array each time.

**Subtasks:**
- [x] T15.1 — Create `src/vimask/core/colormaps.py` with a `COLORMAP_REGISTRY` dict
      mapping each `Colormap` enum value to a pyqtgraph-compatible LUT array of
      shape `(256, 4)` in RGBA uint8.
- [x] T15.2 — Implement `Gray`: linear ramp from `[0,0,0,255]` to `[255,255,255,255]`.
- [x] T15.3 — Implement `Heat`: black → red → yellow → white (classic ds9 heat).
      Define 4 anchor colors and interpolate with `np.interp`.
- [x] T15.4 — Implement `Cool`: cyan → magenta gradient.
- [x] T15.5 — Implement `Rainbow`: blue → cyan → green → yellow → red.
- [x] T15.6 — Implement `Viridis`: load via `pg.colormap.get('viridis', source='matplotlib')`
      with a fallback to a hardcoded 5-stop approximation if matplotlib is unavailable.
- [x] T15.7 — Implement `DisplayController.get_lut() -> np.ndarray` that returns the
      LUT for the current colormap from `COLORMAP_REGISTRY`.
- [x] T15.8 — In `ImageCanvas`, implement `apply_lut(lut: np.ndarray)` that calls
      `self.getImageItem().setLookupTable(lut)` and triggers a repaint.

---

### T16 — Implement Contrast/Bias Controls

**Depends on:** T13, T14

**Context:**
Provide a UI widget that lets users interactively set the display clip values (`vmin`,
`vmax`). This is equivalent to ds9's "Scale → Parameters" window. Use two `QDoubleSpinBox`
widgets (for precise numeric entry) paired with a dual-handle `QSlider` or a
`pyqtgraph.LinearRegionItem` on the histogram. Keep the spinboxes and the histogram
region in sync — when one changes, the other updates. Emit a signal that triggers a
display refresh via `DisplayController`.

**Subtasks:**
- [x] T16.1 — Create `src/vimask/components/contrast_panel.py` with
      `ContrastPanel(QWidget)` containing:
  - A `QLabel` "Min:" and `QDoubleSpinBox` for `vmin`.
  - A `QLabel` "Max:" and `QDoubleSpinBox` for `vmax`.
  - A `QPushButton` "Auto (ZScale)" that resets limits using ZScale.
  - A `QPushButton` "Auto (MinMax)" that resets limits to data min/max.
- [x] T16.2 — Implement `ContrastPanel.set_limits(vmin: float, vmax: float)` that
      updates both spinboxes without triggering their `valueChanged` signals
      (use `blockSignals(True/False)`).
- [x] T16.3 — Connect `valueChanged` on both spinboxes to emit a custom
      `limits_changed = Signal(float, float)` signal with the new `(vmin, vmax)`.
- [x] T16.4 — In `MainWindow`, instantiate `ContrastPanel` and add it to the left
      `QDockWidget`. Connect `limits_changed` to
      `DisplayController.set_vmin_vmax(vmin, vmax)` which updates state and emits
      `display_changed`.
- [x] T16.5 — When `DisplayController` auto-computes limits (e.g., on ZScale reset),
      emit a `limits_updated = Signal(float, float)` signal that `ContrastPanel`
      listens to, so the spinboxes stay in sync with programmatic changes.

---

### T17 — Implement Zoom and Pan

**Depends on:** T12

**Context:**
PyQtGraph's `ViewBox` handles zoom and pan natively. The default behavior is right-click
drag to zoom and middle-click drag to pan. Reconfigure it to match ds9 conventions:
scroll wheel to zoom (centered on cursor), left-click drag to pan. Also add a
"Fit to Window" action that resets the view to show the full image. Constrain the view
so the user cannot pan completely away from the image.

**Subtasks:**
- [x] T17.1 — In `ImageCanvas.__init__()`, get the `ViewBox` via
      `self.view` (pyqtgraph `ImageView` exposes it) and configure:
  - `setMouseMode(pg.ViewBox.PanMode)` — left-click drag pans.
  - `setWheelScrollZoom(True)` — scroll wheel zooms.
- [x] T17.2 — Override `wheelEvent` in `ImageCanvas` to zoom centered on the
      cursor position rather than the center of the view:
      use `viewBox.scaleBy((factor, factor), center=cursor_pos)`.
- [x] T17.3 — Implement `ImageCanvas.fit_to_window()` that calls
      `self.view.autoRange()` to reset zoom/pan to show the full image.
- [x] T17.4 — Connect the View menu action `Fit to Window` (`Ctrl+0`) and add a
      toolbar button for it, wiring both to `self.canvas.fit_to_window()`.
- [x] T17.5 — Set `ViewBox.setLimits()` after an image is loaded to constrain panning
      to ±10% beyond the image boundaries.

---

## Phase 4 — Coordinate Readout

---

### T18 — Implement CoordinatePanel

**Depends on:** T05

**Context:**
`CoordinatePanel` is a slim read-only widget that displays cursor position and pixel
value in real time. It lives in the status bar as a permanent widget (wired in T08).
Use a monospaced font so columns don't jump around as values change. Display `---` for
all fields when the cursor is outside the image or no image is loaded.

**Subtasks:**
- [x] T18.1 — Create `src/vimask/components/coordinate_panel.py` with
      `CoordinatePanel(QWidget)`.
- [x] T18.2 — Layout: a horizontal `QHBoxLayout` with four `QLabel` fields:
  - `X: ----` (pixel x, integer)
  - `Y: ----` (pixel y, integer)
  - `Value: ----------` (flux value, scientific notation `{:.4e}`)
  - `RA/Dec: --:--:--.-- --:--:--.--` (hidden if no WCS)
- [x] T18.3 — Apply a monospaced font (e.g., `QFont("Courier", 9)`) to all labels.
- [x] T18.4 — Implement `CoordinatePanel.update_coords(x: int, y: int, value: float,
      ra: float | None, dec: float | None)`:
  - Updates pixel x, y, and value labels.
  - If `ra` and `dec` are not `None`, format as sexagesimal using
    `astropy.coordinates.Angle` and update the RA/Dec label.
  - If `ra`/`dec` are `None`, hide the RA/Dec label.
- [x] T18.5 — Implement `CoordinatePanel.clear()` that resets all labels to `---`.
- [x] T18.6 — Replace `self._status_coord_label` in `MainWindow` with an actual
      `CoordinatePanel` instance added as a permanent status bar widget.

---

### T19 — Integrate WCS Coordinate Display

**Depends on:** T18, T09

**Context:**
When a FITS file with a valid WCS is loaded, `FITSLoader` returns a
`astropy.wcs.WCS` object. Store this on `MainWindow` alongside `_fits_data`.
For every cursor position, use `wcs.pixel_to_world(x, y)` to get an
`astropy.coordinates.SkyCoord` and extract RA/Dec. Wrap in `try/except` since
WCS transformations can fail for pixels outside valid bounds.

**Subtasks:**
- [x] T19.1 — In `MainWindow._on_fits_loaded()`, store `fits_data.wcs` as
      `self._wcs` (may be `None`).
- [x] T19.2 — Implement `MainWindow._pixel_to_sky(x: float, y: float) -> tuple[float, float] | None`:
  - If `self._wcs` is `None`, return `None`.
  - Call `self._wcs.pixel_to_world(x, y)` wrapped in `try/except`.
  - Return `(sky_coord.ra.deg, sky_coord.dec.deg)` on success, `None` on failure.
- [x] T19.3 — Wire the result of `_pixel_to_sky()` into `CoordinatePanel.update_coords()`
      in the mouse move handler (T20).
- [x] T19.4 — Format RA as `HH:MM:SS.ss` and Dec as `±DD:MM:SS.s` using
      `astropy.coordinates.Angle(ra, unit='deg').to_string(unit='hourangle', sep=':')`
      and equivalent for Dec.

---

### T20 — Connect Mouse Events to CoordinatePanel

**Depends on:** T18, T12

**Context:**
The `ImageCanvas.mouse_moved` signal (defined in T12.5) emits floating-point image
pixel coordinates. The `MainWindow` slot must translate these to integer pixel indices,
look up the flux value from `self._fits_data.data`, call `_pixel_to_sky()`, and pass
everything to `CoordinatePanel.update_coords()`. Guard against out-of-bounds indices.

**Subtasks:**
- [x] T20.1 — In `MainWindow`, connect `self.canvas.mouse_moved` to a new slot
      `self._on_cursor_moved(x: float, y: float)`.
- [x] T20.2 — In `_on_cursor_moved()`:
  - Convert `x, y` to integer pixel indices `ix, iy`.
  - Check bounds: `0 <= ix < width` and `0 <= iy < height`.
  - If out of bounds, call `self.coord_panel.clear()` and return.
  - Look up `value = self._fits_data.data[iy, ix]` (note row-major indexing).
  - Call `self._pixel_to_sky(x, y)` to get `ra_dec`.
  - Call `self.coord_panel.update_coords(ix, iy, value, ra, dec)`.
- [x] T20.3 — Also call `self.coord_panel.clear()` when the cursor leaves the canvas
      (connect to `leaveEvent` on `ImageCanvas`).

---

## Phase 5 — Mask Data Model

---

### T21 — Implement MaskManager

**Depends on:** T09

**Context:**
`MaskManager` owns the master mask array — a `np.ndarray` of dtype `uint8` with shape
matching the image (0 = unmasked, 1 = masked). It is the single source of truth for
all mask state. All masking tools interact with it via `add_pixels()` and
`remove_pixels()`, never writing to the array directly. It emits a Qt signal after
every change so the canvas overlay can re-render. It also owns export and import logic
(import/export implementations wired in T30–T32).

**Subtasks:**
- [x] T21.1 — Create `src/vimask/core/mask_manager.py` with `MaskManager(QObject)`.
- [x] T21.2 — Implement `MaskManager.initialize(shape: tuple[int, int])`:
  - Create `self._mask = np.zeros(shape, dtype=np.uint8)`.
  - Store `self._shape = shape`.
  - Emit `mask_changed`.
- [x] T21.3 — Implement `MaskManager.add_pixels(indices: np.ndarray)`:
  - `indices` is an array of shape `(N, 2)` with `(row, col)` pairs, or a
    boolean mask of the same shape as `self._mask`.
  - Set those pixels to `1`.
  - Emit `mask_changed`.
- [x] T21.4 — Implement `MaskManager.remove_pixels(indices: np.ndarray)`:
  - Same signature as `add_pixels`, set to `0`.
  - Emit `mask_changed`.
- [x] T21.5 — Implement `MaskManager.clear_all()`:
  - `self._mask[:] = 0`.
  - Emit `mask_changed`.
- [x] T21.6 — Define `mask_changed = Signal()` and expose a read-only
      `mask` property returning `self._mask`.
- [x] T21.7 — Write unit tests in `tests/core/test_mask_manager.py`:
  - `test_initialize_zeros`: mask is all zeros after init.
  - `test_add_pixels`: pixels set to 1.
  - `test_remove_pixels`: pixels set back to 0.
  - `test_clear_all`: all zeros after clear.

---

### T22 — Implement Mask Overlay Rendering

**Depends on:** T21, T12

**Context:**
The mask overlay is a second `pyqtgraph.ImageItem` stacked on top of the image
`ImageItem` inside the same `ViewBox`. It displays an RGBA image where masked pixels
have a semi-transparent red color and unmasked pixels are fully transparent (alpha=0).
It must update whenever `MaskManager.mask_changed` fires and must stay perfectly
aligned with the base image (same pixel coordinates, same zoom/pan state — which is
automatic since both items share the same `ViewBox`).

**Subtasks:**
- [x] T22.1 — In `ImageCanvas.__init__()`, create a second `pg.ImageItem()` as
      `self._mask_overlay` and add it to the same `ViewBox` as the main image:
      `self.view.addItem(self._mask_overlay)`.
- [x] T22.2 — Implement `ImageCanvas.update_mask_overlay(mask: np.ndarray,
      color: tuple[int,int,int] = (255, 0, 0), opacity: float = 0.5)`:
  - Build an RGBA array of shape `(H, W, 4)` initialized to all zeros.
  - Where `mask == 1`, set RGB to `color` and alpha to `int(opacity * 255)`.
  - Call `self._mask_overlay.setImage(rgba.transpose(1, 0, 2))`.
- [x] T22.3 — In `MainWindow`, connect `self.mask_manager.mask_changed` to a slot
      `self._on_mask_changed()` that calls
      `self.canvas.update_mask_overlay(self.mask_manager.mask)`.
- [x] T22.4 — Ensure the overlay item has `setZValue(10)` so it always renders above
      the base image item.

---

### T23 — Implement Mask Visibility and Opacity Controls

**Depends on:** T22

**Context:**
The toggle visibility feature simply shows or hides `self._mask_overlay` without
clearing the underlying mask data. Opacity is stored as a `DisplayController`-like
setting and applied on every overlay refresh. The toggle button in the toolbar
(T07) and the menu action (T06) should stay in sync (both checkable, same state).

**Subtasks:**
- [x] T23.1 — Implement `ImageCanvas.set_mask_visible(visible: bool)`:
      `self._mask_overlay.setVisible(visible)`.
- [x] T23.2 — In `MainWindow`, implement `_on_toggle_mask(checked: bool)`:
  - Call `self.canvas.set_mask_visible(checked)`.
  - Keep the toolbar toggle button and menu action in sync by setting
    `action.setChecked(checked)` on both.
- [x] T23.3 — Add `self._mask_opacity: float = 0.5` to `MainWindow` state.
      Pass it to `update_mask_overlay()` on every refresh call.
- [x] T23.4 — Expose `MainWindow.set_mask_opacity(opacity: float)` that updates
      `self._mask_opacity` and immediately triggers a mask overlay refresh.
      This will be called by `SettingsPanel` in T34.

---

## Phase 6 — Masking Tools

---

### T24 — Implement ToolManager

**Depends on:** T21, T12

**Context:**
`ToolManager` acts as the intermediary between user mouse interactions on the
`ImageCanvas` and the `MaskManager`. It holds a reference to the currently active
tool instance and routes `mouse_press`, `mouse_move`, and `mouse_release` events to
it. It also owns the current mask mode (`ADD` or `REMOVE`) and passes it to tools.
All tool classes will inherit from a `BaseTool` abstract class that defines the
interface.

**Subtasks:**
- [x] T24.1 — Create `src/vimask/tools/base_tool.py` with `BaseTool(ABC)`:
  - Abstract methods: `on_press(x, y)`, `on_move(x, y)`, `on_release(x, y)`,
    `on_key_press(key)`.
  - Concrete `__init__(mask_manager: MaskManager, mode_getter: Callable[[], MaskMode])`.
  - `MaskMode` enum: `ADD`, `REMOVE` in `base_tool.py`.
- [x] T24.2 — Create `src/vimask/core/tool_manager.py` with `ToolManager`:
  - `set_active_tool(tool: BaseTool)` — store and activate the new tool.
  - `set_mode(mode: MaskMode)` — update the current mode; active tool will read it
    via the `mode_getter` callable.
  - `handle_press(x, y)`, `handle_move(x, y)`, `handle_release(x, y)`,
    `handle_key(key)` — delegate to `self._active_tool`.
- [x] T24.3 — In `ImageCanvas`, add three additional signals:
      `mouse_pressed = Signal(float, float)`,
      `mouse_released = Signal(float, float)`,
      `key_pressed = Signal(int)`.
      Override `mousePressEvent`, `mouseReleaseEvent`, `keyPressEvent` to emit them
      with image-space coordinates.
- [x] T24.4 — In `MainWindow`, instantiate `ToolManager` and connect
      `canvas.mouse_pressed/mouse_moved/mouse_released/key_pressed` to
      `tool_manager.handle_press/move/release/key`.
- [x] T24.5 — In `MainWindow._on_select_<tool>()` slots (from T06), call
      `self.tool_manager.set_active_tool(...)` with the appropriate tool instance.

---

### T25 — Implement Brush Tool

**Depends on:** T24

**Context:**
The brush tool paints pixels as the user clicks and drags. Given a brush size `r`,
every pixel within a square (or circular) neighborhood of radius `r` centered on the
cursor is added to or removed from the mask. Use a circular brush (Euclidean distance
≤ r) for a more natural feel. Precompute the brush kernel as a boolean offset array
to avoid recomputing it on every move event.

**Subtasks:**
- [x] T25.1 — Create `src/vimask/tools/brush_tool.py` with `BrushTool(BaseTool)`.
- [x] T25.2 — Add `brush_size: int = 3` parameter to `__init__()`. Implement
      `set_brush_size(size: int)` that recomputes the kernel.
- [x] T25.3 — Implement `_compute_kernel(size: int) -> np.ndarray`:
  - Build a `(2*size+1, 2*size+1)` boolean array where `True` where
    `dx² + dy² <= size²` (circular brush).
- [x] T25.4 — Implement `_get_affected_pixels(cx: int, cy: int) -> np.ndarray`:
  - Apply the kernel offsets to `(cx, cy)`.
  - Filter out-of-bounds pixels using image shape from `mask_manager`.
  - Return array of valid `(row, col)` pairs.
- [x] T25.5 — Implement `on_press(x, y)` and `on_move(x, y)`:
  - Convert float coords to int pixel indices.
  - Call `_get_affected_pixels()`.
  - Call `mask_manager.add_pixels()` or `remove_pixels()` depending on mode.
- [x] T25.6 — Implement `on_release(x, y)` as a no-op.
- [x] T25.7 — Add a `QSpinBox` for brush size to the toolbar (between shape tools
      and the mode toggle), connected to `BrushTool.set_brush_size()`. Range: 1–50,
      default: 3. Only visible/enabled when Brush is the active tool.

---

### T26 — Implement Rectangle Tool

**Depends on:** T24

**Context:**
The rectangle tool selects all pixels inside a rectangular region. On `mouse_press`,
record the start corner. On `mouse_move`, draw a temporary rubber-band rectangle as
a `pyqtgraph.RectROI` or a `QRubberBand` overlay (prefer `pg.RectROI` since it lives
in image space). On `mouse_release`, compute all pixel indices inside the rectangle
and apply them to `MaskManager`.

**Subtasks:**
- [x] T26.1 — Create `src/vimask/tools/rectangle_tool.py` with `RectangleTool(BaseTool)`.
- [x] T26.2 — On `on_press(x, y)`: store `self._start = (x, y)`. Create a
      `pg.RectROI([x, y], [0, 0], pen='r')` and add it to the canvas `ViewBox`.
- [x] T26.3 — On `on_move(x, y)`: update the ROI size to `(x - start_x, y - start_y)`.
      Handle negative deltas (dragging up-left) by adjusting the ROI position and size
      so the rectangle always has positive width/height.
- [x] T26.4 — On `on_release(x, y)`:
  - Compute `(r0, r1, c0, c1)` from start and end coords, clamped to image bounds.
  - Build a boolean mask array using `mask[r0:r1, c0:c1] = True`.
  - Call `mask_manager.add_pixels()` or `remove_pixels()`.
  - Remove the temporary ROI from the `ViewBox`.
- [x] T26.5 — Write a unit test in `tests/core/` that verifies the pixel index
      computation for a known rectangle is correct.

---

### T27 — Implement Circle Tool

**Depends on:** T24

**Context:**
The circle tool defines a circle by its center (press point) and radius (drag distance).
Use the Euclidean distance formula to determine which pixels fall inside the circle.
Vectorize the computation using NumPy broadcasting (`np.ogrid`) to avoid per-pixel
Python loops, which is critical for large images.

**Subtasks:**
- [x] T27.1 — Create `src/vimask/tools/circle_tool.py` with `CircleTool(BaseTool)`.
- [x] T27.2 — On `on_press(x, y)`: store `self._center = (x, y)`. Add a temporary
      `pg.CircleROI` placeholder to the canvas `ViewBox`.
- [x] T27.3 — On `on_move(x, y)`: compute radius as
      `r = sqrt((x - cx)² + (y - cy)²)`. Update the `CircleROI` position and size.
- [x] T27.4 — On `on_release(x, y)`:
  - Compute final radius.
  - Use `np.ogrid[0:H, 0:W]` to build row/col grids.
  - Boolean mask: `(rows - cy)² + (cols - cx)² <= r²`.
  - Call `mask_manager.add_pixels(boolean_mask)` or `remove_pixels(boolean_mask)`.
  - Remove the temporary ROI.
- [x] T27.5 — Write a unit test verifying the circular pixel selection for a known
      center and radius.

---

### T28 — Implement Ellipse Tool

**Depends on:** T24

**Context:**
The ellipse is defined by its bounding box (same interaction as the rectangle tool).
The pixel selection test uses the standard ellipse equation:
`(dx/a)² + (dy/b)² <= 1`, where `a` and `b` are the semi-axes derived from the
bounding box. Reuse the `np.ogrid` broadcasting approach from T27.

**Subtasks:**
- [x] T28.1 — Create `src/vimask/tools/ellipse_tool.py` with `EllipseTool(BaseTool)`.
- [x] T28.2 — On `on_press(x, y)`: store start corner. Add a temporary
      `pg.EllipseROI` placeholder.
- [x] T28.3 — On `on_move(x, y)`: update `EllipseROI` bounds.
- [x] T28.4 — On `on_release(x, y)`:
  - Derive center `(cx, cy)` and semi-axes `(a, b)` from the bounding box.
  - Guard against degenerate (zero-size) ellipses.
  - Build boolean mask: `((rows-cy)/b)² + ((cols-cx)/a)² <= 1`.
  - Apply to `MaskManager`. Remove temporary ROI.
- [x] T28.5 — Write a unit test for the ellipse pixel selection formula.

---

### T29 — Implement Polygon Tool

**Depends on:** T24

**Context:**
The polygon tool collects vertices one click at a time and closes the polygon on
double-click or when the user presses `Enter`. Use `matplotlib.path.Path.contains_points()`
to determine which image pixels fall inside the polygon — this is the most reliable
approach and handles complex/concave polygons correctly. Draw live feedback using a
`pyqtgraph.PlotDataItem` that updates with each new vertex.

**Subtasks:**
- [x] T29.1 — Create `src/vimask/tools/polygon_tool.py` with `PolygonTool(BaseTool)`.
- [x] T29.2 — Maintain `self._vertices: list[tuple[float, float]]`. On `on_press(x, y)`:
  - Append `(x, y)` to `_vertices`.
  - Update the live polygon preview line on the canvas using a
    `pg.PlotDataItem` that connects all vertices plus a dashed line to the cursor.
- [x] T29.3 — On `on_move(x, y)`: update only the last "rubber-band" segment of the
      preview line (from the last vertex to the cursor) without adding a new vertex.
- [x] T29.4 — Detect polygon close: a double-click (`on_press` called twice within
      250ms at the same position) or `on_key_press(Qt.Key_Return)`.
- [x] T29.5 — On polygon close:
  - Require at least 3 vertices; otherwise discard.
  - Build a flat array of all pixel centers in the image:
    `points = np.column_stack([cols.ravel(), rows.ravel()])`.
  - Use `matplotlib.path.Path(vertices).contains_points(points)`.
  - Reshape to `(H, W)` boolean mask and apply to `MaskManager`.
  - Remove the preview line from the canvas.
- [x] T29.6 — On `Escape` key, cancel the polygon in progress: clear `_vertices` and
      remove the preview line.
- [x] T29.7 — Add `matplotlib` to `[project.dependencies]` in `pyproject.toml`
      (needed for `matplotlib.path.Path`).

---

## Phase 7 — Import / Export

---

### T30 — Implement FITS Mask Export

**Depends on:** T21, T09

**Context:**
The exported FITS mask must be a direct scientific companion to the source image: same
dimensions, same WCS, same header metadata. Copy all header cards from the source
image header, then overwrite `BITPIX`, `NAXIS`, `NAXIS1`, `NAXIS2` with values
appropriate for a uint8 image. Add a `COMMENT` card identifying the file as a VIMask
output. Use `astropy.io.fits.writeto()` with `overwrite=True`.

**Subtasks:**
- [x] T30.1 — Add `MaskManager.export_fits(path: str, source_header: fits.Header)`:
  - Copy `source_header` with `source_header.copy()`.
  - Update `BITPIX=8`, ensure `NAXIS=2`, `NAXIS1=W`, `NAXIS2=H`.
  - Add `COMMENT = 'Mask generated by VIMask'`.
  - Write with `fits.writeto(path, self._mask, header=header, overwrite=True)`.
- [x] T30.2 — Implement `MainWindow._on_export_fits()`:
  - Guard: show `QMessageBox.warning()` if no image/mask is loaded.
  - Show `QFileDialog.getSaveFileName()` filtered to `*.fits`.
  - Call `self.mask_manager.export_fits(path, self._fits_data.header)`.
  - Call `self.show_status(f"Mask exported: {path}")`.
  - Wrap in `try/except` with `QMessageBox.critical()` on failure.
- [x] T30.3 — Write a unit test that exports a mask to a temp file and verifies:
  - The output FITS shape matches the input.
  - All values are 0 or 1.
  - The header contains the `COMMENT` card.

---

### T31 — Implement NumPy Mask Export

**Depends on:** T21

**Context:**
The `.npy` export is straightforward — just `np.save(path, mask_array)`. No header or
WCS is preserved. This format is useful for users who want to directly load the mask in
a Python script with `np.load()`. Ensure the exported array dtype is `uint8` (not bool)
to be consistent with the FITS export.

**Subtasks:**
- [x] T31.1 — Add `MaskManager.export_npy(path: str)`:
      `np.save(path, self._mask.astype(np.uint8))`.
- [x] T31.2 — Implement `MainWindow._on_export_npy()`:
  - Guard: warn if no mask loaded.
  - Show `QFileDialog.getSaveFileName()` filtered to `*.npy`.
  - Call `self.mask_manager.export_npy(path)`.
  - `show_status(f"NumPy mask exported: {path}")`.
- [x] T31.3 — Write a unit test: export, reload with `np.load()`, verify shape and dtype.

---

### T32 — Implement FITS Mask Import

**Depends on:** T21, T09, T22

**Context:**
Allow users to load a previously exported FITS mask back into the application. Validate
that the imported mask has the same spatial dimensions as the currently loaded image
before applying it. This prevents accidentally loading a mask from a different image.
After loading, trigger a full mask overlay refresh.

**Subtasks:**
- [x] T32.1 — Add `MaskManager.import_fits(path: str, expected_shape: tuple[int,int])`:
  - Open the FITS file with `fits.open(path)`.
  - Read the first image HDU's data as `uint8`.
  - Validate that `data.shape == expected_shape`; raise `ValueError` with a
    descriptive message if not.
  - Set `self._mask = data.astype(np.uint8)`.
  - Emit `mask_changed`.
- [x] T32.2 — Implement `MainWindow._on_import_mask()`:
  - Guard: show `QMessageBox.warning()` if no source image is loaded yet
    (a mask must be associated with an image).
  - Show `QFileDialog.getOpenFileName()` filtered to `*.fits *.fit`.
  - Call `self.mask_manager.import_fits(path, self._fits_data.data.shape)`.
  - On `ValueError`, show `QMessageBox.critical()` explaining the shape mismatch.
  - Call `self.show_status(f"Mask imported: {path}")`.
- [x] T32.3 — Write a unit test: create a mask, export it, reload it, verify the
      array is identical to the original.

---

## Phase 8 — Settings Panel

---

### T33 — Implement SettingsPanel

**Depends on:** T05

**Context:**
`SettingsPanel` is a `QDialog` opened from the **Settings → Preferences…** menu action.
It lets users configure persistent application preferences. Use `QSettings` with
`QSettings("VIMask", "VIMask")` to persist values across application restarts.
Load current settings on dialog open; apply and save on **OK**. Provide a
**Reset to Defaults** button. Changes take effect immediately when OK is pressed
(not live-preview to avoid confusion).

**Subtasks:**
- [x] T33.1 — Create `src/vimask/components/settings_panel.py` with
      `SettingsPanel(QDialog)`.
- [x] T33.2 — Add a **Display** group box with:
  - "Default Scaling Mode" `QComboBox` (6 modes from T14).
  - "Default Colormap" `QComboBox` (5 colormaps from T15).
- [x] T33.3 — Add a **Mask Overlay** group box with:
  - "Overlay Color" `QPushButton` that opens a `QColorDialog` to pick RGBA color.
    Show a colored swatch on the button face.
  - "Overlay Opacity" `QSlider` (0–100, default 50) with a `QLabel` showing
    the current percentage.
- [x] T33.4 — Add a **Brush** group box with:
  - "Default Brush Size" `QSpinBox` (range 1–50, default 3).
- [x] T33.5 — Add `QDialogButtonBox` with **OK**, **Cancel**, and
      **Reset to Defaults** buttons.
- [x] T33.6 — Implement `_load_settings()` called on `__init__()`:
  - Read all values from `QSettings`, falling back to documented defaults.
- [x] T33.7 — Implement `_save_settings()` called on **OK**:
  - Write all current widget values to `QSettings`.
- [x] T33.8 — Implement `_reset_defaults()` for **Reset to Defaults**:
  - Reset all widgets to hardcoded default values (do NOT save until OK).

---

### T34 — Wire Settings to Application Components

**Depends on:** T33, T23, T13, T25

**Context:**
After `SettingsPanel` is accepted, `MainWindow` must propagate the new settings to
all relevant components. Also, on application startup, `MainWindow` must read the
saved `QSettings` values and apply them as initial state, so the app always starts
in the user's preferred configuration.

**Subtasks:**
- [x] T34.1 — Implement `MainWindow._on_open_settings()`:
  - Instantiate and `exec()` a `SettingsPanel`.
  - If accepted, call `_apply_settings()`.
- [x] T34.2 — Implement `MainWindow._apply_settings()`:
  - Read new values from `QSettings`.
  - Call `self.display_controller.set_scaling_mode(mode)`.
  - Call `self.display_controller.set_colormap(colormap)`.
  - Call `self.set_mask_opacity(opacity / 100.0)`.
  - Store new overlay color and trigger `_on_mask_changed()` to re-render with new color.
  - Call `self.tool_manager.get_tool("brush").set_brush_size(size)` if brush tool exists.
- [x] T34.3 — In `MainWindow.__init__()`, call `_apply_settings()` after all
      components are instantiated, so saved preferences are applied on startup.
- [x] T34.4 — Update `ImageCanvas.update_mask_overlay()` signature to accept
      `color: tuple[int,int,int,int]` (RGBA) instead of just RGB, so the alpha
      channel can be independently controlled from the overlay color's own alpha.

---

## Phase 9 — Polish, Testing & Packaging

---

### T35 — Integration Testing & Bug Fixes

**Depends on:** T06, T07, T08, T11, T16, T17, T20, T23, T25, T26, T27, T28, T29, T30, T31, T32, T34

**Context:**
At this point all components exist. This task is a dedicated integration pass:
run the full application against real FITS files, exercise every feature, and fix
any issues that only appear when components interact. Focus on edge cases that unit
tests cannot catch: very large images (>4K×4K), images with no WCS, MEF files with
non-image extensions, empty masks, degenerate tool inputs (zero-size shapes), and
concurrent rapid mouse events.

**Subtasks:**
- [x] T35.1 — Download or generate 3 test FITS files:
  - A small synthetic 512×512 image with no WCS.
  - A realistic 2K×2K image with a valid WCS header.
  - A MEF file with ≥3 extensions (can be generated with `astropy`).
- [x] T35.2 — Manually exercise the full user flow (from PRD Section 5) on each
      test file. Record any crashes, visual glitches, or incorrect behaviors.
- [x] T35.3 — Test all 6 scaling modes and 5 colormaps on each test image.
      Verify no NaN/inf artifacts appear.
- [x] T35.4 — Test all 5 masking tools in both Add and Remove modes.
      Verify the overlay updates correctly after each operation.
- [x] T35.5 — Test export/import round-trip: draw a mask, export as FITS, reload,
      verify the re-imported mask matches the original pixel-for-pixel.
- [x] T35.6 — Test on at least two platforms (macOS + Linux or Windows).
      Document and fix any platform-specific layout or font issues.
- [x] T35.7 — Profile memory usage with a 4K×4K FITS image. Ensure the app does
      not duplicate the full array unnecessarily (use `tracemalloc` or `memory_profiler`).
- [x] T35.8 — Fix all bugs found during the above testing steps.

---

### T36 — Write README & User Documentation

**Depends on:** T35

**Context:**
A good README is essential for an open-source tool. It should let a new user go from
"never heard of VIMask" to "successfully masking an image" in under 5 minutes. Include
screenshots (capture them during T35 testing). Write a short "Why VIMask?" motivation
paragraph that speaks to the target audience (professional astronomers).

**Subtasks:**
- [x] T36.1 — Write **Project Overview** section: what VIMask is, who it's for,
      and why it exists (link to ds9 for context).
- [x] T36.2 — Write **Installation** section:
  - Prerequisites: Python 3.10+, pip.
  - Install command: `pip install vimask` (PyPI, future) or
    `pip install git+https://github.com/<org>/vimask`.
  - Dev install: `pip install -e ".[dev]"`.
- [x] T36.3 — Write **Quick Start** section with numbered steps mirroring the
      user flow from PRD Section 5, with a screenshot of the main window.
- [x] T36.4 — Write **Features** section: brief bullet list linking to each
      major feature (display modes, masking tools, export formats).
- [x] T36.5 — Write **Keyboard Shortcuts** table covering all shortcuts defined
      in T06 and T29.
- [x] T36.6 — Write **Contributing** section: how to fork, branch, run tests
      (`pytest -v`), and open a pull request. Reference `TASKS.md` and `PRD.md`
      for project context.
- [x] T36.7 — Write **License** section (MIT) and add a `LICENSE` file to the
      project root.

---

### T37 — Developer Documentation & Code Quality

**Depends on:** T35

**Context:**
Good in-code documentation makes the project maintainable and welcoming to contributors.
This task is a dedicated pass to add docstrings, type hints, and inline comments where
the intent is non-obvious. Also add a `CONTRIBUTING.md` with the architecture overview
so new contributors understand the component model before touching the code.

**Subtasks:**
- [x] T37.1 — Add a Google-style docstring to every public class and method across
      all modules. Minimum: one-line summary + Args/Returns for non-trivial methods.
- [x] T37.2 — Ensure all function signatures have complete PEP 484 type hints.
      Run `mypy src/` and resolve all errors at `--ignore-missing-imports` level.
- [x] T37.3 — Add inline comments in `BrushTool`, `PolygonTool`, and
      `DisplayController` explaining the non-obvious math (brush kernel, polygon
      fill, log scaling offset).
- [x] T37.4 — Create `CONTRIBUTING.md` with:
  - Architecture diagram (ASCII) matching the components in PRD Section 4.
  - Data flow description: FITS file → `FITSLoader` → `MainWindow` →
    `DisplayController` + `MaskManager` → `ImageCanvas`.
  - Signal/slot wiring table: which signals each component emits and which
    slots consume them.
- [x] T37.5 — Run `pytest --tb=short -v` and confirm all tests pass with 0 failures.
      Aim for ≥80% coverage on `core/` modules (`pytest-cov`).

---

### T38 — Packaging, Release & GitHub Publication

**Depends on:** T36, T37

**Context:**
The final task prepares the project for public release on GitHub. Tag a `v0.1.0`
release, write a `CHANGELOG`, and ensure the package can be installed cleanly from
the GitHub URL. Optionally publish to PyPI for maximum discoverability in the
astronomy community.

**Subtasks:**
- [x] T38.1 — Finalize `pyproject.toml` metadata:
  - Add `authors`, `keywords` (`["astronomy", "fits", "mask", "image"]`),
    `classifiers` (`"Topic :: Scientific/Engineering :: Astronomy"`),
    and `project.urls` with `Homepage` and `Bug Tracker` pointing to GitHub.
- [x] T38.2 — Create `CHANGELOG.md` with a `## [0.1.0] - YYYY-MM-DD` section
      listing all major features shipped in this release.
- [x] T38.3 — Ensure the console entry point works: install in a clean virtual
      environment, run `vimask`, confirm the window opens.
- [x] T38.4 — Push all code to GitHub. Create a `v0.1.0` tag:
      `git tag -a v0.1.0 -m "Initial release"` and `git push origin v0.1.0`.
- [x] T38.5 — Create a GitHub Release from the `v0.1.0` tag, paste the
      `CHANGELOG.md` content as the release notes, and attach the source tarball.
- [x] T38.6 — *(Optional)* Build a distribution with `python -m build` and
      publish to PyPI with `twine upload dist/*`. Verify the PyPI page renders
      correctly.

---

## Task Summary Table

| ID   | Title                              | Phase | Depends On                                                  |
|------|------------------------------------|-------|-------------------------------------------------------------|
| T01  | Initialize Project Structure       | 0     | —                                                           |
| T02  | Configure Package & Dependencies   | 0     | T01                                                         |
| T03  | Set Up Testing Framework           | 0     | T02                                                         |
| T04  | Create Application Entry Point     | 1     | T02                                                         |
| T05  | Build MainWindow Skeleton          | 1     | T04                                                         |
| T06  | Build Menu Bar                     | 1     | T05                                                         |
| T07  | Build Toolbar                      | 1     | T05                                                         |
| T08  | Create Status Bar                  | 1     | T05                                                         |
| T09  | Implement FITSLoader               | 2     | T02                                                         |
| T10  | Implement Extension Selector Dialog| 2     | T09                                                         |
| T11  | Wire FITSLoader to MainWindow      | 2     | T05, T09, T10                                               |
| T12  | Implement ImageCanvas              | 3     | T05, T09                                                    |
| T13  | Implement DisplayController        | 3     | T12                                                         |
| T14  | Implement Scaling Modes            | 3     | T13                                                         |
| T15  | Implement Colormaps                | 3     | T13                                                         |
| T16  | Implement Contrast/Bias Controls   | 3     | T13, T14                                                    |
| T17  | Implement Zoom and Pan             | 3     | T12                                                         |
| T18  | Implement CoordinatePanel          | 4     | T05                                                         |
| T19  | Integrate WCS Coordinate Display   | 4     | T18, T09                                                    |
| T20  | Connect Mouse Events to Panel      | 4     | T18, T12                                                    |
| T21  | Implement MaskManager              | 5     | T09                                                         |
| T22  | Implement Mask Overlay Rendering   | 5     | T21, T12                                                    |
| T23  | Implement Visibility & Opacity     | 5     | T22                                                         |
| T24  | Implement ToolManager              | 6     | T21, T12                                                    |
| T25  | Implement Brush Tool               | 6     | T24                                                         |
| T26  | Implement Rectangle Tool           | 6     | T24                                                         |
| T27  | Implement Circle Tool              | 6     | T24                                                         |
| T28  | Implement Ellipse Tool             | 6     | T24                                                         |
| T29  | Implement Polygon Tool             | 6     | T24                                                         |
| T30  | Implement FITS Mask Export         | 7     | T21, T09                                                    |
| T31  | Implement NumPy Mask Export        | 7     | T21                                                         |
| T32  | Implement FITS Mask Import         | 7     | T21, T09, T22                                               |
| T33  | Implement SettingsPanel            | 8     | T05                                                         |
| T34  | Wire Settings to Components        | 8     | T33, T23, T13, T25                                          |
| T35  | Integration Testing & Bug Fixes    | 9     | T06–T08, T11, T16, T17, T20, T23, T25–T32, T34             |
| T36  | Write README & User Documentation  | 9     | T35                                                         |
| T37  | Developer Documentation & Quality  | 9     | T35                                                         |
| T38  | Packaging, Release & GitHub        | 9     | T36, T37                                                    |

---

*Document Version: 1.0 | Status: Ready for Implementation*