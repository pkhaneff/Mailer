"""
Email scanner coordinator service.
Orchestrates mail fetching, customer filtering, attachment validation, atomic storage, and notifications.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email import message_from_bytes
from email.message import Message
from email.utils import parsedate_to_datetime
import logging
import threading
import time
from typing import Optional

from outlook_pdf_watcher.config import AppConfig
from outlook_pdf_watcher.mail.base import MailClient
from outlook_pdf_watcher.persistence.repositories import MessageRepository
from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter
from outlook_pdf_watcher.services.file_storage import FileStorage
from outlook_pdf_watcher.services.notification import NotificationService
from outlook_pdf_watcher.services.retry_policy import RetryPolicy
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher

logger = logging.getLogger("outlook_pdf_watcher.scanner")


@dataclass(frozen=True)
class ScanSummary:
    """Metrics and statistics for a single mailbox scan cycle."""
    scanned_uids_count: int
    new_candidates_count: int
    matched_emails_count: int
    saved_pdfs_count: int
    skipped_sender_count: int
    no_pdf_count: int
    error_count: int


class EmailScanner:
    """
    Central orchestration service for Outlook PDF Watcher.
    Coordinates polling, incremental processing, safe file writes, and state tracking.
    """

    def __init__(
        self,
        config: AppConfig,
        mail_client: MailClient,
        sender_matcher: SenderMatcher,
        attachment_filter: AttachmentFilter,
        file_storage: FileStorage,
        repository: MessageRepository,
        notification_service: NotificationService,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> None:
        self.config = config
        self.mail_client = mail_client
        self.sender_matcher = sender_matcher
        self.attachment_filter = attachment_filter
        self.file_storage = file_storage
        self.repository = repository
        self.notification_service = notification_service
        self.retry_policy = retry_policy or RetryPolicy()

        self.account_key = f"{config.email.username}@{config.email.host}:{config.email.port}"
        self.mailbox = config.email.folder

    def _determine_since_date(self) -> Optional[date]:
        """Compute start date for search query based on startup mode and backfill days."""
        if self.config.monitor.startup_mode == "backfill" and self.config.monitor.backfill_days > 0:
            return (datetime.now(timezone.utc) - timedelta(days=self.config.monitor.backfill_days)).date()
        return None

    def _extract_effective_datetime(
        self,
        internal_date: Optional[datetime],
        email_message: Message,
    ) -> datetime:
        """
        Determine canonical message datetime:
        Prefers IMAP INTERNALDATE (server arrival time). Falls back to Date header if unavailable.
        """
        if internal_date is not None:
            return internal_date

        date_hdr = email_message.get("Date")
        if date_hdr:
            try:
                parsed = parsedate_to_datetime(date_hdr)
                if parsed:
                    return parsed
            except Exception:
                pass

        return datetime.now(timezone.utc)

    def scan_once(self) -> ScanSummary:
        """
        Execute a single scan cycle:
        1. Connects if necessary.
        2. Retrieves UIDVALIDITY and mailbox UIDs.
        3. Identifies unprocessed UIDs via SQLite.
        4. Filters by customer sender and extracts valid PDFs.
        5. Saves attachments atomically and records status.
        """
        logger.info("=== Starting scan cycle for %s (%s) ===", self.account_key, self.mailbox)

        if not self.mail_client.is_connected():
            self.mail_client.connect()

        uidvalidity = self.mail_client.get_uidvalidity()
        since_date = self._determine_since_date()

        all_uids = self.mail_client.search_uids(since_date=since_date)
        scanned_count = len(all_uids)

        # Retrieve already processed UIDs from SQLite
        processed_uids = self.repository.get_processed_uids(
            account_key=self.account_key,
            mailbox=self.mailbox,
            uidvalidity=uidvalidity,
        )

        candidate_uids = [uid for uid in all_uids if uid not in processed_uids]
        logger.info(
            "Found %d total UIDs in mailbox; %d already processed; %d new candidates to process.",
            scanned_count,
            len(processed_uids),
            len(candidate_uids),
        )

        matched_emails = 0
        saved_pdfs = 0
        skipped_senders = 0
        no_pdf_emails = 0
        errors = 0

        for uid in candidate_uids:
            try:
                msg_data = self.mail_client.fetch_message(uid)
                email_obj = message_from_bytes(msg_data.raw_bytes)
                raw_sender = email_obj.get("From", "")
                display_sender = AttachmentFilter.decode_mime_words(raw_sender) or raw_sender
                effective_dt = self._extract_effective_datetime(msg_data.internal_date, email_obj)
                received_at_iso = effective_dt.isoformat()

                # Step 1: Check Sender Match
                customer = self.sender_matcher.match(raw_sender)
                if customer is None:
                    skipped_senders += 1
                    logger.debug("UID %s: Sender '%s' not configured -> skipping.", uid, display_sender)
                    self.repository.record_processed_message(
                        account_key=self.account_key,
                        mailbox=self.mailbox,
                        uidvalidity=uidvalidity,
                        uid=uid,
                        sender=display_sender,
                        received_at=received_at_iso,
                        status="skipped_sender",
                        details=f"Unconfigured sender: {display_sender}",
                    )
                    continue

                matched_emails += 1
                logger.info("UID %s: Matched customer '%s' from sender '%s'.", uid, customer.name, display_sender)

                # Step 2: Extract & Validate PDF Attachments
                valid_pdfs = self.attachment_filter.extract_valid_pdfs(email_obj)
                if not valid_pdfs:
                    no_pdf_emails += 1
                    logger.info("UID %s: No valid PDF attachments found.", uid)
                    self.repository.record_processed_message(
                        account_key=self.account_key,
                        mailbox=self.mailbox,
                        uidvalidity=uidvalidity,
                        uid=uid,
                        sender=raw_sender,
                        received_at=received_at_iso,
                        status="no_pdf",
                        details="No valid PDF attachments in message",
                    )
                    continue

                # Step 3: Save Attachments Safely to Disk
                saved_records: list[dict] = []
                for pdf in valid_pdfs:
                    result = self.file_storage.save_attachment(
                        attachment=pdf,
                        customer_folder_name=customer.name,
                        received_at=effective_dt,
                    )
                    saved_records.append(
                        {
                            "original_name": pdf.original_name,
                            "saved_path": str(result.saved_path),
                            "sha256": result.sha256,
                            "size_bytes": result.size_bytes,
                        }
                    )
                    saved_pdfs += 1
                    logger.info("Saved PDF: %s (%d bytes)", result.saved_path, result.size_bytes)

                # Step 4: Record Atomically to SQLite Database
                date_folder = self.file_storage.format_date_folder(effective_dt)
                self.repository.record_message_with_attachments(
                    account_key=self.account_key,
                    mailbox=self.mailbox,
                    uidvalidity=uidvalidity,
                    uid=uid,
                    sender=raw_sender,
                    received_at=received_at_iso,
                    customer_id=customer.id,
                    attachments=saved_records,
                    details=f"Saved {len(saved_records)} PDF(s) into {date_folder}",
                )

                # Step 5: Desktop Notification
                if self.config.monitor.notify_on_saved:
                    self.notification_service.notify_saved_pdfs(
                        customer_name=customer.name,
                        count=len(saved_records),
                        date_folder=date_folder,
                    )

            except Exception as exc:
                errors += 1
                logger.error("Error processing message UID %s: %s", uid, exc, exc_info=True)
                if self.config.monitor.notify_on_error:
                    self.notification_service.notify_error(f"Lỗi xử lý email UID {uid}: {exc}")
                # Note: We deliberately do NOT mark message as 'saved' in DB so it can be retried

        logger.info(
            "=== Scan cycle complete: %d candidates, %d matched, %d PDFs saved, %d errors ===",
            len(candidate_uids),
            matched_emails,
            saved_pdfs,
            errors,
        )

        return ScanSummary(
            scanned_uids_count=scanned_count,
            new_candidates_count=len(candidate_uids),
            matched_emails_count=matched_emails,
            saved_pdfs_count=saved_pdfs,
            skipped_sender_count=skipped_senders,
            no_pdf_count=no_pdf_emails,
            error_count=errors,
        )

    def start_polling(self, stop_event: Optional[threading.Event] = None) -> None:
        """
        Continuous monitoring loop.
        Periodically triggers scan_once() and waits for the configured interval.
        Gracefully handles reconnects and stops when stop_event is signaled.
        """
        event = stop_event or threading.Event()
        poll_interval = self.config.monitor.poll_interval_seconds
        logger.info("Starting polling loop with interval %d seconds. Press Ctrl+C to stop.", poll_interval)

        while not event.is_set():
            try:
                self.retry_policy.execute_with_retry(
                    self.scan_once,
                    operation_name="Mailbox Scan",
                )
            except Exception as exc:
                logger.error("Scan cycle encountered fatal failure: %s", exc)
                # Ensure connection is cleaned up before next attempt
                self.mail_client.disconnect()

            # Wait for next cycle or termination signal
            event.wait(timeout=poll_interval)

        logger.info("Polling loop received shutdown signal. Disconnecting...")
        self.mail_client.disconnect()
