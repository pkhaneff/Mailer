"""
Unit tests for database state tracking and idempotency.
"""

from outlook_pdf_watcher.persistence.repositories import MessageRepository


def test_record_processed_message(message_repo: MessageRepository) -> None:
    """Should record message state and retrieve processed UIDs."""
    msg_id = message_repo.record_processed_message(
        account_key="user@example.com:993",
        mailbox="INBOX",
        uidvalidity="12345",
        uid=101,
        sender="stranger@other.com",
        received_at="2026-10-16T10:00:00Z",
        status="skipped_sender",
        details="Not a customer",
    )
    assert msg_id > 0

    # Verify UID is marked as processed
    uids = message_repo.get_processed_uids("user@example.com:993", "INBOX", "12345")
    assert 101 in uids
    assert 999 not in uids

    assert message_repo.is_message_processed("user@example.com:993", "INBOX", "12345", 101)
    assert not message_repo.is_message_processed("user@example.com:993", "INBOX", "12345", 102)


def test_atomic_message_with_attachments(message_repo: MessageRepository) -> None:
    """Should atomically persist both message and attached files records."""
    attachments = [
        {
            "original_name": "quote.pdf",
            "saved_path": "/storage/quote.pdf",
            "sha256": "hash1",
            "size_bytes": 1024,
        },
        {
            "original_name": "drawing.pdf",
            "saved_path": "/storage/drawing.pdf",
            "sha256": "hash2",
            "size_bytes": 2048,
        },
    ]

    msg_id = message_repo.record_message_with_attachments(
        account_key="user@example.com:993",
        mailbox="INBOX",
        uidvalidity="12345",
        uid=202,
        sender="customer@partner.com",
        received_at="2026-10-16T10:00:00Z",
        customer_id="cust_a",
        attachments=attachments,
        details="Saved 2 files",
    )

    assert msg_id > 0
    stats = message_repo.get_summary_stats()
    assert stats.get("saved") == 1
    assert stats.get("total_attachments") == 2


def test_idempotent_duplicate_uid_upsert(message_repo: MessageRepository) -> None:
    """Should update existing record without raising duplicate key errors on conflict."""
    # First insert
    message_repo.record_processed_message(
        account_key="user@example.com:993",
        mailbox="INBOX",
        uidvalidity="12345",
        uid=303,
        sender="customer@partner.com",
        received_at="2026-10-16T10:00:00Z",
        status="no_pdf",
    )

    # Second insert with updated status (e.g. re-evaluated or retry)
    updated_id = message_repo.record_processed_message(
        account_key="user@example.com:993",
        mailbox="INBOX",
        uidvalidity="12345",
        uid=303,
        sender="customer@partner.com",
        received_at="2026-10-16T10:00:00Z",
        status="saved",
        details="Reprocessed",
    )

    assert updated_id > 0
    uids = message_repo.get_processed_uids("user@example.com:993", "INBOX", "12345")
    assert len(uids) == 1


def test_get_recent_attachments(message_repo: MessageRepository) -> None:
    """Should query recent attachments ordered by ID descending."""
    attachments = [
        {
            "original_name": "invoice_1.pdf",
            "saved_path": "/storage/invoice_1.pdf",
            "sha256": "h1",
            "size_bytes": 1000,
        },
    ]
    message_repo.record_message_with_attachments(
        account_key="user@test.com:993",
        mailbox="INBOX",
        uidvalidity="99",
        uid=501,
        sender="billing@client.com",
        received_at="2026-10-16T12:00:00Z",
        customer_id="client_billing",
        attachments=attachments,
    )

    recent = message_repo.get_recent_attachments(limit=10)
    assert len(recent) == 1
    assert recent[0]["customer_id"] == "client_billing"
    assert recent[0]["original_name"] == "invoice_1.pdf"
    assert recent[0]["sender"] == "billing@client.com"

