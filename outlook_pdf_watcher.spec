# -*- mode: python ; coding: utf-8 -*-
"""Bundle public application resources; never include local account data."""
import sys
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("qdarktheme") + collect_data_files("tzdata")
datas += [
    ("config.example.yaml", "."),
    ("src/outlook_pdf_watcher/assets/logo.svg", "outlook_pdf_watcher/assets"),
]
hiddenimports = ["keyring.backends", "outlook_pdf_watcher.assets"]
if sys.platform == "win32":
    datas += collect_data_files("win10toast")
    hiddenimports += ["keyring.backends.Windows", "win10toast"]
elif sys.platform == "darwin":
    hiddenimports += ["keyring.backends.macOS"]

a = Analysis(
    ["src/outlook_pdf_watcher/__main__.py"],
    pathex=["src"],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "pytest_cov", "tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="MailLingerK",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
