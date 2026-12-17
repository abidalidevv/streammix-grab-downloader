import os
import re
import json
import time
import shutil
import hashlib
import datetime
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from .config import get_downloads_dir, DATA_DIR, BIN_DIR, find_ffmpeg, find_ffprobe, log_error

_URL_INFO_CACHE: Dict[str, tuple] = {}
_URL_INFO_TTL = 300.0
_VALID_MEDIA_EXTS = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".m4a", ".mp3", ".opus")
_DL_INDEX_FILE = DATA_DIR / "dl_index.json"


def _load_dl_index() -> Dict[str, str]:
    if _DL_INDEX_FILE.exists():
        try:
            d = json.loads(_DL_INDEX_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def _save_dl_index(url_hash: str, filename: str):
    try:
        idx = _load_dl_index()
        idx[url_hash] = filename
        if len(idx) > 500:
            keys = list(idx.keys())[-500:]
            idx = {k: idx[k] for k in keys}
        _DL_INDEX_FILE.write_text(json.dumps(idx, indent=2), encoding="utf-8")
    except Exception:
        pass


def is_url(val: str) -> bool:
    if not val:
        return False
    low = val.strip().lower()
    return low.startswith("http://") or low.startswith("https://")


def detect_platform(url: str) -> str:
    low = (url or "").strip().lower()
    if "youtube.com" in low or "youtu.be" in low:
        return "Youtube"
    if "twitch.tv" in low:
        return "Twitch"
    if "instagram.com" in low or "instagr.am" in low:
        return "Instagram"
    if "facebook.com" in low or "fb.watch" in low or "fb.com" in low:
        return "Facebook"
    if "twitter.com" in low or "x.com" in low or "t.co/" in low:
        return "Twitter"
    return "Web"


def clean_media_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return raw
    try:
        parsed = urlparse(raw)
        host = parsed.netloc.lower()
        qs = parse_qs(parsed.query, keep_blank_values=False)

        if "youtube.com" in host or "youtu.be" in host:
            for k in ("t", "feature", "ab_channel", "si", "pp"):
                qs.pop(k, None)
            if "watch" in parsed.path and "v" in qs:
                qs = {"v": qs["v"]}
        elif "instagram.com" in host or "instagr.am" in host:
            for k in ("igsh", "igshid", "utm_source", "utm_medium"):
                qs.pop(k, None)
        elif "facebook.com" in host or "fb.watch" in host:
            for k in ("fbclid", "mibextid", "rdid", "share_url"):
                qs.pop(k, None)
        elif "twitter.com" in host or "x.com" in host:
            for k in ("s", "t", "ref_src", "ref_url"):
                qs.pop(k, None)

        new_query = urlencode(qs, doseq=True)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, ""))
    except Exception:
        return raw


def _apply_optional_cookies(opts: Dict[str, Any]) -> Dict[str, Any]:
    cookies_file = DATA_DIR / "cookies.txt"
    if cookies_file.exists() and cookies_file.stat().st_size > 20:
        opts["cookiefile"] = str(cookies_file)
    return opts


def _build_yt_dlp_base_opts(extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    opts: Dict[str, Any] = {
        "nocheckcertificate": True,
        "remote_components": ["ejs:github"],
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            )
        },
    }
    js_runtimes: Dict[str, Dict[str, str]] = {}
    deno_exe = BIN_DIR / ("deno.exe" if os.name == "nt" else "deno")
    if deno_exe.exists():
        js_runtimes["deno"] = {"path": str(deno_exe.resolve())}
    else:
        which_deno = shutil.which("deno")
        if which_deno:
            js_runtimes["deno"] = {"path": which_deno}
    node_bin = shutil.which("node")
    if node_bin:
        js_runtimes["node"] = {"path": node_bin}
    if js_runtimes:
        opts["js_runtimes"] = js_runtimes
    _apply_optional_cookies(opts)
    if extra:
        opts.update(extra)
    return opts


