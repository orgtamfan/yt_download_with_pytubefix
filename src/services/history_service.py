"""Download history persistence service."""

from __future__ import annotations

from datetime import UTC, datetime

from src.database.db import Database
from src.database.models import DownloadRecord


class HistoryService:
    """Stores, lists, and removes local download history records."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def record_download(
        self,
        title: str,
        url: str,
        output_format: str,
        quality: str,
        file_path: str,
        status: str,
    ) -> DownloadRecord:
        """Insert a new download history record and return it."""
        created_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        cursor = self._db.execute(
            """
            INSERT INTO downloads (title, url, format, quality, file_path, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (title, url, output_format, quality, file_path, status, created_at),
        )
        return DownloadRecord(
            id=cursor.lastrowid,
            title=title,
            url=url,
            format=output_format,
            quality=quality,
            file_path=file_path,
            status=status,
            created_at=created_at,
        )

    def list_history(self, limit: int = 200) -> list[DownloadRecord]:
        """Return recent download history ordered newest first."""
        rows = self._db.fetch_all(
            """
            SELECT id, title, url, format, quality, file_path, status, created_at
            FROM downloads
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [
            DownloadRecord(
                id=int(row["id"]),
                title=str(row["title"]),
                url=str(row["url"]),
                format=str(row["format"]),
                quality=str(row["quality"]),
                file_path=str(row["file_path"]),
                status=str(row["status"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def delete_record(self, record_id: int) -> None:
        """Remove a single history record without deleting files on disk."""
        self._db.execute("DELETE FROM downloads WHERE id = ?", (record_id,))

    def clear_history(self) -> None:
        """Delete all history records."""
        self._db.execute("DELETE FROM downloads")
