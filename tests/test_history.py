"""Tests for SQLite download history persistence."""

from pathlib import Path

from src.database.db import Database
from src.services.history_service import HistoryService


def test_history_record_list_delete_and_clear(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    try:
        service = HistoryService(db)
        downloaded_file = tmp_path / "sample.mp4"
        downloaded_file.write_text("content", encoding="utf-8")

        rec1 = service.record_download(
            title="Video 1",
            url="https://youtu.be/abc123XYZ",
            output_format="mp4",
            quality="720p",
            file_path=str(downloaded_file),
            status="Completed",
        )
        rec2 = service.record_download(
            title="Video 2",
            url="https://youtu.be/def456UVW",
            output_format="mp3",
            quality="480p",
            file_path="",
            status="Failed",
        )

        items = service.list_history()
        assert [item.id for item in items] == [rec2.id, rec1.id]

        assert rec1.id is not None
        service.delete_record(rec1.id)
        assert downloaded_file.exists()
        assert len(service.list_history()) == 1

        service.clear_history()
        assert service.list_history() == []
    finally:
        db.close()
