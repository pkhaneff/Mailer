"""
Desktop notification service for Windows.
Displays Toast notifications on successful PDF downloads and critical errors,
with multi-tier fallback (win10toast -> PowerShell -> log only).
"""

import logging
import os
import subprocess
import sys
from typing import Optional

logger = logging.getLogger("outlook_pdf_watcher.notification")


class NotificationService:
    """Manages Windows desktop toast notifications."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._toaster = None

        if self.enabled and sys.platform == "win32":
            try:
                from win10toast import ToastNotifier
                self._toaster = ToastNotifier()
            except ImportError:
                self._toaster = None

    def _show_powershell_toast(self, title: str, message: str) -> bool:
        """Fallback to PowerShell balloon/toast notification if win10toast is absent."""
        if sys.platform != "win32":
            return False

        # Escape double quotes for PowerShell script
        escaped_title = title.replace('"', '`"')
        escaped_msg = message.replace('"', '`"')

        ps_script = (
            f"[void] [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); "
            f"$notify = New-Object System.Windows.Forms.NotifyIcon; "
            f"$notify.Icon = [System.Drawing.SystemIcons]::Information; "
            f"$notify.BalloonTipTitle = \"{escaped_title}\"; "
            f"$notify.BalloonTipText = \"{escaped_msg}\"; "
            f"$notify.Visible = $true; "
            f"$notify.ShowBalloonTip(5000);"
        )

        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                timeout=5,
                check=False,
            )
            return True
        except Exception as exc:
            logger.debug("PowerShell balloon notification failed: %s", exc)
            return False

    def notify(self, title: str, message: str) -> None:
        """Send a desktop notification or log if unsupported."""
        if not self.enabled:
            return

        logger.info("NOTIFICATION: [%s] %s", title, message)

        if sys.platform != "win32":
            return

        # Attempt 1: win10toast
        if self._toaster is not None:
            try:
                self._toaster.show_toast(
                    title,
                    message,
                    duration=5,
                    threaded=True,
                )
                return
            except Exception as exc:
                logger.debug("win10toast failed: %s. Attempting PowerShell fallback.", exc)

        # Attempt 2: PowerShell balloon tooltip
        self._show_powershell_toast(title, message)

    def notify_saved_pdfs(self, customer_name: str, count: int, date_folder: str) -> None:
        """Trigger notification for successfully saved PDF files."""
        title = "Outlook PDF Watcher"
        message = f"Đã lưu {count} tệp PDF từ '{customer_name}' vào thư mục ngày {date_folder}."
        self.notify(title, message)

    def notify_error(self, error_message: str) -> None:
        """Trigger notification for critical operational failures."""
        title = "Outlook PDF Watcher - Lỗi"
        message = f"Cảnh báo: {error_message[:150]}"
        self.notify(title, message)
