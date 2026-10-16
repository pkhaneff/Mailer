"""
Pytest configuration and shared test fixtures.
"""

from email.message import EmailMessage
from pathlib import Path
import pytest

from outlook_pdf_watcher.config import (
    AppConfig,
    CustomerConfig,
    DatabaseConfig,
    EmailConfig,
    MonitorConfig,
    StorageConfig,
)
from outlook_pdf_watcher.persistence.database import Database
from outlook_pdf_watcher.persistence.repositories import MessageRepository


@pytest.fixture
def temp_storage_dir(tmp_path: Path) -> Path:
    """Provide isolated temporary directory for PDF output."""
    dest = tmp_path / "CustomerPDF"
    dest.mkdir(parents=True, exist_ok=True)
    return dest


@pytest.fixture
def sample_customers() -> list[CustomerConfig]:
    """Provide a list of configured test customers."""
    return [
        CustomerConfig(
            id="cust_a",
            name="PDF_Khach_A",
            senders=["customera@example.com", "sales@customera.com"],
            enabled=True,
        ),
        CustomerConfig(
            id="cust_b",
            name="PDF_Khach_B",
            senders=["customerb@example.com"],
            enabled=True,
        ),
        CustomerConfig(
            id="cust_inactive",
            name="PDF_Inactive",
            senders=["inactive@example.com"],
            enabled=False,
        ),
    ]


@pytest.fixture
def sample_config(temp_storage_dir: Path, sample_customers: list[CustomerConfig]) -> AppConfig:
    """Provide a complete AppConfig instance for testing."""
    return AppConfig(
        email=EmailConfig(
            host="imap.testserver.com",
            username="testuser@company.com",
            port=993,
            protocol="imap",
            use_ssl=True,
            folder="INBOX",
            timeout_seconds=10,
        ),
        storage=StorageConfig(
            root=temp_storage_dir,
            date_format="%d%m%Y",
            timezone="Asia/Ho_Chi_Minh",
            conflict_policy="suffix",
        ),
        database=DatabaseConfig(
            path=Path(":memory:"),
        ),
        monitor=MonitorConfig(
            poll_interval_seconds=30,
            startup_mode="backfill",
            backfill_days=7,
            notify_on_saved=False,
            notify_on_error=False,
        ),
        customers=sample_customers,
    )


@pytest.fixture
def memory_db() -> Database:
    """Provide an initialized in-memory SQLite database."""
    db = Database(db_path=":memory:")
    yield db
    db.close()


@pytest.fixture
def message_repo(memory_db: Database) -> MessageRepository:
    """Provide MessageRepository backed by an in-memory database."""
    return MessageRepository(database=memory_db)


@pytest.fixture
def valid_pdf_bytes() -> bytes:
    """Return standard valid PDF binary bytes with %PDF- signature."""
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF"


@pytest.fixture
def sample_email_with_pdf(valid_pdf_bytes: bytes) -> EmailMessage:
    """Build an email message containing a valid PDF attachment."""
    msg = EmailMessage()
    msg["From"] = "Customer A <customera@example.com>"
    msg["To"] = "company@example.com"
    msg["Subject"] = "Bao gia don hang"
    msg["Date"] = "Wed, 16 Oct 2026 10:30:00 +0700"
    msg.set_content("Xin chao, gui ban bao gia dinh kem.")

    msg.add_attachment(
        valid_pdf_bytes,
        maintype="application",
        subtype="pdf",
        filename="Bao_gia.pdf",
    )
    return msg
