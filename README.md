# Outlook PDF Watcher 📨📑

Ứng dụng tự động theo dõi hộp thư Outlook qua giao thức IMAP, phát hiện email từ các khách hàng đã cấu hình, trích xuất tệp PDF đính kèm hợp lệ, lưu vào thư mục khách hàng theo ngày nhận (chuẩn hóa múi giờ `Asia/Ho_Chi_Minh`), ghi nhật ký trạng thái vào SQLite và phát thông báo Windows Toast.

Được phát triển tuân thủ nghiêm ngặt theo tài liệu kỹ thuật [thiet-ke-outlook-pdf-watcher.md](./thiet-ke-outlook-pdf-watcher.md) cùng toàn bộ bộ quy chuẩn phát triển phần mềm trong repository (`clean-code.md`, `naming-conventions.md`, `project-structure.md`, `database.md`, `error-handling.md`, `security.md`, `monitoring.md`, `testing.md`).

---

## 🌟 Tính năng nổi bật

1. **Kết nối IMAP bảo mật & Không xâm lấn:**
   - Hỗ trợ SSL/TLS (cổng 993 mặc định).
   - Truy vấn nội dung qua lệnh `BODY.PEEK[]` để **tuyệt đối không làm thay đổi trạng thái đọc (`\Seen`)** của email trên máy chủ hoặc Outlook Web.
   - Quản lý `UIDVALIDITY` để phân biệt khi máy chủ email đánh lại số UID.

2. **Bảo mật thông tin đăng nhập (Windows Credential Manager):**
   - **Tuyệt đối không lưu mật khẩu** trong mã nguồn hoặc file YAML `config.yaml`.
   - Lưu trữ và truy xuất mật khẩu an toàn qua Windows Credential Manager (thông qua thư viện `keyring`) hoặc biến môi trường `OUTLOOK_PDF_WATCHER_PASSWORD`.

