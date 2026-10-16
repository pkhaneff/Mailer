"""
IMAP client implementation using imapclient library.
Ensures non-intrusive email reading (BODY.PEEK[]), TLS security, and clean error wrapping.
"""

from datetime import date, datetime
import logging
from typing import Optional

from imapclient import IMAPClient
from imapclient.exceptions import IMAPClientError, LoginError

from outlook_pdf_watcher.config import EmailConfig
from outlook_pdf_watcher.exceptions import AuthenticationError, MailConnectionError
from outlook_pdf_watcher.mail.base import MailClient, MailMessageData

logger = logging.getLogger("outlook_pdf_watcher.mail")


class ImapClient(MailClient):
    """
    IMAP connector managing TLS connection, folder selection, and message retrieval.
    """

    def __init__(self, config: EmailConfig, password: str) -> None:
        self.config = config
        self._password = password
        self._client: Optional[IMAPClient] = None
        self._uidvalidity: Optional[str] = None

    def connect(self) -> None:
        """Connect to IMAP server, authenticate, and select configured folder."""
        try:
            logger.info("Connecting to IMAP server %s:%d (SSL=%s)...", self.config.host, self.config.port, self.config.use_ssl)
            self._client = IMAPClient(
                host=self.config.host,
                port=self.config.port,
                ssl=self.config.use_ssl,
                timeout=self.config.timeout_seconds,
            )

            # If port 143 / non-SSL, upgrade with STARTTLS if supported
            if not self.config.use_ssl:
                try:
                    self._client.starttls()
                    logger.info("Upgraded connection with STARTTLS.")
                except Exception as tls_err:
                    logger.debug("STARTTLS not initiated or unsupported: %s", tls_err)

            logger.info("Authenticating user '%s'...", self.config.username)
            self._client.login(self.config.username, self._password)

            # Select folder (readonly=True ensures \Seen flag is never touched by server)
            logger.info("Selecting mailbox '%s'...", self.config.folder)
            self._client.select_folder(self.config.folder, readonly=True)

            # Fetch UIDVALIDITY
            status = self._client.folder_status(self.config.folder, ["UIDVALIDITY"])
            self._uidvalidity = str(status.get(b"UIDVALIDITY") or status.get("UIDVALIDITY", "unknown"))
            logger.info("Mailbox '%s' selected successfully (UIDVALIDITY: %s).", self.config.folder, self._uidvalidity)

        except LoginError as exc:
            self.disconnect()
            raise AuthenticationError(
                f"IMAP login failed for user '{self.config.username}' on {self.config.host}: {exc}"
            ) from exc
        except (IMAPClientError, OSError, TimeoutError) as exc:
            self.disconnect()
            raise MailConnectionError(
                f"Failed to connect to IMAP server {self.config.host}:{self.config.port}: {exc}"
            ) from exc

    def disconnect(self) -> None:
        """Cleanly close folder and disconnect from server."""
        if self._client is not None:
            try:
                self._client.logout()
            except Exception:
                pass
            finally:
                self._client = None
                self._uidvalidity = None
                logger.info("Disconnected from IMAP server.")

    def is_connected(self) -> bool:
        """Verify whether client is initialized and active."""
        return self._client is not None

    def get_uidvalidity(self) -> str:
        """Return UIDVALIDITY of currently selected mailbox."""
        if not self._uidvalidity:
            raise MailConnectionError("Client is not connected or mailbox not selected.")
        return self._uidvalidity

    def search_uids(self, since_date: Optional[date] = None) -> list[int]:
        """Search UIDs in current mailbox, optionally filtered by since_date."""
        if self._client is None:
            raise MailConnectionError("Cannot search UIDs: IMAP client is disconnected.")

        try:
            if since_date:
                criteria = ["SINCE", since_date]
            else:
                criteria = ["ALL"]

            uids: list[int] = self._client.search(criteria)
            return sorted(uids)
        except Exception as exc:
            raise MailConnectionError(f"Failed to search message UIDs: {exc}") from exc

    def fetch_message(self, uid: int) -> MailMessageData:
        """
        Fetch internaldate and message body using BODY.PEEK[]
        to guarantee message is not marked as read on server.
        """
        if self._client is None:
            raise MailConnectionError("Cannot fetch message: IMAP client is disconnected.")

        try:
            # Request INTERNALDATE and BODY.PEEK[]
            fetch_data = self._client.fetch([uid], ["INTERNALDATE", "BODY.PEEK[]"])
            if uid not in fetch_data:
                raise MailConnectionError(f"UID {uid} not returned in fetch response.")

            msg_data = fetch_data[uid]
            internal_date = msg_data.get(b"INTERNALDATE") or msg_data.get("INTERNALDATE")

            # Extract raw body bytes
            raw_body = msg_data.get(b"BODY[]") or msg_data.get(b"BODY.PEEK[]") or msg_data.get("BODY[]") or b""
            if not isinstance(raw_body, bytes):
                raw_body = bytes(raw_body)

            return MailMessageData(
                uid=uid,
                internal_date=internal_date if isinstance(internal_date, datetime) else None,
                raw_bytes=raw_body,
            )
        except Exception as exc:
            raise MailConnectionError(f"Failed to fetch UID {uid}: {exc}") from exc
