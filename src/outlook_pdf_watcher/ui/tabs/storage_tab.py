"""
Tab for configuring PDF storage directories, naming schemes, and live visual preview.
"""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import AppConfig
from outlook_pdf_watcher.ui.storage_preview import StorageStructurePreviewWidget


class StorageConfigTab(QWidget):
    """Tab providing intuitive storage path setup and visual folder structure suggestions."""

    config_changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)

        # 1. Root Directory Section
        root_group = QGroupBox("📁 Thư mục lưu trữ chính (Storage Root)")
        form_root = QFormLayout(root_group)
        form_root.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form_root.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form_root.setHorizontalSpacing(18)
        form_root.setVerticalSpacing(10)

        root_picker_layout = QHBoxLayout()
        self.root_input = QLineEdit()
        self.root_input.setPlaceholderText("Ví dụ: D:/CustomerPDF hoặc F:/CustomerPDF")
        self.root_input.textChanged.connect(self._on_values_changed)
        root_picker_layout.addWidget(self.root_input, 1)

        self.btn_browse = QPushButton("📂 Chọn thư mục...")
        self.btn_browse.setStyleSheet("padding: 5px 12px; font-weight: bold;")
        self.btn_browse.clicked.connect(self._on_browse_root)
        root_picker_layout.addWidget(self.btn_browse)

        form_root.addRow("<b>Đường dẫn gốc:</b>", root_picker_layout)

        main_layout.addWidget(root_group)

        # 2. Storage Rules Section
        rules_group = QGroupBox("⚙️ Quy tắc phân cấp ngày & Xử lý trùng lặp")
        form_rules = QFormLayout(rules_group)
        form_rules.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form_rules.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form_rules.setHorizontalSpacing(18)
        form_rules.setVerticalSpacing(10)

        # Date Format string
        date_fmt_layout = QHBoxLayout()
        self.date_fmt_input = QLineEdit("%d%m%Y")
        self.date_fmt_input.setPlaceholderText("%d%m%Y")
        self.date_fmt_input.textChanged.connect(self._on_date_format_text_changed)
        date_fmt_layout.addWidget(self.date_fmt_input, 1)
        form_rules.addRow("<b>Mã định dạng ngày:</b>", date_fmt_layout)

        # Timezone
        self.timezone_combo = QComboBox()
        self.timezone_combo.addItems(["Asia/Ho_Chi_Minh", "UTC", "Asia/Tokyo", "Asia/Singapore", "Asia/Bangkok"])
        self.timezone_combo.currentIndexChanged.connect(self._on_values_changed)
        form_rules.addRow("<b>Múi giờ chuẩn hóa:</b>", self.timezone_combo)

        # Conflict policy
        conflict_layout = QHBoxLayout()
        self.radio_suffix = QRadioButton("Thêm hậu tố _2, _3")
        self.radio_suffix.setChecked(True)
        self.radio_suffix.toggled.connect(self._on_values_changed)

        self.radio_skip = QRadioButton("Bỏ qua")
        self.radio_skip.toggled.connect(self._on_values_changed)

        self.conflict_group = QButtonGroup(self)
        self.conflict_group.addButton(self.radio_suffix)
        self.conflict_group.addButton(self.radio_skip)

        conflict_layout.addWidget(self.radio_suffix)
        conflict_layout.addWidget(self.radio_skip)
        conflict_layout.addStretch()
        form_rules.addRow("<b>Khi trùng tên tệp:</b>", conflict_layout)

        main_layout.addWidget(rules_group)

        # 3. Suggested Structure Live Visual Preview
        self.preview_widget = StorageStructurePreviewWidget(self)
        self.preview_widget.format_changed.connect(self._on_preset_format_selected)
        main_layout.addWidget(self.preview_widget)

        main_layout.addStretch()

    def _on_browse_root(self) -> None:
        current_dir = self.root_input.text().strip() or str(Path.home())
        chosen_dir = QFileDialog.getExistingDirectory(
            self,
            "Chọn thư mục gốc lưu trữ PDF khách hàng",
            current_dir,
        )
        if chosen_dir:
            self.root_input.setText(chosen_dir.replace("\\", "/"))

    def _on_preset_format_selected(self, fmt: str) -> None:
        self.date_fmt_input.blockSignals(True)
        self.date_fmt_input.setText(fmt)
        self.date_fmt_input.blockSignals(False)
        self._on_values_changed()

    def _on_date_format_text_changed(self, text: str) -> None:
        self.preview_widget.set_date_format(text.strip())
        self._on_values_changed()

    def _on_values_changed(self) -> None:
        root_dir = self.root_input.text().strip() or "D:/CustomerPDF"
        date_fmt = self.date_fmt_input.text().strip() or "%d%m%Y"
        policy = "suffix" if self.radio_suffix.isChecked() else "skip"
        self.preview_widget.refresh(
            root_dir=root_dir,
            customer_name="PDF_Khach_A",
            date_fmt=date_fmt,
            conflict_policy=policy,
        )
        self.config_changed.emit()

    def load_from_config(self, config: AppConfig) -> None:
        self.root_input.setText(str(config.storage.root).replace("\\", "/"))
        self.date_fmt_input.setText(config.storage.date_format)
        self.preview_widget.set_date_format(config.storage.date_format)

        idx = self.timezone_combo.findText(config.storage.timezone)
        if idx >= 0:
            self.timezone_combo.setCurrentIndex(idx)
        else:
            self.timezone_combo.addItem(config.storage.timezone)
            self.timezone_combo.setCurrentText(config.storage.timezone)

        if config.storage.conflict_policy == "skip":
            self.radio_skip.setChecked(True)
        else:
            self.radio_suffix.setChecked(True)

        self._on_values_changed()

    def apply_to_dict(self, data: dict) -> None:
        policy = "suffix" if self.radio_suffix.isChecked() else "skip"
        data["storage"] = {
            "root": self.root_input.text().strip() or "D:/CustomerPDF",
            "date_format": self.date_fmt_input.text().strip() or "%d%m%Y",
            "timezone": self.timezone_combo.currentText(),
            "conflict_policy": policy,
        }
