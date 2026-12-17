import os
import asyncio
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import (
    FRONTEND_DIR, DATA_DIR,
    get_downloads_dir, get_default_downloads_dir, save_settings,
    find_ffmpeg, find_ffprobe, get_recent_logs
)
from .downloader import is_url, fetch_url_info, list_downloaded_media, detect_platform
from .manager import download_manager

app = FastAPI(title="StreamMix Standalone Downloader", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/health")
async def api_health():
    return {
        "status": "online",
        "ffmpeg": find_ffmpeg(),
        "ffprobe": find_ffprobe(),
        "downloads_dir": str(get_downloads_dir().resolve()),
    }


@app.get("/api/settings/download-dir")
async def api_get_download_dir():
    cur = get_downloads_dir()
    dflt = get_default_downloads_dir()
    return {
        "download_dir": str(cur.resolve()),
        "default_dir": str(dflt.resolve()),
        "is_custom": str(cur.resolve()).lower() != str(dflt.resolve()).lower(),
    }


class DownloadDirReq(BaseModel):
    download_dir: str = ""


@app.post("/api/settings/download-dir")
async def api_set_download_dir(req: DownloadDirReq):
    raw = (req.download_dir or "").strip()
    if raw:
        target = Path(raw)
        try:
            target.mkdir(parents=True, exist_ok=True)
            probe = target / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Folder is not writable: {e}")
        save_settings({"download_dir": str(target.resolve())})
    else:
        save_settings({"download_dir": ""})
    return await api_get_download_dir()


@app.post("/api/settings/pick-folder")
async def api_pick_folder():
    def _pick() -> Optional[str]:
        import tkinter as tk
        from tkinter import filedialog
        root_tk = tk.Tk()
        root_tk.withdraw()
        root_tk.attributes("-topmost", True)
        chosen = filedialog.askdirectory(initialdir=str(get_downloads_dir()), title="Choose Download Folder")
        root_tk.destroy()
        return chosen or None

    chosen = await asyncio.to_thread(_pick)
    if not chosen:
        return {"cancelled": True, "download_dir": str(get_downloads_dir().resolve())}
    save_settings({"download_dir": str(Path(chosen).resolve())})
    return {"cancelled": False, **(await api_get_download_dir())}


class ProbeReq(BaseModel):
    url: str


@app.post("/api/probe")
async def api_probe(req: ProbeReq):
    import re
    val = (req.url or "").strip()
    if not is_url(val):
        raise HTTPException(status_code=400, detail="Please enter a valid http(s) URL.")
    try:
        info = await asyncio.to_thread(fetch_url_info, val)
        return {"success": True, **info}
    except Exception as e:
        clean_err = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).strip()
        if "getaddrinfo failed" in clean_err.lower() or "failed to resolve" in clean_err.lower():
            clean_err = "Network / DNS Error: Could not reach the website. Please check your internet/VPN connection."
        raise HTTPException(status_code=400, detail=f"Probe failed ({detect_platform(val)}): {clean_err}")


class StartDownloadReq(BaseModel):
    url: str
    quality: str = "1080p"
    full_video: bool = True
    start_seconds: float = 0.0
    slice_seconds: Optional[float] = None


@app.post("/api/downloads/start")
async def api_start_download(req: StartDownloadReq):
    if not is_url(req.url):
        raise HTTPException(status_code=400, detail="Please provide a valid URL (YouTube, Twitch, Instagram, Facebook, Twitter/X).")
    dl_id = download_manager.start_job(
        url=req.url,
        quality=req.quality,
        full_video=req.full_video,
        start_seconds=req.start_seconds,
        slice_seconds=req.slice_seconds,
    )
    return {"success": True, "download_id": dl_id}


@app.get("/api/downloads/jobs")
async def api_list_jobs():
    return {"jobs": download_manager.get_all()}


@app.post("/api/downloads/jobs/{dl_id}/cancel")
async def api_cancel_job(dl_id: str):
    return {"success": download_manager.cancel(dl_id)}


@app.post("/api/downloads/jobs/clear")
async def api_clear_jobs():
    download_manager.clear_finished()
    return {"success": True}


@app.get("/api/downloads/library")
async def api_library():
    items = await asyncio.to_thread(list_downloaded_media)
    return {"files": items, "folder": str(get_downloads_dir().resolve())}


@app.get("/api/downloads/file/{filename}")
async def api_serve_file(filename: str):
    dl_dir = get_downloads_dir().resolve()
    target = (dl_dir / Path(filename).name).resolve()
    if target.parent != dl_dir or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(target))


@app.delete("/api/downloads/library/{filename}")
async def api_delete_file(filename: str):
    dl_dir = get_downloads_dir().resolve()
    target = (dl_dir / Path(filename).name).resolve()
    if target.parent != dl_dir:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if target.exists() and target.is_file():
        target.unlink()
        return {"success": True}
    raise HTTPException(status_code=404, detail="File not found")


@app.post("/api/downloads/open-folder")
async def api_open_folder():
    dl_dir = get_downloads_dir()
    dl_dir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(str(dl_dir.resolve()))
    else:
        subprocess.Popen(["xdg-open", str(dl_dir.resolve())])
    return {"success": True, "path": str(dl_dir.resolve())}


@app.get("/api/settings/cookies")
async def api_cookies_status():
    cf = DATA_DIR / "cookies.txt"
    exists = cf.exists() and cf.stat().st_size > 20
    return {"exists": exists, "size_bytes": cf.stat().st_size if exists else 0}


@app.post("/api/settings/cookies")
async def api_upload_cookies(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) < 20:
        raise HTTPException(status_code=400, detail="Invalid cookies.txt file.")
    (DATA_DIR / "cookies.txt").write_bytes(content)
    return {"success": True, "size_bytes": len(content)}


@app.delete("/api/settings/cookies")
async def api_delete_cookies():
    cf = DATA_DIR / "cookies.txt"
    if cf.exists():
        cf.unlink(missing_ok=True)
    return {"success": True}


@app.get("/api/logs")
async def api_logs():
    return {"logs": get_recent_logs(200)}