3. **Xác minh PDF & Chống tấn công Path Traversal:**
   - Kiểm tra chữ ký Magic Bytes bắt buộc `%PDF-`.
   - Từ chối payload rỗng hoặc tệp giả mạo đổi đuôi `.pdf`.
   - Khử độc tên file (Sanitize filename), loại bỏ các ký tự đặc biệt của Windows và chặn các đường dẫn tấn công điều hướng (`../`, `..\`).

4. **Lưu trữ tệp nguyên tử (Atomic File Storage):**
   - Ghi dữ liệu vào tệp tạm thời `.tmp` trong cùng thư mục đích, thực hiện `flush()` và `os.fsync()`, sau đó đổi tên nguyên tử (`os.replace`).
   - Cấu trúc thư mục: `<root>/<customer_folder>/<ddMMyyyy>/<filename>.pdf`.
   - Tự động thêm hậu tố `_2`, `_3` khi trùng tên file để không ghi đè dữ liệu cũ.

5. **Theo dõi trạng thái & Chống xử lý trùng lặp (Idempotent SQLite):**
   - Lưu trạng thái vào SQLite với chế độ `WAL (Write-Ahead Logging)` và `Foreign Keys`.
   - Bảng `processed_messages` lưu trạng thái email (`saved`, `no_pdf`, `skipped_sender`, `error`).
   - Bảng `saved_attachments` lưu dấu vết SHA-256, kích thước và đường dẫn tệp.
   - Tránh quét hoặc tải lặp lại các email đã hoàn tất.

6. **Thông báo Desktop Toast:**
   - Phát Windows Toast Notification khi lưu file thành công hoặc khi xảy ra lỗi nghiêm trọng.
   - Hỗ trợ fallback đa tầng (win10toast -> PowerShell Balloon -> System Log) giúp ứng dụng chạy ổn định trên mọi môi trường.

---

## 📁 Cấu trúc thư mục dự án

```text
Mailer/
├── src/
│   └── outlook_pdf_watcher/
│       ├── __init__.py            # Khởi tạo package
│       ├── __main__.py            # CLI entry point (run, scan-once, check-config, ...)
│       ├── config.py              # Đọc, parse và validate cấu hình nghiêm ngặt
│       ├── exceptions.py          # Cây ngoại lệ AppError có mã lỗi machine-readable
│       ├── logging_config.py      # Cấu hình log xoay vòng (RotatingFileHandler)
│       ├── mail/
│       │   ├── __init__.py
│       │   ├── base.py            # Interface trừu tượng MailClient
│       │   └── imap_client.py     # Triển khai IMAP với imapclient & BODY.PEEK[]
│       ├── persistence/
│       │   ├── __init__.py
│       │   ├── database.py        # Quản lý kết nối SQLite, DDL và WAL mode
│       │   └── repositories.py    # Repository xử lý truy vấn và giao dịch atomic
│       └── services/
│           ├── __init__.py
│           ├── attachment_filter.py # Kiểm tra MIME, Magic Bytes %PDF- và sanitize
│           ├── email_scanner.py   # Bộ điều phối trung tâm (Coordinator)
│           ├── file_storage.py    # Quản lý đường dẫn, ngày nhận và ghi file an toàn
│           ├── notification.py    # Dịch vụ thông báo desktop Windows Toast
│           ├── retry_policy.py    # Exponential backoff có jitter cho lỗi mạng
│           └── sender_matcher.py  # Chuẩn hóa địa chỉ và ánh xạ khách hàng
├── tests/
│   ├── conftest.py                # Fixtures dùng chung cho pytest
│   ├── test_attachment_filter.py  # Kiểm thử trích xuất & xác minh PDF
│   ├── test_config.py             # Kiểm thử validation cấu hình & chống trùng sender
│   ├── test_database.py           # Kiểm thử SQLite, foreign keys và deduplication
│   ├── test_email_scanner.py      # Kiểm thử toàn diện luồng scanner với MockMailClient
│   ├── test_file_storage.py       # Kiểm thử ghi file nguyên tử, timezone, suffix
│   └── test_sender_matcher.py     # Kiểm thử chuẩn hóa địa chỉ email và matching
├── scripts/
│   └── setup_credentials.py       # Công cụ lưu mật khẩu vào Windows Credential Manager
├── config.example.yaml            # File mẫu cấu hình
├── requirements.txt               # Danh sách dependencies
├── pyproject.toml                 # Cấu hình package & pytest
└── README.md
```

---

## 🚀 Hướng dẫn cài đặt & Khởi chạy

### 1. Cài đặt môi trường ảo Python

```bash
# Tạo môi trường ảo (khuyến nghị Python 3.10+)
python -m venv .venv

# Kích hoạt trên Windows PowerShell
.venv\Scripts\Activate.ps1

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

### 2. Thiết lập mật khẩu an toàn (Windows Credential Manager)

Chạy script cấu hình mật khẩu để lưu mật khẩu hộp thư vào Windows Credential Manager:

```bash
python scripts/setup_credentials.py
```
*Chọn `1` để nhập username và mật khẩu IMAP. Mật khẩu được mã hóa an toàn bởi Windows.*

### 3. Cấu hình ứng dụng

Sao chép file mẫu:
```bash
cp config.example.yaml config.yaml
```

Mở `config.yaml` và chỉnh sửa các tham số thực tế:
- `email.host`: Địa chỉ máy chủ IMAP (do IT cung cấp).
- `email.username`: Tài khoản email công ty.
- `storage.root`: Đường dẫn thư mục bạn muốn lưu PDF (ví dụ `D:/CustomerPDF`).
- `customers`: Khai báo danh sách thư mục khách hàng và các email tương ứng.

### 4. Kiểm tra cấu hình & Kết nối

Trước khi cho chạy nền, kiểm tra tính hợp lệ của cấu hình và thông tin kết nối:

```bash
# Kiểm tra cấu hình YAML và mật khẩu đã lưu
python -m outlook_pdf_watcher check-config

# Thử kết nối đến máy chủ IMAP
python -m outlook_pdf_watcher test-connection

# Chạy thử nghiệm ở chế độ Dry-run (không ghi file, không ghi DB)
python -m outlook_pdf_watcher dry-run
```

### 5. Chạy ứng dụng

```bash
# Chạy một vòng quét duy nhất rồi thoát
python -m outlook_pdf_watcher scan-once

# Chạy giám sát liên tục (Polling theo chu kỳ cấu hình, mặc định 30 giây)
python -m outlook_pdf_watcher run
```
*Nhấn `Ctrl + C` để dừng chương trình an toàn bất kỳ lúc nào.*

---

## 🧪 Chạy Kiểm thử Tự động (Tests)

Toàn bộ các tầng dịch vụ đều đi kèm bộ kiểm thử tự động đạt độ phủ cao với `pytest`:

```bash
pytest -v
```

Hoặc đo độ phủ mã nguồn (Coverage):
```bash
pytest --cov=outlook_pdf_watcher tests/
```

---

## 🛡️ Tuân thủ Quy chuẩn Dự án

- **Clean Code & SRP:** Mỗi hàm thực hiện một trách nhiệm duy nhất, chiều dài hàm dưới 30 dòng, tên biến và hàm tường minh.
- **Error Handling:** Phân định rõ lỗi có thể thử lại (`MailConnectionError`) với chính sách Exponential Backoff + Jitter, và lỗi nghiêm trọng cần người dùng can thiệp (`AuthenticationError`, `ConfigError`).
- **Database Best Practices:** Luôn dùng Parameterized Queries, ràng buộc Unique Constraint, index tìm kiếm và chế độ WAL.
- **Logging có cấu trúc:** Xoay vòng file log tự động (`maxBytes=5MB`, lưu 5 backups), không bao giờ ghi mật khẩu vào log.
