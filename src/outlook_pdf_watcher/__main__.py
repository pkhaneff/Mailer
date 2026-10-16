"""
CLI entry point for Outlook PDF Watcher.
Provides commands for running the watcher, checking config, testing connections, and dry-run execution.
"""

import argparse
from datetime import datetime, timezone
from email import message_from_bytes
import logging
from pathlib import Path
import signal
import sys
import threading
from typing import Optional

from outlook_pdf_watcher.config import AppConfig, get_password, load_config
from outlook_pdf_watcher.logging_config import setup_logging
from outlook_pdf_watcher.mail import ImapClient, MailClient, Pop3Client
from outlook_pdf_watcher.persistence.database import Database
from outlook_pdf_watcher.persistence.repositories import MessageRepository
from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter
from outlook_pdf_watcher.services.email_scanner import EmailScanner
from outlook_pdf_watcher.services.file_storage import FileStorage
from outlook_pdf_watcher.services.notification import NotificationService
from outlook_pdf_watcher.services.retry_policy import RetryPolicy
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher

logger = logging.getLogger("outlook_pdf_watcher.main")


def create_mail_client(config: AppConfig, password: str) -> MailClient:
    """Instantiate appropriate mail client (IMAP or POP3) based on configuration."""
    if config.email.protocol == "pop3":
        return Pop3Client(config=config.email, password=password)
    return ImapClient(config=config.email, password=password)


def build_scanner(config: AppConfig, password: str) -> tuple[EmailScanner, Database]:
    """Assemble all dependencies and instantiate EmailScanner."""
    database = Database(db_path=config.database.path)
    repository = MessageRepository(database=database)

    mail_client = create_mail_client(config, password)
    sender_matcher = SenderMatcher(customers=config.customers)
    attachment_filter = AttachmentFilter()
    file_storage = FileStorage(
        root_dir=config.storage.root,
        timezone_name=config.storage.timezone,
        date_format=config.storage.date_format,
        conflict_policy=config.storage.conflict_policy,
    )
    notification_service = NotificationService(enabled=config.monitor.notify_on_saved or config.monitor.notify_on_error)
    retry_policy = RetryPolicy()

    scanner = EmailScanner(
        config=config,
        mail_client=mail_client,
        sender_matcher=sender_matcher,
        attachment_filter=attachment_filter,
        file_storage=file_storage,
        repository=repository,
        notification_service=notification_service,
        retry_policy=retry_policy,
    )

    return scanner, database


