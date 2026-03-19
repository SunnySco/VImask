"""
vimask.dialogs.extension_selector
----------------------------------
Dialog for selecting a FITS image extension (HDU) when a file contains
more than one candidate 2-D image HDU.

Usage
-----
    extensions = FITSLoader.list_extensions(path)
    ext_index  = ExtensionSelectorDialog.pick(extensions, parent=self)
    if ext_index is None:
        return  # user cancelled
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class ExtensionSelectorDialog(QDialog):
    """Modal dialog that lets the user pick one 2-D image HDU from a FITS file.

    Parameters
    ----------
    extensions:
        List of dicts as returned by :meth:`FITSLoader.list_extensions`.
        Each dict must contain the keys ``index``, ``name``, ``type``,
        and ``shape``.
    parent:
        Optional parent widget.
    """

    # Column layout
    _COLUMNS = ("Index", "Name", "Type", "Shape")

    def __init__(
        self,
        extensions: list[dict],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        self._extensions = extensions
        self._selected_index: int | None = None

        self.setWindowTitle("Select FITS Extension")
        self.setMinimumWidth(480)
        self.setMinimumHeight(280)
        self.setModal(True)

        self._build_ui()

        # Pre-select the first row so the user can hit Enter immediately.
        if self._table.rowCount() > 0:
            self._table.selectRow(0)
            self._sync_ok_button()

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    @classmethod
    def pick(
        cls,
        extensions: list[dict],
        parent: Optional[QWidget] = None,
    ) -> int | None:
        """Convenience factory that handles the single-extension fast-path.

        If *extensions* contains exactly one entry the dialog is **not** shown
        and its ``index`` value is returned directly.  If *extensions* is
        empty, ``None`` is returned.  Otherwise the dialog is presented and
        the user's choice (or ``None`` on Cancel) is returned.

        Parameters
        ----------
        extensions:
            As returned by :meth:`FITSLoader.list_extensions`.
        parent:
            Optional parent widget.

        Returns
        -------
        int | None
            The chosen HDU index, or ``None`` if the user cancelled / the list
            was empty.
        """
        if not extensions:
            return None

        if len(extensions) == 1:
            return int(extensions[0]["index"])

        dlg = cls(extensions, parent=parent)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.selected_extension()
        return None

    def selected_extension(self) -> int | None:
        """Return the HDU index chosen by the user, or ``None``."""
        return self._selected_index

    # ------------------------------------------------------------------
    # Private — UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # ---- Instruction label ----------------------------------------
        info = QLabel(
            "This FITS file contains multiple image extensions.\n"
            "Select the extension you want to open:"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        # ---- Table -------------------------------------------------------
        self._table = QTableWidget(
            len(self._extensions),
            len(self._COLUMNS),
            parent=self,
        )
        self._table.setHorizontalHeaderLabels(list(self._COLUMNS))
        self._table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setSortingEnabled(False)

        # Monospaced font for numeric/shape cells
        mono = QFont("Monospace")
        mono.setStyleHint(QFont.StyleHint.TypeWriter)

        for row, ext in enumerate(self._extensions):
            idx_item = QTableWidgetItem(str(ext["index"]))
            idx_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            idx_item.setFont(mono)

            name_item = QTableWidgetItem(str(ext.get("name", "")))

            type_item = QTableWidgetItem(str(ext.get("type", "")))

            shape = ext.get("shape", ())
            shape_str = " × ".join(str(s) for s in shape) if shape else ""
            shape_item = QTableWidgetItem(shape_str)
            shape_item.setFont(mono)
            shape_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )

            self._table.setItem(row, 0, idx_item)
            self._table.setItem(row, 1, name_item)
            self._table.setItem(row, 2, type_item)
            self._table.setItem(row, 3, shape_item)

        # Stretch Name and Type; fixed widths for Index and Shape
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        # Connect double-click to accept immediately
        self._table.doubleClicked.connect(self._on_double_click)
        self._table.itemSelectionChanged.connect(self._sync_ok_button)

        layout.addWidget(self._table)

        # ---- Button box --------------------------------------------------
        self._button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )

        self._ok_button: QPushButton = self._button_box.button(
            QDialogButtonBox.StandardButton.Ok
        )
        self._ok_button.setEnabled(False)

        self._button_box.accepted.connect(self._on_accept)
        self._button_box.rejected.connect(self.reject)

        layout.addWidget(self._button_box)

    # ------------------------------------------------------------------
    # Private — slots / callbacks
    # ------------------------------------------------------------------

    def _sync_ok_button(self) -> None:
        """Enable OK only when a row is selected."""
        has_selection = bool(self._table.selectedItems())
        self._ok_button.setEnabled(has_selection)

    def _current_hdu_index(self) -> int | None:
        """Return the HDU index of the currently selected table row, or None."""
        selected = self._table.selectedItems()
        if not selected:
            return None
        row = self._table.currentRow()
        if row < 0 or row >= len(self._extensions):
            return None
        return int(self._extensions[row]["index"])

    def _on_accept(self) -> None:
        self._selected_index = self._current_hdu_index()
        self.accept()

    def _on_double_click(self) -> None:
        """Double-clicking a row immediately confirms the selection."""
        idx = self._current_hdu_index()
        if idx is not None:
            self._selected_index = idx
            self.accept()
