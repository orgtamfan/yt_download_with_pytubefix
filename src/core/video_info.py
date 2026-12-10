"""Video metadata inspection isolated behind a service-friendly interface."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pytubefix import YouTube

from src.core.exceptions import ExtractionError, InvalidURLError
from src.utils.logger import get_logger
from src.utils.validators import validate_youtube_url

LOGGER = get_logger("video_info")


@dataclass(frozen=True)
class StreamOption:
    """Metadata describing an available downloadable stream."""

    itag: int
    media_type: str
    resolution: str | None = None
    abr: str | None = None
    mime_type: str = ""
    filesize: int | None = None
    is_progressive: bool = False


@dataclass(frozen=True)
class VideoInfo:
    """Normalized metadata for a YouTube video."""

    url: str
    title: str
    author: str | None = None
    length_seconds: int | None = None
    thumbnail_url: str | None = None
    video_options: list[StreamOption] = field(default_factory=list)
    audio_options: list[StreamOption] = field(default_factory=list)
    available_resolutions: list[str] = field(default_factory=list)


def _safe_attr(obj: Any, attr: str, default: Any = None) -> Any:
    try:
        value = getattr(obj, attr)
        return default if value is None else value
    except Exception:
        return default


def _to_stream_option(stream: Any, media_type: str) -> StreamOption:
    return StreamOption(
        itag=int(getattr(stream, "itag", 0) or 0),
        media_type=media_type,
        resolution=getattr(stream, "resolution", None),
        abr=getattr(stream, "abr", None),
        mime_type=str(getattr(stream, "mime_type", "") or ""),
        filesize=getattr(stream, "filesize", None),
        is_progressive=bool(getattr(stream, "is_progressive", False)),
    )


def _resolution_sort_key(res: str) -> int:
    digits = "".join(ch for ch in res if ch.isdigit())
    return int(digits) if digits else 0


def fetch_video_info(
    url: str,
    youtube_factory: Callable[..., Any] = YouTube,
) -> VideoInfo:
    """Retrieve normalized metadata and available formats for a YouTube URL."""
    validated_url = validate_youtube_url(url)

    try:
        yt = youtube_factory(validated_url)
        title = str(_safe_attr(yt, "title", "Untitled Video"))
        author = _safe_attr(yt, "author")
        length = _safe_attr(yt, "length")
        thumbnail_url = _safe_attr(yt, "thumbnail_url")

        streams = yt.streams
        video_streams = list(streams.filter(only_video=True))
        audio_streams = list(streams.filter(only_audio=True))
    except InvalidURLError:
        raise
    except Exception as exc:
        LOGGER.exception("Failed to fetch video info for URL: %s", validated_url)
        raise ExtractionError(str(exc)) from exc

    video_options = [_to_stream_option(s, "video") for s in video_streams]
    audio_options = [_to_stream_option(s, "audio") for s in audio_streams]

    resolutions = sorted(
        {opt.resolution for opt in video_options if opt.resolution},
        key=_resolution_sort_key,
    )

    return VideoInfo(
        url=validated_url,
        title=title,
        author=str(author) if author else None,
        length_seconds=int(length) if isinstance(length, (int, float)) else None,
        thumbnail_url=str(thumbnail_url) if thumbnail_url else None,
        video_options=video_options,
        audio_options=audio_options,
        available_resolutions=resolutions,
    )
