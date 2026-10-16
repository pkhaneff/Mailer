@echo off
chcp 65001 > nul
title Đóng gói Outlook PDF Watcher thành phần mềm chạy trực tiếp
echo ==============================================================================
echo       BẮT ĐẦU ĐÓNG GÓI ỨNG DỤNG OUTLOOK PDF WATCHER (STANDALONE EXE)
echo ==============================================================================
echo.

cd /d "%~dp0"

REM 1. Tìm môi trường Python
set "PYTHON_EXE="
if exist "mailer\Scripts\python.exe" (
    set "PYTHON_EXE=mailer\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)

echo [*] Sử dụng Python: %PYTHON_EXE%
%PYTHON_EXE% --version
if errorlevel 1 (
    echo [ERROR] Không tìm thấy Python! Vui lòng kiểm tra lại môi trường ảo.
    pause
    exit /b 1
)

echo.
echo [*] Đang kiểm tra thư viện PyInstaller...
%PYTHON_EXE% -m pip show pyinstaller > nul 2>&1
if errorlevel 1 (
    echo [*] Chưa có PyInstaller, tiến hành cài đặt tự động...
    %PYTHON_EXE% -m pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Cài đặt PyInstaller thất bại!
        pause
        exit /b 1
    )
)

echo.
echo [*] Đang tiến hành build phần mềm với PyInstaller...
echo     (Quá trình này mất khoảng 30s - 1 phút, vui lòng chờ...)
%PYTHON_EXE% -m PyInstaller --clean -y outlook_pdf_watcher.spec

if errorlevel 1 (
    echo.
    echo [ERROR] Đóng gói thất bại! Vui lòng kiểm tra lỗi ở trên.
    pause
    exit /b 1
)

echo.
echo [*] Chuẩn bị thư mục phân phối hoàn chỉnh...
set "DIST_DIR=dist\OutlookPDFWatcher"

if exist "config.example.yaml" (
    copy /Y "config.example.yaml" "%DIST_DIR%\config.example.yaml" > nul
)
if exist "config.yaml" (
    copy /Y "config.yaml" "%DIST_DIR%\config.yaml" > nul
    echo     + Đã copy tệp config.yaml hiện tại vào bản đóng gói.
)
if not exist "%DIST_DIR%\data" mkdir "%DIST_DIR%\data"
if not exist "%DIST_DIR%\logs" mkdir "%DIST_DIR%\logs"

REM Tạo file hướng dẫn cho người nhận
(
echo ==============================================================================
echo              HƯỚNG DẪN SỬ DỤNG - OUTLOOK PDF WATCHER
echo ==============================================================================
echo.
echo 1. KHỞI ĐỘNG ỨNG DỤNG:
echo    - Nhấp đúp chuột vào file: OutlookPDFWatcher.exe
echo    - Không cần cài đặt Python hay bất kỳ phần mềm phụ trợ nào!
echo.
echo 2. CẤU HÌNH LẦN ĐẦU:
echo    - Tab "Cấu hình Mail": Nhập Host, Port, Email và Mật khẩu email.
echo    - Tab "Cấu hình Thư mục": Chọn thư mục máy tính muốn lưu các tệp PDF.
echo    - Tab "Quản lý Khách hàng": Thêm các email gửi đến cần lọc PDF.
echo    - Bấm nút "Lưu toàn bộ cấu hình" (màu xanh lá ở góc dưới bên phải).
echo.
echo 3. SỬ DỤNG:
echo    - Tại Tab "Bảng điều khiển", bấm nút "Bắt đầu giám sát".
echo    - Ứng dụng sẽ tự động quét hòm thư theo chu kỳ và tải PDF về.
echo    - Khi đóng ứng dụng, bạn có thể chọn "Thu nhỏ xuống khay hệ thống" (System Tray)
echo      để ứng dụng tiếp tục chạy ngầm mà không chiếm diện tích màn hình.
echo.
echo ==============================================================================
) > "%DIST_DIR%\HUONG_DAN_SU_DUNG.txt"

echo.
echo [*] Đang nén thành file ZIP để dễ dàng gửi cho người khác...
powershell -Command "if (Test-Path 'dist\OutlookPDFWatcher-Portable.zip') { Remove-Item -Force 'dist\OutlookPDFWatcher-Portable.zip' }; Compress-Archive -Path 'dist\OutlookPDFWatcher\*' -DestinationPath 'dist\OutlookPDFWatcher-Portable.zip' -Force"

echo.
echo ==============================================================================
echo [THÀNH CÔNG] PHẦN MỀM ĐÃ ĐƯỢC ĐÓNG GÓI XONG!
echo ==============================================================================
echo.
echo 1. Thư mục chạy trực tiếp (Portable):
echo    dist\OutlookPDFWatcher\OutlookPDFWatcher.exe
echo.
echo 2. File nén ZIP sẵn sàng gửi cho người khác:
echo    dist\OutlookPDFWatcher-Portable.zip
echo.
echo Người nhận chỉ cần giải nén file ZIP và mở OutlookPDFWatcher.exe là dùng được ngay!
echo ==============================================================================
echo.
pause
