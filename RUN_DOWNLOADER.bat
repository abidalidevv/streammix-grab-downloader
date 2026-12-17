@echo off
setlocal enabledelayedexpansion
title StreamMix Downloader - Launcher
color 0b
cd /d "%~dp0"

if /I "%~1"=="--source" goto :LAUNCH_SOURCE
if /I "%~1"=="--exe" goto :LAUNCH_EXE

if exist "%~dp0dist\StreamMixDownloader\StreamMixDownloader.exe" (
    echo   [1] Launch Python Source   ^(Default in 3s^)
    echo   [2] Launch Standalone EXE
    choice /C 12 /T 3 /D 1 /N /M "Choose [1 or 2]: "
    if errorlevel 2 goto :LAUNCH_EXE
    goto :LAUNCH_SOURCE
)

:LAUNCH_SOURCE
set "PYTHON_CMD="
for %%P in (
    "%~dp0.venv\Scripts\python.exe"
    "%~dp0venv\Scripts\python.exe"
    "C:\Python315\python.exe"
    "C:\Python314\python.exe"
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
    "%LocalAppData%\Programs\Python\Python315\python.exe"
    "%LocalAppData%\Programs\Python\Python313\python.exe"
    "%LocalAppData%\Programs\Python\Python312\python.exe"
) do (
    if exist "%%~P" if "!PYTHON_CMD!"=="" (
        "%%~P" -c "import sys" >nul 2>&1
        if !errorlevel! equ 0 set "PYTHON_CMD=%%~P"
    )
)
if "!PYTHON_CMD!"=="" (
    py -c "import sys" >nul 2>&1
    if !errorlevel! equ 0 set "PYTHON_CMD=py"
)
if "!PYTHON_CMD!"=="" (
    python -c "import sys" >nul 2>&1
    if !errorlevel! equ 0 set "PYTHON_CMD=python"
)
if "!PYTHON_CMD!"=="" (
    color 0c
    echo [ERROR] Python 3.10+ not found!
    pause
    exit /b 1
)

"!PYTHON_CMD!" -c "import fastapi, uvicorn, webview, multipart, psutil, yt_dlp, yt_dlp_ejs, curl_cffi, brotli, websockets, Cryptodome" >nul 2>&1
if !errorlevel! neq 0 (
    echo [*] Installing missing requirements...
    "!PYTHON_CMD!" -m pip install -r "%~dp0requirements.txt"
    if !errorlevel! neq 0 (
        pause
        exit /b 1
    )
)

"!PYTHON_CMD!" "%~dp0desktop_launcher.py"
if !errorlevel! neq 0 pause
exit /b 0

:LAUNCH_EXE
powershell -NoProfile -Command "Unblock-File -Path (Get-ChildItem -LiteralPath '%~dp0dist\StreamMixDownloader' -Recurse -File).FullName -ErrorAction SilentlyContinue" >nul 2>&1
cd /d "%~dp0dist\StreamMixDownloader"
start "" "StreamMixDownloader.exe"
exit /b 0
