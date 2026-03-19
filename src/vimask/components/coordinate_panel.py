"""
vimask.components.coordinate_panel
------------------------------------
CoordinatePanel – a thin status-bar-style widget that displays the current
cursor position in both image-pixel and (when a WCS is available) sky
coordinates (RA / Dec).

The panel is updated by connecting its ``update_position`` slot to the
``ImageCanvas.pixel_hovered`` signal and supplying the current WCS object
whenever a new FITS file is loaded.

Layout (single row, fixed height):
    [ Pixel  x: 1234  y:  567 ]  [ RA  12h 34m 56.7s  Dec  +01° 23′ 45.6″ ]  [ value: 1.234e+03 ]
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)


# ---------------------------------------------------------------------------
# Small helper: fixed-width monospaced label
# ---------------------------------------------------------------------------

def _mono_label(text: str = "", min_width: int = 0) -> QLabel:
    lbl = QLabel(text)
    font = QFont("Monospace")
    font.setStyleHint(QFont.StyleHint.TypeWriter)
    lbl.setFont(font)
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    if min_width:
        lbl.setMinimumWidth(min_width)
    return lbl


def _vertical_separator() -> QFrame:
    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.VLine)
    sep.setFrameShadow(QFrame.Shadow.Sunken)
    return sep


# ---------------------------------------------------------------------------
# CoordinatePanel
# ---------------------------------------------------------------------------

class CoordinatePanel(QWidget):
    """
    Compact single-row panel that shows cursor position information.

    Attributes updated at runtime
    -----------------------------
    update_position(x, y)   – call (or connect as slot) when the cursor moves
    set_fits_data(fits_data) – call after a new FITS file is loaded so the
                               panel can read the WCS and the data array for
                               pixel-value lookup
    clear()                  – reset all labels to their placeholder strings
    """

    # Placeholder strings shown when no image is loaded / cursor is outside
    _PLACEHOLDER_PIX = "x: ----  y: ----"
    _PLACEHOLDER_SKY = "RA: --h --m --.--s   Dec: ±--° --′ --.--″"
    _PLACEHOLDER_VAL = "value: --------"

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._wcs = None          # astropy.wcs.WCS | None
        self._data: np.ndarray | None = None   # current image data array

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(28)

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(8)

        # ---- Pixel coordinates ----------------------------------------
        pix_prefix = QLabel("Pixel")
        pix_prefix.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(pix_prefix)

        self._lbl_pixel = _mono_label(self._PLACEHOLDER_PIX, min_width=140)
        self._lbl_pixel.setToolTip("Cursor position in image pixel coordinates (0-based)")
        layout.addWidget(self._lbl_pixel)

        layout.addWidget(_vertical_separator())

        # ---- Sky / WCS coordinates ------------------------------------
        sky_prefix = QLabel("Sky")
        sky_prefix.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(sky_prefix)

        self._lbl_sky = _mono_label(self._PLACEHOLDER_SKY, min_width=300)
        self._lbl_sky.setToolTip(
            "Cursor position in sky coordinates (requires a valid WCS in the FITS header)"
        )
        layout.addWidget(self._lbl_sky)

        layout.addWidget(_vertical_separator())

        # ---- Pixel value ----------------------------------------------
        self._lbl_value = _mono_label(self._PLACEHOLDER_VAL, min_width=160)
        self._lbl_value.setToolTip("Image pixel value at the cursor position")
        layout.addWidget(self._lbl_value)

        # Spacer to push everything to the left
        layout.addStretch(1)

        self.setLayout(layout)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_fits_data(self, fits_data) -> None:
        """
        Register a newly loaded FITS dataset so that sky coordinates and
        pixel values can be looked up on mouse moves.

        Parameters
        ----------
        fits_data:
            A :class:`~vimask.core.fits_loader.FITSData` instance, or *None*
            to clear the panel.
        """
        if fits_data is None:
            self._wcs = None
            self._data = None
            self.clear()
            return

        self._wcs = fits_data.wcs      # may be None if no WCS in header
        self._data = fits_data.data

        # Update sky-label style to indicate WCS availability
        if self._wcs is None:
            self._lbl_sky.setToolTip(
                "No WCS information found in the FITS header – sky coordinates unavailable."
            )
            self._lbl_sky.setEnabled(False)
        else:
            self._lbl_sky.setToolTip(
                "Cursor position in sky coordinates (WCS from FITS header)"
            )
            self._lbl_sky.setEnabled(True)

    @Slot(float, float)
    def update_position(self, img_x: float, img_y: float) -> None:
        """
        Update all coordinate labels for cursor position (*img_x*, *img_y*).

        This slot is intended to be connected to ``ImageCanvas.pixel_hovered``.

        Parameters
        ----------
        img_x, img_y:
            Cursor position in 0-based image-pixel coordinates (floats).
        """
        # ---- Pixel coordinates ----------------------------------------
        self._lbl_pixel.setText(f"x: {img_x:8.2f}   y: {img_y:8.2f}")

        # ---- Pixel value ----------------------------------------------
        if self._data is not None:
            col = int(round(img_x))
            row = int(round(img_y))
            h, w = self._data.shape
            if 0 <= row < h and 0 <= col < w:
                val = float(self._data[row, col])
                self._lbl_value.setText(f"value: {val:>12.4g}")
            else:
                self._lbl_value.setText(self._PLACEHOLDER_VAL)
        else:
            self._lbl_value.setText(self._PLACEHOLDER_VAL)

        # ---- Sky / WCS coordinates ------------------------------------
        if self._wcs is not None:
            self._update_sky_coords(img_x, img_y)
        else:
            self._lbl_sky.setText(self._PLACEHOLDER_SKY)

    def clear(self) -> None:
        """Reset all labels to their placeholder / empty state."""
        self._lbl_pixel.setText(self._PLACEHOLDER_PIX)
        self._lbl_sky.setText(self._PLACEHOLDER_SKY)
        self._lbl_value.setText(self._PLACEHOLDER_VAL)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _update_sky_coords(self, img_x: float, img_y: float) -> None:
        """
        Convert image pixel coordinates to RA/Dec via the WCS and update
        the sky-coordinates label.

        Uses *astropy* pixel_to_world with 0-based (x, y) convention.
        On any error the placeholder string is shown instead.
        """
        try:
            # astropy WCS pixel_to_world expects (x, y) = (column, row)
            sky = self._wcs.pixel_to_world(img_x, img_y)
            ra_deg: float = float(sky.ra.deg)
            dec_deg: float = float(sky.dec.deg)

            ra_str = _format_ra_hms(ra_deg)
            dec_str = _format_dec_dms(dec_deg)

            self._lbl_sky.setText(f"RA: {ra_str}   Dec: {dec_str}")
        except Exception:  # noqa: BLE001
            self._lbl_sky.setText(self._PLACEHOLDER_SKY)


# ---------------------------------------------------------------------------
# Coordinate formatting helpers
# ---------------------------------------------------------------------------

def _format_ra_hms(ra_deg: float) -> str:
    """Format *ra_deg* (degrees, 0–360) as  HH h MM m SS.SS s."""
    ra_deg = ra_deg % 360.0
    total_sec = ra_deg / 15.0 * 3600.0       # convert degrees → seconds of time
    h = int(total_sec // 3600)
    remainder = total_sec - h * 3600
    m = int(remainder // 60)
    s = remainder - m * 60
    return f"{h:02d}h {m:02d}m {s:05.2f}s"


def _format_dec_dms(dec_deg: float) -> str:
    """Format *dec_deg* (degrees, −90 to +90) as ±DD° MM′ SS.S″."""
    sign = "+" if dec_deg >= 0.0 else "-"
    abs_deg = abs(dec_deg)
    d = int(abs_deg)
    remainder = (abs_deg - d) * 60.0
    m = int(remainder)
    s = (remainder - m) * 60.0
    return f"{sign}{d:02d}° {m:02d}′ {s:04.1f}″"
