"""
vimask.core.fits_loader
-----------------------
Loads 2D image data from FITS files (single-extension and MEF).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS, FITSFixedWarning


@dataclass
class FITSData:
    """Container for a single loaded FITS image plane."""

    data: np.ndarray          # 2-D float array (or native dtype)
    header: fits.Header       # Full HDU header
    wcs: WCS | None           # Parsed WCS, or None if unavailable
    source_path: str          # Absolute path of the source file
    extension_index: int      # HDU index that was loaded


class FITSLoader:
    """Static helpers for reading FITS files."""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @staticmethod
    def load(path: str, extension: int = 0) -> FITSData:
        """Load a 2-D image from *path* at HDU *extension*.

        Parameters
        ----------
        path:
            Filesystem path to the FITS file.
        extension:
            Zero-based HDU index to read (default 0 = primary HDU).

        Returns
        -------
        FITSData
            Populated dataclass with data, header, WCS, source_path,
            and extension_index.

        Raises
        ------
        ValueError
            If the HDU contains no data, or the data are not 2-D.
        FileNotFoundError
            If *path* does not exist (raised by astropy).
        """
        with fits.open(path, memmap=True, ignore_missing_simple=True) as hdul:
            if extension < 0 or extension >= len(hdul):
                raise ValueError(
                    f"Extension index {extension} out of range "
                    f"(file has {len(hdul)} HDUs)."
                )

            hdu = hdul[extension]
            header = hdu.header.copy()

            # ---- validate data ----------------------------------------
            raw = hdu.data
            if raw is None:
                raise ValueError(
                    f"HDU {extension} in '{path}' contains no image data."
                )

            # Collapse trivial leading dimensions (e.g. (1, 1, N, M) → (N, M))
            data: np.ndarray = np.squeeze(raw)

            if data.ndim != 2:
                raise ValueError(
                    f"HDU {extension} in '{path}' has shape {raw.shape} "
                    f"which does not reduce to a 2-D array "
                    f"(got {data.ndim}-D after squeezing)."
                )

            # Ensure we have an in-memory copy (not a memmap) so the file
            # can be closed safely.
            data = np.array(data)

            # ---- build WCS --------------------------------------------
            wcs: WCS | None = None
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", FITSFixedWarning)
                    candidate = WCS(header, naxis=2)
                # Only keep it if it looks like a genuine sky WCS.
                if candidate.has_celestial:
                    wcs = candidate
            except Exception:  # noqa: BLE001
                wcs = None

        return FITSData(
            data=data,
            header=header,
            wcs=wcs,
            source_path=str(path),
            extension_index=extension,
        )

    # ------------------------------------------------------------------

    @staticmethod
    def list_extensions(path: str) -> list[dict]:
        """Return metadata for every HDU in *path* that holds 2-D image data.

        Parameters
        ----------
        path:
            Filesystem path to the FITS file.

        Returns
        -------
        list[dict]
            Each element has keys:
            ``index``  – zero-based HDU index (int)
            ``name``   – EXTNAME / HDUNAME value, or empty string
            ``type``   – HDU class name string (e.g. ``"PrimaryHDU"``)
            ``shape``  – tuple of the squeezed 2-D shape, e.g. ``(2048, 2048)``
        """
        extensions: list[dict] = []

        with fits.open(path, memmap=True, ignore_missing_simple=True) as hdul:
            for idx, hdu in enumerate(hdul):
                raw = hdu.data
                if raw is None:
                    continue

                squeezed = np.squeeze(raw)
                if squeezed.ndim != 2:
                    continue

                # Prefer EXTNAME; fall back to HDUNAME; then empty string.
                name: str = (
                    hdu.header.get("EXTNAME", "")
                    or hdu.header.get("HDUNAME", "")
                    or ""
                )

                extensions.append(
                    {
                        "index": idx,
                        "name": str(name).strip(),
                        "type": type(hdu).__name__,
                        "shape": squeezed.shape,
                    }
                )

        return extensions
