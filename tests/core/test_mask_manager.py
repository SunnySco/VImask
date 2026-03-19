"""
tests/core/test_mask_manager.py
--------------------------------
Unit tests for :class:`vimask.core.mask_manager.MaskManager`.

Phase 5 will flesh these out with full coverage.  For now we have a small
set of smoke / sanity tests to confirm the class is importable and that the
core data-model invariants hold.
"""

from __future__ import annotations

import numpy as np
import pytest

from vimask.core.mask_manager import MaskManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def manager_64() -> MaskManager:
    """Return a fresh 64×64 MaskManager (all False)."""
    return MaskManager(shape=(64, 64))


# ---------------------------------------------------------------------------
# Placeholder / smoke tests (Phase 5 will expand these)
# ---------------------------------------------------------------------------

class TestMaskManagerInit:
    """Basic construction and property checks."""

    def test_import(self) -> None:
        """MaskManager must be importable."""
        from vimask.core.mask_manager import MaskManager  # noqa: PLC0415
        assert MaskManager is not None

    def test_uninitialised_state(self) -> None:
        """An uninitialised manager has no mask or shape."""
        mgr = MaskManager()
        assert mgr.mask is None
        assert mgr.shape is None
        assert mgr.is_empty is True
        assert mgr.masked_count == 0
        assert mgr.total_pixels == 0

    def test_reset_shape(self, manager_64: MaskManager) -> None:
        """After reset() the mask should be a 64×64 all-False bool array."""
        mgr = manager_64
        assert mgr.mask is not None
        assert mgr.shape == (64, 64)
        assert mgr.mask.dtype == np.bool_
        assert mgr.mask.shape == (64, 64)
        assert not mgr.mask.any()

    def test_is_empty_on_fresh_mask(self, manager_64: MaskManager) -> None:
        """A freshly reset mask should report is_empty == True."""
        assert manager_64.is_empty is True

    def test_total_pixels(self, manager_64: MaskManager) -> None:
        assert manager_64.total_pixels == 64 * 64

    def test_masked_count_zero_initially(self, manager_64: MaskManager) -> None:
        assert manager_64.masked_count == 0


# ---------------------------------------------------------------------------
# clear() / fill_all()
# ---------------------------------------------------------------------------

class TestClearAndFill:
    def test_clear_already_empty(self, manager_64: MaskManager) -> None:
        """clear() on an all-False mask should remain all-False."""
        manager_64.clear()
        assert manager_64.masked_count == 0

    def test_fill_all(self, manager_64: MaskManager) -> None:
        """fill_all() should set every pixel to True."""
        manager_64.fill_all()
        assert manager_64.masked_count == 64 * 64
        assert not manager_64.is_empty

    def test_clear_after_fill(self, manager_64: MaskManager) -> None:
        """clear() after fill_all() should restore an all-False mask."""
        manager_64.fill_all()
        manager_64.clear()
        assert manager_64.masked_count == 0
        assert manager_64.is_empty


# ---------------------------------------------------------------------------
# paint_disk()
# ---------------------------------------------------------------------------

class TestPaintDisk:
    def test_paint_disk_add(self, manager_64: MaskManager) -> None:
        """Painting a disk in add mode should create masked pixels."""
        manager_64.paint_disk(32.0, 32.0, radius=5.0, add=True)
        assert manager_64.masked_count > 0

    def test_paint_disk_remove(self, manager_64: MaskManager) -> None:
        """Painting a disk in remove mode should clear pixels."""
        manager_64.fill_all()
        before = manager_64.masked_count
        manager_64.paint_disk(32.0, 32.0, radius=5.0, add=False)
        assert manager_64.masked_count < before

    def test_paint_disk_out_of_bounds_safe(self, manager_64: MaskManager) -> None:
        """A disk centred near the edge should not raise an error."""
        manager_64.paint_disk(-5.0, -5.0, radius=3.0, add=True)
        # Should not raise; pixels inside bounds may or may not be set.

    def test_paint_disk_zero_radius_safe(self, manager_64: MaskManager) -> None:
        """A zero-radius disk should not raise; may paint at most one pixel."""
        manager_64.paint_disk(32.0, 32.0, radius=0.0, add=True)
        assert manager_64.masked_count <= 1


