"""Headless smoke tests for the PySide6 MainWindow."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402
from src.database.db import Database  # noqa: E402
from src.services.download_service import DownloadService  # noqa: E402
from src.services.history_service import HistoryService  # noqa: E402
from src.services.settings_service import SettingsService  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def test_main_window_initializes_and_switches_pages(qapp, tmp_path: Path) -> None:
    db = Database(tmp_path / "ui_test.db")
    download_service = DownloadService(max_workers=1)
    try:
        window = MainWindow(
            download_service=download_service,
            history_service=HistoryService(db),
            settings_service=SettingsService(db),
        )
        assert window.pages.count() == 4
        window.sidebar.setCurrentRow(1)
        assert window.pages.currentIndex() == 1
        window.sidebar.setCurrentRow(2)
        assert window.pages.currentIndex() == 2
        window.sidebar.setCurrentRow(3)
        assert window.pages.currentIndex() == 3
        window.close()
    finally:
        download_service.shutdown(wait=False)
        db.close()
