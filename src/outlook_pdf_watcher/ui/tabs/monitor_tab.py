"""
Tab for configuring background monitoring interval, backfill behavior, and notifications.
"""

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import AppConfig


class MonitorConfigTab(QWidget):
    """Tab configuring polling cycles, backfill scan period, and Windows toast alerts."""

    config_changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)

        # 1. Polling Cycle
        poll_group = QGroupBox("⏱️ Chu kỳ kiểm tra hòm thư tự động")
        form_poll = QFormLayout(poll_group)
        form_poll.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(5, 3600)
        self.interval_spin.setValue(30)
        self.interval_spin.setSuffix(" giây")
        self.interval_spin.valueChanged.connect(self.config_changed.emit)
        form_poll.addRow("<b>Khoảng cách giữa các lần quét:</b>", self.interval_spin)

        poll_hint = QLabel("💡 30 - 60 giây là chu kỳ lý tưởng để không làm quá tải máy chủ email.")
        poll_hint.setStyleSheet("color: #888888; font-size: 11px;")
        form_poll.addRow("", poll_hint)

        main_layout.addWidget(poll_group)

        # 2. Startup Mode & Backfill
        mode_group = QGroupBox("🔍 Chế độ quét khi khởi động")
        form_mode = QFormLayout(mode_group)
        form_mode.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        mode_layout = QHBoxLayout()
        self.radio_backfill = QRadioButton("Quét bù các ngày trước (Backfill)")
        self.radio_backfill.setChecked(True)
        self.radio_backfill.toggled.connect(self._on_mode_toggled)

        self.radio_latest = QRadioButton("Chỉ quét email mới nhất")
        self.radio_latest.toggled.connect(self._on_mode_toggled)

        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.radio_backfill)
        self.mode_group.addButton(self.radio_latest)

        mode_layout.addWidget(self.radio_backfill)
        mode_layout.addWidget(self.radio_latest)
        mode_layout.addStretch()
        form_mode.addRow("<b>Chế độ khởi động:</b>", mode_layout)

        self.backfill_spin = QSpinBox()
        self.backfill_spin.setRange(1, 180)
        self.backfill_spin.setValue(7)
        self.backfill_spin.setSuffix(" ngày")
        self.backfill_spin.valueChanged.connect(self.config_changed.emit)
        form_mode.addRow("<b>Số ngày quét bù:</b>", self.backfill_spin)

        mode_hint = QLabel("💡 Giúp quét và tải lại các email gửi đến trong kỳ nghỉ lễ hoặc khi máy tính tắt nguồn.")
        mode_hint.setStyleSheet("color: #888888; font-size: 11px;")
        form_mode.addRow("", mode_hint)

        main_layout.addWidget(mode_group)

        # 3. Desktop Notifications
        notify_group = QGroupBox("🔔 Thông báo Desktop (Windows Toast)")
        layout_notify = QVBoxLayout(notify_group)

        self.notify_saved_check = QCheckBox("Hiển thị thông báo khi lưu thành công tệp PDF mới")
        self.notify_saved_check.setChecked(True)
        self.notify_saved_check.toggled.connect(self.config_changed.emit)
        layout_notify.addWidget(self.notify_saved_check)

        self.notify_error_check = QCheckBox("Hiển thị thông báo khi gặp lỗi nghiêm trọng (mất mạng, sai mật khẩu)")
        self.notify_error_check.setChecked(True)
        self.notify_error_check.toggled.connect(self.config_changed.emit)
        layout_notify.addWidget(self.notify_error_check)

        main_layout.addWidget(notify_group)

        # 4. Database Path
        db_group = QGroupBox("🗄️ Cơ sở dữ liệu trạng thái (SQLite)")
        form_db = QFormLayout(db_group)
        self.db_input = QLineEdit("data/watcher_state.db")
        self.db_input.textChanged.connect(self.config_changed.emit)
        form_db.addRow("<b>Đường dẫn tệp SQLite:</b>", self.db_input)
        main_layout.addWidget(db_group)

        main_layout.addStretch()

    def _on_mode_toggled(self) -> None:
        self.backfill_spin.setEnabled(self.radio_backfill.isChecked())
        self.config_changed.emit()

    def load_from_config(self, config: AppConfig) -> None:
        self.interval_spin.setValue(config.monitor.poll_interval_seconds)
        if config.monitor.startup_mode == "latest":
            self.radio_latest.setChecked(True)
        else:
            self.radio_backfill.setChecked(True)
        self.backfill_spin.setValue(config.monitor.backfill_days)
        self.backfill_spin.setEnabled(self.radio_backfill.isChecked())
        self.notify_saved_check.setChecked(config.monitor.notify_on_saved)
        self.notify_error_check.setChecked(config.monitor.notify_on_error)
        self.db_input.setText(str(config.database.path))

    def apply_to_dict(self, data: dict) -> None:
        mode = "latest" if self.radio_latest.isChecked() else "backfill"
        data["monitor"] = {
            "poll_interval_seconds": self.interval_spin.value(),
            "startup_mode": mode,
            "backfill_days": self.backfill_spin.value(),
            "notify_on_saved": self.notify_saved_check.isChecked(),
            "notify_on_error": self.notify_error_check.isChecked(),
        }
        data["database"] = {
            "path": self.db_input.text().strip() or "data/watcher_state.db",
        }
