"""URL validation and download option normalization."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from src.core.exceptions import InvalidURLError

SUPPORTED_RESOLUTIONS: dict[str, str] = {
    "360": "360p",
    "480": "480p",
    "720": "720p",
    "1080": "1080p",
}
SUPPORTED_VIDEO_FORMATS = {"mp4", "avi"}
SUPPORTED_AUDIO_FORMATS = {"mp3", "m4a"}
SUPPORTED_FORMATS = SUPPORTED_VIDEO_FORMATS | SUPPORTED_AUDIO_FORMATS

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def extract_video_id(url: str) -> str | None:
    """Extract the YouTube video ID from a URL, or return None if invalid."""
    if not url or not isinstance(url, str):
        return None

    candidate = url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return None

    host = parsed.netloc.lower().split(":")[0]
    if host not in _YOUTUBE_HOSTS:
        return None

    path_parts = [part for part in parsed.path.split("/") if part]

    if host.endswith("youtu.be"):
        video_id = path_parts[0] if path_parts else ""
        return video_id if _VIDEO_ID_RE.match(video_id) else None

    if parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        return video_id if _VIDEO_ID_RE.match(video_id) else None

    if len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live", "v"}:
        video_id = path_parts[1]
        return video_id if _VIDEO_ID_RE.match(video_id) else None

    return None


def is_valid_youtube_url(url: str) -> bool:
    """Return True if the given string is a valid supported YouTube video URL."""
    return extract_video_id(url) is not None


def validate_youtube_url(url: str) -> str:
    """Validate and normalize a YouTube video URL or raise InvalidURLError."""
    if not url or not isinstance(url, str) or not url.strip():
        raise InvalidURLError("Please enter a YouTube URL.")

    cleaned = url.strip()
    if not is_valid_youtube_url(cleaned):
        raise InvalidURLError(
            f"Invalid YouTube URL: '{cleaned}'. Please provide a valid youtube.com or youtu.be link."
        )
    return cleaned


def extract_urls(raw_input: str) -> list[str]:
    """Extract unique HTTP(S) URLs from raw text, including concatenated URLs."""
    if not raw_input or not isinstance(raw_input, str):
        return []

    spaced_input = raw_input.strip().replace("https", " https").replace("http://", " http://")
    found_links = re.findall(r"(https?://[^\s]+)", spaced_input)
    urls: list[str] = []

    for link in found_links:
        clean_link = link.strip().rstrip("),.;")
        if clean_link.endswith("http"):
            clean_link = clean_link[:-4]
        if clean_link.endswith("https"):
            clean_link = clean_link[:-5]
        if clean_link and clean_link not in urls:
            urls.append(clean_link)

    return urls


def normalize_quality(value: str | None) -> str:
    """Normalize a quality string into '360p', '480p', '720p', '1080p', or 'best'."""
    if not value:
        return "480p"

    normalized = str(value).strip().lower().replace("p", "")
    if normalized in SUPPORTED_RESOLUTIONS:
        return SUPPORTED_RESOLUTIONS[normalized]
    if normalized in {"best", "max"}:
        return "best"
    raise ValueError(f"Invalid quality '{value}'. Choose one of: 360, 480, 720, 1080, best.")


def normalize_format(value: str | None) -> str:
    """Normalize an output format string into one of mp4, avi, mp3, m4a."""
    if not value:
        return "mp4"
    normalized = str(value).strip().lower().lstrip(".")
    if normalized not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Invalid format '{value}'. Choose one of: {', '.join(sorted(SUPPORTED_FORMATS))}."
        )
    return normalized
