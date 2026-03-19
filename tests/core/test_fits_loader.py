"""
tests/core/test_fits_loader.py
-------------------------------
Unit tests for :class:`vimask.core.fits_loader.FITSLoader`.

Fixtures
--------
All FITS file fixtures are defined in ``tests/conftest.py``:

  sample_fits_path      – single-extension FITS (64×64 float32, primary HDU)
  sample_mef_fits_path  – multi-extension FITS with:
                              ext 0 – PrimaryHDU  (no data)
                              ext 1 – ImageHDU  "SCI"   64×64 float32
                              ext 2 – ImageHDU  "ERR"   64×64 float32
                              ext 3 – ImageHDU  "MASK"  32×32 int16
"""

from __future__ import annotations

import numpy as np
import pytest

from vimask.core.fits_loader import FITSData, FITSLoader


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _assert_fits_data_valid(fd: FITSData, expected_shape: tuple[int, int]) -> None:
    """Common assertions that apply to every successfully loaded FITSData."""
    assert isinstance(fd, FITSData), "load() must return a FITSData instance"
    assert fd.data is not None, "FITSData.data must not be None"
    assert isinstance(fd.data, np.ndarray), "FITSData.data must be a numpy array"
    assert fd.data.ndim == 2, f"Expected 2-D data, got {fd.data.ndim}-D"
    assert fd.data.shape == expected_shape, (
        f"Expected shape {expected_shape}, got {fd.data.shape}"
    )
    assert fd.header is not None, "FITSData.header must not be None"
    assert fd.source_path, "FITSData.source_path must be a non-empty string"


# ---------------------------------------------------------------------------
# T1 – load primary HDU from a single-extension file
# ---------------------------------------------------------------------------

