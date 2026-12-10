"""Desktop application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from src.database.db import Database
from src.services.download_service import DownloadService
from src.services.history_service import HistoryService
from src.services.settings_service import SettingsService
from src.ui.main_window import MainWindow
from src.utils.logger import setup_logging


def main() -> int:
    """Launch the PySide6 desktop application."""
    log_path = Path.home() / ".yt_download_with_pytubefix" / "app.log"
    setup_logging(log_path)

    db = Database()
    history_service = HistoryService(db)
    settings_service = SettingsService(db)
    settings = settings_service.get_settings()
    download_service = DownloadService(max_workers=settings.max_concurrent_downloads)

    app = QApplication(sys.argv)
    app.setApplicationName("YT Download with PyTubeFix")

    window = MainWindow(
        download_service=download_service,
        history_service=history_service,
        settings_service=settings_service,
    )
    window.show()

    try:
        return app.exec()
    finally:
        download_service.shutdown(wait=False)
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
