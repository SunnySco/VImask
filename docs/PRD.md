# VIMask — Product Requirements Document (PRD)

---

## 1. Project Overview

**VIMask** is an open-source Python desktop application designed for professional astronomers who need to manually generate 2D pixel masks for scientific astronomical images. While automated pipelines are powerful, many real-world scenarios — such as masking bright stars, satellite trails, optical artifacts, or irregular galaxy edges — require precise human judgment that automated tools cannot reliably handle.

VIMask aims to provide a familiar, intuitive interface inspired by the widely used astronomy image viewer **SAOImageDS9 (ds9)**, bringing professional-grade image display capabilities together with interactive pixel-level masking tools. The resulting masks can be exported as FITS files (preserving WCS information) or as NumPy arrays for direct use in scientific Python workflows.

The project will be developed as open-source software and hosted on GitHub, encouraging community contributions from the astronomy and data science communities.

---

## 2. Core Requirements

### 2.1 Functional Requirements

| ID | Requirement |
|----|-------------|
| FR-01 | The application must open and display FITS image files, including multi-extension FITS (MEF) files. |
| FR-02 | By default, the primary HDU (Header Data Unit) of a FITS file shall be loaded; the user must be able to select a specific extension from MEF files via an open dialog. |
| FR-03 | The application must support multiple image display scaling modes: `Linear`, `Log`, `Square Root`, `Squared`, `ZScale`, and `MinMax`. |
| FR-04 | The application must support multiple colormaps including: `Gray`, `Heat`, `Cool`, `Rainbow`, and `Viridis`. |
| FR-05 | The user must be able to manually adjust image contrast and bias (custom scale min/max clipping). |
| FR-06 | The application must support interactive zoom (mouse scroll wheel) and pan (click and drag). |
| FR-07 | The application must display real-time pixel information: pixel coordinates (x, y) and flux value under the cursor. |
| FR-08 | If the FITS file contains a valid WCS header, the application must display the corresponding RA/Dec coordinates alongside the pixel coordinates. |
| FR-09 | The application must provide a **brush tool** for painting individual pixels into the mask. |
| FR-10 | The application must provide **geometric shape tools** (rectangle, circle, ellipse, polygon) for selecting regions to mask. |
| FR-11 | Mask selections must support both **additive** (add to mask) and **subtractive** (remove from mask) modes. |
| FR-12 | A **clear all** function must be available to reset the entire mask. |
| FR-13 | The mask overlay must be displayed as a **semi-transparent color layer** on top of the image. |
| FR-14 | The user must be able to **toggle the mask overlay** visibility on/off. |
| FR-15 | Mask overlay opacity must be adjustable via an application settings option. |
| FR-16 | The application must export the final mask as a **FITS file** (binary, 0/1 values) preserving the same WCS and header metadata as the input image. |
| FR-17 | The application must export the mask as a **NumPy array** (`.npy` format) without WCS information. |
| FR-18 | The user must be able to **re-import an existing FITS mask** to continue editing a previously saved masking session. |

### 2.2 Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-01 | The application must handle large FITS images (e.g., 4K×4K pixels and beyond) without significant UI lag during display and navigation. |
| NFR-02 | The application shall be cross-platform, supporting macOS, Linux, and Windows. |
| NFR-03 | The codebase must be open-source (MIT or BSD license) and hosted on GitHub. |
| NFR-04 | The application must be installable via standard Python tooling (e.g., `pip`). |

---

## 3. Core Features

### 3.1 Image Display

- **FITS Loading**: Open single-extension and multi-extension FITS files. On open, prompt the user to select the target extension for MEF files.
- **Scaling Modes**: `Linear`, `Log`, `Square Root`, `Squared`, `ZScale`, `MinMax`.
- **Colormaps**: `Gray`, `Heat`, `Cool`, `Rainbow`, `Viridis`.
- **Contrast / Bias Control**: Manual input fields and/or interactive slider to set the lower and upper clip values for image display scaling.
- **Zoom & Pan**: Scroll wheel to zoom in/out, click-and-drag to pan across the image.

### 3.2 Coordinate & Pixel Readout

