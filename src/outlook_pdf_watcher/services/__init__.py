"""
Services module coordinating business logic, attachment extraction, storage, and notifications.
"""

from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter, ValidAttachment
from outlook_pdf_watcher.services.email_scanner import EmailScanner, ScanSummary
from outlook_pdf_watcher.services.file_storage import FileStorage, SavedFileResult
from outlook_pdf_watcher.services.notification import NotificationService
from outlook_pdf_watcher.services.retry_policy import RetryPolicy
from outlook_pdf_watcher.services.sender_matcher import SenderMatcher

__all__ = [
    "AttachmentFilter",
    "ValidAttachment",
    "EmailScanner",
    "ScanSummary",
    "FileStorage",
    "SavedFileResult",
    "NotificationService",
    "RetryPolicy",
    "SenderMatcher",
]
