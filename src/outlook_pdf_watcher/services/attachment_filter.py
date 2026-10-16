"""
Attachment inspection and validation service.
Extracts, verifies, and sanitizes PDF attachments from email MIME messages.
"""

from dataclasses import dataclass
from email.header import decode_header
from email.message import Message
import hashlib
import re
from typing import Optional

PDF_MAGIC_BYTES = b"%PDF-"
INVALID_FILENAME_CHARS = re.compile(r'[\\/*?:"<>|\x00-\x1f]')


@dataclass(frozen=True)
class ValidAttachment:
    """Represents a validated, sanitized PDF attachment."""
    original_name: str
    sanitized_name: str
    payload: bytes
    sha256: str
    size_bytes: int


class AttachmentFilter:
    """Scans and validates email attachments for genuine PDF files."""

    @staticmethod
    def decode_mime_words(header_value: str) -> str:
        """Decode RFC 2047 encoded email header words (e.g., UTF-8 / Base64)."""
        if not header_value:
            return ""
        decoded_fragments: list[str] = []
        for fragment, encoding in decode_header(header_value):
            if isinstance(fragment, bytes):
                enc = encoding or "utf-8"
                try:
                    decoded_fragments.append(fragment.decode(enc, errors="replace"))
                except (LookupError, UnicodeDecodeError):
                    decoded_fragments.append(fragment.decode("utf-8", errors="replace"))
            else:
                decoded_fragments.append(str(fragment))
        return "".join(decoded_fragments)

    @classmethod
    def sanitize_filename(cls, raw_name: Optional[str]) -> str:
        """
        Sanitize attachment filename:
        - Decodes MIME encoded-words
        - Strips directory path traversal (/ and \\)
        - Removes invalid Windows filesystem characters (< > : " / \\ | ? *)
        - Trims trailing spaces and dots
        - Ensures valid .pdf extension
        """
        if not raw_name:
            return "attachment.pdf"

        name = cls.decode_mime_words(raw_name)
        # Strip path traversal components
        name = name.replace("\\", "/").split("/")[-1].strip()
        # Remove invalid chars
        name = INVALID_FILENAME_CHARS.sub("_", name)
        # Strip leading/trailing dots and spaces
        name = name.strip(". ")
        if not name:
            name = "attachment"

        # Guarantee .pdf extension
        if not name.lower().endswith(".pdf"):
            name = f"{name}.pdf"

        return name

    @staticmethod
    def is_valid_pdf_signature(payload: bytes) -> bool:
        """
        Verify PDF magic bytes (%PDF-).
        Strips leading whitespace or BOM if present before checking.
        """
        if not payload:
            return False
        # Strip up to 1024 bytes of possible leading whitespace or UTF-8 BOM
        stripped = payload.lstrip(b"\r\n\t \xef\xbb\xbf")
        return stripped.startswith(PDF_MAGIC_BYTES)

    def extract_valid_pdfs(self, email_message: Message) -> list[ValidAttachment]:
        """
        Traverse MIME tree and extract all valid PDF attachments.
        Skips non-PDF files, corrupted/fake PDFs, and empty payloads.
        """
        valid_attachments: list[ValidAttachment] = []

        for part in email_message.walk():
            # Skip container parts
            if part.is_multipart():
                continue

            content_type = part.get_content_type().lower()
            disposition = str(part.get("Content-Disposition", "")).lower()
            filename = part.get_filename()

            is_pdf_content_type = content_type == "application/pdf"
            is_pdf_extension = filename is not None and filename.lower().endswith(".pdf")
            is_attachment = "attachment" in disposition or filename is not None

            # Must either declare PDF MIME type or have .pdf extension as attachment
            if not ((is_pdf_content_type or is_pdf_extension) and is_attachment):
                continue

            payload = part.get_payload(decode=True)
            if not payload or len(payload) == 0:
                continue

            # Verify magic signature
            if not self.is_valid_pdf_signature(payload):
                continue

            raw_filename = filename or "attachment.pdf"
            sanitized = self.sanitize_filename(raw_filename)
            sha256_hash = hashlib.sha256(payload).hexdigest()

            valid_attachments.append(
                ValidAttachment(
                    original_name=raw_filename,
                    sanitized_name=sanitized,
                    payload=payload,
                    sha256=sha256_hash,
                    size_bytes=len(payload),
                )
            )

        return valid_attachments
