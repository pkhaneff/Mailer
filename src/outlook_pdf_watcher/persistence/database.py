"""
SQLite connection manager and schema migration.
Adheres to database standards: parameterized queries, foreign key enforcement, WAL mode.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Optional

from outlook_pdf_watcher.exceptions import DatabaseError

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS processed_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_key TEXT NOT NULL,
    mailbox TEXT NOT NULL,
    uidvalidity TEXT NOT NULL,
    uid INTEGER NOT NULL,
    sender TEXT NOT NULL,
    received_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('saved', 'no_pdf', 'skipped_sender', 'error')),
    details TEXT,
    processed_at TEXT NOT NULL,
    CONSTRAINT uniq_message_uid UNIQUE (account_key, mailbox, uidvalidity, uid)
);

CREATE INDEX IF NOT EXISTS idx_processed_messages_lookup
ON processed_messages(account_key, mailbox, uidvalidity, uid);

CREATE TABLE IF NOT EXISTS saved_attachments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    customer_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    saved_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    saved_at TEXT NOT NULL,
    FOREIGN KEY(message_id) REFERENCES processed_messages(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_saved_attachments_message_id
ON saved_attachments(message_id);

CREATE INDEX IF NOT EXISTS idx_saved_attachments_sha256
ON saved_attachments(sha256);
"""


class Database:
    """Manages SQLite database connections and schema lifecycle."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = Path(db_path) if str(db_path) != ":memory:" else None
        self._memory_conn: Optional[sqlite3.Connection] = None

        if self.db_path is None:
            # Persistent in-memory connection for tests
            self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._memory_conn.row_factory = sqlite3.Row
        else:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.initialize_schema()

    def get_connection(self) -> sqlite3.Connection:
        """Create or return a configured connection."""
        if self._memory_conn is not None:
            return self._memory_conn

        assert self.db_path is not None
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    @contextmanager
    def session(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager providing an active transaction."""
        conn = self.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception as exc:
            conn.rollback()
            raise DatabaseError(f"Database transaction failed: {exc}") from exc
        finally:
            if self._memory_conn is None:
                conn.close()

    def initialize_schema(self) -> None:
        """Apply schema DDL statements."""
        try:
            with self.session() as conn:
                conn.executescript(SCHEMA_SQL)
        except Exception as exc:
            raise DatabaseError(f"Failed to initialize database schema: {exc}") from exc

    def close(self) -> None:
        """Close persistent resources if any."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None
