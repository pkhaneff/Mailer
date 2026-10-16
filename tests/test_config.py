"""
Unit tests for configuration loading and validation rules.
"""

from pathlib import Path
import pytest

from outlook_pdf_watcher.config import load_config, parse_config
from outlook_pdf_watcher.exceptions import ConfigError


def test_parse_valid_configuration(tmp_path: Path) -> None:
    """Should successfully parse valid configuration dictionary."""
    data = {
        "email": {
            "host": "imap.example.com",
            "username": "user@example.com",
            "port": 993,
            "use_ssl": True,
            "folder": "INBOX",
        },
        "storage": {
            "root": str(tmp_path),
            "date_format": "%d%m%Y",
            "timezone": "Asia/Ho_Chi_Minh",
            "conflict_policy": "suffix",
        },
        "customers": [
            {
                "id": "c1",
                "name": "Customer1",
                "senders": ["Sender1@example.com"],
            }
        ],
    }

    config = parse_config(data)
    assert config.email.host == "imap.example.com"
    assert config.email.port == 993
    assert config.storage.root == tmp_path
    assert len(config.customers) == 1
    # Check lowercase normalization
    assert config.customers[0].senders == ["sender1@example.com"]


def test_parse_valid_pop3_configuration(tmp_path: Path) -> None:
    """Should successfully parse POP3 configuration with default port 995."""
    data = {
        "email": {
            "protocol": "pop3",
            "host": "imap.example.com",
            "username": "user@example.com",
        },
        "storage": {"root": str(tmp_path)},
        "customers": [{"id": "c1", "name": "Customer1", "senders": ["sender@example.com"]}],
    }
    config = parse_config(data)
    assert config.email.protocol == "pop3"
    assert config.email.port == 995
    assert config.email.host == "imap.example.com"


def test_parse_missing_email_section() -> None:
    """Should raise ConfigError when 'email' section is omitted."""
    data = {"storage": {"root": "/tmp"}}
    with pytest.raises(ConfigError, match="Missing or invalid 'email' section"):
        parse_config(data)


def test_parse_invalid_port() -> None:
    """Should raise ConfigError when port is out of range."""
    data = {
        "email": {"host": "imap.example.com", "username": "user@example.com", "port": 99999},
        "storage": {"root": "/tmp"},
    }
    with pytest.raises(ConfigError, match="Invalid port"):
        parse_config(data)


def test_reject_duplicate_sender_across_customers() -> None:
    """
    Should reject configuration if the same sender email address
    is assigned to multiple customers (per Section 5.3 of specification).
    """
    data = {
        "email": {"host": "imap.example.com", "username": "user@example.com"},
        "storage": {"root": "/tmp"},
        "customers": [
            {
                "id": "customer_a",
                "name": "Customer A",
                "senders": ["shared@partner.com", "sales@a.com"],
            },
            {
                "id": "customer_b",
                "name": "Customer B",
                "senders": ["SHARED@partner.com"],  # Case-insensitive duplicate
            },
        ],
    }

    with pytest.raises(ConfigError, match="configured for multiple customers"):
        parse_config(data)


def test_parse_invalid_conflict_policy() -> None:
    """Should raise ConfigError for unknown conflict policy."""
    data = {
        "email": {"host": "imap.example.com", "username": "user@example.com"},
        "storage": {"root": "/tmp", "conflict_policy": "overwrite_all"},
    }
    with pytest.raises(ConfigError, match="Unsupported conflict_policy"):
        parse_config(data)


def test_load_config_from_file(tmp_path: Path) -> None:
    """Should load and parse configuration from a valid YAML file."""
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        """
email:
  host: "imap.test.com"
  username: "test@test.com"
storage:
  root: "/data/pdfs"
customers:
  - id: "c1"
    name: "Cust1"
    senders: ["c1@test.com"]
""",
        encoding="utf-8",
    )

    config = load_config(yaml_file)
    assert config.email.host == "imap.test.com"
    assert config.email.username == "test@test.com"
    assert len(config.customers) == 1


def test_save_and_reload_config(tmp_path: Path) -> None:
    """Should save config dict to file and successfully reload it."""
    from outlook_pdf_watcher.config import save_config

    out_file = tmp_path / "saved_config.yaml"
    data = {
        "email": {
            "protocol": "pop3",
            "host": "mail.example.com",
            "port": 995,
            "use_ssl": True,
            "username": "tester@example.com",
            "folder": "INBOX",
            "timeout_seconds": 30,
        },
        "storage": {
            "root": str(tmp_path / "CustomerPDF"),
            "date_format": "%d%m%Y",
            "timezone": "Asia/Ho_Chi_Minh",
            "conflict_policy": "suffix",
        },
        "database": {
            "path": str(tmp_path / "test.db"),
        },
        "monitor": {
            "poll_interval_seconds": 30,
            "startup_mode": "backfill",
            "backfill_days": 7,
            "notify_on_saved": True,
            "notify_on_error": True,
        },
        "customers": [
            {
                "id": "cust1",
                "name": "Customer_One",
                "senders": ["one@example.com"],
                "enabled": True,
            }
        ],
    }

    save_config(data, out_file)
    assert out_file.exists()

    reloaded = load_config(out_file)
    assert reloaded.email.host == "mail.example.com"
    assert reloaded.email.port == 995
    assert reloaded.customers[0].id == "cust1"

