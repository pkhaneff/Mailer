"""
Unit tests for sender address parsing and customer matching.
"""

import pytest

from outlook_pdf_watcher.config import CustomerConfig
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher


@pytest.fixture
def matcher(sample_customers: list[CustomerConfig]) -> SenderMatcher:
    return SenderMatcher(sample_customers)


def test_match_exact_lowercase(matcher: SenderMatcher) -> None:
    """Should match exact normalized email address."""
    cust = matcher.match("customera@example.com")
    assert cust is not None
    assert cust.id == "cust_a"


def test_match_case_insensitive(matcher: SenderMatcher) -> None:
    """Should match regardless of upper or mixed case in sender address."""
    cust = matcher.match("CUSTOMERa@EXAMPLE.COM")
    assert cust is not None
    assert cust.id == "cust_a"


def test_match_rfc_display_name(matcher: SenderMatcher) -> None:
    """Should extract address from RFC formatted 'Name <email>' header."""
    cust = matcher.match('"Customer Sales Department" <sales@customera.com>')
    assert cust is not None
    assert cust.id == "cust_a"


def test_match_secondary_sender_address(matcher: SenderMatcher) -> None:
    """Should match secondary sender address configured for the same customer."""
    cust = matcher.match("sales@customera.com")
    assert cust is not None
    assert cust.id == "cust_a"


def test_reject_unknown_sender(matcher: SenderMatcher) -> None:
    """Should return None for unconfigured sender."""
    assert matcher.match("stranger@unknown.com") is None
    assert not matcher.is_known_sender("stranger@unknown.com")


def test_ignore_disabled_customer(matcher: SenderMatcher) -> None:
    """Should not match senders belonging to customers with enabled=False."""
    assert matcher.match("inactive@example.com") is None


def test_normalize_address_handles_empty_or_whitespace() -> None:
    """Should safely handle empty strings and whitespace without throwing exceptions."""
    assert SenderMatcher.normalize_address("") == ""
    assert SenderMatcher.normalize_address("   ") == ""
    assert SenderMatcher.normalize_address("  user@domain.com  ") == "user@domain.com"
