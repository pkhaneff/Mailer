"""
Application launcher for Outlook PDF Watcher Desktop UI.
"""

from pathlib import Path
import sys
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import QApplication
import qdarktheme

from outlook_pdf_watcher.ui.main_window import MainWindow
from outlook_pdf_watcher.ui.theme import logo_icon, stylesheet


def run_ui(config_path: str | Path = "config.yaml") -> int:
    """Launch the PyQt6 Desktop Application."""
    # Enable high-DPI scaling
    app = QApplication(sys.argv)
    app.setApplicationName("MailLingerK")
    app.setOrganizationName("MailLingerK")
    app.setWindowIcon(logo_icon())

    # Modern dark theme
    if hasattr(qdarktheme, "setup_theme"):
        qdarktheme.setup_theme("dark")
    elif hasattr(qdarktheme, "load_stylesheet"):
        app.setStyleSheet(qdarktheme.load_stylesheet("dark"))
    app.setStyleSheet(stylesheet())

    # Set readable font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = MainWindow(config_path=config_path)
    window.show()

    return app.exec()


if __name__ == "__main__":
    cfg = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    sys.exit(run_ui(cfg))
