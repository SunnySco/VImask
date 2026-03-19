"""
tests/conftest.py
-----------------
Shared pytest fixtures for VIMask test suite.

Provides:
    sample_fits_path      – path to a single-extension FITS file with synthetic data
    sample_mef_fits_path  – path to a multi-extension FITS file (MEF) with three
                            IMAGE extensions of varying sizes
"""

from __future__ import annotations

import numpy as np
import pytest
from astropy.io import fits
from astropy.wcs import WCS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_wcs(naxis1: int = 64, naxis2: int = 64) -> WCS:
    """Return a minimal tangent-projection WCS for a synthetic image."""
    wcs = WCS(naxis=2)
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    wcs.wcs.crpix = [naxis1 / 2.0, naxis2 / 2.0]
    wcs.wcs.crval = [180.0, 0.0]          # RA=180 deg, Dec=0 deg
    wcs.wcs.cdelt = [-0.000277778, 0.000277778]  # ~1 arcsec/pixel
    wcs.wcs.set()
    return wcs


def _make_image(
    naxis1: int = 64,
    naxis2: int = 64,
    seed: int = 42,
    dtype: type = np.float32,
) -> np.ndarray:
    """Return a 2-D synthetic image (Gaussian noise + faint point source)."""
    rng = np.random.default_rng(seed)
    data = rng.normal(loc=100.0, scale=15.0, size=(naxis2, naxis1)).astype(dtype)
    # inject a simple point source near the centre
    cy, cx = naxis2 // 2, naxis1 // 2
    data[cy - 2 : cy + 3, cx - 2 : cx + 3] += 500.0
    return data


# ---------------------------------------------------------------------------
# Single-extension FITS fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sample_fits_path(tmp_path_factory: pytest.TempPathFactory) -> str:
    """
    Write a single-HDU FITS file to a temporary directory and return its path.

    The file contains a 64×64 float32 image in the primary HDU, with a minimal
    WCS header and a few standard FITS keywords.
    """
    tmp_dir = tmp_path_factory.mktemp("fits_single")
    path = tmp_dir / "sample.fits"

    naxis1, naxis2 = 64, 64
    data = _make_image(naxis1, naxis2, seed=0)
    wcs = _make_wcs(naxis1, naxis2)

    hdr = wcs.to_header()
    hdr["OBJECT"] = "SYNTHETIC"
    hdr["INSTRUME"] = "VIMASK_TEST"
    hdr["BUNIT"] = "counts"
    hdr["EXPTIME"] = 300.0
    hdr.comments["EXPTIME"] = "Exposure time in seconds"

    primary_hdu = fits.PrimaryHDU(data=data, header=hdr)
    hdul = fits.HDUList([primary_hdu])
    hdul.writeto(str(path), overwrite=True)

    return str(path)


# ---------------------------------------------------------------------------
# Multi-extension FITS (MEF) fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sample_mef_fits_path(tmp_path_factory: pytest.TempPathFactory) -> str:
    """
    Write a multi-extension FITS file to a temporary directory and return its path.

    Structure:
        ext 0 – PrimaryHDU  (no data, only header)
        ext 1 – ImageHDU    "SCI"   64×64  float32  + WCS
        ext 2 – ImageHDU    "ERR"   64×64  float32  (no WCS)
        ext 3 – ImageHDU    "MASK"  32×32  int16    (no WCS)
    """
    tmp_dir = tmp_path_factory.mktemp("fits_mef")
    path = tmp_dir / "sample_mef.fits"

    # --- Primary HDU (header only) ---
    primary_hdr = fits.Header()
    primary_hdr["SIMPLE"] = True
    primary_hdr["TELESCOP"] = "VIMASK_TEST"
    primary_hdr["OBJECT"] = "SYNTHETIC_MEF"
    primary_hdu = fits.PrimaryHDU(header=primary_hdr)

    # --- SCI extension ---
    sci_data = _make_image(64, 64, seed=1, dtype=np.float32)
    sci_wcs = _make_wcs(64, 64)
    sci_hdr = sci_wcs.to_header()
    sci_hdr["EXTNAME"] = "SCI"
    sci_hdr["EXTVER"] = 1
    sci_hdr["BUNIT"] = "electrons"
    sci_hdu = fits.ImageHDU(data=sci_data, header=sci_hdr, name="SCI")

    # --- ERR extension ---
    rng = np.random.default_rng(99)
    err_data = np.abs(rng.normal(loc=0.0, scale=5.0, size=(64, 64))).astype(np.float32)
    err_hdr = fits.Header()
    err_hdr["EXTNAME"] = "ERR"
    err_hdr["EXTVER"] = 1
    err_hdr["BUNIT"] = "electrons"
    err_hdu = fits.ImageHDU(data=err_data, header=err_hdr, name="ERR")

    # --- MASK extension (smaller, integer) ---
    mask_data = np.zeros((32, 32), dtype=np.int16)
    mask_data[10:15, 10:15] = 1   # small flagged region
    mask_hdr = fits.Header()
    mask_hdr["EXTNAME"] = "MASK"
    mask_hdr["EXTVER"] = 1
    mask_hdu = fits.ImageHDU(data=mask_data, header=mask_hdr, name="MASK")

    hdul = fits.HDUList([primary_hdu, sci_hdu, err_hdu, mask_hdu])
    hdul.writeto(str(path), overwrite=True)

    return str(path)
