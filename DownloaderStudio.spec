# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('backend', 'backend'), ('frontend', 'frontend'), ('bin', 'bin')]
binaries = []
hiddenimports = [
    'webview', 'clr_loader', 'pythonnet',
    'backend', 'backend.config', 'backend.downloader', 'backend.manager', 'backend.server',
    'asyncio', 'multiprocessing', 'psutil', 'brotli', 'websockets', 'Cryptodome',
    'yt_dlp_ejs', 'curl_cffi'
]
for pkg in ('uvicorn', 'fastapi', 'yt_dlp', 'yt_dlp_ejs', 'curl_cffi', 'webview', 'clr_loader', 'pythonnet'):
    tmp = collect_all(pkg)
    datas += tmp[0]; binaries += tmp[1]; hiddenimports += tmp[2]

a = Analysis(
    ['desktop_launcher.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='StreamMixDownloader',
    debug=False,
    strip=False,
    upx=True,
    console=False,
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False, upx=True, upx_exclude=[],
    name='StreamMixDownloader',
)
