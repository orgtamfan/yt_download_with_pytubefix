"""History page displaying persisted download records from SQLite."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.database.models import DownloadRecord
from src.services.history_service import HistoryService


class HistoryPage(QWidget):
    """Displays persistent download history with file/folder shortcuts and cleanup."""

    def __init__(self, history_service: HistoryService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._history_service = history_service
        self._records: list[DownloadRecord] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        header = QLabel("History")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        top_row.addWidget(header)
        top_row.addStretch(1)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        open_file_btn = QPushButton("Open File")
        open_file_btn.clicked.connect(self._open_selected_file)
        open_folder_btn = QPushButton("Open Folder")
        open_folder_btn.clicked.connect(self._open_selected_folder)
        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_selected)
        clear_btn = QPushButton("Clear History")
        clear_btn.setObjectName("DangerButton")
        clear_btn.clicked.connect(self._clear_history)

        for btn in (refresh_btn, open_file_btn, open_folder_btn, remove_btn, clear_btn):
            top_row.addWidget(btn)
        layout.addLayout(top_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Title", "Format", "Quality", "Status", "Date", "File Path"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.refresh()

    def refresh(self) -> None:
        """Reload records from SQLite and repopulate the table."""
        self._records = self._history_service.list_history()
        self.table.setRowCount(0)
        for record in self._records:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                record.title,
                record.format.upper(),
                record.quality,
                record.status,
                record.created_at,
                record.file_path,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, record.id)
                self.table.setItem(row, col, item)

    def _selected_record(self) -> DownloadRecord | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._records):
            return None
        return self._records[row]

    def _open_selected_file(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        path = Path(record.file_path)
        if not record.file_path or not path.exists():
            QMessageBox.warning(self, "File Not Found", "The downloaded file no longer exists on disk.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_selected_folder(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        folder = Path(record.file_path).parent if record.file_path else None
        if not folder or not folder.exists():
            QMessageBox.warning(self, "Folder Not Found", "The containing folder does not exist.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _remove_selected(self) -> None:
        record = self._selected_record()
        if record is None or record.id is None:
            return
        self._history_service.delete_record(record.id)
        self.refresh()

    def _clear_history(self) -> None:
        if not self._records:
            return
        reply = QMessageBox.question(
            self,
            "Clear History",
            "Remove all download history records? Downloaded files on disk will not be deleted.",
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._history_service.clear_history()
            self.refresh()
