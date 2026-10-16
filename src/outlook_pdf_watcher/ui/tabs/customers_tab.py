"""
Tab for managing customer configurations and sender email mappings.
"""

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from outlook_pdf_watcher.config import AppConfig, CustomerConfig
from outlook_pdf_watcher.ui.customer_dialog import CustomerDialog


class CustomersTab(QWidget):
    """Tab providing visual table management for customers and their authorized sender emails."""

    config_changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.customers: list[CustomerConfig] = []
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header description
        info_label = QLabel(
            "👥 <b>Danh sách khách hàng theo dõi:</b> "
            "Mỗi khách hàng được gán một hoặc nhiều địa chỉ email. Khi có email chứa file PDF từ các địa chỉ này, "
            "hệ thống sẽ tự động tải và lưu vào thư mục tương ứng."
        )
        info_label.setStyleSheet("color: #cccccc;")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        # Customers Table
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            "Mã ID",
            "Tên thư mục lưu",
            "Danh sách Email người gửi",
            "Trạng thái",
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._on_edit_customer)
        layout.addWidget(self.table)

        # Action Buttons
        btn_bar = QHBoxLayout()

        self.btn_add = QPushButton("➕ Thêm khách hàng mới")
        self.btn_add.setStyleSheet("padding: 6px 14px; font-weight: bold;")
        self.btn_add.clicked.connect(self._on_add_customer)
        btn_bar.addWidget(self.btn_add)

        self.btn_edit = QPushButton("✏️ Chỉnh sửa")
        self.btn_edit.setStyleSheet("padding: 6px 14px;")
        self.btn_edit.clicked.connect(self._on_edit_customer)
        btn_bar.addWidget(self.btn_edit)

        self.btn_toggle = QPushButton("🔄 Bật / Tắt")
        self.btn_toggle.setStyleSheet("padding: 6px 14px;")
        self.btn_toggle.clicked.connect(self._on_toggle_customer)
        btn_bar.addWidget(self.btn_toggle)

        self.btn_delete = QPushButton("🗑️ Xóa khách hàng")
        self.btn_delete.setStyleSheet("padding: 6px 14px; color: #f48771;")
        self.btn_delete.clicked.connect(self._on_delete_customer)
        btn_bar.addWidget(self.btn_delete)

        btn_bar.addStretch()
        layout.addLayout(btn_bar)

    def _render_table(self) -> None:
        self.table.setRowCount(0)
        for row_idx, cust in enumerate(self.customers):
            self.table.insertRow(row_idx)

            # ID
            id_item = QTableWidgetItem(cust.id)
            self.table.setItem(row_idx, 0, id_item)

            # Name
            name_item = QTableWidgetItem(cust.name)
            name_item.setToolTip(f"Thư mục: {cust.name}")
            self.table.setItem(row_idx, 1, name_item)

            # Senders
            senders_str = ", ".join(cust.senders)
            senders_item = QTableWidgetItem(senders_str)
            senders_item.setToolTip(senders_str)
            self.table.setItem(row_idx, 2, senders_item)

            # Status
            status_text = "🟢 Đang bật" if cust.enabled else "⚪ Tạm tắt"
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not cust.enabled:
                status_item.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(row_idx, 3, status_item)

    def _get_selected_index(self) -> Optional[int]:
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return None
        return selected[0].row()

    def _on_add_customer(self) -> None:
        dlg = CustomerDialog(customer=None, existing_customers=self.customers, parent=self)
        if dlg.exec():
            new_cust = dlg.get_customer()
            self.customers.append(new_cust)
            self._render_table()
            self.config_changed.emit()

    def _on_edit_customer(self) -> None:
        idx = self._get_selected_index()
        if idx is None:
            QMessageBox.information(self, "Thông báo", "Vui lòng chọn một khách hàng trong bảng để chỉnh sửa.")
            return

        cust = self.customers[idx]
        dlg = CustomerDialog(customer=cust, existing_customers=self.customers, parent=self)
        if dlg.exec():
            updated = dlg.get_customer()
            self.customers[idx] = updated
            self._render_table()
            self.config_changed.emit()

    def _on_toggle_customer(self) -> None:
        idx = self._get_selected_index()
        if idx is None:
            QMessageBox.information(self, "Thông báo", "Vui lòng chọn một khách hàng để bật/tắt.")
            return

        cust = self.customers[idx]
        self.customers[idx] = CustomerConfig(
            id=cust.id,
            name=cust.name,
            senders=cust.senders,
            enabled=not cust.enabled,
        )
        self._render_table()
        self.config_changed.emit()

    def _on_delete_customer(self) -> None:
        idx = self._get_selected_index()
        if idx is None:
            QMessageBox.information(self, "Thông báo", "Vui lòng chọn một khách hàng để xóa.")
            return

        cust = self.customers[idx]
        reply = QMessageBox.question(
            self,
            "Xác nhận xóa",
            f"Bạn có chắc muốn xóa khách hàng '{cust.name}' (ID: {cust.id}) khỏi danh sách cấu hình không?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.customers.pop(idx)
            self._render_table()
            self.config_changed.emit()

    def load_from_config(self, config: AppConfig) -> None:
        self.customers = list(config.customers)
        self._render_table()

    def apply_to_dict(self, data: dict) -> None:
        data["customers"] = [
            {
                "id": c.id,
                "name": c.name,
                "senders": list(c.senders),
                "enabled": c.enabled,
            }
            for c in self.customers
        ]
