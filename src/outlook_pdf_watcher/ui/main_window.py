"""
Main application window for Outlook PDF Watcher Desktop UI.
Connects configuration management, background scanning workers, system tray, and tab views.
"""

import logging
from pathlib import Path
import sys
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QSystemTrayIcon,
    QTabBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import (
    AppConfig,
    get_password,
    load_config,
    save_config,
)
from outlook_pdf_watcher.ui.log_handler import QLogEmitter, QtLogHandler
from outlook_pdf_watcher.ui.tabs.customers_tab import CustomersTab
from outlook_pdf_watcher.ui.tabs.dashboard_tab import DashboardTab
from outlook_pdf_watcher.ui.tabs.mail_tab import MailConfigTab
from outlook_pdf_watcher.ui.tabs.monitor_tab import MonitorConfigTab
from outlook_pdf_watcher.ui.tabs.storage_tab import StorageConfigTab
from outlook_pdf_watcher.ui.worker import ScannerWorker
from outlook_pdf_watcher.ui.theme import ACCENT, MUTED, logo_icon

logger = logging.getLogger("outlook_pdf_watcher.ui.main")


class MainWindow(QMainWindow):
    """Main window orchestrating all desktop UI components and background scanning."""

    def __init__(self, config_path: str | Path = "config.yaml", parent=None) -> None:
        super().__init__(parent)
        self.config_path = Path(config_path)
        self.config: Optional[AppConfig] = None
        self.worker: Optional[ScannerWorker] = None
        self._is_closing = False

        self.setWindowTitle("MailLingerK — Quản lý & Giám sát hóa đơn PDF")
        self.setWindowIcon(logo_icon())
        self.resize(1000, 720)
        self.setMinimumSize(850, 600)

        # Setup logging hook into UI
        self.log_emitter = QLogEmitter()
        self.log_handler = QtLogHandler(self.log_emitter)
        self.log_handler.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s - %(name)s - %(message)s", datefmt="%H:%M:%S")
        self.log_handler.setFormatter(formatter)
        logging.getLogger().addHandler(self.log_handler)

        self._init_ui()
        self._init_system_tray()
        self._load_config()

        # Connect log emitter to dashboard
        self.log_emitter.new_log.connect(self.tab_dashboard.append_log)

    def _init_ui(self) -> None:
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(24, 20, 24, 14)
        main_layout.setSpacing(16)

        header = QHBoxLayout()
        brand_icon = QLabel()
        brand_icon.setPixmap(logo_icon().pixmap(42, 42))
        header.addWidget(brand_icon)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_name = QLabel("MailLingerK")
        brand_name.setStyleSheet("font-size: 21px; font-weight: 700; color: #f6f7fb;")
        brand_subtitle = QLabel("Theo dõi PDF từ Outlook, tự động và an toàn")
        brand_subtitle.setStyleSheet(f"font-size: 10px; color: {MUTED};")
        brand_text.addWidget(brand_name)
        brand_text.addWidget(brand_subtitle)
        header.addLayout(brand_text)
        header.addStretch()
        compatibility = QLabel("●  Outlook Web  ·  Outlook App")
        compatibility.setStyleSheet(f"color: {ACCENT}; font-weight: 600; padding: 8px 12px; background: #2a1d22; border-radius: 8px;")
        header.addWidget(compatibility)
        main_layout.addLayout(header)

        # Tabs container
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        self.tab_dashboard = DashboardTab(self)
        self.tab_mail = MailConfigTab(self)
        self.tab_storage = StorageConfigTab(self)
        self.tab_customers = CustomersTab(self)
        self.tab_monitor = MonitorConfigTab(self)

        self.tabs.addTab(self.tab_dashboard, "Tổng quan")
        self.tabs.addTab(self.tab_mail, "Mail")
        self.tabs.addTab(self.tab_storage, "Lưu trữ")
        self.tabs.addTab(self.tab_customers, "Khách hàng")
        self.tabs.addTab(self.tab_monitor, "Tự động")
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabBar().setExpanding(False)

        main_layout.addWidget(self.tabs, 1)

        # Bottom Bar: Configuration persistence actions
        bottom_bar = QHBoxLayout()
        self.lbl_config_path = QLabel(f"Tệp cấu hình: {self.config_path.resolve()}")
        self.lbl_config_path.setStyleSheet("color: #888888; font-size: 11px;")
        bottom_bar.addWidget(self.lbl_config_path, 1)

        self.btn_reload = QPushButton("🔄 Nạp lại cấu hình")
        self.btn_reload.clicked.connect(self._load_config)
        bottom_bar.addWidget(self.btn_reload)

        self.btn_save = QPushButton("💾 Lưu toàn bộ cấu hình")
        self.btn_save.setFixedHeight(34)
        self.btn_save.setStyleSheet(
            "background-color: #2ea043; color: white; font-weight: bold; padding: 0 18px; border-radius: 4px;"
        )
        self.btn_save.clicked.connect(self._save_all_config)
        bottom_bar.addWidget(self.btn_save)

        main_layout.addLayout(bottom_bar)

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Sẵn sàng.")

        # Wire dashboard signals
        self.tab_dashboard.start_requested.connect(self.start_monitoring)
        self.tab_dashboard.stop_requested.connect(self.stop_monitoring)
        self.tab_dashboard.scan_once_requested.connect(self.run_scan_once)

    def _init_system_tray(self) -> None:
        """Create Windows System Tray Icon."""
        icon = logo_icon()
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip("MailLingerK")

        from PyQt6.QtWidgets import QMenu
        tray_menu = QMenu()

        act_show = QAction("Mở cửa sổ chính", self)
        act_show.triggered.connect(self.show_normal_and_raise)
        tray_menu.addAction(act_show)

        act_scan = QAction("Quét ngay bây giờ", self)
        act_scan.triggered.connect(self.run_scan_once)
        tray_menu.addAction(act_scan)

        tray_menu.addSeparator()

        act_quit = QAction("Thoát hoàn toàn", self)
        act_quit.triggered.connect(self._force_quit)
        tray_menu.addAction(act_quit)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_normal_and_raise()

    def show_normal_and_raise(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _force_quit(self) -> None:
        self._is_closing = True
        self.stop_monitoring()
        self.close()

    def changeEvent(self, event) -> None:
        # Optional: minimize to tray
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        if not self._is_closing:
            reply = QMessageBox.question(
                self,
                "Thu nhỏ hay Thoát?",
                "Bạn muốn thu nhỏ ứng dụng xuống khay hệ thống (System Tray) để tiếp tục giám sát "
                "hay muốn thoát hoàn toàn?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            # Yes = Minimize to tray, No = Exit completely, Cancel = Cancel
            if reply == QMessageBox.StandardButton.Yes:
                event.ignore()
                self.hide()
                self.tray_icon.showMessage(
                    "MailLingerK",
                    "Ứng dụng vẫn đang chạy ngầm dưới thanh tác vụ để theo dõi email.",
                    QSystemTrayIcon.MessageIcon.Information,
                    2000,
                )
                return
            elif reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return

        self.stop_monitoring()
        event.accept()

    def _load_config(self) -> None:
        if not self.config_path.exists():
            # Tự động nạp mẫu từ config.example.yaml nếu có (kể cả khi chạy file .exe đóng gói)
            example_candidates = [
                Path("config.example.yaml"),
                Path(getattr(sys, "_MEIPASS", ".")) / "config.example.yaml",
            ]
            for cand in example_candidates:
                if cand.is_file():
                    try:
                        import shutil
                        shutil.copyfile(cand, self.config_path)
                        self.tab_dashboard.append_log(
                            "INFO",
                            f"Đã tự động khởi tạo tệp cấu hình '{self.config_path.name}' từ cấu hình mẫu."
                        )
                        break
                    except Exception as err:
                        logger.warning("Không thể tự động sao chép config.example.yaml: %s", err)

        if not self.config_path.exists():
            self.tab_dashboard.append_log(
                "WARNING",
                f"Không tìm thấy {self.config_path}. Vui lòng nhập thông tin cấu hình và bấm 'Lưu toàn bộ cấu hình'."
            )
            return

        try:
            self.config = load_config(self.config_path)
            self.tab_mail.load_from_config(self.config)
            self.tab_storage.load_from_config(self.config)
            self.tab_customers.load_from_config(self.config)
            self.tab_monitor.load_from_config(self.config)

            self.tab_dashboard.refresh_stats_and_table(self.config.database.path)
            self.status_bar.showMessage(f"Đã nạp thành công cấu hình từ {self.config_path.name}.", 4000)
            self.tab_dashboard.append_log("INFO", f"Nạp cấu hình từ {self.config_path.resolve()} thành công.")
        except Exception as exc:
            logger.error("Failed to load config: %s", exc)
            QMessageBox.critical(self, "Lỗi đọc cấu hình", f"Không thể đọc file {self.config_path}:\n{exc}")
            self.tab_dashboard.append_log("ERROR", f"Lỗi đọc cấu hình: {exc}")

    def _save_all_config(self) -> None:
        """Collect configuration from all tabs, validate and persist to YAML & Windows Credential Manager."""
        data: dict = {}
        try:
            self.tab_mail.apply_to_dict(data)
            self.tab_storage.apply_to_dict(data)
            self.tab_customers.apply_to_dict(data)
            self.tab_monitor.apply_to_dict(data)

            # Save YAML
            save_config(data, self.config_path)

            # Save Password to Windows Credential Manager if entered
            self.tab_mail.save_credentials_if_provided()

            # Reload updated config
            self.config = load_config(self.config_path)
            self.status_bar.showMessage("Đã lưu toàn bộ cấu hình thành công!", 4000)
            self.tab_dashboard.append_log("INFO", "Cấu hình và mật khẩu đã được lưu thành công.")
            QMessageBox.information(
                self,
                "Lưu thành công",
                f"Cấu hình đã được lưu an toàn vào {self.config_path.name}.\n"
                f"Mật khẩu đã được mã hóa an toàn trong Windows Credential Manager.",
            )
        except Exception as exc:
            logger.error("Failed to save config: %s", exc)
            QMessageBox.critical(self, "Lỗi lưu cấu hình", f"Không thể lưu cấu hình:\n{exc}")
            self.tab_dashboard.append_log("ERROR", f"Lỗi lưu cấu hình: {exc}")

    def start_monitoring(self) -> None:
        """Start background polling worker."""
        if not self.config:
            QMessageBox.warning(self, "Chưa có cấu hình", "Vui lòng lưu cấu hình trước khi bắt đầu giám sát.")
            return

        try:
            password = get_password(self.config.email.username)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Chưa có mật khẩu",
                f"Không tìm thấy mật khẩu cho tài khoản '{self.config.email.username}'.\n"
                f"Vui lòng nhập mật khẩu trong tab 'Cấu hình Mail' và bấm 'Lưu toàn bộ cấu hình'.",
            )
            self.tabs.setCurrentWidget(self.tab_mail)
            return

        self.tab_dashboard.set_monitoring_state(running=True)
        self.status_bar.showMessage("Đang giám sát email tự động...")

        self.worker = ScannerWorker(config=self.config, password=password, single_shot=False)
        self.worker.cycle_started.connect(self.tab_dashboard.set_scanning_state)
        self.worker.cycle_finished.connect(self._on_cycle_finished)
        self.worker.error_occurred.connect(self._on_scan_error)
        self.worker.start()
        self.tab_dashboard.append_log("INFO", "Bắt đầu tiến trình giám sát hòm thư tự động.")

    def stop_monitoring(self) -> None:
        """Stop background polling worker."""
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None

        self.tab_dashboard.set_monitoring_state(running=False)
        self.status_bar.showMessage("Đã tạm dừng giám sát.", 3000)
        self.tab_dashboard.append_log("INFO", "Đã dừng tiến trình giám sát.")

    def run_scan_once(self) -> None:
        """Execute a single scan iteration."""
        if not self.config:
            QMessageBox.warning(self, "Chưa có cấu hình", "Vui lòng lưu cấu hình trước khi quét.")
            return

        try:
            password = get_password(self.config.email.username)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Chưa có mật khẩu",
                f"Vui lòng nhập mật khẩu trong tab 'Cấu hình Mail' và bấm 'Lưu toàn bộ cấu hình'.",
            )
            self.tabs.setCurrentWidget(self.tab_mail)
            return

        self.tab_dashboard.set_scanning_state()
        self.status_bar.showMessage("Đang quét hòm thư...")

        self.single_worker = ScannerWorker(config=self.config, password=password, single_shot=True)
        self.single_worker.cycle_finished.connect(self._on_cycle_finished)
        self.single_worker.error_occurred.connect(self._on_scan_error)
        self.single_worker.start()

    def _on_cycle_finished(self, summary) -> None:
        running = self.worker is not None and self.worker.isRunning()
        self.tab_dashboard.set_monitoring_state(running=running)
        if self.config:
            self.tab_dashboard.refresh_stats_and_table(self.config.database.path)

        if summary:
            msg = (
                f"Hoàn thành quét: {summary.scanned_uids_count} email được kiểm tra, "
                f"{summary.matched_emails_count} khớp khách hàng, "
                f"{summary.saved_pdfs_count} PDF đã lưu."
            )
            self.status_bar.showMessage(msg, 5000)
            self.tab_dashboard.append_log("INFO", msg)

    def _on_scan_error(self, err_msg: str) -> None:
        self.status_bar.showMessage(f"Lỗi: {err_msg}", 5000)
        self.tab_dashboard.append_log("ERROR", f"Lỗi quét: {err_msg}")
