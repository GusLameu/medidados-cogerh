# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules

hiddenimports = [
    *collect_submodules('tkinterdnd2'),
    'matplotlib.backends.backend_tkagg',
    'mplcursors',
    'PIL._tkinter_finder',
    'httpx',
    'dotenv',
]

a = Analysis(
    ['main.py'],
    pathex=['.', './src'],
    binaries=[],
    datas=[
        ('logo.ico', '.'),
        ('Medidores - 2026.xlsx', '.'),
        ('src/core/column_mappings.json', 'src/core'),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={
        'matplotlib': {
            'backends': ['TkAgg'],
        },
    },
    runtime_hooks=[],
    excludes=[
        'oracledb',
        'fastapi',
        'uvicorn',
        'api',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Medidados',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='logo.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='Medidados',
)