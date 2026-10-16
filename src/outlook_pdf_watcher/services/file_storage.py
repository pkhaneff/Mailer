"""
Safe local file storage for PDF attachments.
Implements folder layout, path traversal guard, collision suffixes, and atomic write.
"""

from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
from typing import Optional
import uuid
import zoneinfo

from outlook_pdf_watcher.exceptions import FileStorageError
from outlook_pdf_watcher.services.attachment_filter import ValidAttachment


@dataclass(frozen=True)
class SavedFileResult:
    """Result of saving an attachment to disk."""
    saved_path: Path
    sha256: str
    size_bytes: int


class FileStorage:
    """Manages secure file saving with atomic rename and conflict resolution."""

    def __init__(
        self,
        root_dir: Path | str,
        timezone_name: str = "Asia/Ho_Chi_Minh",
        date_format: str = "%d%m%Y",
        conflict_policy: str = "suffix",
    ) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.timezone_name = timezone_name
        self.date_format = date_format
        self.conflict_policy = conflict_policy

        try:
            self.tz = zoneinfo.ZoneInfo(self.timezone_name)
        except Exception:
            # Fallback to local system timezone if tzdata not installed
            self.tz = datetime.now().astimezone().tzinfo or zoneinfo.ZoneInfo("UTC")

        # Ensure root directory exists
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def format_date_folder(self, received_at: Optional[datetime]) -> str:
        """Convert datetime to target timezone and format as date string (e.g. 16102026)."""
        if received_at is None:
            dt = datetime.now(self.tz)
        else:
            if received_at.tzinfo is None:
                # Naive datetime assumed UTC
                dt = received_at.replace(tzinfo=zoneinfo.ZoneInfo("UTC")).astimezone(self.tz)
            else:
                dt = received_at.astimezone(self.tz)
        return dt.strftime(self.date_format)

    def resolve_target_directory(self, customer_folder_name: str, date_folder_name: str) -> Path:
        """
        Build destination directory path and enforce sandbox inside root_dir.
        Guards against directory traversal attacks.
        """
        # Sanitize folder names
        safe_customer = "".join(c for c in customer_folder_name if c.isalnum() or c in ("_", "-")).strip()
        safe_date = "".join(c for c in date_folder_name if c.isalnum()).strip()

        if not safe_customer:
            safe_customer = "Default_Customer"
        if not safe_date:
            safe_date = datetime.now(self.tz).strftime(self.date_format)

        dest_dir = (self.root_dir / safe_customer / safe_date).resolve()

        # Path traversal guard: must be sub-path of root_dir
        try:
            dest_dir.relative_to(self.root_dir)
        except ValueError as exc:
            raise FileStorageError(
                f"Directory traversal detected: '{dest_dir}' is not within '{self.root_dir}'"
            ) from exc

        dest_dir.mkdir(parents=True, exist_ok=True)
        return dest_dir

    def resolve_non_conflicting_path(self, dest_dir: Path, filename: str) -> Path:
        """
        Determine target file path. If file exists, appends _2, _3 according to suffix policy.
        """
        base_path = dest_dir / filename
        if not base_path.exists():
            return base_path

        if self.conflict_policy == "skip":
            return base_path

        # Conflict policy == "suffix"
        stem = base_path.stem
        suffix = base_path.suffix
        counter = 2
        while True:
            candidate = dest_dir / f"{stem}_{counter}{suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def save_attachment(
        self,
        attachment: ValidAttachment,
        customer_folder_name: str,
        received_at: Optional[datetime] = None,
    ) -> SavedFileResult:
        """
        Atomically write attachment to disk:
        1. Resolve target folder and non-conflicting path.
        2. Write to temporary file in the same folder.
        3. Flush and fsync data to disk.
        4. Atomic rename (os.replace) to final path.
        """
        date_folder = self.format_date_folder(received_at)
        dest_dir = self.resolve_target_directory(customer_folder_name, date_folder)
        final_path = self.resolve_non_conflicting_path(dest_dir, attachment.sanitized_name)

        # Temporary file path in same directory to ensure atomic rename on same filesystem
        temp_filename = f".tmp_{os.getpid()}_{uuid.uuid4().hex[:8]}_{attachment.sanitized_name}"
        temp_path = dest_dir / temp_filename

        try:
            with open(temp_path, "wb") as f:
                f.write(attachment.payload)
                f.flush()
                os.fsync(f.fileno())

            # Atomic rename (on Windows NTFS, os.replace is atomic)
            os.replace(temp_path, final_path)
        except Exception as exc:
            # Clean up temp file if exists
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise FileStorageError(
                f"Failed to atomically write attachment '{attachment.sanitized_name}' to '{final_path}': {exc}"
            ) from exc

        return SavedFileResult(
            saved_path=final_path,
            sha256=attachment.sha256,
            size_bytes=attachment.size_bytes,
        )
