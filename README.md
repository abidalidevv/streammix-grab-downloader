# StreamMix Grab — Multi-Platform Media Downloader & IDM Chrome Extension

A standalone, fast, resumable desktop media downloader + Manifest V3 Chrome extension (IDM-style floating download bar) powered by **yt-dlp**, **Deno JS runtime**, **FFmpeg**, and **FastAPI**.

## Features

- **Multi-Platform Support:** YouTube, Twitch (VODs, Clips & fast HLS time slices), Instagram, Facebook, Twitter / X, and direct web video streams.
- **High-Speed Parallel Engine:** Up to **4 concurrent downloads** with **8x fragment concurrency**, `.part` resume on network drops, and HTTP 416 auto-recovery.
- **Instant Domain Detection:** Immediately identifies the pasted URL's platform icon locally (`0ms`) and runs non-blocking metadata inspection in the background.
- **Smart File Naming & Save Path:** Defaults to `Desktop\Downloads` with custom folder selection (`Browse` / `Set Path`) and saves files cleanly as:
  `Platform_VideoTitle_YYYY-MM-DD.mp4` *(e.g. `Youtube_Video Title_2026-12-17.mp4`)*.
- **Chrome IDM Extension (`extension/`):** Adds a floating **Download Video** bar onto playing HTML5 `<video>` elements + network stream sniffer popup.

---

## Quick Start (Windows)

### 1. Run the Desktop Downloader
1. Place `ffmpeg.exe`, `ffprobe.exe`, and `deno.exe` inside `bin/` (pre-bundled in local builds; excluded from Git due to GitHub's 100 MB file limit).
2. Double-click **`RUN_DOWNLOADER.bat`** (Python 3.10+ auto-installs dependencies from `requirements.txt`).
3. Optional: Run **`BUILD_DOWNLOADER.bat`** to package a standalone `.exe` and portable `.zip` via PyInstaller.

### 2. Install the Chrome Extension (IDM Mode)
1. Start **`RUN_DOWNLOADER.bat`** so the local API (`127.0.0.1:8100`) is running.
2. Open `chrome://extensions` in Google Chrome and enable **Developer mode**.
3. Click **Load unpacked** and select the **`extension/`** folder.
4. Play any video on YouTube, Twitch, Instagram, Facebook, or X — click the floating **⬇ Download Video** bar to start downloading immediately.

---

## Folder Structure

```text
├── backend/
│   ├── config.py        # Paths (Desktop\Downloads default), settings, logging
│   ├── downloader.py    # yt-dlp + Deno + FFmpeg slice & resumable download engine
│   ├── manager.py       # 4-worker parallel download queue manager
│   └── server.py        # FastAPI REST API + file serving
├── frontend/
│   ├── index.html       # Clean desktop studio UI
│   ├── styles.css
│   └── app.js
├── extension/           # Chrome Manifest V3 IDM-style extension
│   ├── manifest.json
│   ├── background.js
│   ├── content.js
│   ├── content.css
│   ├── popup.html
│   └── popup.js
├── desktop_launcher.py  # Native WebView2 / Edge / Chrome App launcher
├── RUN_DOWNLOADER.bat
├── BUILD_DOWNLOADER.bat
├── DownloaderStudio.spec
└── requirements.txt
```

## Notes
- For private or rate-limited Instagram, Facebook, or YouTube links, upload a Netscape-format `cookies.txt` via the **Cookies** button in the top toolbar.
