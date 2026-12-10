"""Downloads page displaying active, queued, completed, and failed tasks."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.downloader import DownloadProgress, DownloadResult, DownloadStatus
from src.workers.download_worker import DownloadTask


def _format_speed(speed_bps: float | None) -> str:
    if not speed_bps or speed_bps <= 0:
        return "-"
    if speed_bps >= 1024 * 1024:
        return f"{speed_bps / (1024 * 1024):.1f} MB/s"
    return f"{speed_bps / 1024:.0f} KB/s"


class DownloadsPage(QWidget):
    """Displays download queue with progress bars, cancel, retry, and folder actions."""

    cancel_requested = Signal(str)
    retry_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._row_by_task: dict[str, int] = {}
        self._file_by_task: dict[str, Path] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        header = QLabel("Downloads")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(header)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Title / URL", "Format", "Progress", "Speed", "Status", "Actions"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 170)
        self.table.setColumnWidth(5, 190)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

    def add_task(self, task: DownloadTask) -> None:
        """Append a newly queued DownloadTask row."""
        row = self.table.rowCount()
        self.table.insertRow(row)
        self._row_by_task[task.task_id] = row

        self.table.setItem(row, 0, QTableWidgetItem(task.request.url))
        self.table.setItem(
            row,
            1,
            QTableWidgetItem(f"{task.request.output_format.upper()} ({task.request.quality})"),
        )

        progress_bar = QProgressBar()
        progress_bar.setRange(0, 100)
        progress_bar.setValue(0)
        self.table.setCellWidget(row, 2, progress_bar)
        self.table.setItem(row, 3, QTableWidgetItem("-"))
        self.table.setItem(row, 4, QTableWidgetItem(task.status.value))
        self._set_actions(row, task.task_id, task.status)

    def update_progress(self, task_id: str, progress: DownloadProgress) -> None:
        """Update progress bar, speed, and status for a running task."""
        row = self._row_by_task.get(task_id)
        if row is None:
            return

        bar = self.table.cellWidget(row, 2)
        if isinstance(bar, QProgressBar):
            bar.setValue(int(progress.percentage))
        self.table.setItem(row, 3, QTableWidgetItem(_format_speed(progress.speed_bps)))
        self.table.setItem(row, 4, QTableWidgetItem(progress.status.value))

    def mark_finished(self, task_id: str, result: DownloadResult) -> None:
        """Update row title, status, and available actions when a task finishes."""
        row = self._row_by_task.get(task_id)
        if row is None:
            return

        if result.title:
            self.table.setItem(row, 0, QTableWidgetItem(result.title))

        bar = self.table.cellWidget(row, 2)
        if isinstance(bar, QProgressBar):
            bar.setValue(100 if result.status == DownloadStatus.COMPLETED else 0)

        status_text = result.status.value
        if result.error_message and result.status == DownloadStatus.FAILED:
            status_text = f"{result.status.value}: {result.error_message}"
        status_item = QTableWidgetItem(status_text)
        status_item.setToolTip(result.error_message or "")
        self.table.setItem(row, 4, status_item)

        if result.file_path is not None:
            self._file_by_task[task_id] = result.file_path
        self._set_actions(row, task_id, result.status)

    def _set_actions(self, row: int, task_id: str, status: DownloadStatus) -> None:
        container = QWidget()
        btn_layout = QHBoxLayout(container)
        btn_layout.setContentsMargins(4, 2, 4, 2)
        btn_layout.setSpacing(6)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if status in {DownloadStatus.PENDING, DownloadStatus.PREPARING, DownloadStatus.DOWNLOADING}:
            cancel_btn = QPushButton("Cancel")
            cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(task_id))
            btn_layout.addWidget(cancel_btn)
        elif status in {DownloadStatus.FAILED, DownloadStatus.CANCELLED}:
            retry_btn = QPushButton("Retry")
            retry_btn.clicked.connect(lambda: self.retry_requested.emit(task_id))
            btn_layout.addWidget(retry_btn)
        elif status == DownloadStatus.COMPLETED:
            open_btn = QPushButton("Open Folder")
            open_btn.clicked.connect(lambda: self._open_folder(task_id))
            btn_layout.addWidget(open_btn)

        self.table.setCellWidget(row, 5, container)

    def _open_folder(self, task_id: str) -> None:
        file_path = self._file_by_task.get(task_id)
        if file_path and file_path.parent.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(file_path.parent)))
