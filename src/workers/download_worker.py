"""Background download worker state and execution wrapper."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from src.core.downloader import (
    Downloader,
    DownloadProgress,
    DownloadRequest,
    DownloadResult,
    DownloadStatus,
)


@dataclass
class DownloadTask:
    """Represents a queued, active, or finished download task."""

    request: DownloadRequest
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: DownloadStatus = DownloadStatus.PENDING
    progress: DownloadProgress = field(
        default_factory=lambda: DownloadProgress(status=DownloadStatus.PENDING, message="Queued")
    )
    result: DownloadResult | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def cancel(self) -> None:
        """Signal cooperative cancellation for this task."""
        self.cancel_event.set()


class DownloadWorker:
    """Executes a DownloadTask on a background thread."""

    def __init__(
        self,
        task: DownloadTask,
        downloader: Downloader,
        on_progress: Callable[[DownloadTask, DownloadProgress], None] | None = None,
        on_finished: Callable[[DownloadTask, DownloadResult], None] | None = None,
    ) -> None:
        self._task = task
        self._downloader = downloader
        self._on_progress = on_progress
        self._on_finished = on_finished

    def run(self) -> DownloadResult:
        """Run the download task synchronously inside a worker thread."""

        def handle_progress(progress: DownloadProgress) -> None:
            self._task.status = progress.status
            self._task.progress = progress
            if self._on_progress is not None:
                self._on_progress(self._task, progress)

        result = self._downloader.download(
            self._task.request,
            progress_callback=handle_progress,
            cancel_event=self._task.cancel_event,
        )
        self._task.status = result.status
        self._task.result = result
        if self._on_finished is not None:
            self._on_finished(self._task, result)
        return result