- Real-time display of cursor pixel position `(x, y)` and the corresponding pixel flux value.
- If the FITS file contains a valid WCS (World Coordinate System) header, additionally display the sky coordinates `(RA, Dec)` in degrees or sexagesimal format.

### 3.3 Masking Tools

- **Brush Tool**: Paint individual pixels by clicking or clicking-and-dragging. Brush size should be configurable.
- **Geometric Shape Tools**:
  - Rectangle
  - Circle
  - Ellipse
  - Polygon (point-by-point definition, closed on double-click or Enter)
- **Mask Modes**:
  - **Add mode**: selected pixels are added to the mask (set to `1`).
  - **Remove mode**: selected pixels are removed from the mask (set to `0`).
- **Clear All**: One-click button to reset all mask values to `0`.

### 3.4 Mask Visualization

- Masked pixels displayed as a **semi-transparent color overlay** (default: red) on top of the image.
- **Toggle visibility**: Show/hide the mask overlay without losing mask data.
- **Opacity control**: Adjustable overlay opacity via the Settings panel.

### 3.5 Mask Import / Export

- **Export as FITS**: Save the mask as a FITS file with the same dimensions, WCS, and header as the source image. Masked pixels = `1`, unmasked pixels = `0`.
- **Export as NumPy array**: Save the mask as a `.npy` binary file (no WCS metadata).
- **Import existing mask**: Load a previously saved FITS mask onto the current image to continue or refine editing.

---

## 4. Core Components

### 4.1 Main Window (`MainWindow`)
The top-level application window containing the menu bar, toolbar, image canvas, info panel, and status bar. Orchestrates communication between all sub-components.

### 4.2 FITS Loader (`FITSLoader`)
Responsible for reading FITS files using `astropy.io.fits`. Handles single-extension and multi-extension files. Presents an extension selection dialog for MEF files. Extracts image data, header, and WCS information.

### 4.3 Image Canvas (`ImageCanvas`)
The central interactive widget where the FITS image is rendered. Responsibilities include:
- Rendering the image with the selected colormap and scaling mode.
- Handling zoom and pan interactions.
- Rendering the mask overlay on top of the image.
- Forwarding mouse events to the active masking tool.

### 4.4 Display Controller (`DisplayController`)
Manages all image rendering parameters:
- Current scaling mode and colormap.
- Contrast/bias (clip min/max) values.
- ZScale algorithm computation.
Triggers image re-renders on parameter changes.

### 4.5 Mask Manager (`MaskManager`)
Owns the mask data (a 2D NumPy boolean/integer array). Responsibilities:
- Apply brush strokes and geometric shape selections in add or remove mode.
- Execute clear-all operation.
- Provide the current mask state to the canvas for overlay rendering.
- Handle mask import (from FITS) and export (to FITS or `.npy`).

### 4.6 Tool Manager (`ToolManager`)
Manages the currently active masking tool (brush or geometric shape). Routes mouse events from the canvas to the appropriate tool handler. Manages tool-specific settings (e.g., brush size, shape type).

### 4.7 Coordinate Readout Panel (`CoordinatePanel`)
A persistent UI panel (typically in the status bar or a side panel) that displays:
- Cursor pixel position (x, y).
- Pixel flux value.
- RA/Dec (if valid WCS is present).

### 4.8 Settings Panel (`SettingsPanel`)
A dialog or docked panel for configuring application preferences:
- Default mask overlay color and opacity.
- Default scaling mode and colormap.
- Brush default size.

### 4.9 Toolbar (`Toolbar`)
Quick-access buttons for:
- Open file / Import mask.
- Export mask (FITS / NumPy).
- Active tool selection (Brush, Rectangle, Circle, Ellipse, Polygon).
- Mask mode toggle (Add / Remove).
- Clear all mask.
- Toggle mask visibility.
- Scaling mode and colormap selectors.

---

## 5. App / User Flow

