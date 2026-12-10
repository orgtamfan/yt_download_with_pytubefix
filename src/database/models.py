"""Data models for SQLite persistence and application settings."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DownloadRecord:
    """Represents one row in the downloads history table."""

    id: int | None
    title: str
    url: str
    format: str
    quality: str
    file_path: str
    status: str
    created_at: str


@dataclass(frozen=True)
class AppSettings:
    """User-configurable application preferences."""

    download_dir: Path
    default_format: str = "mp4"
    default_quality: str = "480p"
    theme: str = "dark"
    filename_template: str = "{title}"
    max_concurrent_downloads: int = 2

    @classmethod
    def defaults(cls) -> AppSettings:
        """Return default application settings."""
        default_dir = Path.home() / "Downloads" / "YT_Downloader"
        return cls(
            download_dir=default_dir,
            default_format="mp4",
            default_quality="480p",
            theme="dark",
            filename_template="{title}",
            max_concurrent_downloads=2,
        )
