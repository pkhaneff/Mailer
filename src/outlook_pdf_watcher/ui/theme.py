"""Shared visual language for the MailLingerK desktop application."""

from pathlib import Path
import sys

from PyQt6.QtGui import QIcon


ACCENT = "#ff5a60"
ACCENT_HOVER = "#ff7075"
BG = "#101216"
SURFACE = "#181b21"
SURFACE_RAISED = "#20242c"
BORDER = "#303641"
TEXT = "#f6f7fb"
MUTED = "#9ba3b2"


def logo_path() -> Path:
    """Return the logo path both from source and a PyInstaller bundle."""
    candidates = [
        Path(getattr(sys, "_MEIPASS", "")) / "outlook_pdf_watcher" / "assets" / "logo.svg",
        Path(__file__).resolve().parents[1] / "assets" / "logo.svg",
    ]
    return next((path for path in candidates if path.is_file()), candidates[-1])


def logo_icon() -> QIcon:
    return QIcon(str(logo_path()))


def stylesheet() -> str:
    """Return the application-wide dark, high-contrast stylesheet."""
    return f"""
        QWidget {{ color: {TEXT}; font-family: 'Segoe UI'; font-size: 10pt; }}
        QMainWindow, QWidget#centralWidget {{ background: {BG}; }}
        QTabWidget::pane {{ background: {BG}; border: 0; }}
        QTabBar {{ qproperty-drawBase: 0; }}
        QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 11px 14px; margin-right: 3px; min-height: 22px; border-bottom: 2px solid transparent; }}
        QTabBar::tab:hover {{ color: {TEXT}; background: {SURFACE}; }}
        QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; background: {SURFACE}; }}
        QGroupBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; margin-top: 14px; padding: 18px 14px 14px; font-weight: 600; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 16px; padding: 0 8px; color: {TEXT}; }}
        QLineEdit, QComboBox, QSpinBox {{ background: {SURFACE_RAISED}; border: 1px solid {BORDER}; border-radius: 8px; min-height: 36px; padding: 0 10px; selection-background-color: {ACCENT}; }}
        QTextEdit {{ background: {SURFACE_RAISED}; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 10px; selection-background-color: {ACCENT}; }}
        QComboBox {{ padding-right: 30px; }}
        QComboBox::drop-down {{ width: 28px; border: 0; border-left: 1px solid {BORDER}; }}
        QComboBox QAbstractItemView {{ background: {SURFACE_RAISED}; border: 1px solid {BORDER}; selection-background-color: #453039; padding: 4px; }}
        QSpinBox {{ padding-right: 28px; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 22px; border: 0; background: transparent; }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus {{ border: 1px solid {ACCENT}; }}
        QPushButton {{ background: {SURFACE_RAISED}; border: 1px solid {BORDER}; border-radius: 8px; min-height: 36px; padding: 0 14px; color: {TEXT}; }}
        QPushButton:hover {{ background: #2b313b; border-color: #555f70; }}
        QPushButton:pressed {{ background: #15181d; }}
        QPushButton:disabled {{ color: #687080; background: #171a20; }}
        QCheckBox, QRadioButton {{ spacing: 8px; min-height: 30px; }}
        QCheckBox::indicator, QRadioButton::indicator {{ width: 18px; height: 18px; }}
        QLabel {{ background: transparent; }}
        QTableWidget {{ background: {SURFACE}; alternate-background-color: #1c2027; border: 1px solid {BORDER}; border-radius: 10px; gridline-color: #292f38; selection-background-color: #442a30; selection-color: {TEXT}; }}
        QHeaderView::section {{ background: #242932; color: {MUTED}; border: 0; border-bottom: 1px solid {BORDER}; padding: 9px; font-weight: 600; }}
        QScrollBar:vertical {{ background: {BG}; width: 10px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: #3a424e; border-radius: 5px; min-height: 30px; }}
        QStatusBar {{ background: {SURFACE}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
        QToolTip {{ background: #2b313b; color: {TEXT}; border: 1px solid #566170; padding: 5px; }}
    """
