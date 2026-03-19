# Changelog

All notable changes to VIMask will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.1.0] - 2026-03-19

### Added

#### Core Infrastructure (T01–T03)
- Established `src/` layout Python package structure with `pyproject.toml` (PEP 517/518)
- Configured `setuptools` build backend; `vimask` console entry point
- Runtime dependencies: PySide6 ≥ 6.6, pyqtgraph ≥ 0.13, astropy ≥ 5.3, numpy ≥ 1.24, matplotlib ≥ 3.7
- `pytest` test framework with shared FITS fixtures (synthetic single-extension and MEF files)
- 127 unit tests across `test_fits_loader`, `test_display_controller`, `test_mask_manager`, and smoke tests

#### Application Shell (T04–T08)
- `MainWindow` (QMainWindow) with 1280×800 default size and 900×600 minimum
- Full **File** menu: Open FITS, Import Mask, Export as FITS, Export as NumPy, Exit — all with keyboard shortcuts
- Full **View** menu: Toggle Mask Overlay (`M`), Fit to Window (`Ctrl+0`), Scaling Mode radio submenu, Colormap radio submenu
- Full **Tools** menu: tool selector group (B/R/C/E/P), Add/Remove mode toggle (`A`), Clear All Mask (`Delete`)
- **Settings** menu: Preferences… action
- `VIMaskToolbar` with tool buttons, mode toggle, scaling/colormap combo-boxes, mask visibility toggle, Clear All, and brush-size spinbox
- Status bar with permanent right-side `CoordinatePanel`

#### FITS Loading (T09–T11)
- `FITSLoader.load()` — opens single-extension and MEF FITS files using `astropy.io.fits` with `memmap=True`; copies data off the memmap before returning; validates 2-D shape; attempts WCS parse (`astropy.wcs.WCS`) and sets `wcs=None` on failure
- `FITSLoader.list_extensions()` — enumerates all HDUs with 2-D image data, returning index, name, type, and shape
- `FITSData` dataclass: `data`, `header`, `wcs`, `source_path`, `extension_index`
- `ExtensionSelectorDialog` — QTableWidget-based modal for MEF extension selection; single-extension fast-path (no dialog shown)
- Full loading pipeline in `MainWindow._on_open_file()` with `QFileDialog`, extension selection, error handling via `QMessageBox`

#### Image Display (T12–T17)
- `ImageCanvas` — pyqtgraph `GraphicsLayoutWidget` with a `PlotItem` / `ViewBox` containing two `ImageItem` layers (image + mask overlay)
- `ViewBox` configured for left-click-drag pan and scroll-wheel zoom; Y-axis inverted for correct FITS orientation; `fit_to_window()` via `autoRange()`
- `DisplayController` — full scaling pipeline:
  - **ZScale**: `astropy.visualization.ZScaleInterval` for automatic black/white point detection
  - **Linear**: linear clip + normalise
  - **Log**: log10 stretch with positive-offset handling to avoid `log(0)`
  - **Square Root**: sqrt stretch with negative-value clamping
  - **Squared**: linear normalise then square
  - **MinMax**: full data range
- `ColormapRegistry` — pre-built `(256, 3)` uint8 LUT arrays for Gray, Heat, Cool, Rainbow, Viridis; runtime registration API
- `ContrastPanel` — vmin/vmax `QDoubleSpinBox` controls, Auto (ZScale) and Auto (MinMax) reset buttons, mask opacity slider; docked in left `QDockWidget`
- Bi-directional sync between menu actions, toolbar combo-boxes, and `DisplayController` for scaling/colormap changes

#### Coordinate Readout (T18–T20)
- `CoordinatePanel` — monospaced status-bar widget showing pixel `(x, y)`, flux value (scientific notation), and RA/Dec in sexagesimal format
- WCS integration: `astropy.wcs.WCS.pixel_to_world()` called on every cursor move; RA formatted as `HH h MM m SS.SS s`, Dec as `±DD° MM′ SS.S″`
- Canvas `leaveEvent` emits sentinel `(-1, -1)` to clear the coordinate panel when the cursor exits

