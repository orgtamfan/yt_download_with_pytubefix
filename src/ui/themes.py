"""Light and dark Qt stylesheets for the desktop application."""

from __future__ import annotations

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #14171f;
    color: #e6e9ef;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QListWidget#Sidebar {
    background-color: #1b202b;
    border: none;
    border-right: 1px solid #2b3242;
    padding: 8px;
    outline: none;
}
QListWidget#Sidebar::item {
    padding: 10px 14px;
    border-radius: 6px;
    margin-bottom: 4px;
}
QListWidget#Sidebar::item:selected {
    background-color: #2f6fed;
    color: #ffffff;
    font-weight: 600;
}
QListWidget#Sidebar::item:hover:!selected {
    background-color: #242a38;
}
QFrame#Card {
    background-color: #1c212c;
    border: 1px solid #2c3344;
    border-radius: 10px;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #12151c;
    border: 1px solid #30384b;
    border-radius: 6px;
    padding: 7px 10px;
    color: #e6e9ef;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #4b83f2;
}
QPushButton {
    background-color: #272e3d;
    border: 1px solid #374055;
    border-radius: 6px;
    padding: 7px 14px;
    color: #e6e9ef;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #313a4d;
}
QPushButton#PrimaryButton {
    background-color: #2f6fed;
    border-color: #2f6fed;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#PrimaryButton:hover {
    background-color: #3d7cf5;
}
QPushButton#DangerButton {
    background-color: #b93848;
    border-color: #b93848;
    color: #ffffff;
}
QTableWidget {
    background-color: #181c26;
    border: 1px solid #2c3344;
    border-radius: 8px;
    gridline-color: #262c3a;
}
QHeaderView::section {
    background-color: #202634;
    color: #cfd6e4;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #2c3344;
    font-weight: 600;
}
QProgressBar {
    background-color: #12151c;
    border: 1px solid #2c3344;
    border-radius: 5px;
    text-align: center;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #2f6fed;
    border-radius: 4px;
}
"""

LIGHT_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #f4f6fa;
    color: #1e2430;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QListWidget#Sidebar {
    background-color: #ffffff;
    border: none;
    border-right: 1px solid #dce2ec;
    padding: 8px;
    outline: none;
}
QListWidget#Sidebar::item {
    padding: 10px 14px;
    border-radius: 6px;
    margin-bottom: 4px;
}
QListWidget#Sidebar::item:selected {
    background-color: #2f6fed;
    color: #ffffff;
    font-weight: 600;
}
QListWidget#Sidebar::item:hover:!selected {
    background-color: #eef2f8;
}
QFrame#Card {
    background-color: #ffffff;
    border: 1px solid #dce2ec;
    border-radius: 10px;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #ffffff;
    border: 1px solid #cbd3e1;
    border-radius: 6px;
    padding: 7px 10px;
    color: #1e2430;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #2f6fed;
}
QPushButton {
    background-color: #eef2f8;
    border: 1px solid #cfd7e5;
    border-radius: 6px;
    padding: 7px 14px;
    color: #1e2430;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #e2e8f2;
}
QPushButton#PrimaryButton {
    background-color: #2f6fed;
    border-color: #2f6fed;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#PrimaryButton:hover {
    background-color: #255ed4;
}
QPushButton#DangerButton {
    background-color: #d64556;
    border-color: #d64556;
    color: #ffffff;
}
QTableWidget {
    background-color: #ffffff;
    border: 1px solid #dce2ec;
    border-radius: 8px;
    gridline-color: #e7ecf4;
}
QHeaderView::section {
    background-color: #f0f3f8;
    color: #364152;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #dce2ec;
    font-weight: 600;
}
QProgressBar {
    background-color: #eef2f8;
    border: 1px solid #cbd3e1;
    border-radius: 5px;
    text-align: center;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #2f6fed;
    border-radius: 4px;
}
"""


def get_stylesheet(theme: str) -> str:
    """Return the QSS stylesheet for 'dark' or 'light' theme."""
    return LIGHT_STYLESHEET if theme == "light" else DARK_STYLESHEET
