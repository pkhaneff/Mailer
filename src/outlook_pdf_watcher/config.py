"""
Configuration parser and validator for Outlook PDF Watcher.
Enforces clean configuration loading, type safety, and strict validation.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Any, Optional
import yaml

from outlook_pdf_watcher.exceptions import AuthenticationError, ConfigError

DEFAULT_SERVICE_NAME = "maillingerk"
LEGACY_SERVICE_NAME = "outlook_pdf_watcher"


@dataclass(frozen=True)
class EmailConfig:
    """IMAP connection parameters."""
    host: str
    username: str
    port: int = 993
    protocol: str = "imap"
    use_ssl: bool = True
    folder: str = "INBOX"
    timeout_seconds: int = 30


@dataclass(frozen=True)
class StorageConfig:
    """PDF attachment storage options."""
    root: Path
    date_format: str = "%d%m%Y"
    timezone: str = "Asia/Ho_Chi_Minh"
    conflict_policy: str = "suffix"  # "suffix" or "skip"


@dataclass(frozen=True)
class DatabaseConfig:
    """SQLite database parameters."""
    path: Path = Path("data/watcher_state.db")


@dataclass(frozen=True)
class MonitorConfig:
    """Polling and notification parameters."""
    poll_interval_seconds: int = 30
    startup_mode: str = "backfill"  # "backfill" or "latest"
    backfill_days: int = 7
    notify_on_saved: bool = True
    notify_on_error: bool = True


@dataclass(frozen=True)
class CustomerConfig:
    """Customer configuration mapping senders to destination folder."""
    id: str
    name: str
    senders: list[str] = field(default_factory=list)
    enabled: bool = True


@dataclass(frozen=True)
class AppConfig:
    """Root configuration holding all sub-configurations."""
    email: EmailConfig
    storage: StorageConfig
    database: DatabaseConfig
    monitor: MonitorConfig
    customers: list[CustomerConfig]


def get_password(username: str, service_name: str = DEFAULT_SERVICE_NAME) -> str:
    """
    Retrieve IMAP/POP3 password securely from Windows Credential Manager or environment.
    Never reads plain-text password from YAML config file.

    Order of resolution:
    1. Environment variable 'MAILLINGERK_PASSWORD' or 'OUTLOOK_PDF_WATCHER_PASSWORD'
    2. Windows Credential Manager via keyring (maillingerk -> fallback to outlook_pdf_watcher)
    """
    env_password = os.getenv("MAILLINGERK_PASSWORD") or os.getenv("OUTLOOK_PDF_WATCHER_PASSWORD")
    if env_password:
        return env_password

    try:
        import keyring
        stored_password = keyring.get_password(service_name, username)
        if not stored_password and service_name != LEGACY_SERVICE_NAME:
            stored_password = keyring.get_password(LEGACY_SERVICE_NAME, username)
        if stored_password:
            return stored_password
    except Exception as exc:
        raise AuthenticationError(
            f"Failed to query Windows Credential Manager for user '{username}'",
            details=str(exc),
        ) from exc

    raise AuthenticationError(
        f"No password found for user '{username}'. "
        f"Please enter the password in the Mail Configuration tab or set MAILLINGERK_PASSWORD."
    )


def set_password(username: str, password: str, service_name: str = DEFAULT_SERVICE_NAME) -> None:
    """Store password securely in Windows Credential Manager via keyring."""
    try:
        import keyring
        keyring.set_password(service_name, username, password)
    except Exception as exc:
        raise AuthenticationError(
            f"Failed to store password in Windows Credential Manager for user '{username}'",
            details=str(exc),
        ) from exc


def has_password(username: str, service_name: str = DEFAULT_SERVICE_NAME) -> bool:
    """Check if password exists in Windows Credential Manager or env."""
    if os.getenv("MAILLINGERK_PASSWORD") or os.getenv("OUTLOOK_PDF_WATCHER_PASSWORD"):
        return True
    try:
        import keyring
        pwd = keyring.get_password(service_name, username)
        if not pwd and service_name != LEGACY_SERVICE_NAME:
            pwd = keyring.get_password(LEGACY_SERVICE_NAME, username)
        return bool(pwd)
    except Exception:
        return False


def save_config(config_data: dict[str, Any], config_path: str | Path) -> None:
    """Validate and write configuration dictionary back to YAML file cleanly."""
    parse_config(config_data)

    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config_data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)


def _validate_senders_uniqueness(customers: list[CustomerConfig]) -> None:
    """
    Ensure no sender address is mapped to multiple customers.
    Per Section 5.3 of specification, this is considered a configuration error.
    """
    seen_senders: dict[str, str] = {}
    for customer in customers:
        if not customer.enabled:
            continue
        for sender in customer.senders:
            clean_sender = sender.strip().lower()
            if clean_sender in seen_senders:
                prev_cust = seen_senders[clean_sender]
                raise ConfigError(
                    f"Sender email '{clean_sender}' is configured for multiple customers: "
                    f"'{prev_cust}' and '{customer.id}'. Senders must be unique.",
                    details={"sender": clean_sender, "customers": [prev_cust, customer.id]},
                )
            seen_senders[clean_sender] = customer.id


def parse_config(data: dict[str, Any]) -> AppConfig:
    """Parse raw dictionary into validated AppConfig object."""
    # 1. Email Config
    email_raw = data.get("email")
    if not isinstance(email_raw, dict):
        raise ConfigError("Missing or invalid 'email' section in configuration.")

    host = email_raw.get("host")
    username = email_raw.get("username")
    if not host or not isinstance(host, str):
        raise ConfigError("Configuration field 'email.host' is required and must be a string.")
    if not username or not isinstance(username, str):
        raise ConfigError("Configuration field 'email.username' is required and must be a string.")

    protocol = str(email_raw.get("protocol", "imap")).lower()
    if protocol not in ("imap", "pop3"):
        raise ConfigError(f"Unsupported protocol: '{protocol}'. Expected 'imap' or 'pop3'.")

    default_port = 995 if protocol == "pop3" else 993
    port = int(email_raw.get("port", default_port))
    if not (1 <= port <= 65535):
        raise ConfigError(f"Invalid port: {port}. Must be between 1 and 65535.")

    clean_host = host.strip()
    for prefix in ("https://", "http://", "imap://", "imaps://", "pop://", "pops://"):
        if clean_host.lower().startswith(prefix):
            clean_host = clean_host[len(prefix):]
    clean_host = clean_host.rstrip("/")

    email_cfg = EmailConfig(
        host=clean_host,
        username=username.strip(),
        port=port,
        protocol=protocol,
        use_ssl=bool(email_raw.get("use_ssl", True)),
        folder=str(email_raw.get("folder", "INBOX")).strip(),
        timeout_seconds=int(email_raw.get("timeout_seconds", 30)),
    )

    # 2. Storage Config
    storage_raw = data.get("storage")
    if not isinstance(storage_raw, dict):
        raise ConfigError("Missing or invalid 'storage' section in configuration.")

    root_dir = storage_raw.get("root")
    if not root_dir:
        raise ConfigError("Configuration field 'storage.root' is required.")

    conflict_policy = str(storage_raw.get("conflict_policy", "suffix")).lower()
    if conflict_policy not in ("suffix", "skip"):
        raise ConfigError(f"Unsupported conflict_policy: '{conflict_policy}'. Expected 'suffix' or 'skip'.")

    storage_cfg = StorageConfig(
        root=Path(root_dir),
        date_format=str(storage_raw.get("date_format", "%d%m%Y")),
        timezone=str(storage_raw.get("timezone", "Asia/Ho_Chi_Minh")),
        conflict_policy=conflict_policy,
    )

    # 3. Database Config
    db_raw = data.get("database", {})
    db_path = Path(db_raw.get("path", "data/watcher_state.db"))
    database_cfg = DatabaseConfig(path=db_path)

    # 4. Monitor Config
    mon_raw = data.get("monitor", {})
    startup_mode = str(mon_raw.get("startup_mode", "backfill")).lower()
    if startup_mode not in ("backfill", "latest"):
        raise ConfigError(f"Unsupported startup_mode: '{startup_mode}'. Expected 'backfill' or 'latest'.")

    monitor_cfg = MonitorConfig(
        poll_interval_seconds=max(5, int(mon_raw.get("poll_interval_seconds", 30))),
        startup_mode=startup_mode,
        backfill_days=max(0, int(mon_raw.get("backfill_days", 7))),
        notify_on_saved=bool(mon_raw.get("notify_on_saved", True)),
        notify_on_error=bool(mon_raw.get("notify_on_error", True)),
    )

    # 5. Customers Config
    customers_raw = data.get("customers", [])
    if not isinstance(customers_raw, list):
        raise ConfigError("Configuration field 'customers' must be a list.")

    customer_list: list[CustomerConfig] = []
    for item in customers_raw:
        if not isinstance(item, dict):
            continue
        cust_id = str(item.get("id", "")).strip()
        cust_name = str(item.get("name", "")).strip()
        if not cust_id or not cust_name:
            raise ConfigError("Each customer must have a non-empty 'id' and 'name'.")

        senders = [s.strip().lower() for s in item.get("senders", []) if isinstance(s, str) and s.strip()]
        customer_list.append(
            CustomerConfig(
                id=cust_id,
                name=cust_name,
                senders=senders,
                enabled=bool(item.get("enabled", True)),
            )
        )

    _validate_senders_uniqueness(customer_list)

    return AppConfig(
        email=email_cfg,
        storage=storage_cfg,
        database=database_cfg,
        monitor=monitor_cfg,
        customers=customer_list,
    )


def load_config(config_path: str | Path) -> AppConfig:
    """Load and validate configuration from a YAML file."""
    path = Path(config_path)
    if not path.is_file():
        raise ConfigError(f"Configuration file not found at: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception as exc:
        raise ConfigError(f"Failed to parse YAML file at {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"Configuration file at {path} must be a valid YAML dictionary.")

    return parse_config(data)
