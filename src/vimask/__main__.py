"""
vimask.__main__
~~~~~~~~~~~~~~~
Application entry point.  Run with:

    python -m vimask
    # or, after installation:
    vimask
"""

from __future__ import annotations

import sys


def main() -> None:
    """Create the QApplication, show the MainWindow, and start the event loop."""
    # Must be imported here (after QApplication exists) on some platforms.
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt

    # Hi-DPI support (PySide6 >= 6.6 enables it by default, but be explicit).
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("VIMask")
    app.setApplicationVersion("0.1.0")
    app.setOrganizationName("VIMask")
    app.setOrganizationDomain("vimask.local")

    # Import here so Qt is initialised before any Qt-dependent code runs.
    from vimask.main_window import MainWindow

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
