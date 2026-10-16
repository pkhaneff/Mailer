"""
Background worker threads for non-blocking mail operations and scanning.
"""

import logging
import threading
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal

from outlook_pdf_watcher.config import AppConfig
from outlook_pdf_watcher.mail import ImapClient, MailClient, Pop3Client
from outlook_pdf_watcher.persistence.database import Database
from outlook_pdf_watcher.persistence.repositories import MessageRepository
from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter
from outlook_pdf_watcher.services.email_scanner import EmailScanner, ScanSummary
from outlook_pdf_watcher.services.file_storage import FileStorage
from outlook_pdf_watcher.services.notification import NotificationService
from outlook_pdf_watcher.services.retry_policy import RetryPolicy
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher

logger = logging.getLogger("outlook_pdf_watcher.ui.worker")


class TestConnectionWorker(QThread):
    """Worker thread testing mail connection without freezing the GUI."""
    test_finished = pyqtSignal(bool, str)  # (is_success, detail_message)

    def __init__(self, config: AppConfig, password: str, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self.password = password

    def run(self) -> None:
        client: Optional[MailClient] = None
        try:
            if self.config.email.protocol == "pop3":
                client = Pop3Client(config=self.config.email, password=self.password)
                logger.info("Testing connection to POP3 server %s:%d...", self.config.email.host, self.config.email.port)
                client.connect()
                uids = client.search_uids()
                count = len(uids)
                client.disconnect()

                msg = (
                    f"Kết nối POP3 thành công!\n"
                    f"• Máy chủ: {self.config.email.host}:{self.config.email.port} (POP3)\n"
                    f"• Tài khoản: {self.config.email.username}\n"
                    f"• Tổng số email trên máy chủ: {count}\n"
                    f"• Trạng thái: Sẵn sàng quét và tải file PDF."
                )
            else:
                client = ImapClient(config=self.config.email, password=self.password)
                logger.info("Testing connection to IMAP server %s:%d...", self.config.email.host, self.config.email.port)
                client.connect()
                folders = client.list_mailboxes()
                client.select_mailbox(self.config.email.folder)
                count = client.get_message_count()
                client.disconnect()

                msg = (
                    f"Kết nối IMAP thành công!\n"
                    f"• Máy chủ: {self.config.email.host}:{self.config.email.port} (IMAP)\n"
                    f"• Tài khoản: {self.config.email.username}\n"
                    f"• Hộp thư: '{self.config.email.folder}' (Tổng số thư: {count})\n"
                    f"• Danh sách thư mục: {', '.join(folders[:5]) if folders else 'N/A'}"
                )
            self.test_finished.emit(True, msg)
        except Exception as exc:
            logger.error("Connection test failed: %s", exc)
            self.test_finished.emit(False, f"Lỗi kết nối: {exc}")
        finally:
            if client:
                try:
                    client.disconnect()
                except Exception:
                    pass


class ScannerWorker(QThread):
    """
    Worker thread managing the email scanner.
    Supports both continuous polling and single scan cycles.
    """
    cycle_started = pyqtSignal()
    cycle_finished = pyqtSignal(object)  # ScanSummary
    error_occurred = pyqtSignal(str)
    status_changed = pyqtSignal(str)

    def __init__(
        self,
        config: AppConfig,
        password: str,
        single_shot: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.password = password
        self.single_shot = single_shot
        self._stop_event = threading.Event()
        self.scanner: Optional[EmailScanner] = None

    def stop(self) -> None:
        """Signal the worker to gracefully stop."""
        self._stop_event.set()
        if self.scanner and self.scanner.mail_client:
            try:
                self.scanner.mail_client.disconnect()
            except Exception:
                pass

    def run(self) -> None:
        try:
            database = Database(db_path=self.config.database.path)
            repository = MessageRepository(database=database)

            if self.config.email.protocol == "pop3":
                mail_client = Pop3Client(config=self.config.email, password=self.password)
            else:
                mail_client = ImapClient(config=self.config.email, password=self.password)

            sender_matcher = SenderMatcher(customers=self.config.customers)
            attachment_filter = AttachmentFilter()
            file_storage = FileStorage(
                root_dir=self.config.storage.root,
                timezone_name=self.config.storage.timezone,
                date_format=self.config.storage.date_format,
                conflict_policy=self.config.storage.conflict_policy,
            )
            notification_service = NotificationService(
                enabled=self.config.monitor.notify_on_saved or self.config.monitor.notify_on_error
            )
            retry_policy = RetryPolicy()

            self.scanner = EmailScanner(
                config=self.config,
                mail_client=mail_client,
                sender_matcher=sender_matcher,
                attachment_filter=attachment_filter,
                file_storage=file_storage,
                repository=repository,
                notification_service=notification_service,
                retry_policy=retry_policy,
            )

            if self.single_shot:
                self.status_changed.emit("Đang quét hộp thư...")
                self.cycle_started.emit()
                summary = self.scanner.scan_once()
                self.cycle_finished.emit(summary)
                self.status_changed.emit("Quét hoàn tất.")
                return

            # Continuous monitoring loop
            poll_interval = self.config.monitor.poll_interval_seconds
            self.status_changed.emit("Đang chạy giám sát tự động...")

            while not self._stop_event.is_set():
                self.cycle_started.emit()
                try:
                    summary = self.scanner.scan_once()
                    self.cycle_finished.emit(summary)
                except Exception as cycle_exc:
                    logger.error("Scan cycle failed: %s", cycle_exc)
                    self.error_occurred.emit(str(cycle_exc))
                    if self.scanner.mail_client:
                        self.scanner.mail_client.disconnect()

                # Sleep in increments so stop responds quickly
                for _ in range(poll_interval):
                    if self._stop_event.is_set():
                        break
                    self.msleep(1000)

            self.status_changed.emit("Đã dừng giám sát.")
        except Exception as exc:
            logger.error("Scanner worker fatal error: %s", exc)
            self.error_occurred.emit(str(exc))
            self.status_changed.emit("Đã dừng do lỗi.")
        finally:
            if self.scanner and self.scanner.mail_client:
                try:
                    self.scanner.mail_client.disconnect()
                except Exception:
                    pass
