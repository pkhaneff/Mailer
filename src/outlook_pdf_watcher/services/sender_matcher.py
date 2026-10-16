"""
Sender matching service.
Maps incoming email sender addresses to configured customer profiles.
"""

from email.utils import parseaddr
from typing import Optional

from outlook_pdf_watcher.config import CustomerConfig


class SenderMatcher:
    """
    Matches incoming email sender addresses to configured customers.
    Performs case-insensitive normalization and address extraction.
    """

    def __init__(self, customers: list[CustomerConfig]) -> None:
        self._sender_map: dict[str, CustomerConfig] = {}
        self._build_lookup_table(customers)

    def _build_lookup_table(self, customers: list[CustomerConfig]) -> None:
        """Populate lookup dictionary with normalized email keys."""
        for customer in customers:
            if not customer.enabled:
                continue
            for raw_sender in customer.senders:
                normalized = self.normalize_address(raw_sender)
                if normalized:
                    self._sender_map[normalized] = customer

    @staticmethod
    def normalize_address(raw_address: str) -> str:
        """
        Extract and normalize the pure email address from a header value.
        Handles forms like 'John Doe <john@example.com>' -> 'john@example.com'.
        """
        if not raw_address:
            return ""
        _, addr = parseaddr(raw_address)
        candidate = addr if addr else raw_address
        return candidate.strip().lower()

    def match(self, raw_sender_header: str) -> Optional[CustomerConfig]:
        """
        Find matching customer for a given From header.
        Returns CustomerConfig if matched, or None if unknown sender.
        """
        normalized = self.normalize_address(raw_sender_header)
        if not normalized:
            return None
        return self._sender_map.get(normalized)

    def is_known_sender(self, raw_sender_header: str) -> bool:
        """Check if sender belongs to any enabled customer."""
        return self.match(raw_sender_header) is not None
