# Contributing to VIMask

Thank you for your interest in contributing! This document gives you the
architectural context you need to make meaningful contributions quickly.

---

## Table of Contents

1. [Getting Started](#getting-started)
2. [Architecture Overview](#architecture-overview)
3. [Component Descriptions](#component-descriptions)
4. [Data Flow](#data-flow)
5. [Signal / Slot Wiring Table](#signal--slot-wiring-table)
6. [Adding a New Tool](#adding-a-new-tool)
7. [Coding Standards](#coding-standards)
8. [Running Tests](#running-tests)
9. [Submitting a Pull Request](#submitting-a-pull-request)

---

## Getting Started

```bash
# 1. Fork and clone
git clone https://github.com/<your-fork>/vimask.git
cd vimask

# 2. Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install in editable mode with dev extras
pip install -e ".[dev]"

# 4. Confirm the test suite is green
pytest -v
```

Launch the application to verify the UI works end-to-end:

```bash
python -m vimask
# or, after pip install:
vimask
```

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           MainWindow                                    │
│                                                                         │
│  ┌─────────────┐   ┌─────────────────────────────────────────────────┐ │
│  │ VIMask-     │   │                  ImageCanvas                    │ │
│  │ Toolbar     │   │   (pyqtgraph GraphicsLayoutWidget)              │ │
│  │             │   │                                                 │ │
│  │  tool btns  │   │   ┌─────────────┐   ┌──────────────────────┐   │ │
│  │  mode tgl   │   │   │  ImageItem  │   │  ImageItem (mask)    │   │ │
│  │  scale cmb  │   │   │  (FITS data)│   │  (RGBA overlay)      │   │ │
│  │  cmap cmb   │   │   └─────────────┘   └──────────────────────┘   │ │
│  │  brush spin │   │          └───────────────────┘                  │ │
│  └─────────────┘   │                  ViewBox                        │ │
│                    │              (zoom / pan)                        │ │
│  ┌─────────────┐   └─────────────────────────────────────────────────┘ │
│  │ Contrast    │                         │ pixel_hovered                │
│  │ Panel       │                         │ tool_applied                 │
│  │ (dock)      │                         ▼                              │
│  │  vmin spin  │   ┌───────────────────────────────────────────────┐   │
│  │  vmax spin  │   │              CoordinatePanel                  │   │
│  │  auto btns  │   │  (status bar permanent widget)                │   │
│  │  opacity    │   │  Pixel (x,y)  |  RA/Dec  |  Flux value       │   │
│  └─────────────┘   └───────────────────────────────────────────────┘   │
│                                                                         │
│  ┌─────────────────────────┐   ┌──────────────────────────────────┐   │
│  │   DisplayController     │   │         MaskManager              │   │
│  │                         │   │                                  │   │
│  │  scaling mode           │   │  _mask: np.ndarray (bool)        │   │
│  │  colormap               │   │  paint_disk()                    │   │
│  │  vmin / vmax            │   │  paint_rectangle()               │   │
│  │  ZScale / limits        │   │  paint_ellipse()                 │   │
│  │  render() → RGBA        │   │  paint_polygon()                 │   │
│  └─────────────────────────┘   │  save_fits() / save_numpy()      │   │
│                                │  load_fits() / load_numpy()      │   │
│  ┌─────────────────────────┐   └──────────────────────────────────┘   │
│  │     ToolManager         │                                           │
│  │                         │   ┌──────────────────────────────────┐   │
│  │  active_tool_key        │   │  Active Tool Instance            │   │
│  │  add_mode               │   │  (BrushTool / RectangleTool /    │   │
│  │  brush_size             │   │   CircleTool / EllipseTool /     │   │
│  │  set_active_tool()      │──►│   PolygonTool)                   │   │
│  └─────────────────────────┘   │                                  │   │
│                                │  on_mouse_press()                │   │
│                                │  on_mouse_move()                 │   │
│                                │  on_mouse_release()              │   │
│                                └──────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

**Design rules:**
- `MainWindow` is the **only** class that wires signals between components.
  Sub-components must not import each other.
- `MaskManager` is the **single source of truth** for the mask array.
  Tools write only through its `paint_*` methods.
- `DisplayController` owns all scaling state. The canvas delegates to it.
- `ImageCanvas` owns the pyqtgraph scene. Tools receive image-pixel coordinates
  from it; they must not touch Qt graphics objects directly.

---

## Component Descriptions

### `MainWindow` (`main_window.py`)

Top-level `QMainWindow`. Instantiates all sub-components, builds the menu bar,
toolbar, status bar, and contrast dock, then wires every signal to its
corresponding slot. All cross-component communication goes through `MainWindow`.

Key attributes:

| Attribute | Type | Purpose |
|-----------|------|---------|
| `canvas` | `ImageCanvas` | Central display widget |
| `_display_controller` | `DisplayController` | Scaling / colormap pipeline |
| `_mask_manager` | `MaskManager` | Mask data model + I/O |
| `_tool_manager` | `ToolManager` | Active tool dispatch |
| `_coord_panel` | `CoordinatePanel` | Status-bar readout |
| `_contrast_panel` | `ContrastPanel` | Levels dock widget |
| `_fits_data` | `FITSData \| None` | Currently loaded image |
| `_wcs` | `WCS \| None` | Shortcut to `_fits_data.wcs` |

---

### `ImageCanvas` (`components/image_canvas.py`)

Wraps a `pyqtgraph.GraphicsLayoutWidget` containing:
- A `PlotItem` with a `ViewBox` (zoom, pan, aspect-lock)
- `_image_item` — `pg.ImageItem` for the FITS image
- `_mask_item` — `pg.ImageItem` for the RGBA mask overlay (Z=10)

Mouse events originate from the pyqtgraph scene. The canvas converts scene
coordinates to image-pixel `(col, row)` and dispatches to the active tool.

---

### `DisplayController` (`core/display_controller.py`)

Pure-Python, Qt-free class. Owns the rendering pipeline:

```
raw data (np.ndarray)
    │
    ├─► _auto_limits() or user override → vmin, vmax
    │
    ├─► _apply_scaling(mode, vmin, vmax) → float32 [0, 1]
    │       Linear / Log / Sqrt / Squared / MinMax / ZScale
    │
    └─► _apply_colormap(scaled, colormap) → uint8 (H, W, 4) RGBA
            uses ColormapRegistry.get_lut()
```

`render()` result is cached; call `_invalidate()` after any state change.

---

### `MaskManager` (`core/mask_manager.py`)

Owns `self._mask: np.ndarray` (dtype `bool`, shape `(H, W)`).

Painting API — all operations clamp to image bounds automatically:

```python
paint_disk(cx, cy, radius, *, add=True)
paint_rectangle(x0, y0, x1, y1, *, add=True)
paint_ellipse(cx, cy, rx, ry, *, add=True)
paint_polygon(vertices, *, add=True)   # bounding-box fallback
set_pixel(col, row, *, add=True)
```

I/O API:

```python
save_fits(path, *, reference_header=None)
save_numpy(path)
load_fits(path)   # classmethod → MaskManager
load_numpy(path)  # classmethod → MaskManager
```

---

### `ToolManager` (`core/tool_manager.py`)

Keeps a `dict[str, BaseTool]` of lazily-instantiated tool objects. Calls
`activate()` / `deactivate()` on the old/new tool when switching. Propagates
shared state (`add_mode`, `brush_size`) to all instantiated tools.

---

### Drawing Tools (`tools/`)

All tools inherit `BaseTool` (ABC) and implement three abstract methods:

```python
on_mouse_press(img_x, img_y, event)
on_mouse_move(img_x, img_y, event)
on_mouse_release(img_x, img_y, event)
```

Tools access the mask manager via `canvas._mask_manager` and signal completion
by emitting `canvas.tool_applied`.

---

### `CoordinatePanel` (`components/coordinate_panel.py`)

Slim `QWidget` living in the status bar as a permanent widget. Connects to
`canvas.pixel_hovered(float, float)`. Calls `astropy.wcs.WCS.pixel_to_world()`
for RA/Dec conversion when a WCS is available.

---

### `ContrastPanel` (`components/contrast_panel.py`)

Docked `QWidget` providing `vmin` / `vmax` spinboxes, Auto reset buttons, and
an opacity slider. Emits `vmin_changed`, `vmax_changed`, `auto_scale_requested`,
`opacity_changed` signals that `MainWindow` connects to `DisplayController`.

---

### `ColormapRegistry` (`core/colormaps.py`)

Builds `(256, 3)` uint8 LUT arrays for each of the five colormaps. LUTs are
cached after the first build. Custom colormaps can be registered at runtime
with `ColormapRegistry.register(name, lut)`.

---

## Data Flow

### Opening a FITS file

```
User clicks "Open" or presses Ctrl+O
    │
    ▼
MainWindow._on_open_file()
    │
    ├─► QFileDialog.getOpenFileName()
    │
    ├─► FITSLoader.list_extensions(path)
    │       │
    │       └─ >1 extension? → ExtensionSelectorDialog.pick()
    │
    ├─► FITSLoader.load(path, ext_index)
    │       → FITSData(data, header, wcs, source_path, extension_index)
    │
    └─► MainWindow._on_fits_loaded(fits_data)
            │
            ├─► DisplayController.set_data(data)
            ├─► DisplayController.compute_limits() → vmin, vmax
            ├─► ContrastPanel.set_levels(vmin, vmax)
            ├─► ImageCanvas.load_fits(fits_data)          # display image
            ├─► MaskManager.reset(data.shape)              # blank mask
            ├─► ImageCanvas.set_mask(mask_manager.mask)
            └─► CoordinatePanel.set_fits_data(fits_data)
```

### Drawing a mask stroke (Brush tool)

```
User left-click-drags on ImageCanvas
    │
    ├─► ViewBox.mousePressEvent (intercepted by ImageCanvas._vb_mouse_press)
    │       │
    │       └─► scene_pos → image (col, row) via ViewBox.mapSceneToView()
    │               │
    │               └─► BrushTool.on_mouse_press(col, row, event)
    │                       └─► MaskManager.paint_disk(col, row, radius, add=True)
    │
    ├─► scene.sigMouseMoved → ImageCanvas._on_scene_mouse_moved()
    │       │
    │       ├─► pixel_hovered.emit(col, row)  ──► CoordinatePanel.update_position()
    │       └─► BrushTool.on_mouse_move(col, row, _MockEvent())
    │               └─► MaskManager.paint_disk(col, row, radius, add=True)
    │
    └─► ViewBox.mouseReleaseEvent (intercepted)
            └─► BrushTool.on_mouse_release()
                    └─► canvas.tool_applied.emit()
                            └─► MainWindow._on_tool_applied()
                                    └─► ImageCanvas.update_mask_overlay(
                                            mask, color, opacity)
```

### Changing a scaling mode

```
User selects "Log" from toolbar combo-box
    │
    ▼
VIMaskToolbar.scaling_changed.emit("Log")
    │
    ▼
MainWindow._on_scaling_changed_toolbar("Log")
    │
    ▼
MainWindow._set_scaling_mode("Log", source="toolbar")
    │
    ├─► DisplayController.set_scaling("Log")
    ├─► DisplayController.compute_limits() → new vmin, vmax
    ├─► ContrastPanel.set_levels(vmin, vmax)    [sync spinboxes]
    ├─► ImageCanvas._refresh_display()
    │       └─► DisplayController.compute_limits()
    │           DisplayController LUT lookup
    │           ImageCanvas.display_image(data, lut, vmin, vmax)
    └─► View menu "Log" action → setChecked(True)   [sync menu]
```

---

## Signal / Slot Wiring Table

All connections are established in `MainWindow._wire_signals()` and
`MainWindow._build_toolbar()`.

| Emitter | Signal | Receiver (slot) | Description |
|---------|--------|-----------------|-------------|
| `canvas` | `pixel_hovered(float, float)` | `MainWindow._on_cursor_moved` | Route coords to CoordinatePanel |
| `canvas` | `tool_applied()` | `MainWindow._on_tool_applied` | Refresh mask overlay after draw |
| `_contrast_panel` | `vmin_changed(float)` | `MainWindow._on_vmin_changed` | Update display lower limit |
| `_contrast_panel` | `vmax_changed(float)` | `MainWindow._on_vmax_changed` | Update display upper limit |
| `_contrast_panel` | `auto_scale_requested()` | `MainWindow._on_auto_scale` | Reset to algo-computed limits |
| `_contrast_panel` | `opacity_changed(float)` | `MainWindow._on_opacity_changed` | Update mask overlay opacity |
| `_toolbar` | `open_requested()` | `MainWindow._on_open_file` | Open FITS dialog |
| `_toolbar` | `export_fits_requested()` | `MainWindow._on_export_fits` | Export FITS mask |
| `_toolbar` | `export_numpy_requested()` | `MainWindow._on_export_numpy` | Export .npy mask |
| `_toolbar` | `tool_changed(str)` | `MainWindow._on_tool_changed_toolbar` | Switch active tool |
| `_toolbar` | `mode_changed(bool)` | `MainWindow._on_add_mode_changed_toolbar` | Add/Remove toggle |
| `_toolbar` | `scaling_changed(str)` | `MainWindow._on_scaling_changed_toolbar` | Change scaling mode |
| `_toolbar` | `colormap_changed(str)` | `MainWindow._on_colormap_changed_toolbar` | Change colormap |
| `_toolbar` | `mask_visibility_changed(bool)` | `MainWindow._on_mask_visibility_toolbar` | Show/hide overlay |
| `_toolbar` | `clear_all_requested()` | `MainWindow._on_clear_all_mask` | Clear entire mask |
| `_toolbar` | `brush_size_changed(int)` | `MainWindow._on_brush_size_changed` | Update brush radius |
| `_scaling_group` (menu) | `triggered(QAction)` | `MainWindow._on_scaling_changed_menu` | Sync from menu |
| `_colormap_group` (menu) | `triggered(QAction)` | `MainWindow._on_colormap_changed_menu` | Sync from menu |
| `_tool_group` (menu) | `triggered(QAction)` | `MainWindow._on_tool_changed_menu` | Sync from menu |
| `_act_add_mode` (menu) | `toggled(bool)` | `MainWindow._on_add_mode_toggled` | Sync from menu |
| `_act_toggle_mask` (menu) | `toggled(bool)` | `MainWindow._on_toggle_mask_visibility` | Sync from menu |
| `_act_clear_mask` (menu) | `triggered()` | `MainWindow._on_clear_all_mask` | Sync from menu |
| `_act_fit_window` (menu) | `triggered()` | `MainWindow._on_fit_to_window` | Fit image to view |
| `_act_preferences` (menu) | `triggered()` | `MainWindow._on_preferences` | Open SettingsDialog |

---

## Adding a New Tool

1. **Create the tool module** in `src/vimask/tools/my_tool.py`:

   ```python
   from vimask.tools.base_tool import BaseTool

   class MyTool(BaseTool):
       KEY = "mytool"      # must be unique
       NAME = "My Tool"

       def on_mouse_press(self, img_x, img_y, event): ...
       def on_mouse_move(self, img_x, img_y, event):  ...
       def on_mouse_release(self, img_x, img_y, event): ...
   ```

2. **Register** it in `ToolManager._register_builtin_tools()`:

   ```python
   from vimask.tools.my_tool import MyTool
   self._tool_classes["mytool"] = MyTool
   ```

3. **Add toolbar button** — in `VIMaskToolbar._build_tool_buttons()` add a
   `("My Tool", "Y", "mytool")` entry to `tool_defs`.

4. **Add menu action** — in `MainWindow._build_tools_menu()` add
   `("&My Tool", "Y", "mytool")` to `_tools`.

5. **Write tests** in `tests/core/test_my_tool.py`.

---

## Coding Standards

- **Docstrings**: Google-style on all public classes and methods.
  Minimum: one-line summary + Args/Returns for non-trivial functions.
- **Type hints**: Full PEP 484 annotations on all function signatures.
- **Imports**: stdlib → third-party → local, separated by blank lines.
- **No circular imports**: tools import from `base_tool` only; components
  import from `core` only; `main_window` imports from everywhere.
- **No direct array mutation in tools**: always go through `MaskManager`.

---

## Running Tests

```bash
# All tests
pytest -v

# Single module
pytest tests/core/test_mask_manager.py -v

# With coverage (aim for ≥ 80 % on core/)
pytest --cov=vimask --cov-report=term-missing

# Stop on first failure
pytest -x
```

All test fixtures are in `tests/conftest.py`. They generate synthetic FITS files
in temporary directories — no external data files required.

---

## Submitting a Pull Request

1. Make sure `pytest -v` passes with **zero failures**.
2. Write or update docstrings and type hints for any changed code.
3. Add a one-line entry to `CHANGELOG.md` under `## [Unreleased]`.
4. Open a PR against `main` with a clear title and description.
   Reference the relevant task ID from `docs/TASKS.md` (e.g. *"Implements T27 —
   Circle Tool"*).
5. A maintainer will review within a few days. Feedback is constructive —
   don't hesitate to ask questions.

---

*Thank you for helping make VIMask better for the astronomy community!*