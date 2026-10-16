"""
Abstract interface for email connectors.
Decouples email protocol implementation from business logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


@dataclass(frozen=True)
class MailMessageData:
    """Raw message payload and server metadata."""
    uid: str | int
    internal_date: Optional[datetime]
    raw_bytes: bytes


class MailClient(ABC):
    """Abstract interface defining required mail server operations."""

    @abstractmethod
    def connect(self) -> None:
        """Establish connection, perform TLS handshake and authentication."""

    @abstractmethod
    def disconnect(self) -> None:
        """Safely close mailbox and terminate connection."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if connection is alive."""

    @abstractmethod
    def get_uidvalidity(self) -> str:
        """Return UIDVALIDITY string of current selected mailbox."""

    @abstractmethod
    def search_uids(self, since_date: Optional[date] = None) -> list[str | int]:
        """
        Search for message UIDs in the current mailbox.
        If since_date is provided, searches messages received on or after that date.
        """

    @abstractmethod
    def fetch_message(self, uid: str | int) -> MailMessageData:
        """
        Fetch message headers, internaldate, and raw bytes without marking message as read.
        """
