"""
Interactive widget that previews and suggests optimal folder structures for PDF attachments.
"""

from datetime import datetime
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


# Recommended format templates with explanations
DATE_TEMPLATES = [
    (
        "%d%m%Y",
        "NgàyThángNăm (ddMMyyyy - Mặc định)",
        "Ví dụ: 16102026. Gọn nhẹ, chuẩn kế toán và văn phòng thường dùng.",
    ),
    (
        "%Y-%m-%d",
        "Chuẩn ISO Quốc tế (yyyy-MM-dd)",
        "Ví dụ: 2026-10-16. Giúp Windows Explorer tự sắp xếp theo trình tự năm -> tháng -> ngày.",
    ),
    (
        "%Y/%m/%d",
        "Phân cấp Năm / Tháng / Ngày (yyyy/MM/dd)",
        "Ví dụ: 2026/10/16. Tạo cây thư mục sâu, cực kỳ thích hợp cho doanh nghiệp có lưu lượng email rất lớn.",
    ),
    (
        "%d-%m-%Y",
        "Ngày-Tháng-Năm gạch ngang (dd-MM-yyyy)",
        "Ví dụ: 16-10-2026. Trực quan, dễ đọc đối với người dùng.",
    ),
]


class StorageStructurePreviewWidget(QGroupBox):
    """Visual widget showing real-time folder tree suggestion based on chosen storage rules."""

    format_changed = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("💡 Gợi ý cấu trúc thư mục & Xem trước trực quan", parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Preset selection header
        preset_layout = QHBoxLayout()
        preset_label = QLabel("<b>Mẫu cấu trúc ngày gợi ý:</b>")
        self.preset_combo = QComboBox()
        for fmt, label, desc in DATE_TEMPLATES:
            self.preset_combo.addItem(f"{label}", fmt)

        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        preset_layout.addWidget(preset_label)
        preset_layout.addWidget(self.preset_combo, 1)
        layout.addLayout(preset_layout)

        # Description of current template
        self.desc_label = QLabel()
        self.desc_label.setStyleSheet("color: #888888; font-style: italic;")
        self.desc_label.setWordWrap(True)
        layout.addWidget(self.desc_label)

        # Tree preview container
        preview_box = QFrame()
        preview_box.setStyleSheet(
            "background-color: #1e1e1e; border: 1px solid #3c3c3c; border-radius: 6px; padding: 8px;"
        )
        box_layout = QVBoxLayout(preview_box)
        box_layout.setContentsMargins(6, 6, 6, 6)

        header_preview = QLabel("🌳 <b>Cây thư mục mẫu sẽ được tạo tự động:</b>")
        header_preview.setStyleSheet("color: #4ec9b0; font-size: 13px;")
        box_layout.addWidget(header_preview)

        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setStyleSheet(
            "background-color: #141414; color: #d4d4d4; font-family: 'Consolas', 'Courier New', monospace; "
            "font-size: 12px; border: none; padding: 6px;"
        )
        self.preview_text.setMaximumHeight(170)
        box_layout.addWidget(self.preview_text)

        layout.addWidget(preview_box)

        # Security & Integrity Callout
        callout = QLabel(
            "🛡️ <b>Đặc điểm an toàn:</b> Hệ thống tự động khử ký tự cấm của Windows, "
            "ghi file dạng nguyên tử (Atomic write qua tệp .tmp), không ghi đè mất dữ liệu cũ "
            "và kiểm tra Magic Bytes %PDF- trước khi lưu."
        )
        callout.setStyleSheet("color: #9cdcfe; font-size: 11px;")
        callout.setWordWrap(True)
        layout.addWidget(callout)

        self._update_preview()

    def _on_preset_selected(self, index: int) -> None:
        fmt = self.preset_combo.itemData(index)
        self.format_changed.emit(fmt)
        self._update_preview()

    def set_date_format(self, date_fmt: str) -> None:
        """Set date format from outside and update combo selection if matches preset."""
        for i in range(self.preset_combo.count()):
            if self.preset_combo.itemData(i) == date_fmt:
                self.preset_combo.setCurrentIndex(i)
                break
        self._update_preview(date_fmt)

    def _update_preview(
        self,
        custom_fmt: Optional[str] = None,
        root_dir: str = "D:/CustomerPDF",
        customer_name: str = "PDF_Khach_A",
        conflict_policy: str = "suffix",
    ) -> None:
        fmt = custom_fmt or self.preset_combo.currentData() or "%d%m%Y"

        # Update description text
        for f, label, desc in DATE_TEMPLATES:
            if f == fmt:
                self.desc_label.setText(desc)
                break
        else:
            self.desc_label.setText("Định dạng ngày tùy chỉnh do người dùng cấu hình.")

        now = datetime.now()
        try:
            date_part = now.strftime(fmt)
        except Exception:
            date_part = "16102026"

        clean_root = root_dir.rstrip("/\\")
        date_folder_display = date_part.replace("/", "\\")

        second_file_name = (
            "Bao_gia_01_2.pdf  <-- [Tự động thêm hậu tố _2 nếu trùng tên]"
            if conflict_policy == "suffix"
            else "Bao_gia_01.pdf    <-- [Bỏ qua nếu đã tồn tại]"
        )

        preview = (
            f"📂 {clean_root}\\\n"
            f"   └── 📂 {customer_name}\\\n"
            f"       └── 📂 {date_folder_display}\\\n"
            f"           ├── 📄 Bao_gia_01.pdf\n"
            f"           ├── 📄 Ban_ve_ky_thuat.pdf\n"
            f"           └── 📄 {second_file_name}"
        )
        self.preview_text.setPlainText(preview)

    def refresh(self, root_dir: str, customer_name: str, date_fmt: str, conflict_policy: str) -> None:
        """Public method to refresh preview when external settings change."""
        self._update_preview(
            custom_fmt=date_fmt,
            root_dir=root_dir,
            customer_name=customer_name,
            conflict_policy=conflict_policy,
        )
