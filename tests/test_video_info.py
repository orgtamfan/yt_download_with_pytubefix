"""Tests for video metadata inspection and stream selection."""

from dataclasses import dataclass

import pytest
from src.core.exceptions import ExtractionError, InvalidURLError
from src.core.stream_selector import (
    estimate_download_size,
    select_audio_stream,
    select_video_stream,
)
from src.core.video_info import fetch_video_info


@dataclass
class FakeStream:
    itag: int
    resolution: str | None = None
    abr: str | None = None
    mime_type: str = "video/mp4"
    filesize: int | None = 1024
    is_progressive: bool = False
    only_video: bool = True
    only_audio: bool = False


class FakeStreamQuery:
    def __init__(self, streams: list[FakeStream]) -> None:
        self._streams = streams

    def filter(self, **kwargs: object) -> "FakeStreamQuery":
        result = self._streams
        if kwargs.get("only_video"):
            result = [s for s in result if s.only_video]
        if kwargs.get("only_audio"):
            result = [s for s in result if s.only_audio]
        if "res" in kwargs:
            result = [s for s in result if s.resolution == kwargs["res"]]
        return FakeStreamQuery(result)

    def order_by(self, _field: str) -> "FakeStreamQuery":
        return FakeStreamQuery(
            sorted(
                self._streams,
                key=lambda s: int((s.resolution or "0").replace("p", "") or 0),
            )
        )

    def desc(self) -> "FakeStreamQuery":
        return FakeStreamQuery(list(reversed(self._streams)))

    def first(self) -> FakeStream | None:
        return self._streams[0] if self._streams else None

    def get_audio_only(self) -> FakeStream | None:
        audio = [s for s in self._streams if s.only_audio]
        return audio[0] if audio else None

    def __iter__(self):
        return iter(self._streams)


class FakeYouTube:
    def __init__(self, url: str) -> None:
        self.url = url
        self.title = "Sample Video"
        self.author = "Sample Channel"
        self.length = 125
        self.thumbnail_url = "https://img.youtube.com/vi/dQw4w9WgXcQ/0.jpg"
        self.streams = FakeStreamQuery(
            [
                FakeStream(itag=18, resolution="360p", filesize=1000),
                FakeStream(itag=136, resolution="720p", filesize=3000),
                FakeStream(
                    itag=140,
                    abr="128kbps",
                    mime_type="audio/mp4",
                    filesize=500,
                    only_video=False,
                    only_audio=True,
                ),
            ]
        )


def test_fetch_video_info_returns_normalized_metadata() -> None:
    info = fetch_video_info(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_factory=FakeYouTube,
    )
    assert info.title == "Sample Video"
    assert info.author == "Sample Channel"
    assert info.length_seconds == 125
    assert info.available_resolutions == ["360p", "720p"]
    assert len(info.audio_options) == 1


def test_fetch_video_info_invalid_url() -> None:
    with pytest.raises(InvalidURLError):
        fetch_video_info("https://example.com/not-youtube", youtube_factory=FakeYouTube)


def test_fetch_video_info_wraps_extraction_error() -> None:
    def failing_factory(_url: str) -> None:
        raise RuntimeError("boom")

    with pytest.raises(ExtractionError):
        fetch_video_info("https://youtu.be/dQw4w9WgXcQ", youtube_factory=failing_factory)


def test_stream_selector_and_size_estimate() -> None:
    streams = FakeYouTube("https://youtu.be/dQw4w9WgXcQ").streams
    assert select_video_stream(streams, "720p").itag == 136
    assert select_video_stream(streams, "best").itag == 136
    assert select_video_stream(streams, "1080p").itag == 136
    audio = select_audio_stream(streams)
    assert audio is not None and audio.itag == 140
    assert estimate_download_size(select_video_stream(streams, "720p"), audio, "mp4") == 3500
    assert estimate_download_size(None, audio, "mp3") == 500