def _kill_child_ffmpeg_for_target(target_tag: str):
    if not target_tag:
        return
    try:
        import psutil
        for proc in psutil.process_iter(["name", "cmdline"]):
            try:
                name = (proc.info.get("name") or "").lower()
                if "ffmpeg" not in name:
                    continue
                cmd = " ".join(proc.info.get("cmdline") or [])
                if target_tag in cmd:
                    proc.kill()
            except Exception:
                pass
    except Exception:
        pass


def cleanup_stale_partials(max_age_sec: float = 21600.0):
    now = time.time()
    dl_dir = get_downloads_dir()
    try:
        for p in dl_dir.glob("*.part.mp4"):
            if p.is_file() and (now - p.stat().st_mtime) > max_age_sec:
                p.unlink(missing_ok=True)
    except Exception:
        pass


def probe_local_media(file_path: str) -> Dict[str, Any]:
    ffprobe = find_ffprobe()
    cmd = [
        ffprobe, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(file_path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=20,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {file_path}")
    data = json.loads(res.stdout or "{}")
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    dur = float(fmt.get("duration") or 0.0)
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    return {
        "duration": dur,
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "has_video": bool(v_stream),
        "has_audio": bool(a_stream),
    }


def sanitize_dl_filename(name: str, fallback: str = "Video") -> str:
    clean = re.sub(r'[\\/*?:"<>|\x00-\x1f]', "", str(name or "")).strip().rstrip(". ")
    clean = re.sub(r"\s+", " ", clean).strip()[:75].strip()
    return clean or fallback


def clear_url_info_cache():
    _URL_INFO_CACHE.clear()


def fetch_url_info(url: str) -> Dict[str, Any]:
    import yt_dlp
    cleaned = clean_media_url(url)
    now = time.time()
    cached = _URL_INFO_CACHE.get(cleaned)
    if cached and (now - cached[0]) < _URL_INFO_TTL:
        return dict(cached[1])

    is_yt = ("youtube.com" in cleaned or "youtu.be" in cleaned)
    opts = _build_yt_dlp_base_opts({
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "socket_timeout": 12,
    })
    if is_yt:
        # Skip heavy DASH/HLS manifest parsing during quick metadata probe (~3x faster)
        opts["extractor_args"] = {"youtube": {"skip": ["dash", "hls", "translated_subs"]}}

    def _extract(o):
        with yt_dlp.YoutubeDL(o) as ydl:
            info = ydl.extract_info(cleaned, download=False)
            if "entries" in info and info["entries"]:
                info = info["entries"][0] or info
            return info

    try:
        info = _extract(opts)
    except Exception as e:
        err_l = str(e).lower()
        if is_yt and "cookiefile" not in opts and ("not a bot" in err_l or "sign in to confirm" in err_l):
            fb = dict(opts)
            fb["extractor_args"] = {"youtube": {"player_client": ["tv_simply", "web_safari", "web"], "skip": ["dash", "hls", "translated_subs"]}}
            info = _extract(fb)
        else:
            raise

    result = {
        "title": info.get("title") or "Untitled Media",
        "duration": float(info.get("duration") or 0.0),
        "thumbnail": info.get("thumbnail") or "",
        "url": cleaned,
        "platform": detect_platform(cleaned),
        "uploader": info.get("uploader") or info.get("channel") or "",
    }
    _URL_INFO_CACHE[cleaned] = (now, result)
    return dict(result)


def list_downloaded_media() -> list:
    items = []
    dl_dir = get_downloads_dir()
    if not dl_dir.exists():
        return items
    for p in dl_dir.iterdir():
        if not p.is_file():
            continue
        if p.suffix.lower() not in _VALID_MEDIA_EXTS or ".part" in p.name.lower():
            continue
        st = p.stat()
        if st.st_size < 10_000:
            continue
        items.append({
            "filename": p.name,
            "path": str(p.resolve()),
            "size_bytes": st.st_size,
            "size_mb": round(st.st_size / (1024 * 1024), 2),
            "mtime": st.st_mtime,
        })
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return items


def _run_ffmpeg_slice(
    cmd: list,
    tmp_part: Path,
    output_target: Path,
    target_sec: float,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    is_cancelled: Optional[Callable[[], bool]] = None,
    process_callback: Optional[Callable[[Any], None]] = None,
    stall_timeout: float = 40.0,
) -> bool:
    import threading
    flags = (subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
        creationflags=flags,
    )
    if process_callback:
        try:
            process_callback(proc)
        except Exception:
            pass

    state = {"sec": 0.0, "last_adv": time.time()}

    def _reader():
        if not proc.stdout:
            return
        for line in proc.stdout:
            if line.startswith("out_time_us="):
                val = line.split("=", 1)[1].strip()
                if val.isdigit():
                    s = int(val) / 1_000_000.0
                    if s > state["sec"]:
                        state["sec"] = s
                        state["last_adv"] = time.time()
                        if progress_callback and target_sec > 0:
                            pct = min(99.5, round((s / target_sec) * 100.0, 1))
                            progress_callback(pct, "Fast Slice")

    rt = threading.Thread(target=_reader, daemon=True)
    rt.start()

    while proc.poll() is None:
        time.sleep(0.5)
        if is_cancelled and is_cancelled():
            proc.kill()
            proc.wait()
            tmp_part.unlink(missing_ok=True)
            raise RuntimeError("Download cancelled by user")
        if (time.time() - state["last_adv"]) > stall_timeout:
            proc.kill()
            proc.wait()
            tmp_part.unlink(missing_ok=True)
            return False

    proc.wait()
    rt.join(timeout=2)
    if proc.returncode == 0 and tmp_part.exists() and tmp_part.stat().st_size > 10_000:
        tmp_part.replace(output_target)
        if progress_callback:
            progress_callback(100.0, "Ready")
        return True
    tmp_part.unlink(missing_ok=True)
    return False


def download_stream(
    url: str,
    output_prefix: str = "Web",
    start_seconds: Optional[float] = None,
    duration_seconds: Optional[float] = None,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    is_cancelled: Optional[Callable[[], bool]] = None,
    full_video: bool = True,
    quality: str = "1080p",
    custom_title: Optional[str] = None,
    process_callback: Optional[Callable[[Any], None]] = None,
    meta_out: Optional[Dict[str, Any]] = None,
) -> str:
    import yt_dlp

    dl_dir = get_downloads_dir()
    dl_dir.mkdir(parents=True, exist_ok=True)

    if meta_out is not None:
        meta_out["range_applied"] = False

    if shutil.disk_usage(dl_dir).free < 300_000_000:
        raise RuntimeError("Insufficient free disk space (<300 MB free).")

    cleaned_url = clean_media_url(url)
    plat_name = detect_platform(cleaned_url)
    is_audio_only = (quality == "audio")
    ext = "m4a" if is_audio_only else "mp4"

    dur_tag = "full" if (full_video or not duration_seconds) else str(int(duration_seconds))
    sig_str = f"{cleaned_url}|{plat_name}|{quality}|{int(start_seconds or 0)}|{dur_tag}"
    url_hash = hashlib.sha1(sig_str.encode("utf-8")).hexdigest()[:8]

    # Check index for 0ms instant reuse or .part resume of same URL
    dl_index = _load_dl_index()
    indexed_name = dl_index.get(url_hash)
    if indexed_name:
        indexed_path = dl_dir / indexed_name
        if indexed_path.is_file() and indexed_path.stat().st_size > 20_000:
            try:
                pr = probe_local_media(str(indexed_path))
                if pr.get("duration", 0.0) > 1.0:
                    if meta_out is not None:
                        meta_out["range_applied"] = (not full_video) and bool(duration_seconds)
                    if progress_callback:
                        progress_callback(100.0, "Cached")
                    return str(indexed_path.resolve())
            except Exception:
                pass

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    title_stem = sanitize_dl_filename(custom_title, fallback=f"Video_{url_hash[:4]}")
    base_stem = f"{plat_name}_{title_stem}_{today_str}"
    output_filename = f"{base_stem}.{ext}"
    output_target = dl_dir / output_filename

    # Resume existing .part if indexed or matching stem
    if indexed_name and (dl_dir / f"{indexed_name}.part").exists():
        output_filename = indexed_name
        output_target = dl_dir / output_filename
    elif output_target.exists() and indexed_name != output_filename:
        # Different video with identical title on same day -> avoid overwrite
        output_filename = f"{base_stem}_{url_hash[:4]}.{ext}"
        output_target = dl_dir / output_filename

    _save_dl_index(url_hash, output_filename)

    def yt_hook(d):
        if is_cancelled and is_cancelled():
            _kill_child_ffmpeg_for_target(output_filename)
            raise RuntimeError("Download cancelled by user")
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            if total > 0:
                pct = min(99.9, round((downloaded / total) * 100.0, 1))
            elif d.get("fragment_count") and d.get("fragment_index"):
                pct = min(99.9, round((float(d["fragment_index"]) / max(1, float(d["fragment_count"]))) * 100.0, 1))
            else:
                pct = 0.0
            speed = d.get("_speed_str") or d.get("speed") or "-- MB/s"
            if isinstance(speed, (int, float)):
                speed = f"{speed / (1024 * 1024):.1f} MB/s"
            else:
                speed = re.sub(r"\x1b\[[0-9;]*m", "", str(speed)).strip()
            if progress_callback:
                progress_callback(pct, speed)

    ffmpeg_path = find_ffmpeg()

    if is_audio_only:
        stream_format = "bestaudio[ext=m4a]/bestaudio/best"
    elif quality == "720p":
        stream_format = (
            "720p60/720p/bestvideo[vcodec^=avc1][height<=720]+bestaudio[ext=m4a]/"
            "bestvideo[vcodec^=avc1][height<=720]+bestaudio/bestvideo[height<=720]+bestaudio/"
            "best[height<=720]/best[ext=mp4]/best"
        )
    elif quality == "best":
        stream_format = (
            "bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/bestvideo+bestaudio/"
            "best[ext=mp4]/best"
        )
    else:
        stream_format = (
            "bestvideo[vcodec^=avc1][height<=1080]+bestaudio[ext=m4a]/"
            "bestvideo[vcodec^=avc1][height<=1080]+bestaudio/"
            "bestvideo[height<=1080]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/"
            "best[height<=1080]/best[ext=mp4]/best"
        )

    def clean_partials():
        for partial in dl_dir.glob(f"{output_target.stem}*"):
            try:
                if partial.is_file() and ".part" in partial.name.lower():
                    partial.unlink(missing_ok=True)
            except Exception:
                pass

    is_yt_source = ("youtube.com" in cleaned_url or "youtu.be" in cleaned_url)
    use_range_cut = (not full_video) and (duration_seconds is not None) and (duration_seconds > 0) and (not is_audio_only)

    if use_range_cut and not is_yt_source:
        slice_t = min(float(duration_seconds), 600.0)
        start = max(0.0, start_seconds or 0.0)
        try:
            with yt_dlp.YoutubeDL(_build_yt_dlp_base_opts({
                "format": stream_format, "quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 20
            })) as ydl_info:
                info = ydl_info.extract_info(cleaned_url, download=False)
                if "entries" in info and info["entries"]:
                    info = info["entries"][0] or info
            direct_url = info.get("url")
            proto = str(info.get("protocol") or "").lower()
            is_hls = ("m3u8" in proto) or (bool(direct_url) and ".m3u8" in str(direct_url).lower())
            if direct_url and not info.get("requested_formats") and is_hls:
                tmp_part = output_target.with_suffix(".part.mp4")
                slice_cmd = [
                    ffmpeg_path, "-y", "-hide_banner", "-nostdin",
                    "-rw_timeout", "15000000",
                    "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_on_network_error", "1",
                    "-extension_picky", "0",
                ]
                if start > 0.05:
                    slice_cmd.extend(["-ss", f"{start:.2f}"])
                slice_cmd.extend([
                    "-i", direct_url, "-t", f"{slice_t:.2f}",
                    "-c", "copy", "-avoid_negative_ts", "make_zero",
                    "-loglevel", "warning", "-nostats", "-progress", "pipe:1",
                    "-f", "mp4", str(tmp_part)
                ])
                if _run_ffmpeg_slice(slice_cmd, tmp_part, output_target, slice_t, progress_callback, is_cancelled, process_callback):
                    if meta_out is not None:
                        meta_out["range_applied"] = True
                    return str(output_target.resolve())
        except RuntimeError:
            raise
        except Exception:
            pass

    ydl_opts = _build_yt_dlp_base_opts({
        "format": stream_format,
        "outtmpl": str(output_target.with_suffix(".%(ext)s")) if is_audio_only else str(output_target),
        "quiet": True,
        "no_warnings": True,
        "nocolor": True,
        "noplaylist": True,
        "playlist_items": "1",
        "continuedl": True,
        "socket_timeout": 30,
        "progress_hooks": [yt_hook],
        "ffmpeg_location": ffmpeg_path,
        "concurrent_fragment_downloads": 8,
        "retries": 15,
        "fragment_retries": 15,
        "file_access_retries": 5,
        "buffersize": 1024 * 1024 * 32,
        "http_chunk_size": 10485760,
    })

    if is_audio_only:
        ydl_opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a", "preferredquality": "192"}]
    else:
        ydl_opts["merge_output_format"] = "mp4"

    if use_range_cut:
        start = max(0.0, start_seconds or 0.0)
        end = start + float(duration_seconds)
        try:
            ydl_opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start, end)])
            ydl_opts["force_keyframes_at_cuts"] = False
        except Exception:
            pass

    class _YtDlpKillProxy:
        def __init__(self, tag: str):
            self.tag = tag
        def kill(self):
            _kill_child_ffmpeg_for_target(self.tag)

    if process_callback:
        try:
            process_callback(_YtDlpKillProxy(output_target.stem))
        except Exception:
            pass

    def _run_ydl(opts: Dict[str, Any]):
        def _do(cur: Dict[str, Any]):
            try:
                with yt_dlp.YoutubeDL(cur) as ydl:
                    ydl.download([cleaned_url])
            except Exception as exc:
                err_l = str(exc).lower()
                if "416" in err_l or "range not satisfiable" in err_l or "unable to resume" in err_l:
                    clean_partials()
                    with yt_dlp.YoutubeDL(cur) as ydl_r:
                        ydl_r.download([cleaned_url])
                else:
                    raise

        try:
            _do(opts)
        except Exception as first_exc:
            err_l = str(first_exc).lower()
            if is_yt_source and "cookiefile" not in opts and ("not a bot" in err_l or "sign in to confirm" in err_l) and not (is_cancelled and is_cancelled()):
                fb = dict(opts)
                fb["extractor_args"] = {"youtube": {"player_client": ["tv_simply", "web_safari", "web"]}}
                _do(fb)
            else:
                raise

    try:
        _run_ydl(ydl_opts)
        if meta_out is not None and "download_ranges" in ydl_opts:
            meta_out["range_applied"] = True
    except Exception as e:
        if "cancelled by user" in str(e).lower() or (is_cancelled and is_cancelled()):
            _kill_child_ffmpeg_for_target(output_target.stem)
            clean_partials()
            raise RuntimeError("Download cancelled by user")

        low = str(e).lower()
        if "rate-limited" in low or "sign in to confirm" in low or "not a bot" in low or "login required" in low:
            msg = "Platform Rate-Limit / Login Required: Partial (.part) saved for resume. Upload cookies.txt in Settings or retry later."
            log_error("downloader", msg, exc=e)
            raise RuntimeError(msg)

        log_error("downloader", f"Resumable download paused/failed ({cleaned_url})", exc=e)
        raise RuntimeError(f"Download error (partial .part saved for resume): {e}")

    if output_target.exists() and output_target.stat().st_size > 1000:
        return str(output_target.resolve())

    for cand in dl_dir.glob(f"{output_target.stem}.*"):
        if cand.is_file() and cand.suffix.lower() in _VALID_MEDIA_EXTS and ".part" not in cand.name.lower() and cand.stat().st_size > 1000:
            _save_dl_index(url_hash, cand.name)
            return str(cand.resolve())

    raise RuntimeError(f"Downloaded file missing or empty for {cleaned_url}")
