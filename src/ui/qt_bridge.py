"""Qt signal bridges and QRunnable workers for non-blocking UI updates."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Signal

from src.core.exceptions import friendly_error_message
from src.core.video_info import fetch_video_info


class DownloadSignalBridge(QObject):
    """Marshals background thread callbacks onto the Qt main thread via signals."""

    progress_updated = Signal(str, object)
    task_finished = Signal(str, object)
    info_fetched = Signal(object)
    info_failed = Signal(str)


class VideoInfoWorker(QRunnable):
    """Fetches video metadata in QThreadPool without blocking the GUI."""

    def __init__(self, url: str, bridge: DownloadSignalBridge) -> None:
        super().__init__()
        self._url = url
        self._bridge = bridge

    def run(self) -> None:
        try:
            info = fetch_video_info(self._url)
            self._bridge.info_fetched.emit(info)
        except Exception as exc:
            self._bridge.info_failed.emit(friendly_error_message(exc))
