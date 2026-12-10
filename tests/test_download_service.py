"""Tests for DownloadService background queue, cancel, and retry."""

import threading
from pathlib import Path

from src.core.downloader import (
    Downloader,
    DownloadRequest,
    DownloadResult,
    DownloadStatus,
)
from src.services.download_service import DownloadService


def test_download_service_submit_and_wait(tmp_path: Path) -> None:
    class StubDownloader(Downloader):
        def download(self, request, progress_callback=None, cancel_event=None):
            return DownloadResult(
                status=DownloadStatus.COMPLETED,
                url=request.url,
                title="Stub",
                file_path=tmp_path / "Stub.m4a",
                output_format=request.output_format,
                quality=request.quality,
            )

    service = DownloadService(downloader=StubDownloader(), max_workers=1)
    try:
        task = service.submit(
            DownloadRequest(url="https://youtu.be/dQw4w9WgXcQ", output_dir=tmp_path)
        )
        result = service.wait(task.task_id, timeout=5.0)
        assert result is not None
        assert result.status == DownloadStatus.COMPLETED
        assert len(service.list_tasks()) == 1
    finally:
        service.shutdown()


def test_download_service_cancel_and_retry(tmp_path: Path) -> None:
    started = threading.Event()
    attempts = 0

    class BlockingDownloader(Downloader):
        def download(self, request, progress_callback=None, cancel_event=None):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                started.set()
                cancel_event.wait(timeout=5.0)
                return DownloadResult(
                    status=DownloadStatus.CANCELLED,
                    url=request.url,
                    error_message="Download was cancelled.",
                )
            return DownloadResult(
                status=DownloadStatus.COMPLETED,
                url=request.url,
                title="Retried",
                file_path=tmp_path / "Retried.mp4",
            )

    service = DownloadService(downloader=BlockingDownloader(), max_workers=1)
    try:
        task = service.submit(
            DownloadRequest(url="https://youtu.be/dQw4w9WgXcQ", output_dir=tmp_path)
        )
        assert started.wait(timeout=2.0)
        assert service.cancel(task.task_id) is True
        cancelled_result = service.wait(task.task_id, timeout=5.0)
        assert cancelled_result is not None
        assert cancelled_result.status == DownloadStatus.CANCELLED

        retried_task = service.retry(task.task_id)
        assert retried_task is not None
        retried_result = service.wait(retried_task.task_id, timeout=5.0)
        assert retried_result is not None
        assert retried_result.status == DownloadStatus.COMPLETED
    finally:
        service.shutdown()
