"""Dashboard page for URL input, video preview, and starting downloads."""

from __future__ import annotations

from PySide6.QtCore import QThreadPool, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.video_info import VideoInfo
from src.database.models import AppSettings
from src.ui.qt_bridge import DownloadSignalBridge, VideoInfoWorker


def _format_duration(seconds: int | None) -> str:
    if seconds is None or seconds < 0:
        return "Unknown"
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


class DashboardPage(QWidget):
    """Main dashboard for inspecting YouTube URLs and queueing downloads."""

    download_requested = Signal(str, str, str, bool)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bridge = DownloadSignalBridge(self)
        self._bridge.info_fetched.connect(self._on_info_fetched)
        self._bridge.info_failed.connect(self._on_info_failed)
        self._current_info: VideoInfo | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QLabel("Dashboard")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(header)

        subtitle = QLabel("Paste a YouTube link to inspect formats or start downloading.")
        subtitle.setStyleSheet("color: #8b95a7;")
        layout.addWidget(subtitle)

        url_card = QFrame()
        url_card.setObjectName("Card")
        url_layout = QVBoxLayout(url_card)
        url_layout.setContentsMargins(16, 16, 16, 16)
        url_layout.setSpacing(12)

        input_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.inspect_button = QPushButton("Inspect")
        self.inspect_button.clicked.connect(self._inspect_url)
        self.download_button = QPushButton("Download")
        self.download_button.setObjectName("PrimaryButton")
        self.download_button.clicked.connect(self._emit_download)

        input_row.addWidget(self.url_input, stretch=1)
        input_row.addWidget(self.inspect_button)
        input_row.addWidget(self.download_button)
        url_layout.addLayout(input_row)

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("Format:"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(["mp4", "avi", "mp3", "m4a"])
        options_row.addWidget(self.format_combo)

        options_row.addWidget(QLabel("Quality:"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["360p", "480p", "720p", "1080p", "best"])
        options_row.addWidget(self.quality_combo)

        self.overwrite_checkbox = QCheckBox("Overwrite existing")
        options_row.addWidget(self.overwrite_checkbox)
        options_row.addStretch(1)
        url_layout.addLayout(options_row)

        layout.addWidget(url_card)

        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(16, 16, 16, 16)
        preview_layout.setSpacing(8)

        preview_title = QLabel("Video Preview")
        preview_title.setStyleSheet("font-size: 15px; font-weight: 600;")
        preview_layout.addWidget(preview_title)

        self.status_label = QLabel("No video inspected yet.")
        self.status_label.setWordWrap(True)
        preview_layout.addWidget(self.status_label)

        self.meta_title_label = QLabel("")
        self.meta_title_label.setWordWrap(True)
        self.meta_title_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        preview_layout.addWidget(self.meta_title_label)

        self.meta_details_label = QLabel("")
        self.meta_details_label.setWordWrap(True)
        preview_layout.addWidget(self.meta_details_label)

        layout.addWidget(preview_card)

        self.summary_label = QLabel("Active downloads: 0 | Queued: 0")
        self.summary_label.setStyleSheet("color: #8b95a7;")
        layout.addWidget(self.summary_label)
        layout.addStretch(1)

        self.apply_settings(settings)

    def apply_settings(self, settings: AppSettings) -> None:
        """Sync default format and quality selectors with user settings."""
        fmt_idx = self.format_combo.findText(settings.default_format)
        if fmt_idx >= 0:
            self.format_combo.setCurrentIndex(fmt_idx)
        qual_idx = self.quality_combo.findText(settings.default_quality)
        if qual_idx >= 0:
            self.quality_combo.setCurrentIndex(qual_idx)

    def update_summary(self, active_count: int, pending_count: int) -> None:
        """Update the active/pending summary footer."""
        self.summary_label.setText(
            f"Active downloads: {active_count} | Queued: {pending_count}"
        )

    def _inspect_url(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self.status_label.setText("Please enter a YouTube URL first.")
            return
        self.inspect_button.setEnabled(False)
        self.status_label.setText("Fetching video information...")
        self.meta_title_label.setText("")
        self.meta_details_label.setText("")
        worker = VideoInfoWorker(url, self._bridge)
        QThreadPool.globalInstance().start(worker)

    def _on_info_fetched(self, info: VideoInfo) -> None:
        self.inspect_button.setEnabled(True)
        self._current_info = info
        self.status_label.setText("Video information loaded.")
        self.meta_title_label.setText(info.title)
        resolutions = ", ".join(info.available_resolutions) or "Audio only"
        self.meta_details_label.setText(
            f"Channel: {info.author or 'Unknown'}  |  "
            f"Duration: {_format_duration(info.length_seconds)}  |  "
            f"Available resolutions: {resolutions}"
        )

    def _on_info_failed(self, message: str) -> None:
        self.inspect_button.setEnabled(True)
        self.status_label.setText(f"Error: {message}")
        self.meta_title_label.setText("")
        self.meta_details_label.setText("")

    def _emit_download(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self.status_label.setText("Please enter a YouTube URL to download.")
            return
        self.download_requested.emit(
            url,
            self.format_combo.currentText(),
            self.quality_combo.currentText(),
            self.overwrite_checkbox.isChecked(),
        )
        self.status_label.setText("Added to download queue.")
