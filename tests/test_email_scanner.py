"""
Integration-level unit tests for EmailScanner coordination logic using mock mail client.
"""

from datetime import date, datetime, timezone
from email.message import EmailMessage
from typing import Optional

from outlook_pdf_watcher.config import AppConfig
from outlook_pdf_watcher.mail.base import MailClient, MailMessageData
from outlook_pdf_watcher.persistence.repositories import MessageRepository
from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter
from outlook_pdf_watcher.services.email_scanner import EmailScanner
from outlook_pdf_watcher.services.file_storage import FileStorage
from outlook_pdf_watcher.services.notification import NotificationService
from outlook_pdf_watcher.services.retry_policy import RetryPolicy
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher


class MockMailClient(MailClient):
    """In-memory mock mail client simulating an IMAP server."""

    def __init__(self, uidvalidity: str = "998877") -> None:
        self._connected = False
        self._uidvalidity = uidvalidity
        self.messages: dict[int, MailMessageData] = {}

    def add_test_email(self, uid: int, msg: EmailMessage, internal_date: Optional[datetime] = None) -> None:
        self.messages[uid] = MailMessageData(
            uid=uid,
            internal_date=internal_date or datetime.now(timezone.utc),
            raw_bytes=msg.as_bytes(),
        )

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def get_uidvalidity(self) -> str:
        return self._uidvalidity

    def search_uids(self, since_date: Optional[date] = None) -> list[int]:
        return sorted(self.messages.keys())

    def fetch_message(self, uid: int) -> MailMessageData:
        return self.messages[uid]


def test_scanner_end_to_end_flow(
    sample_config: AppConfig,
    message_repo: MessageRepository,
    valid_pdf_bytes: bytes,
) -> None:
    """
    Should execute full scan cycle:
    - Save PDF for matching customer A.
    - Skip unknown sender.
    - Mark no_pdf for matching customer B without attachments.
    - Keep processing without crashing.
    """
    mock_client = MockMailClient()

    # 1. Email from Customer A with valid PDF
    msg1 = EmailMessage()
    msg1["From"] = "Customer A <customera@example.com>"
    msg1["Subject"] = "Bao gia A"
    msg1.set_content("Noi dung email")
    msg1.add_attachment(valid_pdf_bytes, maintype="application", subtype="pdf", filename="Bao_gia.pdf")
    mock_client.add_test_email(1, msg1)

    # 2. Email from Unknown Sender
    msg2 = EmailMessage()
    msg2["From"] = "Spammer <spammer@unknown.com>"
    msg2["Subject"] = "Quang cao"
    msg2.set_content("Quang cao sp")
    mock_client.add_test_email(2, msg2)

    # 3. Email from Customer B without PDF
    msg3 = EmailMessage()
    msg3["From"] = "customerb@example.com"
    msg3["Subject"] = "Thong tin chung"
    msg3.set_content("Khong co file dinh kem nao")
    mock_client.add_test_email(3, msg3)

    sender_matcher = SenderMatcher(sample_config.customers)
    attachment_filter = AttachmentFilter()
    file_storage = FileStorage(
        root_dir=sample_config.storage.root,
        timezone_name=sample_config.storage.timezone,
        date_format=sample_config.storage.date_format,
        conflict_policy=sample_config.storage.conflict_policy,
    )
    notification = NotificationService(enabled=False)

    scanner = EmailScanner(
        config=sample_config,
        mail_client=mock_client,
        sender_matcher=sender_matcher,
        attachment_filter=attachment_filter,
        file_storage=file_storage,
        repository=message_repo,
        notification_service=notification,
    )

    # First cycle
    summary = scanner.scan_once()

    assert summary.scanned_uids_count == 3
    assert summary.new_candidates_count == 3
    assert summary.matched_emails_count == 2  # msg1 and msg3
    assert summary.saved_pdfs_count == 1     # msg1 only
    assert summary.skipped_sender_count == 1 # msg2
    assert summary.no_pdf_count == 1         # msg3
    assert summary.error_count == 0

    # Verify PDF was physically saved in folder
    saved_files = list(sample_config.storage.root.rglob("*.pdf"))
    assert len(saved_files) == 1
    assert saved_files[0].name == "Bao_gia.pdf"
    assert "PDF_Khach_A" in str(saved_files[0])

    # Second cycle (should skip all already processed UIDs)
    second_summary = scanner.scan_once()
    assert second_summary.new_candidates_count == 0
    assert second_summary.saved_pdfs_count == 0
