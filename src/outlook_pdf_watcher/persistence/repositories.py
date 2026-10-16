"""
Repository for recording and querying processed messages and saved attachments.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from outlook_pdf_watcher.persistence.database import Database


class MessageRepository:
    """Handles persistence operations for processed email metadata and PDF files."""

    def __init__(self, database: Database) -> None:
        self.db = database

    def get_processed_uids(
        self,
        account_key: str,
        mailbox: str,
        uidvalidity: str,
    ) -> set[int]:
        """Retrieve set of all UIDs already recorded for the given mailbox and uidvalidity."""
        query = """
            SELECT uid FROM processed_messages
            WHERE account_key = ? AND mailbox = ? AND uidvalidity = ?;
        """
        with self.db.session() as conn:
            cursor = conn.execute(query, (account_key, mailbox, uidvalidity))
            return {row["uid"] for row in cursor.fetchall()}

    def is_message_processed(
        self,
        account_key: str,
        mailbox: str,
        uidvalidity: str,
        uid: int,
    ) -> bool:
        """Check if a specific message UID has already been processed."""
        query = """
            SELECT 1 FROM processed_messages
            WHERE account_key = ? AND mailbox = ? AND uidvalidity = ? AND uid = ?
            LIMIT 1;
        """
        with self.db.session() as conn:
            cursor = conn.execute(query, (account_key, mailbox, uidvalidity, uid))
            return cursor.fetchone() is not None

    def record_processed_message(
        self,
        account_key: str,
        mailbox: str,
        uidvalidity: str,
        uid: int,
        sender: str,
        received_at: str,
        status: str,
        details: Optional[str] = None,
        processed_at: Optional[str] = None,
    ) -> int:
        """Insert or replace a processed message record."""
        now_iso = processed_at or datetime.now(timezone.utc).isoformat()
        query = """
            INSERT INTO processed_messages (
                account_key, mailbox, uidvalidity, uid, sender, received_at, status, details, processed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_key, mailbox, uidvalidity, uid) DO UPDATE SET
                status = excluded.status,
                details = excluded.details,
                processed_at = excluded.processed_at;
        """
        with self.db.session() as conn:
            cursor = conn.execute(
                query,
                (account_key, mailbox, uidvalidity, uid, sender, received_at, status, details, now_iso),
            )
            # Retrieve last row id if newly inserted or updated
            id_cursor = conn.execute(
                """
                SELECT id FROM processed_messages
                WHERE account_key = ? AND mailbox = ? AND uidvalidity = ? AND uid = ?;
                """,
                (account_key, mailbox, uidvalidity, uid),
            )
            row = id_cursor.fetchone()
            return int(row["id"]) if row else cursor.lastrowid

    def record_saved_attachment(
        self,
        message_id: int,
        customer_id: str,
        original_name: str,
        saved_path: str,
        sha256: str,
        size_bytes: int,
        saved_at: Optional[str] = None,
    ) -> int:
        """Record a successfully saved PDF attachment in database."""
        now_iso = saved_at or datetime.now(timezone.utc).isoformat()
        query = """
            INSERT INTO saved_attachments (
                message_id, customer_id, original_name, saved_path, sha256, size_bytes, saved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """
        with self.db.session() as conn:
            cursor = conn.execute(
                query,
                (message_id, customer_id, original_name, saved_path, sha256, size_bytes, now_iso),
            )
            return cursor.lastrowid

    def record_message_with_attachments(
        self,
        account_key: str,
        mailbox: str,
        uidvalidity: str,
        uid: int,
        sender: str,
        received_at: str,
        customer_id: str,
        attachments: list[dict[str, Any]],
        details: Optional[str] = None,
    ) -> int:
        """
        Atomic transaction saving both message record with status='saved'
        and all its attachment records.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        msg_query = """
            INSERT INTO processed_messages (
                account_key, mailbox, uidvalidity, uid, sender, received_at, status, details, processed_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'saved', ?, ?)
            ON CONFLICT(account_key, mailbox, uidvalidity, uid) DO UPDATE SET
                status = 'saved',
                details = excluded.details,
                processed_at = excluded.processed_at;
        """
        att_query = """
            INSERT INTO saved_attachments (
                message_id, customer_id, original_name, saved_path, sha256, size_bytes, saved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """
        with self.db.session() as conn:
            conn.execute(
                msg_query,
                (account_key, mailbox, uidvalidity, uid, sender, received_at, details, now_iso),
            )
            row = conn.execute(
                """
                SELECT id FROM processed_messages
                WHERE account_key = ? AND mailbox = ? AND uidvalidity = ? AND uid = ?;
                """,
                (account_key, mailbox, uidvalidity, uid),
            ).fetchone()
            message_id = int(row["id"])

            for att in attachments:
                conn.execute(
                    att_query,
                    (
                        message_id,
                        customer_id,
                        att["original_name"],
                        att["saved_path"],
                        att["sha256"],
                        att["size_bytes"],
                        now_iso,
                    ),
                )

            return message_id

    def get_summary_stats(self) -> dict[str, int]:
        """Get aggregate counts of messages and saved attachments."""
        with self.db.session() as conn:
            status_counts = conn.execute(
                "SELECT status, COUNT(*) as count FROM processed_messages GROUP BY status;"
            ).fetchall()
            att_count = conn.execute(
                "SELECT COUNT(*) as count FROM saved_attachments;"
            ).fetchone()["count"]

            stats = {row["status"]: row["count"] for row in status_counts}
            stats["total_attachments"] = att_count
            return stats

    def get_recent_attachments(self, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve recent saved attachments joined with message metadata."""
        query = """
            SELECT 
                a.id,
                a.customer_id,
                a.original_name,
                a.saved_path,
                a.size_bytes,
                a.saved_at,
                m.sender,
                m.received_at
            FROM saved_attachments a
            JOIN processed_messages m ON a.message_id = m.id
            ORDER BY a.id DESC
            LIMIT ?;
        """
        with self.db.session() as conn:
            cursor = conn.execute(query, (limit,))
            return [dict(row) for row in cursor.fetchall()]

