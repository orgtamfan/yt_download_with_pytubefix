"""Domain exceptions and user-friendly error mapping."""

from __future__ import annotations


class DownloaderError(Exception):
    """Base exception for all downloader errors."""


class InvalidURLError(DownloaderError):
    """Raised when a URL is malformed or not a supported YouTube URL."""


class StreamUnavailableError(DownloaderError):
    """Raised when no matching audio or video stream is available."""


class DownloadCancelledError(DownloaderError):
    """Raised when a download is cancelled by the user."""


class MergeError(DownloaderError):
    """Raised when ffmpeg fails to merge or convert media streams."""


class InsufficientDiskSpaceError(DownloaderError):
    """Raised when the target drive lacks enough free space."""


class FileAlreadyExistsError(DownloaderError):
    """Raised when the destination file exists and overwrite is disabled."""


class ExtractionError(DownloaderError):
    """Raised when video metadata or stream extraction fails."""


def friendly_error_message(error: Exception) -> str:
    """Map technical exceptions to understandable user-facing messages."""
    if isinstance(error, DownloadCancelledError):
        return "Download was cancelled."
    if isinstance(error, InvalidURLError):
        return str(error)
    if isinstance(error, (StreamUnavailableError, FileAlreadyExistsError, InsufficientDiskSpaceError)):
        return str(error)
    if isinstance(error, MergeError):
        return str(error)
    if isinstance(error, PermissionError):
        return "Permission denied while accessing the output directory or file."
    if isinstance(error, FileNotFoundError):
        return f"Required file or tool was not found: {error.filename or error}"

    raw = str(error)
    lowered = raw.lower()

    if "http error 403" in lowered or "403: forbidden" in lowered:
        return (
            "YouTube rejected the stream request (HTTP 403). "
            "Try updating pytubefix or retrying later."
        )
    if "detected as a bot" in lowered or "po_token" in lowered:
        return (
            "YouTube blocked the request for bot verification. "
            "Try updating pytubefix or configuring a PO token."
        )
    if "could not find match for multiple" in lowered or "regex" in lowered:
        return (
            "YouTube player extraction failed. "
            "Update pytubefix to the latest version and try again."
        )
    if "unavailable" in lowered or "private" in lowered or "age restricted" in lowered:
        return "This video is unavailable, private, or restricted."
    if any(token in lowered for token in ("timed out", "connection", "urlopen error", "name resolution")):
        return "Network connection failed. Check your internet connection and try again."

    return raw or "An unexpected error occurred during download."
