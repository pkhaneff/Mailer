"""
Dialog for creating and editing customer configurations.
Includes validation against duplicate senders and Windows path illegal characters.
"""

import re
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import CustomerConfig


class CustomerDialog(QDialog):
    """Modal dialog to add or edit a customer entry."""

    def __init__(
        self,
        customer: Optional[CustomerConfig] = None,
        existing_customers: Optional[list[CustomerConfig]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.customer = customer
        self.existing_customers = existing_customers or []
        self.setWindowTitle("Chỉnh sửa khách hàng" if customer else "Thêm khách hàng mới")
        self.resize(500, 420)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # ID
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("Ví dụ: khach_a")
        if self.customer:
            self.id_input.setText(self.customer.id)
            self.id_input.setEnabled(False)  # ID immutable when editing
        form.addRow("<b>Mã khách hàng (ID):</b>", self.id_input)

        # Folder Name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Ví dụ: PDF_Khach_A (Tên thư mục con)")
        if self.customer:
            self.name_input.setText(self.customer.name)
        form.addRow("<b>Tên thư mục lưu:</b>", self.name_input)

        # Hint for folder name
        name_hint = QLabel("💡 Tên này dùng để tạo thư mục lưu riêng cho khách hàng trên ổ đĩa.")
        name_hint.setStyleSheet("color: #888888; font-size: 11px;")
        form.addRow("", name_hint)

        # Senders
        self.senders_input = QTextEdit()
        self.senders_input.setPlaceholderText("Nhập một hoặc nhiều email, mỗi email trên một dòng:\nví dụ:\nketoan@khachhang.com\ndonhang@khachhang.com")
        if self.customer:
            self.senders_input.setPlainText("\n".join(self.customer.senders))
        form.addRow("<b>Email người gửi:</b>", self.senders_input)

        senders_hint = QLabel("💡 Mỗi khi email từ các địa chỉ này gửi đến có kèm file PDF, ứng dụng sẽ tự động trích xuất.")
        senders_hint.setStyleSheet("color: #888888; font-size: 11px;")
        form.addRow("", senders_hint)

        # Enabled Checkbox
        self.enabled_check = QCheckBox("Kích hoạt theo dõi khách hàng này")
        self.enabled_check.setChecked(self.customer.enabled if self.customer else True)
        form.addRow("<b>Trạng thái:</b>", self.enabled_check)

        layout.addLayout(form)

        # Dialog Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("Lưu khách hàng")
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy bỏ")
        button_box.accepted.connect(self._validate_and_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _validate_and_accept(self) -> None:
        cust_id = self.id_input.text().strip()
        name = self.name_input.text().strip()
        raw_senders = self.senders_input.toPlainText().splitlines()

        if not cust_id:
            QMessageBox.warning(self, "Lỗi nhập liệu", "Mã khách hàng (ID) không được để trống.")
            self.id_input.setFocus()
            return

        if not name:
            QMessageBox.warning(self, "Lỗi nhập liệu", "Tên thư mục khách hàng không được để trống.")
            self.name_input.setFocus()
            return

        # Check illegal characters in folder name
        illegal_chars = r'[<>:"/\\|?*]'
        if re.search(illegal_chars, name):
            QMessageBox.warning(
                self,
                "Lỗi tên thư mục",
                "Tên thư mục không được chứa các ký tự cấm của Windows: < > : \" / \\ | ? *",
            )
            self.name_input.setFocus()
            return

        # Clean senders
        senders: list[str] = []
        for line in raw_senders:
            # Handle comma or space separated as well
            parts = re.split(r"[,;\s]+", line.strip())
            for p in parts:
                cleaned = p.strip().lower()
                if cleaned and "@" in cleaned:
                    if cleaned not in senders:
                        senders.append(cleaned)

        if not senders:
            QMessageBox.warning(
                self,
                "Lỗi nhập liệu",
                "Vui lòng nhập ít nhất một địa chỉ email người gửi hợp lệ (có chứa ký tự '@').",
            )
            self.senders_input.setFocus()
            return

        # Validate senders uniqueness against other customers
        for other in self.existing_customers:
            if self.customer and other.id == self.customer.id:
                continue  # skip self
            if not other.enabled:
                continue
            for s in senders:
                if s in [o.lower() for o in other.senders]:
                    QMessageBox.warning(
                        self,
                        "Trùng địa chỉ email",
                        f"Địa chỉ email '{s}' đã được gán cho khách hàng '{other.name}' (ID: {other.id}).\n"
                        f"Một email người gửi chỉ được gán cho một khách hàng duy nhất để tránh xung đột thư mục.",
                    )
                    return

        # Check ID collision if adding new
        if not self.customer:
            for other in self.existing_customers:
                if other.id.lower() == cust_id.lower():
                    QMessageBox.warning(
                        self,
                        "Trùng mã khách hàng",
                        f"Mã khách hàng '{cust_id}' đã tồn tại. Vui lòng chọn mã khác.",
                    )
                    self.id_input.setFocus()
                    return

        self.result_customer = CustomerConfig(
            id=cust_id,
            name=name,
            senders=senders,
            enabled=self.enabled_check.isChecked(),
        )
        self.accept()

    def get_customer(self) -> CustomerConfig:
        return self.result_customer
