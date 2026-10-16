"""
POP3 client implementation using standard poplib library.
Supports SSL/TLS (port 995), UIDL message tracking, and safe non-destructive retrieval.
"""

from datetime import date, datetime
import logging
import poplib
from typing import Optional

from outlook_pdf_watcher.config import EmailConfig
from outlook_pdf_watcher.exceptions import AuthenticationError, MailConnectionError
from outlook_pdf_watcher.mail.base import MailClient, MailMessageData

logger = logging.getLogger("outlook_pdf_watcher.mail.pop3")


class Pop3Client(MailClient):
    """
    POP3 connector managing SSL (port 995), UIDL message tracking, and safe retrieval.
    Guarantees no emails are ever deleted from the server.
    """

    def __init__(self, config: EmailConfig, password: str) -> None:
        self.config = config
        self._password = password
        self._client: Optional[poplib.POP3_SSL | poplib.POP3] = None
        # Maps uid (UIDL string) to current session message number (1-based index)
        self._uid_to_msgnum: dict[str, int] = {}
        self._connected = False

    def connect(self) -> None:
        """Connect to POP3 server, authenticate, and cache message UIDLs."""
        try:
            logger.info(
                "Connecting to POP3 server %s:%d (SSL=%s)...",
                self.config.host,
                self.config.port,
                self.config.use_ssl,
            )

            if self.config.use_ssl:
                self._client = poplib.POP3_SSL(
                    host=self.config.host,
                    port=self.config.port,
                    timeout=self.config.timeout_seconds,
                )
            else:
                self._client = poplib.POP3(
                    host=self.config.host,
                    port=self.config.port,
                    timeout=self.config.timeout_seconds,
                )

            logger.info("Authenticating user '%s' via POP3...", self.config.username)
            self._client.user(self.config.username)
            self._client.pass_(self._password)
            self._connected = True

            # Cache UIDL list
            self._refresh_uidl_map()
            logger.info("POP3 authenticated successfully. Total messages on server: %d", len(self._uid_to_msgnum))

        except poplib.error_proto as exc:
            self.disconnect()
            err_msg = str(exc)
            if "authentication" in err_msg.lower() or "logon" in err_msg.lower() or "password" in err_msg.lower():
                raise AuthenticationError(f"POP3 authentication failed for user '{self.config.username}': {exc}") from exc
            raise MailConnectionError(f"POP3 protocol error on {self.config.host}:{self.config.port}: {exc}") from exc
        except (OSError, TimeoutError) as exc:
            self.disconnect()
            raise MailConnectionError(f"Failed to connect to POP3 server {self.config.host}:{self.config.port}: {exc}") from exc

    def _refresh_uidl_map(self) -> None:
        """Retrieve UIDL list and map unique ID strings to message numbers."""
        if self._client is None:
            return

        response, items, _ = self._client.uidl()
        self._uid_to_msgnum.clear()

        for item in items:
            # item can be bytes or str, e.g. b"1 000000014a5b6c"
            line = item.decode("ascii", errors="ignore") if isinstance(item, bytes) else str(item)
            parts = line.strip().split()
            if len(parts) >= 2:
                msg_num = int(parts[0])
                uid_str = parts[1]
                self._uid_to_msgnum[uid_str] = msg_num

    def disconnect(self) -> None:
        """Safely quit POP3 session without deleting any messages."""
        if self._client is not None:
            try:
                self._client.quit()
            except Exception:
                pass
            finally:
                self._client = None
                self._connected = False
                self._uid_to_msgnum.clear()
                logger.info("Disconnected from POP3 server.")

    def is_connected(self) -> bool:
        """Check if active connection exists."""
        return self._connected and self._client is not None

    def get_uidvalidity(self) -> str:
        """
        POP3 does not have a folder UIDVALIDITY concept.
        Returns a fixed string 'POP3_DEFAULT' to maintain compatibility.
        """
        return "POP3_DEFAULT"

    def list_mailboxes(self) -> list[str]:
        """POP3 only supports a single root mailbox (INBOX)."""
        return ["INBOX"]

    def select_mailbox(self, mailbox: str = "INBOX") -> None:
        """POP3 does not support folder switching; INBOX is always selected."""
        pass

    def get_message_count(self) -> int:
        """Return count of messages on POP3 server."""
        return len(self._uid_to_msgnum)


    def search_uids(self, since_date: Optional[date] = None) -> list[str]:
        """
        Return list of all message unique IDs (UIDLs) on server.
        Note: POP3 protocol does not support server-side date queries;
        filtering occurs during email processing.
        """
        if not self.is_connected():
            raise MailConnectionError("POP3 client is not connected.")

        return list(self._uid_to_msgnum.keys())

    def fetch_message(self, uid: str | int) -> MailMessageData:
        """
        Fetch full email message content by its UIDL.
        Does NOT delete the message from the server.
        """
        if self._client is None or not self.is_connected():
            raise MailConnectionError("POP3 client is not connected.")

        uid_str = str(uid)
        msg_num = self._uid_to_msgnum.get(uid_str)
        if msg_num is None:
            # Refresh map in case new messages arrived
            self._refresh_uidl_map()
            msg_num = self._uid_to_msgnum.get(uid_str)

        if msg_num is None:
            raise MailConnectionError(f"POP3 UID '{uid_str}' not found on server.")

        try:
            # Retrieve full message lines
            response, lines, octets = self._client.retr(msg_num)
            raw_bytes = b"\r\n".join(lines)

            return MailMessageData(
                uid=uid_str,
                internal_date=None,  # POP3 has no server INTERNALDATE; scanner will use Date header
                raw_bytes=raw_bytes,
            )
        except Exception as exc:
            raise MailConnectionError(f"Failed to fetch POP3 message UID '{uid_str}': {exc}") from exc
