<p align="center">
  <img src="docs/images/cover.svg" alt="MailLingerK — Từ hộp thư đến thư mục, PDF được sắp xếp ngay trên máy bạn" width="100%">
</p>

<p align="center">
  <strong>Tự động lấy PDF từ email. Phân loại theo khách hàng. Lưu trên máy của bạn.</strong>
</p>

<p align="center">
  <a href="#bắt-đầu">Bắt đầu</a> ·
  <a href="#những-gì-ứng-dụng-làm-được">Tính năng</a> ·
  <a href="#dữ-liệu-và-quyền-truy-cập">Dữ liệu &amp; quyền truy cập</a> ·
  <a href="https://github.com/pkhaneff/Mailer/releases">Releases</a> ·
  <a href="LICENSE">MIT License</a>
</p>

## Bớt tải file. Bớt sắp xếp thủ công.

MailLingerK theo dõi hộp thư, tìm email từ những người gửi bạn chọn và lưu PDF đính kèm vào đúng thư mục khách hàng, theo ngày nhận. Phù hợp với công việc xử lý hóa đơn, báo giá và chứng từ lặp lại mỗi ngày.

Ứng dụng chạy trên máy người dùng, kết nối trực tiếp đến máy chủ email và lưu file cùng lịch sử xử lý tại máy. Không cần triển khai backend hay database server riêng.

> **Trạng thái:** bản source `0.1.0` hỗ trợ IMAP/POP3 bằng tài khoản và mật khẩu. Đăng nhập Google/Microsoft qua OAuth chưa được triển khai. Việc kết nối phụ thuộc vào phương thức đăng nhập và chính sách của nhà cung cấp email.

## Những gì ứng dụng làm được

| Nhu cầu | Cách MailLingerK xử lý |
| --- | --- |
| Chỉ nhận tài liệu từ đúng khách hàng | Ánh xạ địa chỉ người gửi vào từng khách hàng; hỗ trợ nhiều địa chỉ cho một khách hàng. |
| Tìm lại PDF nhanh hơn | Lưu theo thư mục khách hàng và ngày nhận, với định dạng ngày và múi giờ tùy chọn. |
| Giảm việc tải lặp | SQLite ghi nhận email đã xử lý; giao diện hiển thị lịch sử file và thống kê. |
| Giữ file cũ khi trùng tên | Chọn thêm hậu tố `_2`, `_3` hoặc bỏ qua file trùng tên. |
| Loại file không đúng định dạng | Kiểm tra phần đầu `%PDF-` và làm sạch tên file trước khi lưu. Đây không phải chức năng quét mã độc. |
| Tự động theo dõi | Quét một lần, giám sát theo chu kỳ hoặc quét bù một khoảng ngày với IMAP. |
| Theo dõi quá trình xử lý | Giao diện desktop, nhật ký hoạt động và thông báo trên Windows. |

### Giao diện desktop

![Giao diện dashboard với khách hàng và email giả lập](docs/images/dashboard.png)

*Ảnh chụp từ mã nguồn của bản phát hành, sử dụng dữ liệu giả lập. Tên package và một số nhãn trong giao diện vẫn là Outlook PDF Watcher.*

### Thư mục có cấu trúc rõ ràng

```text
CustomerPDF/
├── Khach_hang_A/
│   └── 04122026/
│       ├── hoa_don.pdf
│       └── hoa_don_2.pdf
└── Khach_hang_B/
    └── 04122026/
        └── bao_gia.pdf
```

Ngày thư mục được tính từ ngày nhận email theo múi giờ cấu hình. Mẫu trên sử dụng định dạng `ddMMyyyy` và chính sách thêm hậu tố khi trùng tên.

## Bắt đầu

### 1. Chuẩn bị môi trường

Cần **Python 3.10 trở lên**, kết nối mạng đến máy chủ email và thư mục lưu PDF có quyền ghi. Giao diện dùng PyQt6; SQLite đi kèm Python.

```bash
git clone https://github.com/pkhaneff/Mailer.git
cd Mailer
```

**Windows — PowerShell**

```powershell
py -3 -m venv mailer
.\mailer\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv mailer
source mailer/bin/activate
```

