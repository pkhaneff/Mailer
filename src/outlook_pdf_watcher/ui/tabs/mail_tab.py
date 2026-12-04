"""
Tab for configuring Email server connection and testing credentials.
"""

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import AppConfig, EmailConfig, has_password, set_password
from outlook_pdf_watcher.ui.worker import TestConnectionWorker


class MailConfigTab(QWidget):
    """Tab allowing intuitive setup of email server credentials and connection testing."""

    config_changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._test_worker: Optional[TestConnectionWorker] = None
        self._init_ui()

    def _init_ui(self) -> None:
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        main_layout = QVBoxLayout(content)
        main_layout.setContentsMargins(8, 8, 8, 12)
        main_layout.setSpacing(14)

        outlook_hint = QLabel(
            "Kết nối trực tiếp hộp thư Microsoft 365/Outlook bằng IMAP bảo mật. "
            "Bạn có thể mở Outlook Web hoặc Outlook App song song; dữ liệu vẫn đồng bộ trên cùng mailbox."
        )
        outlook_hint.setWordWrap(True)
        outlook_hint.setStyleSheet("color: #cdd3df; background: #2a1d22; border: 1px solid #58323a; border-radius: 10px; padding: 10px 12px;")
        main_layout.addWidget(outlook_hint)

        # 1. Server Settings Group
        server_group = QGroupBox("🌐 Cấu hình máy chủ thư điện tử (Mail Server)")
        form_server = QVBoxLayout(server_group)
        form_server.setContentsMargins(18, 24, 18, 16)
        form_server.setSpacing(7)

        # Protocol
        self.protocol_combo = QComboBox()
        self.protocol_combo.addItems(["IMAP (Khuyến nghị cho Outlook/Gmail)", "POP3"])
        self.protocol_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.protocol_combo.setMinimumContentsLength(25)
        self.protocol_combo.currentIndexChanged.connect(self._on_protocol_changed)
        form_server.addWidget(QLabel("Giao thức (Protocol)"))
        form_server.addWidget(self.protocol_combo)

        preset_row = QHBoxLayout()
        preset_label = QLabel("Cấu hình nhanh:")
        preset_label.setStyleSheet("color: #9ba3b2;")
        preset_row.addWidget(preset_label)
        outlook_preset = QPushButton("Microsoft 365 / Outlook")
        outlook_preset.clicked.connect(self._apply_outlook_preset)
        preset_row.addWidget(outlook_preset)
        preset_row.addStretch()
        form_server.addLayout(preset_row)

        # Host
        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("Ví dụ: imap.outlook.com hoặc imap.example.com")
        self.host_input.textChanged.connect(self.config_changed.emit)
        form_server.addWidget(QLabel("Địa chỉ máy chủ (Host)"))
        form_server.addWidget(self.host_input)

        # Port & SSL
        port_ssl_layout = QHBoxLayout()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(993)
        self.port_spin.valueChanged.connect(self.config_changed.emit)
        port_ssl_layout.addWidget(self.port_spin)

        self.ssl_check = QCheckBox("Sử dụng mã hóa an toàn SSL/TLS")
        self.ssl_check.setChecked(True)
        self.ssl_check.toggled.connect(self.config_changed.emit)
        port_ssl_layout.addWidget(self.ssl_check)
        port_ssl_layout.addStretch()
        form_server.addWidget(QLabel("Cổng kết nối (Port)"))
        form_server.addLayout(port_ssl_layout)

        # Folder
        self.folder_input = QLineEdit("INBOX")
        self.folder_input.setPlaceholderText("INBOX")
        self.folder_input.textChanged.connect(self.config_changed.emit)
        form_server.addWidget(QLabel("Hộp thư theo dõi"))
        form_server.addWidget(self.folder_input)

        # Timeout
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 120)
        self.timeout_spin.setValue(30)
        self.timeout_spin.setSuffix(" giây")
        form_server.addWidget(QLabel("Thời gian chờ (Timeout)"))
        form_server.addWidget(self.timeout_spin)

        main_layout.addWidget(server_group)

        # 2. Authentication Group
        auth_group = QGroupBox("🔐 Tài khoản & Mật khẩu")
        form_auth = QGridLayout(auth_group)
        form_auth.setContentsMargins(18, 24, 18, 16)
        form_auth.setHorizontalSpacing(16)
        form_auth.setVerticalSpacing(10)
        form_auth.setColumnStretch(1, 1)

        # Username
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("Ví dụ: user@company.com")
        self.user_input.textChanged.connect(self._on_user_changed)
        form_auth.addWidget(QLabel("Tài khoản Email:"), 0, 0)
        form_auth.addWidget(self.user_input, 0, 1)

        # Password
        pwd_layout = QHBoxLayout()
        self.pwd_input = QLineEdit()
        self.pwd_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pwd_input.setPlaceholderText("Nhập mật khẩu mới (hoặc để trống nếu đã lưu)")
        pwd_layout.addWidget(self.pwd_input, 1)

        self.btn_toggle_pwd = QPushButton("👁 Hiện")
        self.btn_toggle_pwd.setFixedWidth(60)
        self.btn_toggle_pwd.clicked.connect(self._toggle_pwd_visibility)
        pwd_layout.addWidget(self.btn_toggle_pwd)
        form_auth.addWidget(QLabel("Mật khẩu:"), 1, 0)
        form_auth.addLayout(pwd_layout, 1, 1)

        # Credential Manager Status
        self.cred_status_label = QLabel()
        self.cred_status_label.setWordWrap(True)
        self.cred_status_label.setStyleSheet("color: #888888; font-size: 11px;")
        form_auth.addWidget(self.cred_status_label, 2, 1)

        main_layout.addWidget(auth_group)

        # 3. Connection Test Action Bar
        test_box = QHBoxLayout()
        self.btn_test_conn = QPushButton("🔍 Kiểm tra kết nối tới Máy chủ")
        self.btn_test_conn.setFixedHeight(36)
        self.btn_test_conn.setStyleSheet("font-weight: bold; padding: 0 15px;")
        self.btn_test_conn.clicked.connect(self._on_test_connection)
        test_box.addWidget(self.btn_test_conn)

        self.test_status_label = QLabel()
        test_box.addWidget(self.test_status_label, 1)
        main_layout.addLayout(test_box)

        main_layout.addStretch()
        scroll_area.setWidget(content)
        page_layout.addWidget(scroll_area)

    def _apply_outlook_preset(self) -> None:
        """Apply Microsoft 365 IMAP defaults shared by Outlook Web and desktop."""
        self.protocol_combo.setCurrentIndex(0)
        self.host_input.setText("outlook.office365.com")
        self.port_spin.setValue(993)
        self.ssl_check.setChecked(True)
        self.folder_input.setText("INBOX")

    def _on_protocol_changed(self, index: int) -> None:
        if index == 1:  # POP3
            if self.port_spin.value() == 993:
                self.port_spin.setValue(995)
        else:  # IMAP
            if self.port_spin.value() == 995:
                self.port_spin.setValue(993)
        self.config_changed.emit()

    def _toggle_pwd_visibility(self) -> None:
        if self.pwd_input.echoMode() == QLineEdit.EchoMode.Password:
            self.pwd_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_toggle_pwd.setText("Ẩn")
        else:
            self.pwd_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_toggle_pwd.setText("👁 Hiện")

    def _on_user_changed(self, user: str) -> None:
        clean_user = user.strip()
        if clean_user and has_password(clean_user):
            self.cred_status_label.setText(f"✓ Đã có mật khẩu an toàn cho '{clean_user}' trong Windows Credential Manager.")
            self.cred_status_label.setStyleSheet("color: #4ec9b0; font-size: 11px;")
        else:
            self.cred_status_label.setText("Chưa có mật khẩu lưu cho tài khoản này. Vui lòng nhập mật khẩu vào ô trên.")
            self.cred_status_label.setStyleSheet("color: #ce9178; font-size: 11px;")
        self.config_changed.emit()

    def _on_test_connection(self) -> None:
        user = self.user_input.text().strip()
        host = self.host_input.text().strip()
        if not user or not host:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Máy chủ (Host) và Tài khoản (Username).")
            return

        pwd = self.pwd_input.text()
        if not pwd:
            from outlook_pdf_watcher.config import get_password
            try:
                pwd = get_password(user)
            except Exception:
                QMessageBox.warning(self, "Chưa có mật khẩu", "Vui lòng nhập mật khẩu vào ô bên trên để kiểm tra kết nối.")
                self.pwd_input.setFocus()
                return

        protocol = "pop3" if self.protocol_combo.currentIndex() == 1 else "imap"
        from outlook_pdf_watcher.config import AppConfig, DatabaseConfig, MonitorConfig, StorageConfig
        from pathlib import Path

        temp_cfg = AppConfig(
            email=EmailConfig(
                host=host,
                username=user,
                port=self.port_spin.value(),
                protocol=protocol,
                use_ssl=self.ssl_check.isChecked(),
                folder=self.folder_input.text().strip() or "INBOX",
                timeout_seconds=self.timeout_spin.value(),
            ),
            storage=StorageConfig(root=Path("D:/Temp")),
            database=DatabaseConfig(),
            monitor=MonitorConfig(),
            customers=[],
        )

        self.btn_test_conn.setEnabled(False)
        self.test_status_label.setText("⏳ Đang thử kết nối tới máy chủ...")
        self.test_status_label.setStyleSheet("color: #dcdcaa;")

        self._test_worker = TestConnectionWorker(temp_cfg, pwd)
        self._test_worker.test_finished.connect(self._on_test_finished)
        self._test_worker.start()

    def _on_test_finished(self, success: bool, message: str) -> None:
        self.btn_test_conn.setEnabled(True)
        if success:
            self.test_status_label.setText("✓ Kết nối thành công!")
            self.test_status_label.setStyleSheet("color: #4ec9b0; font-weight: bold;")
            QMessageBox.information(self, "Kiểm tra kết nối", message)
        else:
            self.test_status_label.setText("✗ Kết nối thất bại.")
            self.test_status_label.setStyleSheet("color: #f48771; font-weight: bold;")
            QMessageBox.critical(self, "Lỗi kết nối", message)

    def load_from_config(self, config: AppConfig) -> None:
        """Populate widgets from existing AppConfig."""
        self.protocol_combo.setCurrentIndex(1 if config.email.protocol.lower() == "pop3" else 0)
        self.host_input.setText(config.email.host)
        self.port_spin.setValue(config.email.port)
        self.ssl_check.setChecked(config.email.use_ssl)
        self.folder_input.setText(config.email.folder)
        self.timeout_spin.setValue(config.email.timeout_seconds)
        self.user_input.setText(config.email.username)
        self._on_user_changed(config.email.username)

    def apply_to_dict(self, data: dict) -> None:
        """Update dictionary with current UI values."""
        protocol = "pop3" if self.protocol_combo.currentIndex() == 1 else "imap"
        data["email"] = {
            "protocol": protocol,
            "host": self.host_input.text().strip(),
            "port": self.port_spin.value(),
            "use_ssl": self.ssl_check.isChecked(),
            "username": self.user_input.text().strip(),
            "folder": self.folder_input.text().strip() or "INBOX",
            "timeout_seconds": self.timeout_spin.value(),
        }

    def save_credentials_if_provided(self) -> None:
        """If user typed a new password into the field, persist it securely into Windows Credential Manager."""
        new_pwd = self.pwd_input.text()
        user = self.user_input.text().strip()
        if new_pwd and user:
            set_password(user, new_pwd)
            self.pwd_input.clear()
            self._on_user_changed(user)
