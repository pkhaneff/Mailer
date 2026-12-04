"""Credential lookup compatibility without accessing a real credential store."""
import keyring

from outlook_pdf_watcher.config import get_password, has_password


def test_current_environment_password_takes_precedence(monkeypatch):
    monkeypatch.setenv("MAILLINGERK_PASSWORD", "current-test-value")
    monkeypatch.setenv("OUTLOOK_PDF_WATCHER_PASSWORD", "legacy-test-value")
    monkeypatch.setattr(keyring, "get_password", lambda *_: (_ for _ in ()).throw(AssertionError("Unexpected credential-store access")))
    assert get_password("user@example.com") == "current-test-value"
    assert has_password("user@example.com")


def test_legacy_credential_store_remains_readable(monkeypatch):
    monkeypatch.delenv("MAILLINGERK_PASSWORD", raising=False)
    monkeypatch.delenv("OUTLOOK_PDF_WATCHER_PASSWORD", raising=False)
    calls = []

    def lookup(service, username):
        calls.append((service, username))
        return "legacy-test-value" if service == "outlook_pdf_watcher" else None

    monkeypatch.setattr(keyring, "get_password", lookup)
    assert get_password("user@example.com") == "legacy-test-value"
    assert calls == [("maillingerk", "user@example.com"), ("outlook_pdf_watcher", "user@example.com")]
    assert has_password("user@example.com")
