"""Main application window with sidebar navigation and service wiring."""

from __future__ import annotations

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from src.core.downloader import (
    DownloadProgress,
    DownloadRequest,
    DownloadResult,
    DownloadStatus,
)
from src.database.models import AppSettings
from src.services.download_service import DownloadService
from src.services.history_service import HistoryService
from src.services.settings_service import SettingsService
from src.ui.dashboard import DashboardPage
from src.ui.downloads_page import DownloadsPage
from src.ui.history_page import HistoryPage
from src.ui.qt_bridge import DownloadSignalBridge
from src.ui.settings_page import SettingsPage
from src.ui.themes import get_stylesheet


class MainWindow(QMainWindow):
    """Top-level desktop window coordinating pages and background services."""

    def __init__(
        self,
        download_service: DownloadService,
        history_service: HistoryService,
        settings_service: SettingsService,
    ) -> None:
        super().__init__()
        self._download_service = download_service
        self._history_service = history_service
        self._settings_service = settings_service
        self._settings = settings_service.get_settings()

        self._bridge = DownloadSignalBridge(self)
        self._bridge.progress_updated.connect(self._on_progress_updated)
        self._bridge.task_finished.connect(self._on_task_finished)

        self.setWindowTitle("YT Download with PyTubeFix")
        self.resize(1040, 680)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(190)
        self.sidebar.addItems(["Dashboard", "Downloads", "History", "Settings"])

        self.pages = QStackedWidget()
        self.dashboard_page = DashboardPage(self._settings)
        self.downloads_page = DownloadsPage()
        self.history_page = HistoryPage(self._history_service)
        self.settings_page = SettingsPage(self._settings_service)

        self.pages.addWidget(self.dashboard_page)
        self.pages.addWidget(self.downloads_page)
        self.pages.addWidget(self.history_page)
        self.pages.addWidget(self.settings_page)

        self.sidebar.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.sidebar.setCurrentRow(0)

        self.dashboard_page.download_requested.connect(self._start_download)
        self.downloads_page.cancel_requested.connect(self._cancel_download)
        self.downloads_page.retry_requested.connect(self._retry_download)
        self.settings_page.settings_saved.connect(self._apply_settings)

        root_layout.addWidget(self.sidebar)
        root_layout.addWidget(self.pages, stretch=1)
        self.setCentralWidget(root)

        self._apply_theme(self._settings.theme)

    def _apply_theme(self, theme: str) -> None:
        self.setStyleSheet(get_stylesheet(theme))

    def _apply_settings(self, settings: AppSettings) -> None:
        self._settings = settings
        self.dashboard_page.apply_settings(settings)
        self._apply_theme(settings.theme)

    def _start_download(self, url: str, fmt: str, quality: str, overwrite: bool) -> None:
        request = DownloadRequest(
            url=url,
            output_dir=self._settings.download_dir,
            output_format=fmt,
            quality=quality,
            overwrite=overwrite,
            index=len(self._download_service.list_tasks()) + 1,
        )
        task = self._download_service.submit(
            request,
            on_progress=lambda t, p: self._bridge.progress_updated.emit(t.task_id, p),
            on_finished=lambda t, r: self._bridge.task_finished.emit(t.task_id, r),
        )
        self.downloads_page.add_task(task)
        self._refresh_summary()

    def _cancel_download(self, task_id: str) -> None:
        self._download_service.cancel(task_id)
        self._refresh_summary()

    def _retry_download(self, task_id: str) -> None:
        new_task = self._download_service.retry(
            task_id,
            on_progress=lambda t, p: self._bridge.progress_updated.emit(t.task_id, p),
            on_finished=lambda t, r: self._bridge.task_finished.emit(t.task_id, r),
        )
        if new_task is not None:
            self.downloads_page.add_task(new_task)
            self._refresh_summary()

    def _on_progress_updated(self, task_id: str, progress: DownloadProgress) -> None:
        self.downloads_page.update_progress(task_id, progress)
        self._refresh_summary()

    def _on_task_finished(self, task_id: str, result: DownloadResult) -> None:
        self.downloads_page.mark_finished(task_id, result)
        self._history_service.record_download(
            title=result.title or result.url,
            url=result.url,
            output_format=result.output_format,
            quality=result.quality,
            file_path=str(result.file_path) if result.file_path else "",
            status=result.status.value,
        )
        self.history_page.refresh()
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        tasks = self._download_service.list_tasks()
        active = sum(
            1
            for t in tasks
            if t.status in {DownloadStatus.PREPARING, DownloadStatus.DOWNLOADING}
        )
        pending = sum(1 for t in tasks if t.status == DownloadStatus.PENDING)
        self.dashboard_page.update_summary(active, pending)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Ensure background workers and database connections shut down cleanly."""
        self._download_service.shutdown(wait=False)
        super().closeEvent(event)
