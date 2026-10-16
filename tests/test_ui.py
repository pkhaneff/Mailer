"""
Tests for Desktop UI widgets and customer dialog validation.
Runs in offscreen mode to ensure compatibility with headless CI environments.
"""

import os
from pathlib import Path
import pytest

# Ensure Qt runs offscreen without requiring a physical monitor
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication

from outlook_pdf_watcher.config import CustomerConfig
from outlook_pdf_watcher.ui.customer_dialog import CustomerDialog
from outlook_pdf_watcher.ui.storage_preview import DATE_TEMPLATES, StorageStructurePreviewWidget


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    """Session-scoped QApplication instance."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_storage_preview_widget(qapp: QApplication) -> None:
    """Storage preview widget should generate correct preview strings."""
    widget = StorageStructurePreviewWidget()
    widget.set_date_format("%Y-%m-%d")
    widget.refresh(
        root_dir="D:/Pdfs",
        customer_name="TestCustomer",
        date_fmt="%Y-%m-%d",
        conflict_policy="suffix",
    )
    preview = widget.preview_text.toPlainText()
    assert "D:\\Pdfs" in preview or "D:/Pdfs" in preview
    assert "TestCustomer" in preview
    assert "Bao_gia_01.pdf" in preview
    assert "Bao_gia_01_2.pdf" in preview


def test_customer_dialog_validation(qapp: QApplication, monkeypatch: pytest.MonkeyPatch) -> None:
    """Customer dialog should reject empty fields and duplicate emails."""
    from PyQt6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: None)

    existing = [
        CustomerConfig(
            id="existing_cust",
            name="ExistingName",
            senders=["used@example.com"],
            enabled=True,
        )
    ]

    dlg = CustomerDialog(customer=None, existing_customers=existing)

    # Empty inputs should not accept
    dlg.id_input.setText("")
    dlg._validate_and_accept()
    assert not hasattr(dlg, "result_customer")

    # Duplicate sender should not accept
    dlg.id_input.setText("new_cust")
    dlg.name_input.setText("NewName")
    dlg.senders_input.setPlainText("used@example.com")
    dlg._validate_and_accept()
    assert not hasattr(dlg, "result_customer")

    # Illegal windows characters in folder name should not accept
    dlg.name_input.setText("New/Name:Illegal")
    dlg.senders_input.setPlainText("valid@example.com")
    dlg._validate_and_accept()
    assert not hasattr(dlg, "result_customer")

    # Valid input should succeed
    dlg.name_input.setText("Valid_Customer_Folder")
    dlg.senders_input.setPlainText("valid@example.com, another@example.com")
    dlg._validate_and_accept()
    assert hasattr(dlg, "result_customer")
    assert dlg.result_customer.id == "new_cust"
    assert dlg.result_customer.name == "Valid_Customer_Folder"
    assert dlg.result_customer.senders == ["valid@example.com", "another@example.com"]
