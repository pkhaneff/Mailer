@echo off
title Outlook PDF Watcher Desktop
cd /d "%~dp0"

REM Kiem tra moi truong ao mailer hoac .venv
if exist "mailer\Scripts\pythonw.exe" (
    start "" "mailer\Scripts\pythonw.exe" -m outlook_pdf_watcher ui
) else if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m outlook_pdf_watcher ui
) else (
    start "" pythonw -m outlook_pdf_watcher ui
)
