"""
vimask.core.display_controller
--------------------------------
DisplayController – translates raw FITS pixel data into a normalised
uint8 / float32 array suitable for rendering by the image canvas.

Responsibilities
----------------
* Apply intensity-scaling algorithms (ZScale, Linear, Log, √, x², MinMax)
* Map the scaled data through a chosen colormap to produce an RGBA image
* Cache computed limits so repeated redraws are cheap
* Expose vmin / vmax for the ContrastPanel to display
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Optional

import numpy as np


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class ScalingMode(str, Enum):
    """Supported intensity-scaling / stretch algorithms."""

    LINEAR   = "linear"
    LOG      = "log"
    SQRT     = "sqrt"          # Square Root
    SQUARED  = "squared"
    ZSCALE   = "zscale"
    MINMAX   = "minmax"

    @classmethod
    def from_label(cls, label: str) -> "ScalingMode":
        """
        Convert a human-readable toolbar/menu label to a ``ScalingMode``.

        Accepted label strings (case-insensitive):
            "Linear", "Log", "Square Root", "Squared", "ZScale", "MinMax"

        Raises
        ------
        ValueError
            If *label* does not map to any known mode.
        """
        _map: dict[str, ScalingMode] = {
            "linear":      cls.LINEAR,
            "log":         cls.LOG,
            "square root": cls.SQRT,
            "sqrt":        cls.SQRT,
            "squared":     cls.SQUARED,
            "zscale":      cls.ZSCALE,
            "minmax":      cls.MINMAX,
        }
        key = label.strip().lower()
        if key not in _map:
            raise ValueError(
                f"Unknown scaling label {label!r}.  "
                f"Valid options: {sorted(_map.keys())}"
            )
        return _map[key]


class ColormapName(str, Enum):
    """Supported colormaps."""

    GRAY     = "gray"
    HEAT     = "heat"
    COOL     = "cool"
    RAINBOW  = "rainbow"
    VIRIDIS  = "viridis"

    @classmethod
    def from_label(cls, label: str) -> "ColormapName":
        """
        Convert a human-readable label to a ``ColormapName``.

        Accepted label strings (case-insensitive):
            "Gray", "Heat", "Cool", "Rainbow", "Viridis"

        Raises
        ------
        ValueError
            If *label* does not map to any known colormap.
        """
        _map: dict[str, ColormapName] = {
            "gray":    cls.GRAY,
            "heat":    cls.HEAT,
            "cool":    cls.COOL,
            "rainbow": cls.RAINBOW,
            "viridis": cls.VIRIDIS,
        }
        key = label.strip().lower()
        if key not in _map:
            raise ValueError(
                f"Unknown colormap label {label!r}.  "
                f"Valid options: {sorted(_map.keys())}"
            )
        return _map[key]


# ---------------------------------------------------------------------------
# DisplayController
# ---------------------------------------------------------------------------

class DisplayController:
    """
    Converts raw FITS data arrays into display-ready RGBA images.

    Typical usage
    -------------
    ::

        dc = DisplayController()
        dc.set_data(fits_data.data)
        dc.set_scaling(ScalingMode.ZSCALE)
        dc.set_colormap(ColormapName.GRAY)
        rgba = dc.render()          # np.ndarray shape (H, W, 4) uint8

    All setters invalidate the cached render; ``render()`` recomputes only
    when the cache is stale.
    """

    # Default settings — match menu / toolbar defaults
    _DEFAULT_SCALING  = ScalingMode.ZSCALE
    _DEFAULT_COLORMAP = ColormapName.GRAY

    def __init__(self) -> None:
        # Raw input data
        self._data: Optional[np.ndarray] = None          # 2-D, any dtype

        # User-controlled settings
        self._scaling:  ScalingMode  = self._DEFAULT_SCALING
        self._colormap: ColormapName = self._DEFAULT_COLORMAP

        # Computed / overridden display limits
        self._vmin: Optional[float] = None
        self._vmax: Optional[float] = None
        self._limits_locked: bool   = False   # True = manual override active

        # Render cache
        self._dirty: bool = True
        self._cached_rgba: Optional[np.ndarray] = None  # (H, W, 4) uint8

    # ------------------------------------------------------------------
    # Data input
    # ------------------------------------------------------------------

    def set_data(self, data: np.ndarray) -> None:
        """
        Provide a new 2-D image array to the controller.

        Parameters
        ----------
        data:
            2-D NumPy array of any numeric dtype.  A view (not a copy) is
            stored internally; the caller should not mutate *data* while the
            controller is in use.

        Raises
        ------
        ValueError
            If *data* is not a 2-D array.
        """
        if data.ndim != 2:
            raise ValueError(
                f"DisplayController expects a 2-D array; got shape {data.shape}."
            )
        self._data = data
        self._vmin = None
        self._vmax = None
        self._limits_locked = False
        self._invalidate()

    def clear(self) -> None:
        """Remove the current data and cached render."""
        self._data  = None
        self._vmin  = None
        self._vmax  = None
        self._limits_locked = False
        self._cached_rgba   = None
        self._dirty = True

    # ------------------------------------------------------------------
    # Scaling mode
    # ------------------------------------------------------------------

    def set_scaling(self, mode: ScalingMode | str) -> None:
        """
        Set the intensity-scaling algorithm.

        Parameters
        ----------
        mode:
            A :class:`ScalingMode` instance, or a label string accepted by
            :meth:`ScalingMode.from_label`.
        """
        if isinstance(mode, str):
            mode = ScalingMode.from_label(mode)
        if mode is not self._scaling:
            self._scaling = mode
            # Reset auto-computed limits when mode changes
            if not self._limits_locked:
                self._vmin = None
                self._vmax = None
            self._invalidate()

    @property
    def scaling(self) -> ScalingMode:
        """Currently active scaling mode."""
        return self._scaling

    # ------------------------------------------------------------------
    # Colormap
    # ------------------------------------------------------------------

    def set_colormap(self, colormap: ColormapName | str) -> None:
        """
        Set the display colormap.

        Parameters
        ----------
        colormap:
            A :class:`ColormapName` instance, or a label string accepted by
            :meth:`ColormapName.from_label`.
        """
        if isinstance(colormap, str):
            colormap = ColormapName.from_label(colormap)
        if colormap is not self._colormap:
            self._colormap = colormap
            self._invalidate()

    @property
    def colormap(self) -> ColormapName:
        """Currently active colormap."""
        return self._colormap

    # ------------------------------------------------------------------
    # Display limits (vmin / vmax)
    # ------------------------------------------------------------------

    def set_limits(self, vmin: float, vmax: float) -> None:
        """
        Manually override the display limits (black / white points).

        Calling this method locks the limits so that a subsequent call to
        :meth:`set_scaling` does **not** reset them.  Call
        :meth:`reset_limits` to return to automatic computation.

        Parameters
        ----------
        vmin:
            Minimum display value (black point).
        vmax:
            Maximum display value (white point).

        Raises
        ------
        ValueError
            If *vmin* >= *vmax*.
        """
        if vmin >= vmax:
            raise ValueError(
                f"vmin ({vmin!r}) must be strictly less than vmax ({vmax!r})."
            )
        self._vmin = float(vmin)
        self._vmax = float(vmax)
        self._limits_locked = True
        self._invalidate()

    def reset_limits(self) -> None:
        """
        Clear any manual limit override and revert to automatic computation.

        The limits will be recomputed from the data on the next call to
        :meth:`render` or :meth:`compute_limits`.
        """
        self._vmin = None
        self._vmax = None
        self._limits_locked = False
        self._invalidate()

    @property
    def vmin(self) -> Optional[float]:
        """
        Current lower display limit, or *None* if not yet computed.
        """
        return self._vmin

    @property
    def vmax(self) -> Optional[float]:
        """
        Current upper display limit, or *None* if not yet computed.
        """
        return self._vmax

    @property
    def limits_locked(self) -> bool:
        """
        *True* when manual limits are active; *False* for auto-scaling.
        """
        return self._limits_locked

    # ------------------------------------------------------------------
    # Limit computation
    # ------------------------------------------------------------------

    def compute_limits(self) -> tuple[float, float]:
        """
        Compute and return (vmin, vmax) from the current data and scaling mode.

        The computed values are cached in ``self._vmin`` / ``self._vmax``
        unless manual limits are locked.  If no data is set, returns (0, 1).

        Returns
        -------
        (vmin, vmax)
        """
        if self._data is None:
            return 0.0, 1.0

        if self._limits_locked and self._vmin is not None:
            return float(self._vmin), float(self._vmax)  # type: ignore[arg-type]

        vmin, vmax = self._auto_limits(self._data, self._scaling)

        self._vmin = vmin
        self._vmax = vmax
        return vmin, vmax

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def render(self) -> np.ndarray:
        """
        Return the display-ready RGBA image as a ``uint8`` array of shape
        ``(H, W, 4)``.

        The result is cached; subsequent calls return the same array unless
        something has changed (data, scaling, colormap, or limits).

        Returns
        -------
        np.ndarray
            Shape ``(H, W, 4)``, dtype ``uint8``, channel order RGBA.
            Returns a 1×1 transparent pixel when no data is loaded.
        """
        if self._data is None:
            return np.zeros((1, 1, 4), dtype=np.uint8)

        if not self._dirty and self._cached_rgba is not None:
            return self._cached_rgba

        # Ensure limits are computed
        vmin, vmax = self.compute_limits()

        # Apply the selected scaling algorithm → float32 in [0, 1]
        scaled = self._apply_scaling(self._data, self._scaling, vmin, vmax)

        # Apply colormap LUT → RGBA uint8
        rgba = self._apply_colormap(scaled, self._colormap)

        self._cached_rgba = rgba
        self._dirty = False
        return rgba

    # ------------------------------------------------------------------
    # Private — limit computation
    # ------------------------------------------------------------------

    @staticmethod
    def _auto_limits(
        data: np.ndarray,
        mode: ScalingMode,
    ) -> tuple[float, float]:
        """
        Compute display limits for *data* according to *mode*.

        For ZScale the astropy ZScaleInterval is used; for MinMax the
        full data range; for all other modes a 0.5–99.5 percentile clip.
        """
        finite = data[np.isfinite(data)]
        if finite.size == 0:
            return 0.0, 1.0

        if mode is ScalingMode.MINMAX:
            vmin = float(finite.min())
            vmax = float(finite.max())
        elif mode is ScalingMode.ZSCALE:
            try:
                from astropy.visualization import ZScaleInterval
                zs = ZScaleInterval()
                vmin, vmax = zs.get_limits(finite)
                vmin, vmax = float(vmin), float(vmax)
            except Exception:
                vmin = float(np.percentile(finite, 0.5))
                vmax = float(np.percentile(finite, 99.5))
        else:
            vmin = float(np.percentile(finite, 0.5))
            vmax = float(np.percentile(finite, 99.5))

        if vmin >= vmax:
            vmin = float(finite.min())
            vmax = float(finite.max())
        if vmin >= vmax:
            vmax = vmin + 1.0
        return vmin, vmax

    # ------------------------------------------------------------------
    # Private — scaling algorithms
    # ------------------------------------------------------------------

    @classmethod
    def _apply_scaling(
        cls,
        data: np.ndarray,
        mode: ScalingMode,
        vmin: float,
        vmax: float,
    ) -> np.ndarray:
        """
        Dispatch to the appropriate scaling function.

        Parameters
        ----------
        data:
            Raw 2-D data array.
        mode:
            Selected :class:`ScalingMode`.
        vmin, vmax:
            Pre-computed display limits.

        Returns
        -------
        np.ndarray
            Float32 array with values in [0.0, 1.0].
        """
        if mode is ScalingMode.LINEAR or mode is ScalingMode.ZSCALE:
            return cls._scale_linear(data, vmin, vmax)
        elif mode is ScalingMode.LOG:
            return cls._scale_log(data, vmin, vmax)
        elif mode is ScalingMode.SQRT:
            return cls._scale_sqrt(data, vmin, vmax)
        elif mode is ScalingMode.SQUARED:
            return cls._scale_squared(data, vmin, vmax)
        elif mode is ScalingMode.MINMAX:
            return cls._scale_linear(data, vmin, vmax)
        else:
            return cls._scale_linear(data, vmin, vmax)

    @staticmethod
    def _scale_linear(
        data: np.ndarray,
        vmin: float,
        vmax: float,
    ) -> np.ndarray:
        """Linearly rescale *data* from [vmin, vmax] → [0, 1] (float32)."""
        span = vmax - vmin
        if span == 0.0:
            span = 1.0
        scaled = (data.astype(np.float32) - vmin) / span
        return np.clip(scaled, 0.0, 1.0, out=scaled)

    @staticmethod
    def _scale_log(
        data: np.ndarray,
        vmin: float,
        vmax: float,
    ) -> np.ndarray:
        """
        Log10 stretch: shift data so vmin ≥ 1, apply log10, then normalise.

        An offset is added to ensure all values are strictly positive before
        taking the logarithm, avoiding log(0) / log(negative) issues.
        """
        d = data.astype(np.float32)
        # Shift so the minimum display value maps to 1
        offset = 1.0 - vmin if vmin < 1.0 else 0.0
        d = d + offset
        vmin_s = vmin + offset
        vmax_s = vmax + offset
        # Clamp to positive range before log
        d = np.clip(d, max(vmin_s, 1e-10), vmax_s)
        log_min = np.log10(max(vmin_s, 1e-10))
        log_max = np.log10(max(vmax_s, 1e-10))
        span = log_max - log_min
        if span == 0.0:
            span = 1.0
        result = (np.log10(d) - log_min) / span
        return np.clip(result, 0.0, 1.0, out=result)

    @staticmethod
    def _scale_sqrt(
        data: np.ndarray,
        vmin: float,
        vmax: float,
    ) -> np.ndarray:
        """Square-root stretch: clip to [vmin, vmax], shift to ≥ 0, sqrt, normalise."""
        d = data.astype(np.float32)
        d = np.clip(d, vmin, vmax)
        shift = -vmin if vmin < 0.0 else 0.0
        d = d + shift
        vmax_s = vmax + shift
        d = np.sqrt(d)
        denom = np.sqrt(vmax_s) if vmax_s > 0.0 else 1.0
        if denom == 0.0:
            denom = 1.0
        result = d / denom
        return np.clip(result, 0.0, 1.0, out=result)

    @staticmethod
    def _scale_squared(
        data: np.ndarray,
        vmin: float,
        vmax: float,
    ) -> np.ndarray:
        """Squared stretch: linear normalise first, then square."""
        span = vmax - vmin
        if span == 0.0:
            span = 1.0
        norm = (data.astype(np.float32) - vmin) / span
        norm = np.clip(norm, 0.0, 1.0, out=norm)
        return norm * norm

    # ------------------------------------------------------------------
    # Private — colormap application
    # ------------------------------------------------------------------

    @staticmethod
    def _apply_colormap(
        scaled: np.ndarray,
        colormap: ColormapName,
    ) -> np.ndarray:
        """
        Convert a [0, 1] float32 2-D array to an RGBA uint8 image using *colormap*.

        Parameters
        ----------
        scaled:
            Float32 2-D array in [0, 1].
        colormap:
            Selected :class:`ColormapName`.

        Returns
        -------
        np.ndarray
            Shape ``(H, W, 4)``, dtype ``uint8``.
        """
        from vimask.core.colormaps import ColormapRegistry

        h, w = scaled.shape
        # Index into LUT: 0–255
        indices = (scaled * 255.0).astype(np.uint8)  # (H, W)
        lut = ColormapRegistry.get_lut(colormap.value)  # (256, 3) uint8

        rgba = np.empty((h, w, 4), dtype=np.uint8)
        rgba[..., 0] = lut[indices, 0]
        rgba[..., 1] = lut[indices, 1]
        rgba[..., 2] = lut[indices, 2]
        rgba[..., 3] = 255   # fully opaque
        return rgba

    @staticmethod
    def _to_gray_rgba(scaled: np.ndarray) -> np.ndarray:
        """
        Convert a [0,1] float32 2-D array to an RGBA uint8 array (greyscale).
        Kept for backwards-compatibility with tests that call it directly.
        """
        grey = (scaled * 255.0).astype(np.uint8)
        h, w = grey.shape
        rgba = np.empty((h, w, 4), dtype=np.uint8)
        rgba[..., 0] = grey
        rgba[..., 1] = grey
        rgba[..., 2] = grey
        rgba[..., 3] = 255
        return rgba

    # ------------------------------------------------------------------
    # Private — cache invalidation
    # ------------------------------------------------------------------

    def _invalidate(self) -> None:
        """Mark the render cache as stale."""
        self._dirty = True
        self._cached_rgba = None
