"""
vimask.core.colormaps
---------------------
Colormap registry for VIMask image display.

Provides a small set of named colormaps suitable for astronomical imaging,
each expressed as a pyqtgraph-compatible lookup table (LUT) — a (256, 3)
uint8 NumPy array mapping intensity values 0–255 to RGB colours.

Available colormaps
-------------------
gray        – perceptually uniform greyscale  (default)
heat        – black → red → orange → yellow → white  (IRAF-style)
cool        – cyan → magenta
rainbow     – blue → cyan → green → yellow → red
viridis     – matplotlib "viridis" approximation (perceptually uniform)

Usage
-----
    from vimask.core.colormaps import ColormapRegistry

    lut = ColormapRegistry.get_lut("heat")   # ndarray shape (256, 3) uint8
    names = ColormapRegistry.names()          # ['gray', 'heat', ...]
"""

from __future__ import annotations

import numpy as np


# ---------------------------------------------------------------------------
# Low-level LUT builders
# ---------------------------------------------------------------------------

def _linear_lut(
    start: tuple[int, int, int],
    end: tuple[int, int, int],
    n: int = 256,
) -> np.ndarray:
    """Return an (n, 3) uint8 LUT linearly interpolated between two RGB colours."""
    lut = np.zeros((n, 3), dtype=np.uint8)
    for ch in range(3):
        lut[:, ch] = np.linspace(start[ch], end[ch], n, dtype=np.float32).astype(np.uint8)
    return lut


