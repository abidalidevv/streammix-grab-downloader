@echo off
setlocal enabledelayedexpansion
title StreamMix Downloader - Standalone EXE Builder
color 0b
cd /d "%~dp0"

set "PYTHON_CMD="
for %%P in (
    "%~dp0.venv\Scripts\python.exe"
    "C:\Python315\python.exe"
    "C:\Python314\python.exe"
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
) do (
    if exist "%%~P" if "!PYTHON_CMD!"=="" (
        "%%~P" -c "import sys" >nul 2>&1
        if !errorlevel! equ 0 set "PYTHON_CMD=%%~P"
    )
)
if "!PYTHON_CMD!"=="" set "PYTHON_CMD=py"

"!PYTHON_CMD!" -c "import PyInstaller, fastapi, uvicorn, webview, psutil, yt_dlp, yt_dlp_ejs, curl_cffi" >nul 2>&1
if !errorlevel! neq 0 (
    "!PYTHON_CMD!" -m pip install -r "%~dp0requirements.txt" pyinstaller
)

"!PYTHON_CMD!" -m PyInstaller "%~dp0DownloaderStudio.spec" --noconfirm
if !errorlevel! neq 0 (
    if /I not "%~1"=="--batch" pause
    exit /b 1
)

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo powershell -NoProfile -Command "Unblock-File -Path (Get-ChildItem -LiteralPath '%%~dp0' -Recurse -File).FullName -ErrorAction SilentlyContinue" ^>nul 2^>^&1
    echo start "" "%%~dp0StreamMixDownloader.exe"
    echo exit /b 0
) > "%~dp0dist\StreamMixDownloader\RUN.bat"

"!PYTHON_CMD!" -c "import sys, shutil; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2])" "%~dp0dist\StreamMixDownloader_Latest" "%~dp0dist\StreamMixDownloader"
if /I not "%~1"=="--batch" pause
exit /b 0
