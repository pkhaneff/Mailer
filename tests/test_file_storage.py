"""
Unit tests for file storage layout, collision handling, and atomic writes.
"""

from datetime import datetime, timezone
from pathlib import Path
import pytest

from outlook_pdf_watcher.services.attachment_filter import ValidAttachment
from outlook_pdf_watcher.services.file_storage import FileStorage


@pytest.fixture
def storage(temp_storage_dir: Path) -> FileStorage:
    return FileStorage(
        root_dir=temp_storage_dir,
        timezone_name="Asia/Ho_Chi_Minh",
        date_format="%d%m%Y",
        conflict_policy="suffix",
    )


@pytest.fixture
def dummy_attachment() -> ValidAttachment:
    content = b"%PDF-1.4\nSample content"
    return ValidAttachment(
        original_name="Bao_gia.pdf",
        sanitized_name="Bao_gia.pdf",
        payload=content,
        sha256="abc123sha",
        size_bytes=len(content),
    )


def test_standard_storage_layout(storage: FileStorage, dummy_attachment: ValidAttachment) -> None:
    """Should save file to <root>/<customer>/<ddMMyyyy>/<filename>.pdf."""
    # 2026-10-16 10:00:00 UTC -> 17:00:00 ICT -> 16102026
    dt = datetime(2026, 10, 16, 10, 0, 0, tzinfo=timezone.utc)
    res = storage.save_attachment(dummy_attachment, customer_folder_name="PDF_Khach_A", received_at=dt)

    assert res.saved_path.exists()
    assert res.saved_path.name == "Bao_gia.pdf"
    assert res.saved_path.parent.name == "16102026"
    assert res.saved_path.parent.parent.name == "PDF_Khach_A"
    assert res.saved_path.read_bytes() == dummy_attachment.payload


def test_timezone_conversion_near_midnight(storage: FileStorage, dummy_attachment: ValidAttachment) -> None:
    """
    Should correctly assign next day's date folder when UTC time crosses midnight in Asia/Ho_Chi_Minh (+07:00).
    UTC 2026-10-16 20:00:00 -> ICT 2026-10-17 03:00:00 -> folder should be '17102026'.
    """
    dt_utc = datetime(2026, 10, 16, 20, 0, 0, tzinfo=timezone.utc)
    date_folder = storage.format_date_folder(dt_utc)
    assert date_folder == "17102026"


def test_file_collision_with_suffix(storage: FileStorage, dummy_attachment: ValidAttachment) -> None:
    """Should append _2, _3 suffix when file with the same name already exists."""
    dt = datetime(2026, 10, 16, 10, 0, 0, tzinfo=timezone.utc)

    # First save
    res1 = storage.save_attachment(dummy_attachment, customer_folder_name="PDF_Khach_A", received_at=dt)
    assert res1.saved_path.name == "Bao_gia.pdf"

    # Second save with same name
    res2 = storage.save_attachment(dummy_attachment, customer_folder_name="PDF_Khach_A", received_at=dt)
    assert res2.saved_path.name == "Bao_gia_2.pdf"
    assert res2.saved_path.exists()

    # Third save with same name
    res3 = storage.save_attachment(dummy_attachment, customer_folder_name="PDF_Khach_A", received_at=dt)
    assert res3.saved_path.name == "Bao_gia_3.pdf"
    assert res3.saved_path.exists()


def test_atomic_write_leaves_no_temp_files(storage: FileStorage, dummy_attachment: ValidAttachment) -> None:
    """Should clean up or rename temporary file, leaving only the final file."""
    dt = datetime(2026, 10, 16, 10, 0, 0, tzinfo=timezone.utc)
    res = storage.save_attachment(dummy_attachment, customer_folder_name="PDF_Khach_A", received_at=dt)

    parent_dir = res.saved_path.parent
    tmp_files = list(parent_dir.glob(".tmp_*"))
    assert len(tmp_files) == 0
