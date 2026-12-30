# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

ROOT_DIR = Path.cwd()

a = Analysis(
    ['main.py'],
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=[
        ('data', 'data'),
        ('pwa/static/icons', 'pwa/static/icons'),
        ('pwa/receipt_ocr.py', 'pwa'),
        ('version.json', '.'),
        ('config.json', '.')
    ],
    hiddenimports=[
        'bio_auth',
        'splash',
        'auth_dialog',
        'update_center',
        'app_config',
        'cloud_sync',
        'excel_sync',
        'matplotlib.backends.backend_qtagg',
        'numpy'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NeemaShop',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='data/app_icon.ico'
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='NeemaShop',
)
