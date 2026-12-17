import os
import sys
import json
import shutil
import threading
from pathlib import Path
from typing import Dict, Any

IS_FROZEN = getattr(sys, "frozen", False)
if IS_FROZEN:
    EXE_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", EXE_DIR / "_internal"))
else:
    EXE_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = EXE_DIR

BASE_DIR = EXE_DIR
FRONTEND_DIR = (BUNDLE_DIR / "frontend") if (BUNDLE_DIR / "frontend").exists() else (BASE_DIR / "frontend")
BIN_DIR = (BUNDLE_DIR / "bin") if (BUNDLE_DIR / "bin").exists() else (BASE_DIR / "bin")


def _resolve_desktop_dir() -> Path:
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            # CSIDL_DESKTOPDIRECTORY = 0x0010
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and buf.value:
                p = Path(buf.value)
                if p.exists():
                    return p
        except Exception:
            pass
    for cand in (Path.home() / "Desktop", Path.home() / "OneDrive" / "Desktop"):
        if cand.exists():
            return cand
    return Path.home() / "Desktop"


def get_default_downloads_dir() -> Path:
    p = _resolve_desktop_dir() / "Downloads"
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        fallback = DATA_DIR / "downloads"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _resolve_data_dir() -> Path:
    target = EXE_DIR / "data"
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return target
    except Exception:
        pass
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    fallback = Path(local_app) / "StreamMixDownloader" / "data"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


DATA_DIR = _resolve_data_dir()
LOGS_DIR = DATA_DIR / "logs"
ERROR_LOG_FILE = LOGS_DIR / "error.log"
SETTINGS_FILE = DATA_DIR / "settings.json"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

bin_str = str(BIN_DIR.resolve())
if bin_str not in os.environ.get("PATH", ""):
    os.environ["PATH"] = bin_str + os.pathsep + os.environ.get("PATH", "")

_LOG_LOCK = threading.RLock()

DEFAULT_SETTINGS: Dict[str, Any] = {
    "default_quality": "1080p",
    "max_concurrent": 4,
    "default_slice_sec": 45,
    "download_dir": "",
}


def get_downloads_dir() -> Path:
    s = load_settings()
    custom = (s.get("download_dir") or "").strip()
    if custom:
        try:
            p = Path(custom)
            p.mkdir(parents=True, exist_ok=True)
            return p
        except Exception:
            pass
    return get_default_downloads_dir()


def find_ffmpeg() -> str:
    local = BIN_DIR / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if local.exists():
        return str(local.resolve())
    return shutil.which("ffmpeg") or "ffmpeg"


def find_ffprobe() -> str:
    local = BIN_DIR / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
    if local.exists():
        return str(local.resolve())
    return shutil.which("ffprobe") or "ffprobe"


def log_error(module: str, message: str, exc: Exception = None):
    import datetime
    import traceback
    with _LOG_LOCK:
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            entry = f"[{ts}] [{module.upper()}] {message}"
            if exc is not None:
                entry += f" ({exc})\n{traceback.format_exc()}"
            with open(ERROR_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(entry.rstrip() + "\n")
        except Exception:
            pass


def get_recent_logs(max_lines: int = 200) -> str:
    if not ERROR_LOG_FILE.exists():
        return ""
    try:
        lines = ERROR_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-max_lines:])
    except Exception:
        return ""


def load_settings() -> Dict[str, Any]:
    s = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                s.update(data)
        except Exception:
            pass
    return s


def save_settings(new_settings: Dict[str, Any]) -> Dict[str, Any]:
    s = load_settings()
    s.update(new_settings)
    SETTINGS_FILE.write_text(json.dumps(s, indent=2), encoding="utf-8")
    return s
