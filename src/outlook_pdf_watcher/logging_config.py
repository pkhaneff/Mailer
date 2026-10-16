"""
Structured logging configuration with log rotation.
Adheres to monitoring guidelines: structured format, rotating files, no secrets logged.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    log_file_path: Optional[str | Path] = None,
    log_level: int = logging.INFO,
    max_bytes: int = 5 * 1024 * 1024,  # 5 MB
    backup_count: int = 5,
) -> logging.Logger:
    """
    Configure application-wide logging with console and optional rotating file handler.

    Args:
        log_file_path: Destination path for log file (created if parent dirs missing).
        log_level: Minimum logging level (e.g. logging.INFO or logging.DEBUG).
        max_bytes: Maximum size of a single log file before rotation.
        backup_count: Number of rotated log files to retain.

    Returns:
        Root logger for 'outlook_pdf_watcher'.
    """
    logger = logging.getLogger("outlook_pdf_watcher")
    logger.setLevel(log_level)

    # Avoid duplicate handlers if setup_logging is called multiple times
    if logger.handlers:
        return logger

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # 1. Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 2. Rotating file handler (if path provided)
    if log_file_path:
        log_path = Path(log_file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            filename=str(log_path),
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