# ---------------------------------------------------------------------------
# paint_rectangle()
# ---------------------------------------------------------------------------

class TestPaintRectangle:
    def test_paint_rectangle_add(self, manager_64: MaskManager) -> None:
        """A 10×10 rectangle should mask exactly 100 pixels."""
        manager_64.paint_rectangle(10.0, 10.0, 19.0, 19.0, add=True)
        assert manager_64.masked_count == 100

    def test_paint_rectangle_remove(self, manager_64: MaskManager) -> None:
        """Painting a rectangle in remove mode should clear those pixels."""
        manager_64.fill_all()
        manager_64.paint_rectangle(10.0, 10.0, 19.0, 19.0, add=False)
        # 64*64 - 100 = 4,000 pixels should remain masked
        assert manager_64.masked_count == 64 * 64 - 100

    def test_paint_rectangle_order_invariant(self, manager_64: MaskManager) -> None:
        """Rectangle painting should work regardless of corner order."""
        mgr_a = MaskManager(shape=(64, 64))
        mgr_b = MaskManager(shape=(64, 64))
        mgr_a.paint_rectangle(5.0, 5.0, 15.0, 20.0, add=True)
        mgr_b.paint_rectangle(15.0, 20.0, 5.0, 5.0, add=True)
        assert mgr_a.masked_count == mgr_b.masked_count


# ---------------------------------------------------------------------------
# paint_ellipse()
# ---------------------------------------------------------------------------

class TestPaintEllipse:
    def test_paint_ellipse_adds_pixels(self, manager_64: MaskManager) -> None:
        """An ellipse of non-zero size should mask at least one pixel."""
        manager_64.paint_ellipse(32.0, 32.0, rx=8.0, ry=5.0, add=True)
        assert manager_64.masked_count > 0

    def test_paint_ellipse_zero_rx_is_safe(self, manager_64: MaskManager) -> None:
        """Zero rx should not raise."""
        manager_64.paint_ellipse(32.0, 32.0, rx=0.0, ry=5.0, add=True)

    def test_paint_ellipse_remove(self, manager_64: MaskManager) -> None:
        """Painting in remove mode should clear ellipse pixels."""
        manager_64.fill_all()
        before = manager_64.masked_count
        manager_64.paint_ellipse(32.0, 32.0, rx=8.0, ry=5.0, add=False)
        assert manager_64.masked_count < before


# ---------------------------------------------------------------------------
# set_pixel()
# ---------------------------------------------------------------------------

class TestSetPixel:
    def test_set_pixel_add(self, manager_64: MaskManager) -> None:
        manager_64.set_pixel(10, 20, add=True)
        assert manager_64.mask[20, 10] is np.bool_(True)

    def test_set_pixel_remove(self, manager_64: MaskManager) -> None:
        manager_64.fill_all()
        manager_64.set_pixel(10, 20, add=False)
        assert manager_64.mask[20, 10] is np.bool_(False)

    def test_set_pixel_out_of_bounds_safe(self, manager_64: MaskManager) -> None:
        """Out-of-bounds coordinates should not raise."""
        manager_64.set_pixel(1000, 1000, add=True)
        assert manager_64.masked_count == 0


# ---------------------------------------------------------------------------
# import_from_array() / export_as_array()
# ---------------------------------------------------------------------------

