# -*- mode: python ; coding: utf-8 -*-

hiddenimports = [
    'tkinterdnd2',
    'tkinterdnd2.TkinterDnD',
    'matplotlib.backends.backend_tkagg',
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
        # O .env do cliente NAO e embutido no executavel: ele e copiado para
        # ao lado do Medidados.exe por scripts/preparar_pacote.py, garantindo
        # que apenas URL/chave da API sejam distribuidas (sem credenciais Oracle).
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
        'src.services.database',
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