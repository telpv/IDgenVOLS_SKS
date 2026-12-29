# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

block_cipher = None

ctk_datas, ctk_binaries, ctk_hidden = collect_all("customtkinter")
mpl_datas, mpl_binaries, mpl_hidden = collect_all("matplotlib")

added_datas = [
    ("cables_db.json", "."),
    *ctk_datas,
    *mpl_datas,
]

added_binaries = [
    *ctk_binaries,
    *mpl_binaries,
]

hidden_imports = [
    "PIL._tkinter_finder",
    "pypdf",
    "openpyxl",
    "ezdxf",
    "numpy",
    "pdf_builder",
    "pdf_diagrams",
    "scheme_editor",
    "sks_engine",
    "sor_and_calc",
    *ctk_hidden,
    *mpl_hidden,
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=added_binaries,
    datas=added_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="GenID_VOLS_SKS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
