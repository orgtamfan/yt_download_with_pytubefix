"""Application settings persistence service."""

from __future__ import annotations

from pathlib import Path

from src.database.db import Database
from src.database.models import AppSettings
from src.utils.validators import normalize_format, normalize_quality


class SettingsService:
    """Reads, validates, and persists user settings in SQLite."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get_settings(self) -> AppSettings:
        """Load persisted settings merged with defaults."""
        defaults = AppSettings.defaults()
        rows = self._db.fetch_all("SELECT key, value FROM settings")
        raw = {str(row["key"]): str(row["value"]) for row in rows}

        download_dir = Path(raw["download_dir"]) if "download_dir" in raw else defaults.download_dir
        default_format = raw.get("default_format", defaults.default_format)
        default_quality = raw.get("default_quality", defaults.default_quality)
        theme = raw.get("theme", defaults.theme)
        if theme not in {"dark", "light"}:
            theme = defaults.theme

        filename_template = raw.get("filename_template", defaults.filename_template) or "{title}"

        try:
            concurrency = int(raw.get("max_concurrent_downloads", defaults.max_concurrent_downloads))
        except ValueError:
            concurrency = defaults.max_concurrent_downloads
        concurrency = max(1, min(5, concurrency))

        return AppSettings(
            download_dir=download_dir,
            default_format=default_format,
            default_quality=default_quality,
            theme=theme,
            filename_template=filename_template,
            max_concurrent_downloads=concurrency,
        )

    def save_settings(self, settings: AppSettings) -> AppSettings:
        """Validate and persist settings."""
        download_dir = settings.download_dir.expanduser()
        if not str(download_dir).strip():
            raise ValueError("Download directory cannot be empty.")
        download_dir.mkdir(parents=True, exist_ok=True)
        if not download_dir.is_dir():
            raise ValueError(f"Invalid download directory: {download_dir}")

        fmt = normalize_format(settings.default_format)
        quality = normalize_quality(settings.default_quality)
        theme = settings.theme if settings.theme in {"dark", "light"} else "dark"
        template = settings.filename_template.strip() or "{title}"
        concurrency = max(1, min(5, int(settings.max_concurrent_downloads)))

        normalized = AppSettings(
            download_dir=download_dir,
            default_format=fmt,
            default_quality=quality,
            theme=theme,
            filename_template=template,
            max_concurrent_downloads=concurrency,
        )

        pairs = {
            "download_dir": str(normalized.download_dir),
            "default_format": normalized.default_format,
            "default_quality": normalized.default_quality,
            "theme": normalized.theme,
            "filename_template": normalized.filename_template,
            "max_concurrent_downloads": str(normalized.max_concurrent_downloads),
        }
        for key, value in pairs.items():
            self._db.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
        return normalized

    def restore_defaults(self) -> AppSettings:
        """Reset all persisted settings to defaults."""
        self._db.execute("DELETE FROM settings")
        return self.save_settings(AppSettings.defaults())
