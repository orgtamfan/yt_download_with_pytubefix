"""Settings page for configuring download directory, defaults, and theme."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.database.models import AppSettings
from src.services.settings_service import SettingsService


class SettingsPage(QWidget):
    """Allows users to customize download and appearance preferences."""

    settings_saved = Signal(object)

    def __init__(self, settings_service: SettingsService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings_service = settings_service

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QLabel("Settings")
        header.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(header)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(14)

        dir_row = QHBoxLayout()
        self.dir_input = QLineEdit()
        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(self._browse_directory)
        dir_row.addWidget(self.dir_input, stretch=1)
        dir_row.addWidget(browse_btn)
        form.addRow("Download Directory:", dir_row)

        self.format_combo = QComboBox()
        self.format_combo.addItems(["mp4", "avi", "mp3", "m4a"])
        form.addRow("Default Format:", self.format_combo)

        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["360p", "480p", "720p", "1080p", "best"])
        form.addRow("Default Quality:", self.quality_combo)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        form.addRow("Theme:", self.theme_combo)

        self.template_input = QLineEdit()
        form.addRow("Filename Template:", self.template_input)

        self.concurrency_spin = QSpinBox()
        self.concurrency_spin.setRange(1, 5)
        form.addRow("Max Concurrent Downloads:", self.concurrency_spin)

        layout.addWidget(card)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save)

        restore_btn = QPushButton("Restore Defaults")
        restore_btn.clicked.connect(self._restore_defaults)

        btn_row.addWidget(save_btn)
        btn_row.addWidget(restore_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)
        layout.addStretch(1)

        self.load_settings(self._settings_service.get_settings())

    def load_settings(self, settings: AppSettings) -> None:
        """Populate form controls from AppSettings."""
        self.dir_input.setText(str(settings.download_dir))
        self.format_combo.setCurrentText(settings.default_format)
        self.quality_combo.setCurrentText(settings.default_quality)
        self.theme_combo.setCurrentText(settings.theme)
        self.template_input.setText(settings.filename_template)
        self.concurrency_spin.setValue(settings.max_concurrent_downloads)

    def _browse_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Select Download Directory",
            self.dir_input.text() or str(Path.home()),
        )
        if selected:
            self.dir_input.setText(selected)

    def _save(self) -> None:
        try:
            updated = self._settings_service.save_settings(
                AppSettings(
                    download_dir=Path(self.dir_input.text().strip()),
                    default_format=self.format_combo.currentText(),
                    default_quality=self.quality_combo.currentText(),
                    theme=self.theme_combo.currentText(),
                    filename_template=self.template_input.text().strip() or "{title}",
                    max_concurrent_downloads=self.concurrency_spin.value(),
                )
            )
            self.load_settings(updated)
            self.settings_saved.emit(updated)
            QMessageBox.information(self, "Settings Saved", "Your preferences have been saved.")
        except Exception as exc:
            QMessageBox.warning(self, "Invalid Settings", str(exc))

    def _restore_defaults(self) -> None:
        restored = self._settings_service.restore_defaults()
        self.load_settings(restored)
        self.settings_saved.emit(restored)
        QMessageBox.information(self, "Defaults Restored", "Default settings have been restored.")
