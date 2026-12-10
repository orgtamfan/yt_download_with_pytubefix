"""Service layer coordinating background downloads, queue, cancellation, and retries."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from src.core.downloader import (
    Downloader,
    DownloadProgress,
    DownloadRequest,
    DownloadResult,
    DownloadStatus,
)
from src.workers.download_worker import DownloadTask, DownloadWorker


class DownloadService:
    """Manages queued and concurrent background downloads."""

    def __init__(
        self,
        downloader: Downloader | None = None,
        max_workers: int = 2,
    ) -> None:
        self._downloader = downloader or Downloader()
        self._executor = ThreadPoolExecutor(max_workers=max(1, max_workers), thread_name_prefix="dl")
        self._lock = threading.Lock()
        self._tasks: dict[str, DownloadTask] = {}
        self._futures: dict[str, Future[DownloadResult]] = {}

    def submit(
        self,
        request: DownloadRequest,
        on_progress: Callable[[DownloadTask, DownloadProgress], None] | None = None,
        on_finished: Callable[[DownloadTask, DownloadResult], None] | None = None,
    ) -> DownloadTask:
        """Queue a new download request for background execution."""
        task = DownloadTask(request=request)
        worker = DownloadWorker(
            task=task,
            downloader=self._downloader,
            on_progress=on_progress,
            on_finished=on_finished,
        )
        with self._lock:
            self._tasks[task.task_id] = task
            future = self._executor.submit(worker.run)
            self._futures[task.task_id] = future
        return task

    def cancel(self, task_id: str) -> bool:
        """Request cancellation for a task; returns True if the task exists."""
        with self._lock:
            task = self._tasks.get(task_id)
            future = self._futures.get(task_id)
        if task is None:
            return False

        task.cancel()
        if future is not None and future.cancel():
            task.status = DownloadStatus.CANCELLED
            task.progress = DownloadProgress(
                status=DownloadStatus.CANCELLED,
                percentage=0.0,
                message="Download was cancelled.",
            )
            task.result = DownloadResult(
                status=DownloadStatus.CANCELLED,
                url=task.request.url,
                output_format=task.request.output_format,
                quality=task.request.quality,
                error_message="Download was cancelled.",
            )
        return True

    def retry(
        self,
        task_id: str,
        on_progress: Callable[[DownloadTask, DownloadProgress], None] | None = None,
        on_finished: Callable[[DownloadTask, DownloadResult], None] | None = None,
    ) -> DownloadTask | None:
        """Re-submit a failed or cancelled task as a new DownloadTask."""
        task = self.get_task(task_id)
        if task is None:
            return None
        if task.status not in {DownloadStatus.FAILED, DownloadStatus.CANCELLED}:
            return None
        return self.submit(task.request, on_progress=on_progress, on_finished=on_finished)

    def get_task(self, task_id: str) -> DownloadTask | None:
        """Return a task by ID, or None if not found."""
        with self._lock:
            return self._tasks.get(task_id)

    def list_tasks(self) -> list[DownloadTask]:
        """Return all tracked tasks in insertion order."""
        with self._lock:
            return list(self._tasks.values())

    def wait(self, task_id: str, timeout: float | None = None) -> DownloadResult | None:
        """Block until a task completes and return its DownloadResult."""
        with self._lock:
            future = self._futures.get(task_id)
            task = self._tasks.get(task_id)
        if future is not None:
            try:
                return future.result(timeout=timeout)
            except Exception:
                return task.result if task else None
        return task.result if task else None

    def shutdown(self, wait: bool = True) -> None:
        """Shut down the worker pool."""
        self._executor.shutdown(wait=wait)
