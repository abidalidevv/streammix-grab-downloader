import asyncio
import time
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional

from .downloader import download_stream, fetch_url_info, probe_local_media, detect_platform, cleanup_stale_partials


class DownloadQueueManager:
    def __init__(self, max_concurrent: int = 4):
        self.max_concurrent = max_concurrent
        self._semaphore: Optional[asyncio.Semaphore] = None
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.worker_tasks: Dict[str, asyncio.Task] = {}
        self.active_processes: Dict[str, Any] = {}
        cleanup_stale_partials()

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)
        return self._semaphore

    def start_job(
        self,
        url: str,
        quality: str = "1080p",
        full_video: bool = True,
        start_seconds: float = 0.0,
        slice_seconds: Optional[float] = None,
    ) -> str:
        dl_id = str(uuid.uuid4())[:8]
        cleaned = url.strip()
        platform = detect_platform(cleaned)
        self.jobs[dl_id] = {
            "id": dl_id,
            "url": cleaned,
            "platform": platform,
            "quality": quality,
            "full_video": full_video,
            "start_seconds": float(start_seconds or 0.0),
            "slice_seconds": float(slice_seconds) if slice_seconds else None,
            "title": cleaned,
            "status": "QUEUED",
            "pct": 0.0,
            "speed": "",
            "stage": "Queued for parallel download...",
            "file_path": None,
            "filename": None,
            "size_mb": 0.0,
            "duration": 0.0,
            "error": None,
            "created_at": time.time(),
        }
        loop = asyncio.get_running_loop()
        self.worker_tasks[dl_id] = loop.create_task(self._worker(dl_id))
        return dl_id

    async def _worker(self, dl_id: str):
        sem = self._get_semaphore()
        async with sem:
            job = self.jobs.get(dl_id)
            if not job or job.get("status") == "CANCELLED":
                return

            job["status"] = "ACTIVE"
            job["stage"] = f"Inspecting {job['platform']} stream..."
            url = job["url"]

            try:
                title = None
                try:
                    info = await asyncio.to_thread(fetch_url_info, url)
                    if info.get("title"):
                        title = info["title"]
                        job["title"] = title
                    if info.get("duration"):
                        job["duration"] = float(info["duration"])
                except Exception:
                    pass

                if job.get("status") == "CANCELLED":
                    return

                def on_prog(pct: float, speed: str):
                    if dl_id in self.jobs and self.jobs[dl_id]["status"] != "CANCELLED":
                        self.jobs[dl_id]["pct"] = round(float(pct), 1)
                        self.jobs[dl_id]["speed"] = str(speed or "")
                        sp = f" ({speed})" if speed else ""
                        self.jobs[dl_id]["stage"] = f"Downloading: {round(float(pct), 1)}%{sp}"

                prefix = job["platform"]
                job["stage"] = "Downloading..."
                file_path = await asyncio.to_thread(
                    download_stream,
                    url=url,
                    output_prefix=prefix,
                    start_seconds=job["start_seconds"],
                    duration_seconds=job["slice_seconds"],
                    progress_callback=on_prog,
                    is_cancelled=lambda: self.jobs.get(dl_id, {}).get("status") == "CANCELLED",
                    full_video=job["full_video"],
                    quality=job["quality"],
                    custom_title=title,
                    process_callback=lambda p: self.active_processes.__setitem__(dl_id, p),
                )

                p = Path(file_path)
                job["file_path"] = str(p.resolve())
                job["filename"] = p.name
                job["size_mb"] = round(p.stat().st_size / (1024 * 1024), 2) if p.exists() else 0.0
                try:
                    pr = await asyncio.to_thread(probe_local_media, str(p))
                    job["duration"] = float(pr.get("duration") or job.get("duration") or 0.0)
                except Exception:
                    pass

                if job.get("status") != "CANCELLED":
                    job["pct"] = 100.0
                    job["status"] = "COMPLETED"
                    job["stage"] = f"Ready ({job['size_mb']} MB)"
            except Exception as e:
                if self.jobs.get(dl_id, {}).get("status") != "CANCELLED":
                    job["status"] = "FAILED"
                    job["error"] = str(e)
                    job["stage"] = f"Error: {str(e)[:120]}"
            finally:
                self.active_processes.pop(dl_id, None)

    def cancel(self, dl_id: str) -> bool:
        job = self.jobs.get(dl_id)
        if not job or job["status"] not in ("QUEUED", "ACTIVE"):
            return False
        job["status"] = "CANCELLED"
        job["stage"] = "Cancelled by user"
        proc = self.active_processes.pop(dl_id, None)
        if proc:
            try:
                proc.kill()
            except Exception:
                pass
        return True

    def cancel_all(self):
        for jid in list(self.jobs.keys()):
            self.cancel(jid)

    def clear_finished(self):
        for jid in [k for k, v in self.jobs.items() if v["status"] in ("COMPLETED", "FAILED", "CANCELLED")]:
            self.jobs.pop(jid, None)

    def get_all(self) -> List[Dict[str, Any]]:
        return sorted(self.jobs.values(), key=lambda x: x["created_at"], reverse=True)


download_manager = DownloadQueueManager(max_concurrent=4)
