# VIMask

**Interactive 2D pixel mask editor for astronomical FITS images**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status: v0.1.0](https://img.shields.io/badge/status-v0.1.0-brightgreen.svg)]()

---

## Why VIMask?

Automated masking pipelines are powerful, but real-world astronomical data regularly
throws situations they cannot handle: satellite trails that cut across a galaxy, bleeding
charge columns from saturated stars, optical ghosts, or irregular nebula edges that
require expert judgment. VIMask gives you a **familiar, ds9-inspired interface** for
precisely defining those masks by hand — and exports them as standard FITS files (with
full WCS/header provenance) or NumPy arrays that drop straight into your Python
reduction scripts.

---

## Features

### Image Display
- **FITS loading** — single-extension and multi-extension (MEF) files; extension
  selector dialog for MEF files
- **Scaling modes** — ZScale (default), Linear, Log, Square Root, Squared, MinMax
- **Colormaps** — Gray, Heat, Cool, Rainbow, Viridis
- **Contrast / bias control** — interactive min/max spinboxes with one-click
  Auto (ZScale) and Auto (MinMax) reset
- **Zoom & pan** — scroll-wheel zoom centred on cursor; left-click drag to pan;
  Fit to Window shortcut

### Coordinate Readout
- Real-time **pixel (x, y)** and **flux value** display as you move the cursor
- **RA / Dec** in sexagesimal format when the FITS header contains a valid WCS

### Masking Tools
| Tool | Shortcut | Description |
|------|----------|-------------|
| Brush | `B` | Paint a circular disk of configurable radius |
| Rectangle | `R` | Click-drag to fill an axis-aligned rectangle |
| Circle | `C` | Click centre, drag to set radius |
| Ellipse | `E` | Click-drag bounding box to fill an ellipse |
| Polygon | `P` | Click vertices one-by-one; double-click or Enter to close |

All tools support **Add mode** (paint pixels into the mask) and **Remove mode**
(erase pixels from the mask) via the toolbar toggle or the `A` shortcut.

### Mask Visualisation
- Semi-transparent **colour overlay** (default: red) composited directly on the image
- **Toggle visibility** without losing mask data (`M`)
- **Adjustable opacity** via the Contrast dock panel or Preferences dialog

### Import / Export
- **Export as FITS** — 0/1 uint8 image preserving the full source header and WCS
- **Export as NumPy** — `.npy` binary file for direct use with `np.load()`
- **Import FITS mask** — reload a previously saved mask to continue editing;
  shape is validated against the currently loaded image

---

## Installation

### Prerequisites
- Python **3.10** or newer
- pip

### From GitHub (recommended during development)

```bash
git clone https://github.com/<your-org>/vimask.git
cd vimask
pip install -e ".[dev]"
```

### Runtime dependencies (installed automatically)

| Package | Version | Purpose |
|---------|---------|---------|
| PySide6 | ≥ 6.6 | Qt6 UI framework |
| pyqtgraph | ≥ 0.13 | High-performance image display |
| astropy | ≥ 5.3 | FITS I/O, WCS, ZScale |
| numpy | ≥ 1.24 | Array operations |
| matplotlib | ≥ 3.7 | Polygon fill (Path.contains_points) |

---

## Quick Start

1. **Launch the application**

   ```bash
   vimask
   # or
   python -m vimask
   ```

2. **Open a FITS file**
   - Use **File → Open FITS…** (`Ctrl+O`) or click the **Open** toolbar button.
   - If the file is a multi-extension MEF, an extension selector dialog appears.
     Pick the science image (e.g. "SCI") and click **OK**.

3. **Adjust the display** *(optional)*
   - Select a **scaling mode** from the toolbar combo-box or the **View → Scaling Mode**
     submenu. *ZScale* gives good defaults for most astronomical images.
   - Select a **colormap** from the adjacent combo-box.
   - Fine-tune black/white points using the **Min / Max** spinboxes in the
     **Contrast / Stretch** dock on the left. Click **Auto** to reset to
     the algorithm-computed limits.

4. **Select a masking tool**
   - Click **Brush**, **Rect**, **Circle**, **Ellipse**, or **Polygon** in the toolbar,
     or use the keyboard shortcuts `B` / `R` / `C` / `E` / `P`.

5. **Choose a mask mode**
   - **Add Mode** (toolbar button checked, label "Add Mode"): painting *adds* pixels
     to the mask.
   - **Remove Mode** (button unchecked, label "Remove Mode"): painting *removes* pixels.
   - Toggle with the `A` key.

6. **Draw on the image**
   - *Brush*: left-click and drag to paint a continuous stroke.
   - *Rectangle / Ellipse*: left-click one corner, drag to the opposite corner, release.
   - *Circle*: left-click the centre, drag to set the radius, release.
   - *Polygon*: left-click each vertex; **double-click** or press **Enter** to close
     and fill. Press **Escape** to cancel.

7. **Review the mask overlay**
   - Masked pixels appear as a semi-transparent red overlay on top of the image.
   - Press `M` or click **Mask On** in the toolbar to toggle visibility.
   - Drag the **Opacity** slider in the Contrast dock to adjust transparency.
   - Click **Clear All** (toolbar) or press `Delete` to wipe the mask and start over.

8. **Export the mask**
   - **File → Export as FITS…** (`Ctrl+S`) — saves a uint8 FITS file with the same
     WCS and header as the source image. Open it in ds9 or load it with
     `astropy.io.fits.open()`.
   - **File → Export as NumPy…** (`Ctrl+Shift+S`) — saves a `.npy` file.
     Reload with:
     ```python
     import numpy as np
     mask = np.load("my_mask.npy").astype(bool)
     ```

9. **Continue an existing session**
   - Use **File → Import Mask…** (`Ctrl+I`) to load a previously saved FITS mask
     back onto the currently open image and continue editing.

---

## Keyboard Shortcuts

| Action | Shortcut |
|--------|----------|
| Open FITS file | `Ctrl+O` |
| Import mask | `Ctrl+I` |
| Export mask as FITS | `Ctrl+S` |
| Export mask as NumPy | `Ctrl+Shift+S` |
| Quit | `Ctrl+Q` |
| Fit image to window | `Ctrl+0` |
| Toggle mask overlay | `M` |
| Toggle Add / Remove mode | `A` |
| Clear entire mask | `Delete` |
| Brush tool | `B` |
| Rectangle tool | `R` |
| Circle tool | `C` |
| Ellipse tool | `E` |
| Polygon tool | `P` |
| Close polygon | `Enter` / double-click |
| Cancel polygon | `Escape` |
| Remove last polygon vertex | `Backspace` |
| Preferences | *(Settings menu)* |

---

## Project Structure

```
vimask/
├── src/vimask/
│   ├── __main__.py            # Entry point  (python -m vimask)
│   ├── main_window.py         # MainWindow — orchestrates all components
│   ├── components/
│   │   ├── image_canvas.py    # pyqtgraph-backed image + mask display widget
│   │   ├── coordinate_panel.py# Real-time pixel / sky coordinate readout
│   │   ├── contrast_panel.py  # vmin/vmax spinboxes + opacity slider
│   │   ├── toolbar.py         # VIMaskToolbar
│   │   └── settings_panel.py  # SettingsPanel widget + SettingsDialog
│   ├── core/
│   │   ├── fits_loader.py     # FITSLoader + FITSData dataclass
│   │   ├── display_controller.py # Scaling / colormap pipeline
│   │   ├── mask_manager.py    # Mask array ownership + I/O
│   │   ├── tool_manager.py    # Active-tool registry + dispatch
│   │   └── colormaps.py       # LUT builders for all 5 colormaps
│   ├── tools/
│   │   ├── base_tool.py       # Abstract BaseTool
│   │   ├── brush_tool.py
│   │   ├── rectangle_tool.py
│   │   ├── circle_tool.py
│   │   ├── ellipse_tool.py
│   │   └── polygon_tool.py
│   └── dialogs/
│       └── extension_selector.py  # MEF extension picker
├── tests/
│   ├── conftest.py            # Shared FITS fixtures
│   └── core/
│       ├── test_fits_loader.py
│       ├── test_display_controller.py
│       ├── test_mask_manager.py
│       └── test_smoke.py
├── docs/
│   ├── PRD.md                 # Product Requirements Document
│   └── TASKS.md               # Detailed implementation task list
└── pyproject.toml
```

### Data flow

```
FITS file
   │
   ▼
FITSLoader ──► FITSData (data, header, wcs)
                  │                │
                  ▼                ▼
         DisplayController    MaskManager
         (scaling + LUT)      (mask array)
                  │                │
                  ▼                ▼
              ImageCanvas ◄────────┘
         (pyqtgraph ViewBox)
                  │
                  ├─► pixel_hovered ──► CoordinatePanel
                  │
                  └─► tool_applied  ──► mask overlay refresh
```

---

## Running Tests

```bash
# From the project root
pytest -v

# With coverage report
pytest --cov=vimask --cov-report=term-missing
```

Tests are entirely self-contained: fixtures in `tests/conftest.py` generate synthetic
FITS files in temporary directories — no external data files required.

---

## Contributing

Contributions are welcome! Here's how to get started:

1. **Fork** the repository on GitHub.

2. **Clone** your fork and install the dev dependencies:
   ```bash
   git clone https://github.com/<your-fork>/vimask.git
   cd vimask
   pip install -e ".[dev]"
   ```

3. **Create a feature branch**:
   ```bash
   git checkout -b feature/my-improvement
   ```

4. **Implement your changes**, following the existing code style:
   - Google-style docstrings on all public classes and methods
   - PEP 484 type hints on all function signatures
   - Unit tests for all new logic in `tests/core/`

5. **Run the test suite** and confirm 0 failures:
   ```bash
   pytest -v
   ```

6. **Open a Pull Request** against the `main` branch. Reference `docs/PRD.md` and
   `docs/TASKS.md` for project context and open tasks.

### Architecture notes for contributors

- **`MainWindow`** is the only class allowed to wire signals between components. Sub-
  components should not import each other directly.
- **`MaskManager`** is the single source of truth for the mask array. Tools must write
  through its `paint_*` methods, never modifying the array directly.
- **`DisplayController`** owns all scaling state. The canvas delegates rendering
  parameter decisions to it.
- **`ImageCanvas`** owns the pyqtgraph scene. Tools receive image-pixel coordinates
  from it via method calls; they do not interact with Qt graphics objects directly.

### Open tasks

See [`docs/TASKS.md`](docs/TASKS.md) for the full implementation checklist. Items still
marked `[ ]` are up for grabs — integration testing, profiling, cross-platform fixes,
and the GitHub/PyPI release (T35–T38).

---

## License

MIT — see [LICENSE](LICENSE) for the full text.
# VImask
