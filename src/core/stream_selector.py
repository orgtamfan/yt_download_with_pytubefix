"""Stream selection helpers for video and audio downloads."""

from __future__ import annotations

from typing import Any


def select_video_stream(streams: Any, quality: str = "480p") -> Any | None:
    """Select the requested video-only stream, or fall back to the highest available."""
    if quality == "best":
        return streams.filter(only_video=True).order_by("resolution").desc().first()

    exact = streams.filter(res=quality, only_video=True).first()
    if exact is not None:
        return exact

    return streams.filter(only_video=True).order_by("resolution").desc().first()


def select_audio_stream(streams: Any) -> Any | None:
    """Select the best available audio-only stream."""
    return streams.get_audio_only()


def estimate_download_size(
    video_stream: Any | None,
    audio_stream: Any | None,
    output_format: str,
) -> int | None:
    """Estimate total download bytes before conversion/merging."""
    audio_size = int(getattr(audio_stream, "filesize", 0) or 0) if audio_stream else 0
    if output_format in {"mp3", "m4a"}:
        return audio_size or None

    video_size = int(getattr(video_stream, "filesize", 0) or 0) if video_stream else 0
    total = video_size + audio_size
    return total or None