class TestLoadPrimaryHDU:
    """Tests for loading the primary (extension 0) HDU of a simple FITS file."""

    def test_load_primary_hdu_returns_fits_data(
        self, sample_fits_path: str
    ) -> None:
        """FITSLoader.load() should return a FITSData for the primary HDU."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        _assert_fits_data_valid(fd, expected_shape=(64, 64))

    def test_load_primary_hdu_extension_index(
        self, sample_fits_path: str
    ) -> None:
        """FITSData.extension_index must equal the requested extension (0)."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert fd.extension_index == 0

    def test_load_primary_hdu_source_path(
        self, sample_fits_path: str
    ) -> None:
        """FITSData.source_path must equal the path that was passed in."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert fd.source_path == sample_fits_path

    def test_load_primary_hdu_data_is_float(
        self, sample_fits_path: str
    ) -> None:
        """The synthetic image was written as float32; data should be numeric."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert np.issubdtype(fd.data.dtype, np.floating), (
            f"Expected floating dtype, got {fd.data.dtype}"
        )

    def test_load_primary_hdu_data_is_in_memory(
        self, sample_fits_path: str
    ) -> None:
        """
        Data must be a regular in-memory array (not a memmap) so the file
        handle can be safely closed after load().
        """
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert not isinstance(fd.data, np.memmap), (
            "FITSLoader.load() must copy data off the memmap before returning"
        )

    def test_load_primary_hdu_wcs_present(
        self, sample_fits_path: str
    ) -> None:
        """The synthetic file has a WCS header; wcs should not be None."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert fd.wcs is not None, (
            "Expected a valid WCS for the synthetic FITS file; got None"
        )

    def test_load_primary_hdu_wcs_is_celestial(
        self, sample_fits_path: str
    ) -> None:
        """The WCS must be a celestial (RA/Dec) system."""
        fd = FITSLoader.load(sample_fits_path, extension=0)
        assert fd.wcs is not None
        assert fd.wcs.has_celestial, (
            "The WCS returned by FITSLoader must have celestial axes (RA/Dec)"
        )

    def test_load_primary_hdu_default_extension_is_zero(
        self, sample_fits_path: str
    ) -> None:
        """Calling load() without an explicit extension should default to 0."""
        fd_explicit = FITSLoader.load(sample_fits_path, extension=0)
        fd_default  = FITSLoader.load(sample_fits_path)
        assert fd_explicit.data.shape == fd_default.data.shape
        assert fd_explicit.extension_index == fd_default.extension_index


# ---------------------------------------------------------------------------
# T2 – load a named IMAGE extension from a multi-extension FITS (MEF) file
# ---------------------------------------------------------------------------

class TestLoadMEFExtension:
    """Tests for loading non-primary extensions from a MEF FITS file."""

    def test_load_sci_extension(self, sample_mef_fits_path: str) -> None:
        """Should load the SCI ImageHDU at extension index 1 (64×64)."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=1)
        _assert_fits_data_valid(fd, expected_shape=(64, 64))

    def test_load_sci_extension_index_stored(
        self, sample_mef_fits_path: str
    ) -> None:
        """extension_index must record which HDU was actually loaded."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=1)
        assert fd.extension_index == 1

    def test_load_err_extension(self, sample_mef_fits_path: str) -> None:
        """Should load the ERR ImageHDU at extension index 2 (64×64)."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=2)
        _assert_fits_data_valid(fd, expected_shape=(64, 64))

    def test_load_mask_extension_shape(
        self, sample_mef_fits_path: str
    ) -> None:
        """The MASK extension at index 3 has shape (32, 32)."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=3)
        _assert_fits_data_valid(fd, expected_shape=(32, 32))

    def test_load_mask_extension_dtype(
        self, sample_mef_fits_path: str
    ) -> None:
        """The MASK extension was written as int16; dtype should be integer."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=3)
        assert np.issubdtype(fd.data.dtype, np.integer), (
            f"MASK extension expected integer dtype, got {fd.data.dtype}"
        )

    def test_load_sci_wcs_present(self, sample_mef_fits_path: str) -> None:
        """The SCI extension in the MEF has WCS keywords; wcs should not be None."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=1)
        assert fd.wcs is not None, (
            "SCI extension in MEF fixture has WCS keywords; expected non-None wcs"
        )

    def test_load_err_no_wcs(self, sample_mef_fits_path: str) -> None:
        """The ERR extension has no WCS header; wcs should be None or non-celestial."""
        fd = FITSLoader.load(sample_mef_fits_path, extension=2)
        # Either None (preferred) or a WCS without celestial axes is acceptable.
        if fd.wcs is not None:
            assert not fd.wcs.has_celestial, (
                "ERR extension has no WCS keywords; any parsed WCS should not "
                "be flagged as celestial."
            )

    def test_load_different_extensions_give_different_data(
        self, sample_mef_fits_path: str
    ) -> None:
        """Loading two different extensions must yield numerically different arrays."""
        sci  = FITSLoader.load(sample_mef_fits_path, extension=1)
        err  = FITSLoader.load(sample_mef_fits_path, extension=2)
        # They have the same shape but different pixel values
        assert sci.data.shape == err.data.shape
        assert not np.array_equal(sci.data, err.data), (
            "SCI and ERR extensions should contain different pixel values"
        )


# ---------------------------------------------------------------------------
# T3 – list_extensions() on a MEF file
# ---------------------------------------------------------------------------

class TestListExtensionsMEF:
    """Tests for FITSLoader.list_extensions() against the MEF fixture."""

    def test_list_extensions_returns_list(
        self, sample_mef_fits_path: str
    ) -> None:
        """list_extensions() must return a list."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        assert isinstance(result, list)

    def test_list_extensions_count(self, sample_mef_fits_path: str) -> None:
        """The MEF fixture has 3 image-bearing HDUs (SCI, ERR, MASK); ext 0 has no data."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        assert len(result) == 3, (
            f"Expected 3 image extensions, got {len(result)}: {result}"
        )

    def test_list_extensions_dict_keys(
        self, sample_mef_fits_path: str
    ) -> None:
        """Each dict must contain exactly the keys: index, name, type, shape."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        required_keys = {"index", "name", "type", "shape"}
        for item in result:
            assert required_keys <= item.keys(), (
                f"Extension dict missing keys. Got {set(item.keys())}, "
                f"expected at least {required_keys}"
            )

    def test_list_extensions_indices_are_int(
        self, sample_mef_fits_path: str
    ) -> None:
        """All 'index' values must be integers."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        for item in result:
            assert isinstance(item["index"], int), (
                f"'index' should be int, got {type(item['index'])}"
            )

    def test_list_extensions_correct_indices(
        self, sample_mef_fits_path: str
    ) -> None:
        """
        The three image HDUs are at indices 1, 2, 3 (ext 0 has no data).
        The returned indices must be in ascending order.
        """
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        indices = [item["index"] for item in result]
        assert indices == sorted(indices), (
            f"Expected indices in ascending order; got {indices}"
        )
        assert set(indices) == {1, 2, 3}, (
            f"Expected image-bearing HDU indices {{1, 2, 3}}, got {set(indices)}"
        )

    def test_list_extensions_names(self, sample_mef_fits_path: str) -> None:
        """Extension names should include 'SCI', 'ERR', and 'MASK'."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        names = {item["name"] for item in result}
        assert "SCI"  in names, f"Expected 'SCI' in names, got {names}"
        assert "ERR"  in names, f"Expected 'ERR' in names, got {names}"
        assert "MASK" in names, f"Expected 'MASK' in names, got {names}"

    def test_list_extensions_shapes_are_tuples(
        self, sample_mef_fits_path: str
    ) -> None:
        """Each 'shape' entry must be a tuple of two positive integers."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        for item in result:
            shape = item["shape"]
            assert isinstance(shape, tuple), (
                f"'shape' should be a tuple, got {type(shape)}"
            )
            assert len(shape) == 2, (
                f"'shape' should be 2-D, got {shape}"
            )
            assert all(isinstance(d, int) and d > 0 for d in shape), (
                f"Both shape dimensions must be positive ints, got {shape}"
            )

    def test_list_extensions_correct_shapes(
        self, sample_mef_fits_path: str
    ) -> None:
        """SCI and ERR are 64×64; MASK is 32×32."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        by_name = {item["name"]: item for item in result}

        assert by_name["SCI"]["shape"]  == (64, 64), (
            f"SCI shape: expected (64, 64), got {by_name['SCI']['shape']}"
        )
        assert by_name["ERR"]["shape"]  == (64, 64), (
            f"ERR shape: expected (64, 64), got {by_name['ERR']['shape']}"
        )
        assert by_name["MASK"]["shape"] == (32, 32), (
            f"MASK shape: expected (32, 32), got {by_name['MASK']['shape']}"
        )

    def test_list_extensions_type_strings(
        self, sample_mef_fits_path: str
    ) -> None:
        """The 'type' field must be a non-empty string for every entry."""
        result = FITSLoader.list_extensions(sample_mef_fits_path)
        for item in result:
            assert isinstance(item["type"], str) and item["type"], (
                f"'type' should be a non-empty string, got {item['type']!r}"
            )

    def test_list_extensions_single_ext_file(
        self, sample_fits_path: str
    ) -> None:
        """list_extensions() on a single-extension file must return exactly 1 entry."""
        result = FITSLoader.list_extensions(sample_fits_path)
        assert len(result) == 1, (
            f"Expected 1 extension for single-HDU file, got {len(result)}"
        )
        assert result[0]["index"] == 0


