"""
tests/core/test_display_controller.py
--------------------------------------
Unit tests for vimask.core.display_controller.DisplayController.

Phase 1 coverage:
  - ScalingMode / ColormapName enum helpers
  - DisplayController construction and default state
  - set_data() / clear() lifecycle
  - set_scaling() / set_colormap() setter round-trips
  - compute_limits() with various data shapes
  - set_limits() manual override and reset_limits()
  - render() returns correct shape / dtype
  - render() cache invalidation

Full rendering quality tests (ZScale algorithm, colormap accuracy, etc.)
will be added in Phase 3 once the real scaling pipeline is wired in.
"""

from __future__ import annotations

import numpy as np
import pytest

from vimask.core.display_controller import (
    ColormapName,
    DisplayController,
    ScalingMode,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_data(
    nrows: int = 32,
    ncols: int = 32,
    seed: int = 0,
    dtype=np.float32,
) -> np.ndarray:
    """Return a synthetic 2-D image array."""
    rng = np.random.default_rng(seed)
    return rng.normal(100.0, 20.0, size=(nrows, ncols)).astype(dtype)


# ---------------------------------------------------------------------------
# ScalingMode enum
# ---------------------------------------------------------------------------

class TestScalingMode:
    def test_from_label_linear(self):
        assert ScalingMode.from_label("Linear") is ScalingMode.LINEAR

    def test_from_label_log(self):
        assert ScalingMode.from_label("Log") is ScalingMode.LOG

    def test_from_label_square_root(self):
        assert ScalingMode.from_label("Square Root") is ScalingMode.SQRT

    def test_from_label_squared(self):
        assert ScalingMode.from_label("Squared") is ScalingMode.SQUARED

    def test_from_label_zscale(self):
        assert ScalingMode.from_label("ZScale") is ScalingMode.ZSCALE

    def test_from_label_minmax(self):
        assert ScalingMode.from_label("MinMax") is ScalingMode.MINMAX

    def test_from_label_case_insensitive(self):
        assert ScalingMode.from_label("linear") is ScalingMode.LINEAR
        assert ScalingMode.from_label("ZSCALE") is ScalingMode.ZSCALE
        assert ScalingMode.from_label("minmax") is ScalingMode.MINMAX

    def test_from_label_unknown_raises(self):
        with pytest.raises(ValueError, match="Unknown scaling label"):
            ScalingMode.from_label("bogus_mode")

    def test_value_is_string(self):
        assert isinstance(ScalingMode.ZSCALE.value, str)


# ---------------------------------------------------------------------------
# ColormapName enum
# ---------------------------------------------------------------------------

class TestColormapName:
    def test_from_label_gray(self):
        assert ColormapName.from_label("Gray") is ColormapName.GRAY

    def test_from_label_heat(self):
        assert ColormapName.from_label("Heat") is ColormapName.HEAT

    def test_from_label_cool(self):
        assert ColormapName.from_label("Cool") is ColormapName.COOL

    def test_from_label_rainbow(self):
        assert ColormapName.from_label("Rainbow") is ColormapName.RAINBOW

    def test_from_label_viridis(self):
        assert ColormapName.from_label("Viridis") is ColormapName.VIRIDIS

    def test_from_label_case_insensitive(self):
        assert ColormapName.from_label("GRAY") is ColormapName.GRAY
        assert ColormapName.from_label("viridis") is ColormapName.VIRIDIS

    def test_from_label_unknown_raises(self):
        with pytest.raises(ValueError, match="Unknown colormap label"):
            ColormapName.from_label("not_a_colormap")


# ---------------------------------------------------------------------------
# DisplayController — construction and defaults
# ---------------------------------------------------------------------------

class TestDisplayControllerDefaults:
    def test_construction_no_error(self):
        dc = DisplayController()
        assert dc is not None

    def test_default_scaling_is_zscale(self):
        dc = DisplayController()
        assert dc.scaling is ScalingMode.ZSCALE

    def test_default_colormap_is_gray(self):
        dc = DisplayController()
        assert dc.colormap is ColormapName.GRAY

    def test_default_vmin_is_none(self):
        dc = DisplayController()
        assert dc.vmin is None

    def test_default_vmax_is_none(self):
        dc = DisplayController()
        assert dc.vmax is None

    def test_default_limits_not_locked(self):
        dc = DisplayController()
        assert dc.limits_locked is False


# ---------------------------------------------------------------------------
# DisplayController — set_data / clear
# ---------------------------------------------------------------------------

class TestDisplayControllerData:
    def test_set_data_2d(self):
        dc = DisplayController()
        data = _make_data(64, 64)
        dc.set_data(data)   # should not raise

    def test_set_data_resets_limits(self):
        dc = DisplayController()
        data = _make_data(32, 32)
        dc.set_data(data)
        dc.set_limits(10.0, 200.0)
        # load fresh data → limits should be cleared
        dc.set_data(_make_data(32, 32, seed=99))
        assert dc.vmin is None
        assert dc.vmax is None
        assert dc.limits_locked is False

    def test_set_data_non_2d_raises(self):
        dc = DisplayController()
        bad = np.ones((4, 4, 4), dtype=np.float32)
        with pytest.raises(ValueError, match="2-D"):
            dc.set_data(bad)

    def test_set_data_1d_raises(self):
        dc = DisplayController()
        with pytest.raises(ValueError, match="2-D"):
            dc.set_data(np.arange(10, dtype=np.float32))

    def test_clear_removes_data(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.clear()
        assert dc.vmin is None
        assert dc.vmax is None

    def test_render_after_clear_returns_tiny_array(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.clear()
        out = dc.render()
        assert out.shape == (1, 1, 4)


# ---------------------------------------------------------------------------
# DisplayController — scaling setter
# ---------------------------------------------------------------------------

class TestDisplayControllerScaling:
    def test_set_scaling_by_enum(self):
        dc = DisplayController()
        dc.set_scaling(ScalingMode.LOG)
        assert dc.scaling is ScalingMode.LOG

    def test_set_scaling_by_label_string(self):
        dc = DisplayController()
        dc.set_scaling("MinMax")
        assert dc.scaling is ScalingMode.MINMAX

    def test_set_scaling_invalidates_cache(self):
        dc = DisplayController()
        data = _make_data()
        dc.set_data(data)
        first = dc.render()
        dc.set_scaling(ScalingMode.LINEAR)
        # After changing scaling the dirty flag should be set,
        # so a second render() should run (not just return the old cache).
        second = dc.render()
        # Both renders should have the same shape / dtype even if values differ.
        assert first.shape == second.shape
        assert second.dtype == np.uint8

    def test_set_scaling_same_value_no_error(self):
        dc = DisplayController()
        dc.set_scaling(ScalingMode.ZSCALE)
        dc.set_scaling(ScalingMode.ZSCALE)   # idempotent — should not raise
        assert dc.scaling is ScalingMode.ZSCALE


# ---------------------------------------------------------------------------
# DisplayController — colormap setter
# ---------------------------------------------------------------------------

class TestDisplayControllerColormap:
    def test_set_colormap_by_enum(self):
        dc = DisplayController()
        dc.set_colormap(ColormapName.VIRIDIS)
        assert dc.colormap is ColormapName.VIRIDIS

    def test_set_colormap_by_label_string(self):
        dc = DisplayController()
        dc.set_colormap("Heat")
        assert dc.colormap is ColormapName.HEAT

    def test_set_colormap_same_value_no_error(self):
        dc = DisplayController()
        dc.set_colormap(ColormapName.GRAY)   # default → same
        assert dc.colormap is ColormapName.GRAY


# ---------------------------------------------------------------------------
# DisplayController — manual limits
# ---------------------------------------------------------------------------

class TestDisplayControllerLimits:
    def test_set_limits_locks(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.set_limits(50.0, 150.0)
        assert dc.limits_locked is True
        assert dc.vmin == pytest.approx(50.0)
        assert dc.vmax == pytest.approx(150.0)

    def test_set_limits_bad_order_raises(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        with pytest.raises(ValueError, match="vmin"):
            dc.set_limits(200.0, 100.0)   # vmin >= vmax

    def test_set_limits_equal_raises(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        with pytest.raises(ValueError, match="vmin"):
            dc.set_limits(100.0, 100.0)

    def test_reset_limits_unlocks(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.set_limits(50.0, 150.0)
        dc.reset_limits()
        assert dc.limits_locked is False
        assert dc.vmin is None
        assert dc.vmax is None

    def test_locked_limits_survive_scaling_change(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.set_limits(10.0, 300.0)
        dc.set_scaling(ScalingMode.LINEAR)
        # Locked limits should not be reset by a scaling change
        assert dc.limits_locked is True
        assert dc.vmin == pytest.approx(10.0)
        assert dc.vmax == pytest.approx(300.0)


# ---------------------------------------------------------------------------
# DisplayController — compute_limits
# ---------------------------------------------------------------------------

class TestDisplayControllerComputeLimits:
    def test_compute_limits_no_data_returns_zero_one(self):
        dc = DisplayController()
        vmin, vmax = dc.compute_limits()
        assert vmin == 0.0
        assert vmax == 1.0

    def test_compute_limits_returns_two_floats(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        vmin, vmax = dc.compute_limits()
        assert isinstance(vmin, float)
        assert isinstance(vmax, float)

    def test_compute_limits_vmin_lt_vmax(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        vmin, vmax = dc.compute_limits()
        assert vmin < vmax

    def test_compute_limits_minmax_uses_full_range(self):
        dc = DisplayController()
        data = _make_data()
        dc.set_data(data)
        dc.set_scaling(ScalingMode.MINMAX)
        finite = data[np.isfinite(data)]
        vmin, vmax = dc.compute_limits()
        assert vmin == pytest.approx(float(finite.min()), rel=1e-5)
        assert vmax == pytest.approx(float(finite.max()), rel=1e-5)

    def test_compute_limits_caches_result(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        v1 = dc.compute_limits()
        v2 = dc.compute_limits()
        assert v1 == v2

    def test_compute_limits_all_nan_returns_zero_one(self):
        dc = DisplayController()
        data = np.full((16, 16), np.nan, dtype=np.float32)
        dc.set_data(data)
        vmin, vmax = dc.compute_limits()
        assert vmin == 0.0
        assert vmax == 1.0

    def test_compute_limits_respects_manual_override(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        dc.set_limits(42.0, 142.0)
        vmin, vmax = dc.compute_limits()
        assert vmin == pytest.approx(42.0)
        assert vmax == pytest.approx(142.0)


# ---------------------------------------------------------------------------
# DisplayController — render
# ---------------------------------------------------------------------------

class TestDisplayControllerRender:
    def test_render_returns_uint8_rgba(self):
        dc = DisplayController()
        dc.set_data(_make_data(32, 48))
        out = dc.render()
        assert out.dtype == np.uint8
        assert out.ndim == 3
        assert out.shape[2] == 4   # RGBA

    def test_render_shape_matches_data(self):
        nrows, ncols = 37, 53
        dc = DisplayController()
        dc.set_data(_make_data(nrows, ncols))
        out = dc.render()
        assert out.shape == (nrows, ncols, 4)

    def test_render_no_data_returns_1x1(self):
        dc = DisplayController()
        out = dc.render()
        assert out.shape == (1, 1, 4)

    def test_render_alpha_channel_fully_opaque(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        out = dc.render()
        # The base image (no mask) should have fully opaque alpha.
        assert np.all(out[..., 3] == 255)

    def test_render_cache_is_reused(self):
        dc = DisplayController()
        dc.set_data(_make_data(seed=5))
        first = dc.render()
        second = dc.render()
        # Same object identity — render returned the cached array.
        assert first is second

    def test_render_cache_invalidated_by_set_data(self):
        dc = DisplayController()
        dc.set_data(_make_data(seed=1))
        first = dc.render()
        dc.set_data(_make_data(seed=2))
        second = dc.render()
        # Different data → cache should have been invalidated.
        assert first is not second

    def test_render_cache_invalidated_by_set_scaling(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        first = dc.render()
        dc.set_scaling(ScalingMode.MINMAX)
        second = dc.render()
        assert first is not second

    def test_render_cache_invalidated_by_set_colormap(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        first = dc.render()
        dc.set_colormap(ColormapName.HEAT)
        second = dc.render()
        assert first is not second

    def test_render_cache_invalidated_by_set_limits(self):
        dc = DisplayController()
        dc.set_data(_make_data())
        first = dc.render()
        dc.set_limits(50.0, 200.0)
        second = dc.render()
        assert first is not second

    def test_render_integer_data(self):
        """render() should handle integer dtype arrays without error."""
        dc = DisplayController()
        data = np.arange(64 * 64, dtype=np.int32).reshape(64, 64)
        dc.set_data(data)
        out = dc.render()
        assert out.dtype == np.uint8
        assert out.shape == (64, 64, 4)

    def test_render_constant_data_no_crash(self):
        """Constant arrays (zero variance) must not crash the renderer."""
        dc = DisplayController()
        data = np.full((32, 32), 500.0, dtype=np.float32)
        dc.set_data(data)
        out = dc.render()   # should not raise
        assert out.shape == (32, 32, 4)
