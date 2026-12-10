"""Filesystem helpers for output directories, filenames, and temp cleanup."""

from __future__ import annotations

import shutil
from pathlib import Path

from src.core.exceptions import FileAlreadyExistsError, InsufficientDiskSpaceError

_INVALID_FILENAME_CHARS = set('<>:"/\\|?*')


def ensure_output_dir(directory: Path) -> Path:
    """Create the output directory if needed and verify it is a directory."""
    resolved = directory.expanduser()
    resolved.mkdir(parents=True, exist_ok=True)
    if not resolved.is_dir():
        raise NotADirectoryError(f"Output path is not a directory: {resolved}")
    return resolved


def clean_filename(title: str, fallback_index: int = 1, max_length: int = 80) -> str:
    """Sanitize a video title into a safe cross-platform filename stem."""
    if title:
        cleaned = "".join(
            ch for ch in title if ch not in _INVALID_FILENAME_CHARS and ord(ch) >= 32
        ).strip(" .")
    else:
        cleaned = ""

    if not cleaned:
        cleaned = f"Video_{fallback_index}"
    return cleaned[:max_length].rstrip(" .")


def remove_temp_file(path: str | Path | None) -> None:
    """Delete a temporary file if it exists, ignoring missing paths."""
    if not path:
        return
    temp = Path(path)
    if temp.exists():
        temp.unlink()


def check_disk_space(directory: Path, required_bytes: int | None) -> None:
    """Raise InsufficientDiskSpaceError when free space is below required_bytes."""
    if not required_bytes or required_bytes <= 0:
        return
    usage = shutil.disk_usage(directory)
    if usage.free < required_bytes:
        raise InsufficientDiskSpaceError(
            f"Not enough disk space in '{directory}'. "
            f"Required: {required_bytes // (1024 * 1024)} MB, "
            f"available: {usage.free // (1024 * 1024)} MB."
        )


def resolve_output_path(
    output_dir: Path,
    stem: str,
    extension: str,
    overwrite: bool = False,
) -> Path:
    """Resolve destination path and enforce overwrite policy."""
    ext = extension.lstrip(".")
    target = output_dir / f"{stem}.{ext}"
    if target.exists():
        if not overwrite:
            raise FileAlreadyExistsError(f"File already exists: '{target.name}'.")
        target.unlink()
    return target
