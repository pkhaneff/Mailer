"""
Retry policy with exponential backoff and jitter for transient errors.
Distinguishes between transient operational failures and fatal authentication/configuration errors.
"""

from collections.abc import Callable
import logging
import random
import time
from typing import Any, TypeVar

from outlook_pdf_watcher.exceptions import AuthenticationError, ConfigError, MailConnectionError

T = TypeVar("T")
logger = logging.getLogger("outlook_pdf_watcher.retry")


class RetryPolicy:
    """Manages retry attempts with exponential backoff and random jitter."""

    def __init__(
        self,
        max_attempts: int = 5,
        base_delay_seconds: float = 2.0,
        max_delay_seconds: float = 60.0,
        jitter_factor: float = 0.25,
    ) -> None:
        self.max_attempts = max(1, max_attempts)
        self.base_delay = base_delay_seconds
        self.max_delay = max_delay_seconds
        self.jitter_factor = jitter_factor

    def is_retryable(self, exception: Exception) -> bool:
        """Check if an exception is considered transient and safe to retry."""
        if isinstance(exception, (AuthenticationError, ConfigError)):
            return False
        if isinstance(exception, (MailConnectionError, OSError, TimeoutError, ConnectionError)):
            return True
        return False

    def calculate_delay(self, attempt: int) -> float:
        """Calculate exponential backoff delay with jitter."""
        # 2^(attempt-1) * base_delay
        raw_delay = min(self.max_delay, self.base_delay * (2 ** max(0, attempt - 1)))
        # Add +/- jitter
        jitter = raw_delay * self.jitter_factor * (random.uniform(-1, 1))
        return max(0.5, raw_delay + jitter)

    def execute_with_retry(
        self,
        func: Callable[[], T],
        operation_name: str = "Operation",
    ) -> T:
        """
        Execute callable. If it raises a retryable exception, wait and retry.
        Fails immediately on non-retryable errors or when max attempts exhausted.
        """
        last_exception: Exception = RuntimeError("No attempt executed")

        for attempt in range(1, self.max_attempts + 1):
            try:
                return func()
            except Exception as exc:
                last_exception = exc
                if not self.is_retryable(exc) or attempt == self.max_attempts:
                    logger.error(
                        "%s failed permanently on attempt %d/%d: %s",
                        operation_name,
                        attempt,
                        self.max_attempts,
                        exc,
                    )
                    raise

                delay = self.calculate_delay(attempt)
                logger.warning(
                    "%s encountered transient error (attempt %d/%d): %s. Retrying in %.1f seconds...",
                    operation_name,
                    attempt,
                    self.max_attempts,
                    exc,
                    delay,
                )
                time.sleep(delay)

        raise last_exception
