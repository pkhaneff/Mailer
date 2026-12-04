@echo off
setlocal
title Build MailLingerK
cd /d "%~dp0"

set "MAILER_PYTHON=python"
if exist ".venv\Scripts\python.exe" set "MAILER_PYTHON=.venv\Scripts\python.exe"
if exist "mailer\Scripts\python.exe" set "MAILER_PYTHON=mailer\Scripts\python.exe"

"%MAILER_PYTHON%" -m pip install ".[gui,notification,build]"
if errorlevel 1 exit /b 1
"%MAILER_PYTHON%" -m PyInstaller --clean --noconfirm outlook_pdf_watcher.spec
if errorlevel 1 exit /b 1

REM Copy public distribution files only. Never copy personal config, DB or logs.
copy /Y "config.example.yaml" "dist\config.example.yaml" > nul
if errorlevel 1 exit /b 1
copy /Y "LICENSE" "dist\LICENSE" > nul
if errorlevel 1 exit /b 1
copy /Y "README.md" "dist\README.md" > nul
if errorlevel 1 exit /b 1

echo Build complete: dist\MailLingerK.exe
endlocal
