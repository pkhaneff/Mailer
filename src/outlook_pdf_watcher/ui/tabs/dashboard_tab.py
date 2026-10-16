"""
Dashboard tab showing real-time statistics, recent saved PDF attachments, and live logs.
"""

import os
from pathlib import Path
import subprocess
from typing import Any, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.persistence.database import Database
from outlook_pdf_watcher.persistence.repositories import MessageRepository


class StatCard(QFrame):
    """Visual metric card displaying a numeric counter with label."""

    def __init__(self, title: str, value: str = "0", color: str = "#4ec9b0", parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"background-color: #252526; border: 1px solid #3c3c3c; border-radius: 8px; padding: 10px;"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet("color: #888888; font-size: 11px; font-weight: bold;")
        layout.addWidget(self.lbl_title)

        self.lbl_value = QLabel(value)
        self.lbl_value.setStyleSheet(f"color: {color}; font-size: 22px; font-weight: bold;")
        layout.addWidget(self.lbl_value)

    def set_value(self, val: str) -> None:
        self.lbl_value.setText(str(val))


class DashboardTab(QWidget):
    """Main operational dashboard for monitoring, starting/stopping scans, and viewing recent files."""

    start_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    scan_once_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.db_path: Path = Path("data/watcher_state.db")
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)

        # 1. Top Control Bar & Status
        top_bar = QHBoxLayout()

        self.status_badge = QLabel("⚪ Đang dừng")
        self.status_badge.setStyleSheet(
            "background-color: #333333; color: #ffffff; padding: 6px 14px; border-radius: 6px; font-weight: bold;"
        )
        top_bar.addWidget(self.status_badge)

        self.btn_start = QPushButton("▶ Bắt đầu theo dõi")
        self.btn_start.setFixedHeight(34)
        self.btn_start.setStyleSheet(
            "background-color: #0e639c; color: white; font-weight: bold; padding: 0 16px; border-radius: 4px;"
        )
        self.btn_start.clicked.connect(self.start_requested.emit)
        top_bar.addWidget(self.btn_start)

        self.btn_stop = QPushButton("⏸ Tạm dừng")
        self.btn_stop.setFixedHeight(34)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setStyleSheet(
            "background-color: #5a5d5e; color: white; font-weight: bold; padding: 0 16px; border-radius: 4px;"
        )
        self.btn_stop.clicked.connect(self.stop_requested.emit)
        top_bar.addWidget(self.btn_stop)

        self.btn_scan_once = QPushButton("⚡ Quét ngay")
        self.btn_scan_once.setFixedHeight(34)
        self.btn_scan_once.setStyleSheet("padding: 0 16px; font-weight: bold;")
        self.btn_scan_once.clicked.connect(self.scan_once_requested.emit)
        top_bar.addWidget(self.btn_scan_once)

        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        # 2. Metric Cards Grid
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)

        self.card_saved = StatCard("📄 TỔNG SỐ PDF ĐÃ LƯU", "0", color="#4ec9b0")
        self.card_messages = StatCard("✉️ EMAIL ĐÃ XỬ LÝ", "0", color="#9cdcfe")
        self.card_errors = StatCard("⚠️ LỖI GẶP PHẢI", "0", color="#f48771")

        cards_layout.addWidget(self.card_saved, 1)
        cards_layout.addWidget(self.card_messages, 1)
        cards_layout.addWidget(self.card_errors, 1)
        main_layout.addLayout(cards_layout)

        # 3. Recent Attachments Table
        recent_group = QGroupBox("📑 Tệp PDF đã tải về gần đây")
        recent_layout = QVBoxLayout(recent_group)

        self.table_recent = QTableWidget(0, 6)
        self.table_recent.setHorizontalHeaderLabels([
            "Thời gian lưu",
            "Khách hàng",
            "Người gửi",
            "Tên tệp PDF",
            "Dung lượng",
            "Hành động",
        ])
        self.table_recent.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recent.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recent.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recent.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table_recent.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recent.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recent.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_recent.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        recent_layout.addWidget(self.table_recent)

        main_layout.addWidget(recent_group, 2)

        # 4. Live Log Console
        log_group = QGroupBox("📜 Nhật ký hoạt động thời gian thực (Live Log)")
        log_layout = QVBoxLayout(log_group)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(
            "background-color: #181818; color: #cccccc; font-family: 'Consolas', 'Courier New', monospace; "
            "font-size: 11px; border: none; padding: 4px;"
        )
        log_layout.addWidget(self.log_text)

        log_btn_bar = QHBoxLayout()
        self.btn_clear_log = QPushButton("🧹 Xóa nhật ký")
        self.btn_clear_log.clicked.connect(self.log_text.clear)
        log_btn_bar.addStretch()
        log_btn_bar.addWidget(self.btn_clear_log)
        log_layout.addLayout(log_btn_bar)

        main_layout.addWidget(log_group, 1)

    def set_monitoring_state(self, running: bool) -> None:
        """Update buttons and status badge to reflect active / inactive monitoring."""
        self.btn_start.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.btn_scan_once.setEnabled(not running)

        if running:
            self.status_badge.setText("🟢 Đang theo dõi...")
            self.status_badge.setStyleSheet(
                "background-color: #1e4620; color: #4ec9b0; padding: 6px 14px; border-radius: 6px; font-weight: bold;"
            )
        else:
            self.status_badge.setText("⚪ Đang dừng")
            self.status_badge.setStyleSheet(
                "background-color: #333333; color: #ffffff; padding: 6px 14px; border-radius: 6px; font-weight: bold;"
            )

    def set_scanning_state(self) -> None:
        self.status_badge.setText("🟡 Đang quét hộp thư...")
        self.status_badge.setStyleSheet(
            "background-color: #4d3800; color: #dcdcaa; padding: 6px 14px; border-radius: 6px; font-weight: bold;"
        )

    def append_log(self, level: str, message: str) -> None:
        """Append a colored log message to the log viewer."""
        color = "#cccccc"
        if level in ("WARNING", "WARN"):
            color = "#dcdcaa"
        elif level in ("ERROR", "FATAL", "CRITICAL"):
            color = "#f48771"
        elif level == "INFO":
            color = "#9cdcfe"

        html_line = f"<span style='color: {color};'>[{level}] {message}</span>"
        self.log_text.append(html_line)

    def refresh_stats_and_table(self, db_path: Path) -> None:
        """Query SQLite database and update metric cards and recent files table."""
        self.db_path = db_path
        if not db_path.exists():
            return

        try:
            db = Database(db_path=db_path)
            repo = MessageRepository(database=db)
            stats = repo.get_summary_stats()

            total_pdfs = stats.get("total_attachments", 0)
            total_msgs = sum(count for k, count in stats.items() if k != "total_attachments")
            total_err = stats.get("error", 0)

            self.card_saved.set_value(str(total_pdfs))
            self.card_messages.set_value(str(total_msgs))
            self.card_errors.set_value(str(total_err))

            # Query recent files
            recent_items = repo.get_recent_attachments(limit=30)
            self._render_recent_table(recent_items)
        except Exception as exc:
            self.append_log("ERROR", f"Không thể tải thống kê DB: {exc}")

    def _render_recent_table(self, items: list[dict[str, Any]]) -> None:
        self.table_recent.setRowCount(0)
        for row_idx, item in enumerate(items):
            self.table_recent.insertRow(row_idx)

            # Saved At
            saved_at = item.get("saved_at", "")[:19].replace("T", " ")
            self.table_recent.setItem(row_idx, 0, QTableWidgetItem(saved_at))

            # Customer
            cust_id = item.get("customer_id", "")
            self.table_recent.setItem(row_idx, 1, QTableWidgetItem(cust_id))

            # Sender
            sender = item.get("sender", "")
            self.table_recent.setItem(row_idx, 2, QTableWidgetItem(sender))

            # Original Filename
            orig_name = item.get("original_name", "")
            name_item = QTableWidgetItem(orig_name)
            name_item.setToolTip(item.get("saved_path", ""))
            self.table_recent.setItem(row_idx, 3, name_item)

            # Size
            size_bytes = item.get("size_bytes", 0)
            if size_bytes > 1024 * 1024:
                size_str = f"{size_bytes / (1024*1024):.1f} MB"
            elif size_bytes > 1024:
                size_str = f"{size_bytes / 1024:.1f} KB"
            else:
                size_str = f"{size_bytes} B"
            self.table_recent.setItem(row_idx, 4, QTableWidgetItem(size_str))

            # Actions (Open File & Open Folder)
            path_str = item.get("saved_path", "")
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(6)

            btn_open_file = QPushButton("📄 Mở")
            btn_open_file.setToolTip("Mở tệp PDF bằng ứng dụng mặc định")
            btn_open_file.clicked.connect(lambda _, p=path_str: self._open_file(p))
            action_layout.addWidget(btn_open_file)

            btn_open_folder = QPushButton("📂 Thư mục")
            btn_open_folder.setToolTip("Mở thư mục chứa file trong Windows Explorer")
            btn_open_folder.clicked.connect(lambda _, p=path_str: self._open_folder(p))
            action_layout.addWidget(btn_open_folder)

            self.table_recent.setCellWidget(row_idx, 5, action_widget)

    def _open_file(self, file_path: str) -> None:
        p = Path(file_path)
        if not p.exists():
            self.append_log("WARNING", f"Tệp không tồn tại trên ổ đĩa: {file_path}")
            return
        try:
            os.startfile(str(p))
        except Exception as exc:
            self.append_log("ERROR", f"Không thể mở tệp: {exc}")

    def _open_folder(self, file_path: str) -> None:
        p = Path(file_path)
        parent_dir = p.parent if p.exists() else Path(file_path).parent
        if not parent_dir.exists():
            self.append_log("WARNING", f"Thư mục không tồn tại: {parent_dir}")
            return
        try:
            # Highlight file in Windows Explorer if file exists
            if p.exists():
                subprocess.Popen(f'explorer /select,"{p}"')
            else:
                os.startfile(str(parent_dir))
        except Exception as exc:
            self.append_log("ERROR", f"Không thể mở thư mục: {exc}")