class TestImportExport:
    def test_export_dtype(self, manager_64: MaskManager) -> None:
        """export_as_array() should return a uint8 array."""
        arr = manager_64.export_as_array()
        assert arr.dtype == np.uint8
        assert arr.shape == (64, 64)

    def test_export_values_match_mask(self, manager_64: MaskManager) -> None:
        """Exported values should be 0 where unmasked and 1 where masked."""
        manager_64.paint_rectangle(0.0, 0.0, 9.0, 9.0, add=True)
        arr = manager_64.export_as_array()
        assert arr[0, 0] == 1
        assert arr[63, 63] == 0

    def test_import_roundtrip(self, manager_64: MaskManager) -> None:
        """import_from_array(export_as_array()) should preserve the mask."""
        manager_64.paint_disk(32.0, 32.0, radius=10.0, add=True)
        exported = manager_64.export_as_array()

        mgr2 = MaskManager(shape=(64, 64))
        mgr2.import_from_array(exported)
        assert np.array_equal(mgr2.mask, manager_64.mask)

    def test_import_shape_mismatch_raises(self, manager_64: MaskManager) -> None:
        """import_from_array with wrong shape should raise ValueError."""
        bad_array = np.zeros((32, 32), dtype=np.uint8)
        with pytest.raises(ValueError, match="shape"):
            manager_64.import_from_array(bad_array)

    def test_import_non_2d_raises(self, manager_64: MaskManager) -> None:
        """import_from_array with a 1-D array should raise ValueError."""
        with pytest.raises(ValueError):
            manager_64.import_from_array(np.zeros(64))

    def test_export_uninitialised_raises(self) -> None:
        """export_as_array() on an uninitialised manager should raise RuntimeError."""
        mgr = MaskManager()
        with pytest.raises(RuntimeError):
            mgr.export_as_array()


# ---------------------------------------------------------------------------
# FITS / NumPy I/O (Phase 5 will add full read-back tests)
# ---------------------------------------------------------------------------

class TestIO:
    def test_save_fits(self, manager_64: MaskManager, tmp_path) -> None:
        """save_fits() should create a file without raising."""
        out = tmp_path / "mask.fits"
        manager_64.paint_rectangle(5.0, 5.0, 20.0, 20.0, add=True)
        manager_64.save_fits(str(out))
        assert out.exists()

    def test_save_numpy(self, manager_64: MaskManager, tmp_path) -> None:
        """save_numpy() should create a .npy file without raising."""
        out = tmp_path / "mask.npy"
        manager_64.save_numpy(str(out))
        assert out.exists()

    def test_load_numpy_roundtrip(self, manager_64: MaskManager, tmp_path) -> None:
        """A saved .npy file should load back to the same mask."""
        manager_64.paint_disk(20.0, 20.0, radius=7.0, add=True)
        out = tmp_path / "mask.npy"
        manager_64.save_numpy(str(out))

        loaded = MaskManager.load_numpy(str(out))
        assert np.array_equal(loaded.mask, manager_64.mask)

    def test_load_fits_roundtrip(self, manager_64: MaskManager, tmp_path) -> None:
        """A saved FITS mask should load back to the same mask."""
        manager_64.paint_rectangle(10.0, 10.0, 30.0, 30.0, add=True)
        out = tmp_path / "mask.fits"
        manager_64.save_fits(str(out))

        loaded = MaskManager.load_fits(str(out))
        assert np.array_equal(loaded.mask, manager_64.mask)

    def test_save_fits_uninitialised_raises(self, tmp_path) -> None:
        """save_fits() without a mask should raise RuntimeError."""
        mgr = MaskManager()
        with pytest.raises(RuntimeError):
            mgr.save_fits(str(tmp_path / "mask.fits"))

    def test_save_numpy_uninitialised_raises(self, tmp_path) -> None:
        """save_numpy() without a mask should raise RuntimeError."""
        mgr = MaskManager()
        with pytest.raises(RuntimeError):
            mgr.save_numpy(str(tmp_path / "mask.npy"))


# ---------------------------------------------------------------------------
# __repr__
# ---------------------------------------------------------------------------

class TestRepr:
    def test_repr_uninitialised(self) -> None:
        mgr = MaskManager()
        assert "uninitialised" in repr(mgr)

    def test_repr_initialised(self, manager_64: MaskManager) -> None:
        r = repr(manager_64)
        assert "64" in r
        assert "0/" in r  # 0 masked pixels initially
