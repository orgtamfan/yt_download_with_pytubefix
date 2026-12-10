"""Tests for SQLite application settings persistence."""

from pathlib import Path

from src.database.db import Database
from src.database.models import AppSettings
from src.services.settings_service import SettingsService


def test_settings_defaults_save_and_restore(tmp_path: Path) -> None:
    db = Database(tmp_path / "settings.db")
    try:
        service = SettingsService(db)
        initial = service.get_settings()
        assert initial.default_format == "mp4"
        assert initial.default_quality == "480p"
        assert initial.theme == "dark"

        custom_dir = tmp_path / "downloads"
        saved = service.save_settings(
            AppSettings(
                download_dir=custom_dir,
                default_format="mp3",
                default_quality="720",
                theme="light",
                filename_template="{title}",
                max_concurrent_downloads=4,
            )
        )
        assert saved.download_dir == custom_dir
        assert custom_dir.is_dir()
        assert saved.default_quality == "720p"

        reloaded = service.get_settings()
        assert reloaded.download_dir == custom_dir
        assert reloaded.default_format == "mp3"
        assert reloaded.theme == "light"
        assert reloaded.max_concurrent_downloads == 4

        restored = service.restore_defaults()
        assert restored.theme == "dark"
        assert restored.default_format == "mp4"
    finally:
        db.close()
