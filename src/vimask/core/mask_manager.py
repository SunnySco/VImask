"""
vimask.core.mask_manager
------------------------
MaskManager – owns the boolean pixel mask for the currently loaded image
and provides methods to modify it (brush, shape fills), query it, and
serialize / deserialize it.

Phase 5 will wire this to the drawing tools and I/O actions.
For now every method is a fully-typed stub so that the rest of the
application can import and instantiate the class without errors.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from astropy.io import fits


class MaskManager:
    """
    Owns and manages a single boolean 2-D pixel mask.

    The mask is aligned to the loaded FITS image: each element corresponds
    to one image pixel.  ``True`` (or 1) means "masked / flagged";
    ``False`` (or 0) means "unmasked / good".

    Parameters
    ----------
    shape:
        ``(nrows, ncols)`` of the associated image.  The mask array will be
        initialised to all-False with this shape.  Pass ``None`` (the default)
        to create a manager with no mask loaded; call :meth:`reset` later.
    """

    def __init__(self, shape: tuple[int, int] | None = None) -> None:
        self._mask: np.ndarray | None = None
        self._shape: tuple[int, int] | None = None

        if shape is not None:
            self.reset(shape)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def reset(self, shape: tuple[int, int]) -> None:
        """
        (Re-)initialise the mask to all-False for the given *shape*.

        Parameters
        ----------
        shape:
            ``(nrows, ncols)`` of the image the mask should cover.
        """
        self._shape = (int(shape[0]), int(shape[1]))
        self._mask = np.zeros(self._shape, dtype=np.bool_)

    def clear(self) -> None:
        """Set every pixel in the current mask to ``False`` (unmasked)."""
        if self._mask is not None:
            self._mask[:] = False

    def fill_all(self) -> None:
        """Set every pixel in the current mask to ``True`` (masked)."""
        if self._mask is not None:
            self._mask[:] = True

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def mask(self) -> np.ndarray | None:
        """
        The underlying boolean NumPy array, or *None* if not initialised.

        Shape: ``(nrows, ncols)``, dtype ``bool``.
        """
        return self._mask

    @property
    def shape(self) -> tuple[int, int] | None:
        """``(nrows, ncols)`` of the mask, or *None* if not initialised."""
        return self._shape

    @property
    def is_empty(self) -> bool:
        """``True`` when no pixel is masked (all False), or mask is None."""
        if self._mask is None:
            return True
        return not bool(self._mask.any())

    @property
    def masked_count(self) -> int:
        """Number of ``True`` (masked) pixels."""
        if self._mask is None:
            return 0
        return int(self._mask.sum())

    @property
    def total_pixels(self) -> int:
        """Total number of pixels in the mask."""
        if self._shape is None:
            return 0
        return self._shape[0] * self._shape[1]

    # ------------------------------------------------------------------
    # Pixel-level painting helpers
    # ------------------------------------------------------------------

    def paint_disk(
        self,
        cx: float,
        cy: float,
        radius: float,
        *,
        add: bool = True,
    ) -> None:
        """
        Set (or unset) all pixels within a circular disk.

        Parameters
        ----------
        cx, cy:
            Centre of the disk in 0-based image pixel coordinates
            (float; column, row order → x, y).
        radius:
            Radius in pixels.
        add:
            If ``True`` pixels are **masked**; if ``False`` pixels are
            **unmasked**.
        """
        if self._mask is None:
            return

        nrows, ncols = self._mask.shape
        r = float(radius)

        # Compute bounding box (clamped to image bounds)
        col_min = max(0, int(np.floor(cx - r)))
        col_max = min(ncols - 1, int(np.ceil(cx + r)))
        row_min = max(0, int(np.floor(cy - r)))
        row_max = min(nrows - 1, int(np.ceil(cy + r)))

        cols = np.arange(col_min, col_max + 1)
        rows = np.arange(row_min, row_max + 1)
        cc, rr = np.meshgrid(cols, rows)

        inside = (cc - cx) ** 2 + (rr - cy) ** 2 <= r ** 2
        self._mask[row_min : row_max + 1, col_min : col_max + 1][inside] = add

    def paint_rectangle(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        *,
        add: bool = True,
    ) -> None:
        """
        Set (or unset) all pixels inside an axis-aligned rectangle.

        Parameters
        ----------
        x0, y0:
            Top-left corner in image pixel coordinates (column, row).
        x1, y1:
            Bottom-right corner in image pixel coordinates (column, row).
        add:
            If ``True`` pixels are **masked**; if ``False`` pixels are
            **unmasked**.
        """
        if self._mask is None:
            return

        nrows, ncols = self._mask.shape
        col_min = max(0, int(round(min(x0, x1))))
        col_max = min(ncols - 1, int(round(max(x0, x1))))
        row_min = max(0, int(round(min(y0, y1))))
        row_max = min(nrows - 1, int(round(max(y0, y1))))

        self._mask[row_min : row_max + 1, col_min : col_max + 1] = add

    def paint_ellipse(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        *,
        add: bool = True,
    ) -> None:
        """
        Set (or unset) all pixels inside an axis-aligned ellipse.

        Parameters
        ----------
        cx, cy:
            Centre in image pixel coordinates (column, row).
        rx, ry:
            Semi-axes in the x (column) and y (row) directions, in pixels.
        add:
            If ``True`` pixels are **masked**; if ``False** pixels are
            **unmasked**.
        """
        if self._mask is None:
            return
        if rx <= 0 or ry <= 0:
            return

        nrows, ncols = self._mask.shape
        col_min = max(0, int(np.floor(cx - rx)))
        col_max = min(ncols - 1, int(np.ceil(cx + rx)))
        row_min = max(0, int(np.floor(cy - ry)))
        row_max = min(nrows - 1, int(np.ceil(cy + ry)))

        cols = np.arange(col_min, col_max + 1)
        rows = np.arange(row_min, row_max + 1)
        cc, rr = np.meshgrid(cols, rows)

        inside = ((cc - cx) / rx) ** 2 + ((rr - cy) / ry) ** 2 <= 1.0
        self._mask[row_min : row_max + 1, col_min : col_max + 1][inside] = add

    def paint_polygon(
        self,
        vertices: Sequence[tuple[float, float]],
        *,
        add: bool = True,
    ) -> None:
        """
        Set (or unset) all pixels inside a filled polygon.

        Uses a scanline rasterisation approach.

        Parameters
        ----------
        vertices:
            Sequence of ``(x, y)`` / ``(column, row)`` pairs defining the
            polygon corners (at least 3 points).
        add:
            If ``True`` pixels are **masked**; if ``False** pixels are
            **unmasked**.
        """
        if self._mask is None:
            return
        if len(vertices) < 3:
            return

        # Stub: full scanline rasterisation wired in Phase 4.
        # For now, mark the bounding box as a placeholder.
        xs = [v[0] for v in vertices]
        ys = [v[1] for v in vertices]
        self.paint_rectangle(min(xs), min(ys), max(xs), max(ys), add=add)

    def set_pixel(self, col: int, row: int, *, add: bool = True) -> None:
        """
        Set or unset a single pixel.

        Parameters
        ----------
        col, row:
            0-based column and row indices.
        add:
            ``True`` to mask, ``False`` to unmask.
        """
        if self._mask is None:
            return
        nrows, ncols = self._mask.shape
        if 0 <= row < nrows and 0 <= col < ncols:
            self._mask[row, col] = add

    # ------------------------------------------------------------------
    # Import / export
    # ------------------------------------------------------------------

    def import_from_array(self, array: np.ndarray) -> None:
        """
        Replace the current mask with a copy of *array*.

        The array is cast to ``bool`` after copying.  Its shape must match
        the current mask shape.

        Parameters
        ----------
        array:
            2-D array to import as a mask.

        Raises
        ------
        ValueError
            If the array is not 2-D or its shape does not match.
        RuntimeError
            If no mask has been initialised (call :meth:`reset` first).
        """
        if self._mask is None:
            raise RuntimeError(
                "MaskManager has no mask yet; call reset(shape) first."
            )
        if array.ndim != 2:
            raise ValueError(
                f"Expected a 2-D array, got shape {array.shape}."
            )
        if array.shape != self._shape:
            raise ValueError(
                f"Array shape {array.shape} does not match "
                f"mask shape {self._shape}."
            )
        self._mask = array.astype(np.bool_, copy=True)

    def export_as_array(self) -> np.ndarray:
        """
        Return a copy of the current mask as a ``uint8`` array (0 / 1).

        Returns
        -------
        np.ndarray
            Shape ``(nrows, ncols)``, dtype ``uint8``.

        Raises
        ------
        RuntimeError
            If no mask has been initialised.
        """
        if self._mask is None:
            raise RuntimeError(
                "MaskManager has no mask yet; call reset(shape) first."
            )
        return self._mask.astype(np.uint8, copy=True)

    def save_fits(
        self,
        path: str | Path,
        *,
        reference_header: fits.Header | None = None,
        overwrite: bool = True,
    ) -> None:
        """
        Write the mask to a FITS file.

        Parameters
        ----------
        path:
            Output file path.  A ``.fits`` suffix is recommended.
        reference_header:
            Optional FITS header to copy WCS / metadata keywords from.
            Mask-specific keywords (``SIMPLE``, ``NAXIS*``, ``BITPIX``) are
            always taken from the mask itself.
        overwrite:
            Whether to silently overwrite an existing file (default ``True``).

        Raises
        ------
        RuntimeError
            If no mask has been initialised.
        """
        if self._mask is None:
            raise RuntimeError(
                "MaskManager has no mask yet; call reset(shape) first."
            )

        hdr = fits.Header()
        if reference_header is not None:
            # Copy a curated subset of WCS / provenance keywords
            _COPY_KEYS = (
                "TELESCOP", "INSTRUME", "OBJECT", "DATE-OBS",
                "RA", "DEC", "EQUINOX", "EPOCH",
                "CTYPE1", "CTYPE2",
                "CRPIX1", "CRPIX2",
                "CRVAL1", "CRVAL2",
                "CDELT1", "CDELT2",
                "CD1_1",  "CD1_2",  "CD2_1",  "CD2_2",
                "PC1_1",  "PC1_2",  "PC2_1",  "PC2_2",
                "CUNIT1", "CUNIT2",
            )
            for key in _COPY_KEYS:
                if key in reference_header:
                    try:
                        hdr[key] = (
                            reference_header[key],
                            reference_header.comments[key],
                        )
                    except Exception:  # noqa: BLE001
                        pass

        hdr["BUNIT"] = ("", "0=good  1=masked")
        hdr["VIMASK"] = ("1", "Created by VIMask")

        primary = fits.PrimaryHDU(
            data=self._mask.astype(np.uint8),
            header=hdr,
        )
        primary.writeto(str(path), overwrite=overwrite)

    def save_numpy(self, path: str | Path) -> None:
        """
        Write the mask to a NumPy ``.npy`` file.

        Parameters
        ----------
        path:
            Output file path.  A ``.npy`` suffix is recommended.

        Raises
        ------
        RuntimeError
            If no mask has been initialised.
        """
        if self._mask is None:
            raise RuntimeError(
                "MaskManager has no mask yet; call reset(shape) first."
            )
        np.save(str(path), self._mask.astype(np.uint8))

    @classmethod
    def load_fits(cls, path: str | Path) -> "MaskManager":
        """
        Create a :class:`MaskManager` from a previously saved FITS mask file.

        Parameters
        ----------
        path:
            Path to a FITS file whose primary HDU contains a 2-D uint8 mask.

        Returns
        -------
        MaskManager
            A new instance pre-loaded with the mask data.

        Raises
        ------
        ValueError
            If the HDU data is missing or not 2-D.
        """
        with fits.open(str(path)) as hdul:
            raw = hdul[0].data
            if raw is None:
                raise ValueError(f"No image data found in '{path}'.")
            arr = np.squeeze(raw)
            if arr.ndim != 2:
                raise ValueError(
                    f"Expected a 2-D mask array; got shape {raw.shape}."
                )
            arr = arr.astype(np.bool_, copy=True)

        manager = cls(shape=arr.shape)
        manager._mask = arr
        return manager

    @classmethod
    def load_numpy(cls, path: str | Path) -> "MaskManager":
        """
        Create a :class:`MaskManager` from a previously saved NumPy mask file.

        Parameters
        ----------
        path:
            Path to a ``.npy`` file containing a 2-D array.

        Returns
        -------
        MaskManager
            A new instance pre-loaded with the mask data.

        Raises
        ------
        ValueError
            If the loaded array is not 2-D.
        """
        arr = np.load(str(path))
        if arr.ndim != 2:
            raise ValueError(
                f"Expected a 2-D array; got shape {arr.shape}."
            )
        arr = arr.astype(np.bool_, copy=True)
        manager = cls(shape=arr.shape)
        manager._mask = arr
        return manager

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        if self._mask is None:
            return "MaskManager(uninitialised)"
        pct = 100.0 * self.masked_count / max(self.total_pixels, 1)
        return (
            f"MaskManager(shape={self._shape}, "
            f"masked={self.masked_count}/{self.total_pixels} "
            f"[{pct:.2f}%])"
        )
