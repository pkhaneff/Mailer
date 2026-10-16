"""
Unit tests for attachment extraction, PDF signature verification, and filename sanitization.
"""

from email.message import EmailMessage
import hashlib

from outlook_pdf_watcher.services.attachment_filter import AttachmentFilter


def test_extract_valid_pdf_attachment(sample_email_with_pdf: EmailMessage, valid_pdf_bytes: bytes) -> None:
    """Should successfully identify and extract a valid PDF attachment."""
    filter_service = AttachmentFilter()
    valid_pdfs = filter_service.extract_valid_pdfs(sample_email_with_pdf)

    assert len(valid_pdfs) == 1
    pdf = valid_pdfs[0]
    assert pdf.original_name == "Bao_gia.pdf"
    assert pdf.sanitized_name == "Bao_gia.pdf"
    assert pdf.payload == valid_pdf_bytes
    assert pdf.sha256 == hashlib.sha256(valid_pdf_bytes).hexdigest()
    assert pdf.size_bytes == len(valid_pdf_bytes)


def test_reject_non_pdf_file_types(valid_pdf_bytes: bytes) -> None:
    """Should skip attachments that are not declared or formatted as PDF."""
    msg = EmailMessage()
    msg["From"] = "test@example.com"
    msg.set_content("No PDFs here")

    # Add .docx attachment
    msg.add_attachment(b"fake docx content", maintype="application", subtype="vnd.docx", filename="contract.docx")
    # Add image
    msg.add_attachment(b"fake png content", maintype="image", subtype="png", filename="chart.png")

    filter_service = AttachmentFilter()
    valid_pdfs = filter_service.extract_valid_pdfs(msg)
    assert len(valid_pdfs) == 0


def test_reject_fake_pdf_extension_without_magic_signature() -> None:
    """Should reject file with .pdf extension that does not start with %PDF-."""
    msg = EmailMessage()
    msg["From"] = "test@example.com"
    msg.set_content("Deceptive email")

    # Add deceptive file with .pdf extension but plain text content
    msg.add_attachment(
        b"THIS IS NOT A REAL PDF FILE",
        maintype="application",
        subtype="pdf",
        filename="fake.pdf",
    )

    filter_service = AttachmentFilter()
    valid_pdfs = filter_service.extract_valid_pdfs(msg)
    assert len(valid_pdfs) == 0


def test_reject_empty_payload() -> None:
    """Should reject attachment with 0 bytes payload."""
    msg = EmailMessage()
    msg["From"] = "test@example.com"
    msg.set_content("Empty file email")

    msg.add_attachment(b"", maintype="application", subtype="pdf", filename="empty.pdf")

    filter_service = AttachmentFilter()
    valid_pdfs = filter_service.extract_valid_pdfs(msg)
    assert len(valid_pdfs) == 0


def test_sanitize_filename_traversal_and_illegal_characters() -> None:
    """Should strip path traversal characters and illegal Windows filesystem symbols."""
    filter_service = AttachmentFilter()

    # Traversal attack
    assert filter_service.sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert filter_service.sanitize_filename("..\\..\\Windows\\system32\\malware.pdf") == "malware.pdf"

    # Illegal chars: < > : " / \ | ? *
    assert filter_service.sanitize_filename('report:2026*final?.pdf') == "report_2026_final_.pdf"

    # Missing extension
    assert filter_service.sanitize_filename("invoice_123") == "invoice_123.pdf"

    # Empty name fallback
    assert filter_service.sanitize_filename("") == "attachment.pdf"
    assert filter_service.sanitize_filename(None) == "attachment.pdf"


def test_extract_multiple_attachments_with_mixed_types(valid_pdf_bytes: bytes) -> None:
    """Should extract only valid PDFs when an email has multiple mixed attachments."""
    msg = EmailMessage()
    msg["From"] = "test@example.com"
    msg.set_content("Mixed attachments")

    # 1. Valid PDF
    msg.add_attachment(valid_pdf_bytes, maintype="application", subtype="pdf", filename="Doc1.pdf")
    # 2. Text file
    msg.add_attachment(b"Notes", maintype="text", subtype="plain", filename="readme.txt")
    # 3. Another valid PDF
    second_pdf = valid_pdf_bytes + b"\n% Second copy"
    msg.add_attachment(second_pdf, maintype="application", subtype="pdf", filename="Doc2.pdf")

    filter_service = AttachmentFilter()
    valid_pdfs = filter_service.extract_valid_pdfs(msg)

    assert len(valid_pdfs) == 2
    names = [p.sanitized_name for p in valid_pdfs]
    assert "Doc1.pdf" in names
    assert "Doc2.pdf" in names
