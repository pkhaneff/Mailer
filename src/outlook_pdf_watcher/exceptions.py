"""
Domain and operational exceptions for Outlook PDF Watcher.
Follows error-handling guidelines with custom error codes and operational flag.
"""

from typing import Any, Optional


class AppError(Exception):
    """
    Base exception class for all application errors.

    Attributes:
        message: Human-readable error message.
        code: Machine-readable error code in UPPER_SNAKE_CASE.
        details: Optional additional diagnostic context or dictionary.
        is_operational: True if error is an expected runtime failure (e.g., network glitch),
                       False if it represents a bug or permanent configuration problem.
    """

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        details: Optional[Any] = None,
        is_operational: bool = True,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details
        self.is_operational = is_operational

    def to_dict(self) -> dict[str, Any]:
        """Serialize error for structured logging or reporting."""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
            "is_operational": self.is_operational,
        }

    def __str__(self) -> str:
        if self.details:
            return f"[{self.code}] {self.message} (details: {self.details})"
        return f"[{self.code}] {self.message}"


class ConfigError(AppError):
    """Raised when configuration file is missing, invalid, or inconsistent."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="CONFIG_ERROR",
            details=details,
            is_operational=False,
        )


class AuthenticationError(AppError):
    """Raised when IMAP authentication fails or credentials are missing."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="AUTH_FAILED",
            details=details,
            is_operational=False,
        )


class MailConnectionError(AppError):
    """Raised when IMAP connection times out or network is unreachable."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="MAIL_CONNECTION_ERROR",
            details=details,
            is_operational=True,
        )


class AttachmentValidationError(AppError):
    """Raised when an attachment fails signature, integrity, or security checks."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="ATTACHMENT_INVALID",
            details=details,
            is_operational=True,
        )


class FileStorageError(AppError):
    """Raised when target folder cannot be created or file cannot be written."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="FILE_STORAGE_ERROR",
            details=details,
            is_operational=True,
        )


class DatabaseError(AppError):
    """Raised when database query or migration fails."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            code="DATABASE_ERROR",
            details=details,
            is_operational=True,
        )