def cmd_run(args: argparse.Namespace) -> int:
    """Run continuous monitoring loop."""
    config = load_config(args.config)
    password = get_password(config.email.username)
    scanner, database = build_scanner(config, password)

    stop_event = threading.Event()

    def signal_handler(signum, frame):
        logger.info("Shutdown signal received (signal %s). Terminating gracefully...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        scanner.start_polling(stop_event=stop_event)
        return 0
    finally:
        database.close()


def cmd_scan_once(args: argparse.Namespace) -> int:
    """Execute a single scan cycle."""
    config = load_config(args.config)
    password = get_password(config.email.username)
    scanner, database = build_scanner(config, password)

    try:
        summary = scanner.scan_once()
        print("\n--- Scan Summary ---")
        print(f"Total UIDs in Mailbox: {summary.scanned_uids_count}")
        print(f"New Candidates:       {summary.new_candidates_count}")
        print(f"Matched Emails:       {summary.matched_emails_count}")
        print(f"Saved PDFs:           {summary.saved_pdfs_count}")
        print(f"Skipped Senders:      {summary.skipped_sender_count}")
        print(f"No PDF Attachments:   {summary.no_pdf_count}")
        print(f"Errors:               {summary.error_count}")
        return 0 if summary.error_count == 0 else 1
    finally:
        scanner.mail_client.disconnect()
        database.close()


def cmd_check_config(args: argparse.Namespace) -> int:
    """Validate configuration file syntax, structure, and check credential availability."""
    print(f"Checking configuration file: {args.config}...")
    try:
        config = load_config(args.config)
        print(" [OK] Configuration YAML syntax and structure are valid.")
        print(f"      - IMAP Host: {config.email.host}:{config.email.port} (SSL: {config.email.use_ssl})")
        print(f"      - User:      {config.email.username}")
        print(f"      - Mailbox:   {config.email.folder}")
        print(f"      - Storage:   {config.storage.root}")
        print(f"      - Customers: {len(config.customers)} configured")

        for cust in config.customers:
            status = "ENABLED" if cust.enabled else "DISABLED"
            print(f"        * [{status}] {cust.name} (id: {cust.id}) -> {', '.join(cust.senders)}")

        print("\nChecking credential status...")
        try:
            pwd = get_password(config.email.username)
            print(" [OK] Password found in Windows Credential Manager / Environment.")
        except Exception as e:
            print(f" [WARNING] Password check failed: {e}")
            print("           Run 'python scripts/setup_credentials.py' to store password.")
            return 2

        return 0
    except Exception as exc:
        print(f" [FAILED] Configuration error: {exc}")
        return 1


def cmd_test_connection(args: argparse.Namespace) -> int:
    """Connect to mail server, verify TLS, credentials, and access."""
    config = load_config(args.config)
    password = get_password(config.email.username)

    print(f"Connecting to {config.email.protocol.upper()} server {config.email.host}:{config.email.port}...")
    client = create_mail_client(config, password)

    try:
        client.connect()
        uidvalidity = client.get_uidvalidity()
        uids = client.search_uids()
        print(" [OK] Successfully connected and authenticated!")
        print(f"      - Protocol:   {config.email.protocol.upper()}")
        print(f"      - Server:     {config.email.host}:{config.email.port}")
        print(f"      - Total UIDs: {len(uids)}")
        return 0
    except Exception as exc:
        print(f" [FAILED] Connection test failed: {exc}")
        return 1
    finally:
        client.disconnect()


def cmd_dry_run(args: argparse.Namespace) -> int:
    """Simulate a scan without saving files or altering SQLite state."""
    config = load_config(args.config)
    password = get_password(config.email.username)

    client = create_mail_client(config, password)
    sender_matcher = SenderMatcher(customers=config.customers)
    attachment_filter = AttachmentFilter()
    database = Database(db_path=config.database.path)
    repository = MessageRepository(database=database)

    print("=== Outlook PDF Watcher - DRY RUN MODE ===")
    print("Files will NOT be written. Database will NOT be updated.\n")

    try:
        client.connect()
        uidvalidity = client.get_uidvalidity()
        all_uids = client.search_uids()
        processed_uids = repository.get_processed_uids(
            account_key=f"{config.email.username}@{config.email.host}:{config.email.port}",
            mailbox=config.email.folder,
            uidvalidity=uidvalidity,
        )

        candidates = [uid for uid in all_uids if uid not in processed_uids]
        print(f"Found {len(all_uids)} total UIDs, {len(processed_uids)} processed, {len(candidates)} new candidates.\n")

        for uid in candidates[:10]:  # Inspect up to first 10 for dry-run output
            data = client.fetch_message(uid)
            msg = message_from_bytes(data.raw_bytes)
            sender = msg.get("From", "")
            subject = msg.get("Subject", "(no subject)")
            matched_customer = sender_matcher.match(sender)

            print(f"- UID {uid}:")
            print(f"  Sender:  {sender}")
            print(f"  Subject: {subject}")

            if matched_customer is None:
                print("  Action:  SKIP (sender not configured)")
            else:
                valid_pdfs = attachment_filter.extract_valid_pdfs(msg)
                if not valid_pdfs:
                    print(f"  Action:  MATCHED '{matched_customer.name}' but NO valid PDF attachments")
                else:
                    print(f"  Action:  WOULD SAVE {len(valid_pdfs)} PDF(s) to '{matched_customer.name}':")
                    for pdf in valid_pdfs:
                        print(f"           * {pdf.sanitized_name} ({pdf.size_bytes} bytes, sha256: {pdf.sha256[:10]}...)")

        if len(candidates) > 10:
            print(f"\n... and {len(candidates) - 10} more candidate emails.")

        return 0
    finally:
        client.disconnect()
        database.close()


def cmd_ui(args: argparse.Namespace) -> int:
    """Launch PyQt6 Desktop Application."""
    from outlook_pdf_watcher.ui.app import run_ui
    return run_ui(config_path=args.config)


def main() -> None:
    """Main CLI and GUI command dispatcher."""
    # Khi chạy dưới dạng file thực thi (.exe) đã đóng gói:
    # Luôn chuyển thư mục làm việc về thư mục chứa file .exe để các đường dẫn tương đối (config, data, logs) hoạt động chuẩn xác
    if getattr(sys, "frozen", False):
        import os
        os.chdir(Path(sys.executable).resolve().parent)

    # If launched without subcommands, default to launching the Desktop UI
    if len(sys.argv) == 1:
        sys.argv.append("ui")

    parser = argparse.ArgumentParser(
        prog="outlook-pdf-watcher",
        description="Monitor Outlook IMAP mailbox for customer PDF attachments.",
    )
    parser.add_argument(
        "-c", "--config",
        default="config.yaml",
        help="Path to YAML configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--log-file",
        default="logs/watcher.log",
        help="Path to rotating log file (default: logs/watcher.log)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: ui
    subparsers.add_parser("ui", help="Launch Outlook PDF Watcher Desktop UI")

    # Subcommand: run
    subparsers.add_parser("run", help="Start continuous monitoring loop")

    # Subcommand: scan-once
    subparsers.add_parser("scan-once", help="Run a single scan iteration and exit")

    # Subcommand: check-config
    subparsers.add_parser("check-config", help="Validate YAML config and credential setup")

    # Subcommand: test-connection
    subparsers.add_parser("test-connection", help="Test IMAP connection and mailbox access")

    # Subcommand: dry-run
    subparsers.add_parser("dry-run", help="Simulate scan without writing files or modifying database")

    args = parser.parse_args()

    numeric_level = getattr(logging, args.log_level.upper(), logging.INFO)
    setup_logging(log_file_path=args.log_file, log_level=numeric_level)

    cmd_map = {
        "ui": cmd_ui,
        "run": cmd_run,
        "scan-once": cmd_scan_once,
        "check-config": cmd_check_config,
        "test-connection": cmd_test_connection,
        "dry-run": cmd_dry_run,
    }

    try:
        sys.exit(cmd_map[args.command](args))
    except Exception as exc:
        logger.fatal("Command '%s' failed: %s", args.command, exc, exc_info=True)
        print(f"\n[FATAL ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