Kiểm tra `python --version` là 3.10 trở lên, sau đó cài thư viện và package:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
```

### 2. Tạo cấu hình cá nhân

Sao chép [config.example.yaml](config.example.yaml) thành `config.yaml`:

```bash
python -c "from pathlib import Path; p = Path('config.yaml'); p.exists() or p.write_bytes(Path('config.example.yaml').read_bytes())"
```

Điền các trường sau bằng thông tin của bạn:

| Nhóm | Thiết lập |
| --- | --- |
| `email` | Giao thức `imap` hoặc `pop3`, host, port, SSL và username. IMAP SSL thường dùng cổng 993; POP3 SSL thường dùng 995. |
| `storage` | Thư mục lưu PDF, định dạng ngày, múi giờ và cách xử lý trùng tên. Có thể dùng `./CustomerPDF` cho đường dẫn local. |
| `customers` | Mã khách hàng, tên thư mục và danh sách email người gửi cần theo dõi. |
| `monitor` | Chu kỳ quét, chế độ khởi động, số ngày quét bù và thông báo. |

Không đặt mật khẩu trong YAML. Nhập và lưu mật khẩu qua tab cấu hình Mail hoặc dùng công cụ:

```bash
python scripts/setup_credentials.py
```

### 3. Mở ứng dụng

```bash
python -m outlook_pdf_watcher ui
```

Kiểm tra cấu hình Mail và thư mục lưu, thêm khách hàng rồi lưu cấu hình. Dùng chức năng kiểm tra kết nối trước khi bắt đầu giám sát.

**Nền tảng:** các tiện ích mở file/thư mục và thông báo desktop của bản này chủ yếu dành cho Windows. macOS/Linux có thể chạy từ source; mức hỗ trợ tích hợp desktop còn hạn chế. Release `v0.1.0` cung cấp source code, chưa kèm binary Windows/macOS đã được kiểm chứng.

### Chạy bằng terminal

| Lệnh | Mục đích |
| --- | --- |
| `python -m outlook_pdf_watcher check-config` | Kiểm tra cấu hình và khả năng tìm thấy mật khẩu. |
| `python -m outlook_pdf_watcher test-connection` | Kiểm tra đăng nhập và truy cập hộp thư. |
| `python -m outlook_pdf_watcher dry-run` | Thử luồng quét mà không lưu PDF hoặc cập nhật trạng thái xử lý. |
| `python -m outlook_pdf_watcher scan-once` | Quét một vòng rồi thoát. |
| `python -m outlook_pdf_watcher run` | Giám sát định kỳ; dừng bằng `Ctrl+C`. |

## Dữ liệu và quyền truy cập

- **Lưu local:** PDF ở thư mục bạn chọn; lịch sử xử lý ở SQLite; nhật ký ở thư mục `logs/`. Luồng xử lý hiện tại không cần server trung gian của dự án.
- **Thông tin đăng nhập:** dùng `keyring` và kho bảo mật của hệ điều hành nếu khả dụng, hoặc biến môi trường `OUTLOOK_PDF_WATCHER_PASSWORD`. Không đưa mật khẩu, token hay cấu hình cá nhân vào repository.
- **Giữ email trên máy chủ:** IMAP tải nội dung bằng `BODY.PEEK[]` để không chủ động đánh dấu thư đã đọc; POP3 không gửi lệnh xóa thư. Hành vi trạng thái của POP3 còn phụ thuộc máy chủ.
- **Ghi file:** dùng file tạm rồi đổi tên; không ghi đè file cùng tên theo hai chính sách được hỗ trợ. Hãy sao lưu thư mục PDF và database nếu cần khôi phục sau sự cố thiết bị.
- **Thư mục đồng bộ:** nếu chọn thư mục nằm trong OneDrive, iCloud hoặc dịch vụ tương tự, dữ liệu có thể được dịch vụ đó đồng bộ theo thiết lập của bạn.

### Giới hạn kết nối cần biết

Ứng dụng chưa tích hợp Gmail API, Microsoft Graph hoặc OAuth. Vì vậy, không thể hứa kết nối mọi tài khoản Gmail/Outlook chỉ bằng email và mật khẩu. Nhà cung cấp có thể yêu cầu mật khẩu ứng dụng, tắt IMAP/POP3 hoặc yêu cầu admin cấp phép.

POP3 không cung cấp cùng khả năng lọc theo thư mục/ngày như IMAP. Quét bù theo ngày hiện chỉ được áp dụng ở phía IMAP. Ứng dụng không thay đổi hoặc vượt qua chính sách truy cập của tổ chức.

## Hướng phát triển

Các mục dưới đây là định hướng, **chưa có trong bản phát hành này**:

- Đăng nhập Google bằng Gmail API + OAuth và Microsoft bằng Graph + OAuth.
- Chỉ xin quyền đọc cần thiết; lưu token trong kho bảo mật của hệ điều hành.
- Quản lý nhiều tài khoản và bổ sung nhập email/PDF từ máy.
- Cải thiện trải nghiệm macOS/Linux và quy trình đóng gói ứng dụng.

## Phát triển và kiểm thử

```bash
python -m pytest
```

Mã nguồn nằm trong `src/outlook_pdf_watcher/`. Bộ kiểm thử bao phủ cấu hình, lọc file, lưu trữ, theo dõi trạng thái, scanner và một số thành phần giao diện. Test dùng dữ liệu giả lập, không thay thế việc kiểm tra kết nối hộp thư thực tế.

Khi báo lỗi qua [GitHub Issues](https://github.com/pkhaneff/Mailer/issues), vui lòng cung cấp hệ điều hành, phiên bản Python, bước tái hiện và log đã che thông tin cá nhân. Không đính kèm cấu hình thật, mật khẩu, token hoặc tài liệu khách hàng.

## License

Phát hành theo [MIT License](LICENSE). Đây là license cho mã nguồn; không thay thế điều khoản của nhà cung cấp email hay chính sách dữ liệu của tổ chức.
