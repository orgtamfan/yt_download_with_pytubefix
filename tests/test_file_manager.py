"""Tests for filesystem helpers."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from src.core.exceptions import FileAlreadyExistsError, InsufficientDiskSpaceError
from src.utils.file_manager import (
    check_disk_space,
    clean_filename,
    ensure_output_dir,
    remove_temp_file,
    resolve_output_path,
)


def test_clean_filename_sanitizes_invalid_chars() -> None:
    assert clean_filename('My: "Test" <Video>?/\\|*') == "My Test Video"
    assert clean_filename("   ...", fallback_index=3) == "Video_3"


def test_ensure_output_dir_creates_directory(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "downloads"
    created = ensure_output_dir(target)
    assert created.is_dir()


def test_resolve_output_path_respects_overwrite(tmp_path: Path) -> None:
    existing = tmp_path / "sample.mp4"
    existing.write_text("old", encoding="utf-8")

    with pytest.raises(FileAlreadyExistsError):
        resolve_output_path(tmp_path, "sample", "mp4", overwrite=False)

    resolved = resolve_output_path(tmp_path, "sample", "mp4", overwrite=True)
    assert resolved == existing
    assert not existing.exists()


def test_remove_temp_file(tmp_path: Path) -> None:
    temp = tmp_path / "temp.part"
    temp.write_text("data", encoding="utf-8")
    remove_temp_file(temp)
    assert not temp.exists()
    remove_temp_file(tmp_path / "missing.part")


def test_check_disk_space_raises_when_insufficient(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.disk_usage", lambda _path: SimpleNamespace(total=1000, used=900, free=100))
    with pytest.raises(InsufficientDiskSpaceError):
        check_disk_space(tmp_path, 500)
