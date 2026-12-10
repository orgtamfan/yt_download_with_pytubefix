"""Tests for core Downloader execution, progress, cancellation, and error handling."""

import threading
from pathlib import Path

from src.core.downloader import (
    Downloader,
    DownloadProgress,
    DownloadRequest,
    DownloadStatus,
)


class FakeDownloadStream:
    def __init__(
        self,
        filesize: int = 100,
        resolution: str | None = "720p",
        on_chunk_hook=None,
        progress_cb_getter=None,
    ) -> None:
        self.filesize = filesize
        self.resolution = resolution
        self._on_chunk_hook = on_chunk_hook
        self._progress_cb_getter = progress_cb_getter

    def download(self, output_path: str, filename: str) -> str:
        cb = self._progress_cb_getter() if self._progress_cb_getter else None
        if cb:
            cb(self, b"half", self.filesize // 2)
        if self._on_chunk_hook:
            self._on_chunk_hook()
        if cb:
            cb(self, b"rest", 0)
        target = Path(output_path) / filename
        target.write_bytes(b"fake-media-bytes")
        return str(target)


class FakeStreams:
    def __init__(self, video_stream, audio_stream) -> None:
        self._video = video_stream
        self._audio = audio_stream

    def filter(self, **kwargs: object) -> "FakeStreams":
        if kwargs.get("only_video"):
            return self
        return self

    def order_by(self, _field: str) -> "FakeStreams":
        return self

    def desc(self) -> "FakeStreams":
        return self

    def first(self):
        return self._video

    def get_audio_only(self):
        return self._audio


def _make_fake_youtube(video_stream=None, audio_stream=None, title: str = "Demo Video"):
    def factory(_url: str, on_progress_callback=None):
        class YT:
            pass

        yt = YT()
        yt.title = title
        if video_stream is not None:
            video_stream._progress_cb_getter = lambda: on_progress_callback
        if audio_stream is not None:
            audio_stream._progress_cb_getter = lambda: on_progress_callback
        yt.streams = FakeStreams(video_stream, audio_stream)
        return yt

    return factory


def test_downloader_m4a_success_and_progress(tmp_path: Path) -> None:
    audio = FakeDownloadStream(filesize=200, resolution=None)
    downloader = Downloader(youtube_factory=_make_fake_youtube(audio_stream=audio))
    events: list[DownloadProgress] = []

    result = downloader.download(
        DownloadRequest(
            url="https://youtu.be/dQw4w9WgXcQ",
            output_dir=tmp_path,
            output_format="m4a",
        ),
        progress_callback=events.append,
    )

    assert result.status == DownloadStatus.COMPLETED
    assert result.file_path is not None and result.file_path.exists()
    assert result.file_path.name == "Demo Video.m4a"
    assert events[0].status == DownloadStatus.PREPARING
    assert events[-1].status == DownloadStatus.COMPLETED
    assert events[-1].percentage == 100.0


def test_downloader_mp4_merges_and_cleans_temp_files(tmp_path: Path) -> None:
    video = FakeDownloadStream(filesize=300, resolution="720p")
    audio = FakeDownloadStream(filesize=100, resolution=None)

    def fake_ffmpeg(cmd, **_kwargs):
        Path(cmd[-1]).write_bytes(b"merged-mp4")

    downloader = Downloader(
        youtube_factory=_make_fake_youtube(video_stream=video, audio_stream=audio),
        ffmpeg_runner=fake_ffmpeg,
    )

    result = downloader.download(
        DownloadRequest(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            output_dir=tmp_path,
            output_format="mp4",
            quality="720p",
        )
    )

    assert result.status == DownloadStatus.COMPLETED
    assert result.file_path == tmp_path / "Demo Video.mp4"
    assert result.file_path.exists()
    assert [p.name for p in tmp_path.iterdir()] == ["Demo Video.mp4"]


def test_downloader_cancellation_cleans_up_and_returns_cancelled(tmp_path: Path) -> None:
    cancel_event = threading.Event()
    audio = FakeDownloadStream(
        filesize=200,
        resolution=None,
        on_chunk_hook=cancel_event.set,
    )
    downloader = Downloader(youtube_factory=_make_fake_youtube(audio_stream=audio))

    result = downloader.download(
        DownloadRequest(
            url="https://youtu.be/dQw4w9WgXcQ",
            output_dir=tmp_path,
            output_format="mp3",
        ),
        cancel_event=cancel_event,
    )

    assert result.status == DownloadStatus.CANCELLED
    assert list(tmp_path.iterdir()) == []


def test_downloader_maps_403_error(tmp_path: Path) -> None:
    def failing_factory(_url: str, **_kwargs):
        raise RuntimeError("HTTP Error 403: Forbidden")

    downloader = Downloader(youtube_factory=failing_factory)
    result = downloader.download(
        DownloadRequest(
            url="https://youtu.be/dQw4w9WgXcQ",
            output_dir=tmp_path,
            output_format="mp4",
        )
    )

    assert result.status == DownloadStatus.FAILED
    assert result.error_message is not None
    assert "403" in result.error_message
