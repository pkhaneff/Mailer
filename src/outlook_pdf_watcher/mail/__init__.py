"""
Mail connector abstractions, IMAP client, and POP3 client implementations.
"""

from outlook_pdf_watcher.mail.base import MailClient, MailMessageData
from outlook_pdf_watcher.mail.imap_client import ImapClient
from outlook_pdf_watcher.mail.pop3_client import Pop3Client

__all__ = ["MailClient", "MailMessageData", "ImapClient", "Pop3Client"]
