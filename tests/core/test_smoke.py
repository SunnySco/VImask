"""Smoke tests — verify that core third-party dependencies are importable."""


def test_numpy_import() -> None:
    """numpy must be importable and report a sane version."""
    import numpy as np  # noqa: PLC0415

    assert hasattr(np, "__version__"), "numpy should expose __version__"
    major = int(np.__version__.split(".")[0])
    assert major >= 1, f"numpy major version should be >= 1, got {np.__version__}"


def test_astropy_import() -> None:
    """astropy must be importable."""
    import astropy  # noqa: PLC0415

    assert hasattr(astropy, "__version__")


def test_pyside6_import() -> None:
    """PySide6 core module must be importable."""
    from PySide6 import QtCore  # noqa: PLC0415

    assert hasattr(QtCore, "qVersion")