def _make_gray(n: int = 256) -> np.ndarray:
    """Greyscale: black → white."""
    ramp = np.arange(n, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


def _make_heat(n: int = 256) -> np.ndarray:
    """
    Heat / fire colormap:
      0–84   black → dark red
      85–169 dark red → orange/yellow
      170–255 orange → white

    Approximates the classic IRAF / DS9 "heat" stretch.
    """
    lut = np.zeros((n, 3), dtype=np.uint8)
    idx = np.arange(n, dtype=np.float32)

    # Red channel: 0 → 255 over full range
    lut[:, 0] = np.clip(idx * (255.0 / (n - 1)), 0, 255).astype(np.uint8)

    # Green channel: 0 up to ~170, then rises steeply to 255
    green = np.where(idx < n * (2 / 3), idx * 1.5, 255.0)
    lut[:, 1] = np.clip(green, 0, 255).astype(np.uint8)

    # Blue channel: stays near zero until the final third, then rises to 255
    blue = np.where(idx < n * (2 / 3), 0.0, (idx - n * (2 / 3)) * 3.0)
    lut[:, 2] = np.clip(blue, 0, 255).astype(np.uint8)

    return lut


def _make_cool(n: int = 256) -> np.ndarray:
    """
    Cool colormap: cyan (0, 255, 255) → magenta (255, 0, 255).
    Matches matplotlib's "cool".
    """
    lut = np.zeros((n, 3), dtype=np.uint8)
    idx = np.linspace(0.0, 1.0, n, dtype=np.float32)

    lut[:, 0] = (idx * 255).astype(np.uint8)             # R: 0 → 255
    lut[:, 1] = ((1.0 - idx) * 255).astype(np.uint8)     # G: 255 → 0
    lut[:, 2] = np.full(n, 255, dtype=np.uint8)           # B: always 255

    return lut


def _make_rainbow(n: int = 256) -> np.ndarray:
    """
    Rainbow colormap cycling through HSV hues from blue (240°) to red (0°).
    Uses a simple piecewise HSV→RGB conversion for the six hue segments.
    """
    lut = np.zeros((n, 3), dtype=np.float32)
    hue = np.linspace(240.0, 0.0, n, dtype=np.float32)   # blue → red

    for i, h in enumerate(hue):
        h_norm = h / 60.0
        hi = int(h_norm) % 6
        f = h_norm - int(h_norm)
        # S=1, V=1 → simplified HSV
        p, q, t = 0.0, 1.0 - f, f
        if hi == 0:
            r, g, b = 1.0, t, p
        elif hi == 1:
            r, g, b = q, 1.0, p
        elif hi == 2:
            r, g, b = p, 1.0, t
        elif hi == 3:
            r, g, b = p, q, 1.0
        elif hi == 4:
            r, g, b = t, p, 1.0
        else:
            r, g, b = 1.0, p, q
        lut[i] = (r, g, b)

    return (lut * 255).astype(np.uint8)


def _make_viridis(n: int = 256) -> np.ndarray:
    """
    Approximation of matplotlib's "viridis" colormap using control points
    sampled from the official viridis data.

    Control points taken from the matplotlib source at indices
    0, 51, 102, 153, 204, 255  (evenly-spaced RGB, 0–255 scale).
    """
    # Control points: (R, G, B) in 0–255
    _CONTROL = np.array(
        [
            [68,   1,  84],   #   0  — deep purple
            [59,  82, 139],   #  51  — blue-purple
            [33, 145, 140],   # 102  — teal
            [94, 201, 98],    # 153  — green
            [253, 231,  37],  # 255  — yellow  (inserted below at 255)
        ],
        dtype=np.float32,
    )
    # x positions (0–255) at which the control points are placed
    _X = np.array([0.0, 64.0, 128.0, 192.0, 255.0], dtype=np.float32)

    idx = np.arange(n, dtype=np.float32) * (255.0 / (n - 1))

    lut = np.zeros((n, 3), dtype=np.uint8)
    for ch in range(3):
        lut[:, ch] = np.clip(
            np.interp(idx, _X, _CONTROL[:, ch]), 0, 255
        ).astype(np.uint8)

    return lut


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

class ColormapRegistry:
    """Central store for named colormaps used by VIMask.

    All LUTs are built once (lazily) and cached for subsequent lookups.

    Supported names (case-insensitive)
    -----------------------------------
    "gray", "heat", "cool", "rainbow", "viridis"
    """

    # Display-friendly ordered list (used for UI combo-box population)
    _ORDERED: list[str] = ["gray", "heat", "cool", "rainbow", "viridis"]

    # Builder functions keyed by canonical (lower-case) name
    _BUILDERS: dict[str, object] = {
        "gray":    _make_gray,
        "heat":    _make_heat,
        "cool":    _make_cool,
        "rainbow": _make_rainbow,
        "viridis": _make_viridis,
    }

    # LUT cache — populated on first access
    _CACHE: dict[str, np.ndarray] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @classmethod
    def names(cls) -> list[str]:
        """Return the ordered list of available colormap names.

        Returns
        -------
        list[str]
            Names in display order (e.g. ``["gray", "heat", ...]``).
        """
        return list(cls._ORDERED)

    @classmethod
    def get_lut(cls, name: str) -> np.ndarray:
        """Return the 256-entry RGB LUT for *name*.

        Parameters
        ----------
        name:
            Colormap name (case-insensitive).  Falls back to ``"gray"`` if
            the name is unrecognised.

        Returns
        -------
        np.ndarray
            Shape ``(256, 3)``, dtype ``uint8``.  Each row maps an intensity
            value 0–255 to an (R, G, B) colour.
        """
        key = name.lower().strip()
        if key not in cls._BUILDERS:
            import warnings
            warnings.warn(
                f"Unknown colormap '{name}'; falling back to 'gray'.",
                UserWarning,
                stacklevel=2,
            )
            key = "gray"

        if key not in cls._CACHE:
            builder = cls._BUILDERS[key]
            cls._CACHE[key] = builder()  # type: ignore[operator]

        return cls._CACHE[key].copy()

    @classmethod
    def get_lut_normalized(cls, name: str) -> np.ndarray:
        """Return the LUT as a float32 array with values in [0.0, 1.0].

        Useful when feeding into matplotlib or pyqtgraph functions that
        expect normalised colour values.

        Parameters
        ----------
        name:
            Colormap name (case-insensitive).

        Returns
        -------
        np.ndarray
            Shape ``(256, 3)``, dtype ``float32``, values in ``[0.0, 1.0]``.
        """
        return cls.get_lut(name).astype(np.float32) / 255.0

    @classmethod
    def clear_cache(cls) -> None:
        """Clear the LUT cache (useful in tests or after custom registration)."""
        cls._CACHE.clear()

    @classmethod
    def register(
        cls,
        name: str,
        lut: np.ndarray,
        *,
        insert_after: str | None = None,
    ) -> None:
        """Register a custom colormap LUT at runtime.

        Parameters
        ----------
        name:
            Name for the colormap (will be lower-cased internally).
        lut:
            Array of shape ``(N, 3)`` with dtype convertible to uint8.
            N is typically 256 but any positive integer is accepted; the
            array is resampled to 256 entries via linear interpolation.
        insert_after:
            If provided, insert *name* in :meth:`names` immediately after
            this existing name.  Otherwise it is appended.

        Raises
        ------
        ValueError
            If *lut* has wrong shape or cannot be converted to uint8.
        """
        key = name.lower().strip()

        if lut.ndim != 2 or lut.shape[1] != 3:
            raise ValueError(
                f"LUT must have shape (N, 3), got {lut.shape}."
            )

        # Resample to 256 if necessary
        if lut.shape[0] != 256:
            src_x = np.linspace(0.0, 255.0, lut.shape[0])
            dst_x = np.arange(256, dtype=np.float32)
            resampled = np.zeros((256, 3), dtype=np.float32)
            for ch in range(3):
                resampled[:, ch] = np.interp(dst_x, src_x, lut[:, ch].astype(np.float32))
            lut_256 = np.clip(resampled, 0, 255).astype(np.uint8)
        else:
            lut_256 = np.asarray(lut, dtype=np.uint8)

        # Store builder as a lambda that returns a copy of the provided LUT
        lut_stored = lut_256.copy()
        cls._BUILDERS[key] = lambda _lut=lut_stored: _lut.copy()

        # Evict old cached entry if present
        cls._CACHE.pop(key, None)

        # Update ordered list
        if key not in cls._ORDERED:
            if insert_after is not None:
                try:
                    pos = cls._ORDERED.index(insert_after.lower()) + 1
                except ValueError:
                    pos = len(cls._ORDERED)
                cls._ORDERED.insert(pos, key)
            else:
                cls._ORDERED.append(key)


# ---------------------------------------------------------------------------
# Module-level convenience alias
# ---------------------------------------------------------------------------

#: Convenience alias for ``ColormapRegistry.get_lut``.
get_lut = ColormapRegistry.get_lut