# ---------------------------------------------------------------------------
# T4 – load() raises ValueError for invalid / out-of-range extensions
# ---------------------------------------------------------------------------

class TestLoadInvalidExtensionRaises:
    """Tests that FITSLoader.load() raises appropriate errors for bad inputs."""

    def test_out_of_range_extension_raises_value_error(
        self, sample_fits_path: str
    ) -> None:
        """
        Requesting an extension index that does not exist must raise ValueError.
        """
        with pytest.raises(ValueError, match=r"[Ee]xtension|[Oo]ut of range|index"):
            FITSLoader.load(sample_fits_path, extension=99)

    def test_header_only_hdu_raises_value_error(
        self, sample_mef_fits_path: str
    ) -> None:
        """
        Extension 0 of the MEF fixture is a PrimaryHDU with no image data.
        load() must raise ValueError rather than returning None or crashing.
        """
        with pytest.raises(ValueError, match=r"[Nn]o.*data|[Ee]mpty|[Nn]one"):
            FITSLoader.load(sample_mef_fits_path, extension=0)

    def test_nonexistent_file_raises(self, tmp_path) -> None:
        """
        Attempting to open a file that does not exist must raise an exception
        (OSError / FileNotFoundError — not silently succeed or return None).
        """
        missing = str(tmp_path / "does_not_exist.fits")
        with pytest.raises((OSError, FileNotFoundError)):
            FITSLoader.load(missing)

    def test_negative_extension_raises(self, sample_fits_path: str) -> None:
        """
        A negative extension index is out of range and must raise ValueError.
        """
        with pytest.raises((ValueError, IndexError, Exception)):
            FITSLoader.load(sample_fits_path, extension=-1)
