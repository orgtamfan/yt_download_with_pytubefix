"""Tests for URL validation and option normalization."""

import pytest
from src.core.exceptions import InvalidURLError
from src.utils.validators import (
    extract_urls,
    extract_video_id,
    is_valid_youtube_url,
    normalize_format,
    normalize_quality,
    validate_youtube_url,
)


@pytest.mark.parametrize(
    ("url", "expected_id"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=42s", "dQw4w9WgXcQ"),
        ("https://youtube.com/shorts/abc123XYZ", "abc123XYZ"),
        ("https://www.youtube.com/embed/abc123XYZ", "abc123XYZ"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_extract_video_id_valid(url: str, expected_id: str) -> None:
    assert extract_video_id(url) == expected_id
    assert is_valid_youtube_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not a url",
        "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://vimeo.com/123456",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/",
    ],
)
def test_extract_video_id_invalid(url: str) -> None:
    assert extract_video_id(url) is None
    assert is_valid_youtube_url(url) is False


def test_validate_youtube_url_raises_on_invalid() -> None:
    with pytest.raises(InvalidURLError):
        validate_youtube_url("https://example.com/video")


def test_extract_urls_handles_concatenated_links() -> None:
    raw = "https://youtu.be/abc123XYZhttps://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert extract_urls(raw) == [
        "https://youtu.be/abc123XYZ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    ]


def test_normalize_quality() -> None:
    assert normalize_quality(None) == "480p"
    assert normalize_quality("720") == "720p"
    assert normalize_quality("1080p") == "1080p"
    assert normalize_quality("max") == "best"
    with pytest.raises(ValueError):
        normalize_quality("4k")


def test_normalize_format() -> None:
    assert normalize_format(None) == "mp4"
    assert normalize_format(".MP3") == "mp3"
    assert normalize_format("m4a") == "m4a"
    with pytest.raises(ValueError):
        normalize_format("mkv")