#### Mask Data Model (T21–T23)
- `MaskManager` — single source of truth for the `(H, W)` boolean mask array
- Paint primitives: `paint_disk()` (circular brush), `paint_rectangle()`, `paint_ellipse()` (all NumPy-vectorised with `np.meshgrid`), `paint_polygon()` (bounding-box fallback)
- `clear()`, `fill_all()`, `set_pixel()`, `import_from_array()`, `export_as_array()` operations
- `save_fits()` / `save_numpy()` / `load_fits()` / `load_numpy()` I/O methods
- Mask overlay rendered as a second `pg.ImageItem` (RGBA, Z=10) composited on the image; toggle visibility and adjustable opacity without clearing mask data

#### Masking Tools (T24–T29)
- `BaseTool` abstract base class with `on_mouse_press`, `on_mouse_move`, `on_mouse_release` interface; `activate()` / `deactivate()` lifecycle; shared `add_mode` and `brush_size` state
- `ToolManager` — lazy instantiation registry; delegates active-tool switching and propagates shared state to all tools
- **BrushTool** — circular disk painted on click-and-drag via `MaskManager.paint_disk()`; configurable radius (1–50 px)
- **RectangleTool** — axis-aligned rectangle on click-drag-release via `MaskManager.paint_rectangle()`
- **CircleTool** — centre-drag interaction; radius = Euclidean distance; commits via `MaskManager.paint_disk()`
- **EllipseTool** — bounding-box interaction; semi-axes derived from box half-extents; commits via `MaskManager.paint_ellipse()`
- **PolygonTool** — click-to-add-vertex workflow; closes on double-click or Enter; uses `matplotlib.path.Path.contains_points()` for accurate concave polygon fill; cancels on Escape; removes last vertex on Backspace
- All tools support Add mode (set pixels to `True`) and Remove mode (set pixels to `False`)

#### Import / Export (T30–T32)
- **Export as FITS** (`Ctrl+S`) — writes uint8 mask FITS file preserving source image WCS and selected header keywords; adds `VIMASK` and `BUNIT` provenance cards
- **Export as NumPy** (`Ctrl+Shift+S`) — writes uint8 `.npy` file via `np.save()`
- **Import FITS mask** (`Ctrl+I`) — loads a previously saved mask; validates shape against current image before applying; error dialog on shape mismatch

#### Settings (T33–T34)
- `SettingsDialog` — full-featured `QDialog` with Display group (scaling mode, colormap), Mask Overlay group (colour picker via `QColorDialog`, opacity slider), and Drawing group (default brush size)
- Persisted via `QSettings("VIMask", "VIMask")` across application restarts
- "Reset to Defaults" button restores hardcoded defaults without saving
- Settings applied on startup from persisted values; propagated to `DisplayController`, `ToolManager`, and `ImageCanvas` on OK

#### Documentation
- `README.md` — full project overview, installation, 9-step quick-start guide, keyboard shortcut table, project structure diagram, data flow diagram, contributing section
- `CONTRIBUTING.md` — ASCII architecture diagram, component descriptions, full data flow walkthroughs (open file, draw stroke, change scaling), signal/slot wiring table, "adding a new tool" guide, coding standards
- `LICENSE` — MIT licence
- `docs/TASKS.md` — all 203 subtasks across T01–T34 marked complete

### Fixed
- `FITSLoader.load()` now raises `ValueError` for negative extension indices (previously would silently wrap around using Python's negative list indexing)

---

## [Unreleased]

### Planned
- T35: Integration testing & bug fixes (large images, cross-platform, memory profiling)
- T36: Extended README with screenshots
- T37: `mypy` type-checking pass; ≥ 80 % test coverage on `core/`
- T38: PyPI packaging and GitHub v0.1.0 release tag