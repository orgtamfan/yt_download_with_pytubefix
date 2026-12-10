"""Core download execution with progress reporting, cancellation, and error mapping."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pytubefix import YouTube

from src.core.exceptions import (
    DownloadCancelledError,
    MergeError,
    StreamUnavailableError,
    friendly_error_message,
)
from src.core.stream_selector import (
    estimate_download_size,
    select_audio_stream,
    select_video_stream,
)
from src.utils.file_manager import (
    check_disk_space,
    clean_filename,
    ensure_output_dir,
    remove_temp_file,
    resolve_output_path,
)
from src.utils.logger import get_logger
from src.utils.validators import normalize_format, normalize_quality, validate_youtube_url

LOGGER = get_logger("downloader")


class DownloadStatus(StrEnum):
    """Lifecycle states for a download task."""

    PENDING = "Pending"
    PREPARING = "Preparing"
    DOWNLOADING = "Downloading"
    COMPLETED = "Completed"
    FAILED = "Failed"
    CANCELLED = "Cancelled"


@dataclass(frozen=True)
class DownloadRequest:
    """Parameters describing a single download job."""

    url: str
    output_dir: Path
    output_format: str = "mp4"
    quality: str = "480p"
    overwrite: bool = False
    index: int = 1


@dataclass(frozen=True)
class DownloadProgress:
    """Progress snapshot emitted during a download."""

    status: DownloadStatus
    percentage: float = 0.0
    bytes_downloaded: int = 0
    total_bytes: int | None = None
    speed_bps: float | None = None
    message: str = ""


@dataclass(frozen=True)
class DownloadResult:
    """Final outcome of a download execution."""

    status: DownloadStatus
    url: str
    title: str | None = None
    file_path: Path | None = None
    output_format: str = "mp4"
    quality: str = "480p"
    error_message: str | None = None


ProgressCallback = Callable[[DownloadProgress], None]


def _check_cancelled(cancel_event: threading.Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise DownloadCancelledError("Download cancelled by user.")


def _emit_progress(
    callback: ProgressCallback | None,
    status: DownloadStatus,
    percentage: float = 0.0,
    bytes_downloaded: int = 0,
    total_bytes: int | None = None,
    speed_bps: float | None = None,
    message: str = "",
) -> None:
    if callback is not None:
        callback(
            DownloadProgress(
                status=status,
                percentage=round(max(0.0, min(100.0, percentage)), 2),
                bytes_downloaded=bytes_downloaded,
                total_bytes=total_bytes,
                speed_bps=speed_bps,
                message=message,
            )
        )


def _resolution_dimensions(resolution: str | None) -> tuple[int, int]:
    res = str(resolution or "")
    if "360" in res:
        return (640, 360)
    if "480" in res:
        return (854, 480)
    if "720" in res:
        return (1280, 720)
    return (1920, 1080)


class Downloader:
    """Executes YouTube audio/video downloads with cancellation and progress updates."""

    def __init__(
        self,
        youtube_factory: Callable[..., Any] = YouTube,
        ffmpeg_runner: Callable[..., Any] = subprocess.run,
    ) -> None:
        self._youtube_factory = youtube_factory
        self._ffmpeg_runner = ffmpeg_runner

    def download(
        self,
        request: DownloadRequest,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> DownloadResult:
        """Execute a download request and return a DownloadResult."""
        title: str | None = None
        output_format = "mp4"
        quality = "480p"
        temp_files: list[Path] = []

        try:
            _check_cancelled(cancel_event)
            validated_url = validate_youtube_url(request.url)
            output_format = normalize_format(request.output_format)
            quality = normalize_quality(request.quality)
            output_dir = ensure_output_dir(request.output_dir)

            _emit_progress(
                progress_callback,
                DownloadStatus.PREPARING,
                0.0,
                message="Fetching video information...",
            )

            started_at = time.monotonic()

            def on_stream_progress(stream: Any, _chunk: bytes, bytes_remaining: int) -> None:
                _check_cancelled(cancel_event)
                total_size = int(getattr(stream, "filesize", 0) or 0)
                if total_size <= 0:
                    return
                downloaded = max(0, total_size - int(bytes_remaining))
                elapsed = max(0.001, time.monotonic() - started_at)
                speed_bps = downloaded / elapsed
                pct = (downloaded / total_size) * 100.0
                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    percentage=pct,
                    bytes_downloaded=downloaded,
                    total_bytes=total_size,
                    speed_bps=speed_bps,
                    message="Downloading...",
                )

            yt = self._youtube_factory(validated_url, on_progress_callback=on_stream_progress)
            title = str(getattr(yt, "title", None) or f"Video_{request.index}")
            safe_name = clean_filename(title, fallback_index=request.index)

            _check_cancelled(cancel_event)
            target_path = resolve_output_path(
                output_dir,
                safe_name,
                output_format,
                overwrite=request.overwrite,
            )

            audio_stream = select_audio_stream(yt.streams)
            video_stream = (
                None if output_format in {"mp3", "m4a"} else select_video_stream(yt.streams, quality)
            )

            if output_format in {"mp3", "m4a"} and audio_stream is None:
                raise StreamUnavailableError("No audio stream is available for this video.")
            if output_format in {"mp4", "avi"} and (video_stream is None or audio_stream is None):
                raise StreamUnavailableError("Could not find compatible video and audio streams.")

            estimated_bytes = estimate_download_size(video_stream, audio_stream, output_format)
            check_disk_space(output_dir, estimated_bytes)

            run_token = uuid.uuid4().hex[:8]

            if output_format == "m4a":
                temp_audio = output_dir / f".tmp_{run_token}_audio.m4a"
                temp_files.append(temp_audio)
                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    0.0,
                    message="Downloading audio...",
                )
                downloaded_path = Path(
                    audio_stream.download(output_path=str(output_dir), filename=temp_audio.name)
                )
                _check_cancelled(cancel_event)
                shutil.move(str(downloaded_path), str(target_path))
            elif output_format == "mp3":
                temp_audio = output_dir / f".tmp_{run_token}_audio"
                temp_files.append(temp_audio)
                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    0.0,
                    message="Downloading audio...",
                )
                downloaded_path = Path(
                    audio_stream.download(output_path=str(output_dir), filename=temp_audio.name)
                )
                if downloaded_path not in temp_files:
                    temp_files.append(downloaded_path)
                _check_cancelled(cancel_event)
                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    95.0,
                    message="Converting audio to MP3...",
                )
                self._convert_to_mp3(downloaded_path, target_path)
            else:
                temp_video = output_dir / f".tmp_{run_token}_video.mp4"
                temp_audio = output_dir / f".tmp_{run_token}_audio.m4a"
                temp_files.extend([temp_video, temp_audio])

                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    0.0,
                    message=f"Downloading video ({getattr(video_stream, 'resolution', quality)})...",
                )
                started_at = time.monotonic()
                video_path = Path(
                    video_stream.download(output_path=str(output_dir), filename=temp_video.name)
                )
                _check_cancelled(cancel_event)

                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    50.0,
                    message="Downloading audio stream...",
                )
                started_at = time.monotonic()
                audio_path = Path(
                    audio_stream.download(output_path=str(output_dir), filename=temp_audio.name)
                )
                _check_cancelled(cancel_event)

                _emit_progress(
                    progress_callback,
                    DownloadStatus.DOWNLOADING,
                    90.0,
                    message=f"Merging to {output_format.upper()}...",
                )
                self._merge_video_audio(
                    video_path=video_path,
                    audio_path=audio_path,
                    target_path=target_path,
                    output_format=output_format,
                    resolution=getattr(video_stream, "resolution", None),
                )

            _check_cancelled(cancel_event)
            _emit_progress(
                progress_callback,
                DownloadStatus.COMPLETED,
                100.0,
                message="Download completed.",
            )
            LOGGER.info("Download completed: %s -> %s", validated_url, target_path)
            return DownloadResult(
                status=DownloadStatus.COMPLETED,
                url=validated_url,
                title=title,
                file_path=target_path,
                output_format=output_format,
                quality=quality,
            )

        except DownloadCancelledError as exc:
            LOGGER.info("Download cancelled: %s", request.url)
            _emit_progress(
                progress_callback,
                DownloadStatus.CANCELLED,
                0.0,
                message=friendly_error_message(exc),
            )
            return DownloadResult(
                status=DownloadStatus.CANCELLED,
                url=request.url,
                title=title,
                output_format=output_format,
                quality=quality,
                error_message=friendly_error_message(exc),
            )
        except Exception as exc:
            LOGGER.exception("Download failed for URL: %s", request.url)
            message = friendly_error_message(exc)
            _emit_progress(
                progress_callback,
                DownloadStatus.FAILED,
                0.0,
                message=message,
            )
            return DownloadResult(
                status=DownloadStatus.FAILED,
                url=request.url,
                title=title,
                output_format=output_format,
                quality=quality,
                error_message=message,
            )
        finally:
            for temp_path in temp_files:
                remove_temp_file(temp_path)

    def _convert_to_mp3(self, input_path: Path, output_path: Path) -> None:
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-q:a",
            "0",
            "-map",
            "a",
            str(output_path),
        ]
        try:
            self._ffmpeg_runner(
                command,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            raise MergeError(f"Failed to convert audio to MP3: {exc}") from exc

    def _merge_video_audio(
        self,
        video_path: Path,
        audio_path: Path,
        target_path: Path,
        output_format: str,
        resolution: str | None,
    ) -> None:
        width, height = _resolution_dimensions(resolution)
        filter_expr = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps=30"
        )
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-vf",
            filter_expr,
        ]
        if output_format == "mp4":
            command.extend(
                [
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "23",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                ]
            )
        else:
            command.extend(
                [
                    "-c:v",
                    "mpeg4",
                    "-vtag",
                    "xvid",
                    "-q:v",
                    "3",
                    "-c:a",
                    "libmp3lame",
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-b:a",
                    "128k",
                ]
            )
        command.append(str(target_path))

        try:
            self._ffmpeg_runner(
                command,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            raise MergeError(f"Failed to merge video and audio: {exc}") from exc
