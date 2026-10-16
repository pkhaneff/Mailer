@echo off
title Outlook PDF Watcher Desktop (Debug Console)
cd /d "%~dp0"

if exist "mailer\Scripts\python.exe" (
    "mailer\Scripts\python.exe" -m outlook_pdf_watcher ui
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m outlook_pdf_watcher ui
) else (
    python -m outlook_pdf_watcher ui
)
pause