```
START
  │
  ▼
[Launch VIMask]
  │
  ▼
[Open FITS File via File Menu / Toolbar]
  │
  ├── Single Extension → Load image directly
  │
  └── Multi-Extension (MEF) → Show Extension Selector Dialog
                                    │
                                    ▼
                              [User selects HDU extension]
  │
  ▼
[Image rendered on Canvas with default scaling (ZScale) and colormap (Gray)]
  │
  ▼
[User adjusts display settings (scaling mode, colormap, contrast/bias)]
  │
  ▼
[User optionally imports an existing FITS mask to continue editing]
  │
  ▼
[User selects masking tool from Toolbar: Brush or Geometric Shape]
  │
  ▼
[User selects mask mode: Add or Remove]
  │
  ├── Brush Tool: Click/drag on canvas to paint pixels
  │
  └── Shape Tool: Draw shape on canvas → confirm → pixels inside are masked/unmasked
  │
  ▼
[Mask overlay displayed in real-time on canvas]
  │
  ├── Toggle overlay visibility as needed
  ├── Adjust overlay opacity in Settings
  ├── Switch between Add/Remove mode to refine
  └── Use Clear All to start over
  │
  ▼
[Export Mask]
  │
  ├── Export as FITS (with WCS/header) → Save dialog → .fits file
  │
  └── Export as NumPy array → Save dialog → .npy file
  │
  ▼
END / Continue editing
```

---

## 6. Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Language | **Python 3.10+** | Primary development language |
| UI Framework | **PySide6** | Cross-platform Qt6 bindings (LGPL, open-source friendly) |
| Image Rendering | **PyQtGraph** | High-performance interactive image display within Qt |
| FITS I/O | **Astropy** (`astropy.io.fits`) | Reading/writing FITS files and headers |
| WCS Handling | **Astropy** (`astropy.wcs`) | Parsing WCS headers, pixel-to-sky coordinate transforms |
| ZScale Algorithm | **Astropy** (`astropy.visualization.ZScaleInterval`) | ZScale normalization |
| Array Operations | **NumPy** | Mask array manipulation, pixel operations |
| Packaging | **setuptools** / **pyproject.toml** | Standard Python packaging for pip installation |
| Version Control | **Git / GitHub** | Source control and open-source distribution |

---

## 7. Implementation Plan

### Phase 1 — Core Image Display (Week 1–2)
- [ ] Set up project structure, `pyproject.toml`, and GitHub repository.
- [ ] Implement `FITSLoader`: open single and multi-extension FITS files, extension selector dialog.
- [ ] Implement `ImageCanvas` with PyQtGraph: render image data.
- [ ] Implement `DisplayController`: integrate scaling modes (Linear, Log, Sqrt, Squared, ZScale, MinMax) and colormaps (Gray, Heat, Cool, Rainbow, Viridis).
- [ ] Implement contrast/bias sliders and input fields.
- [ ] Implement zoom (scroll wheel) and pan (drag) interactions.

### Phase 2 — Coordinate Readout (Week 2)
- [ ] Implement `CoordinatePanel`: real-time display of pixel (x, y) and flux value.
- [ ] Integrate `astropy.wcs` to display RA/Dec when a valid WCS header is present.
- [ ] Connect mouse move events from `ImageCanvas` to `CoordinatePanel`.

### Phase 3 — Masking Tools (Week 3–4)
- [ ] Implement `MaskManager`: initialize mask array, add/remove pixel operations, clear all.
- [ ] Implement `ToolManager` with mode switching (Add / Remove).
- [ ] Implement **Brush Tool**: configurable brush size, paint on click/drag.
- [ ] Implement **Geometric Shape Tools**: Rectangle, Circle, Ellipse, Polygon.
- [ ] Render mask overlay on `ImageCanvas` with semi-transparent color.
- [ ] Implement toggle visibility and opacity control.

### Phase 4 — Import / Export (Week 5)
- [ ] Implement **Export to FITS**: write 0/1 mask array with source image header and WCS.
- [ ] Implement **Export to NumPy**: write `.npy` binary file.
- [ ] Implement **Import FITS mask**: load an existing mask file and overlay it on the current image.

### Phase 5 — Settings, Polish & Packaging (Week 6)
- [ ] Implement `SettingsPanel`: overlay color/opacity, default scaling, brush size.
- [ ] Finalize `MainWindow`, `Toolbar`, and menu bar layout.
- [ ] Cross-platform testing (macOS, Linux, Windows).
- [ ] Write README, usage documentation, and contribution guidelines.
- [ ] Publish v0.1.0 release on GitHub.

---

*Document Version: 1.0*
*Status: Draft*
```
