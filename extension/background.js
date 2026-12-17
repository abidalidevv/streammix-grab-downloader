const BASE_PORT = 8100;
let activePort = BASE_PORT;
const tabStreams = new Map();

async function findDownloaderBaseUrl() {
  const candidates = [activePort];
  for (let p = BASE_PORT; p < BASE_PORT + 10; p++) {
    if (p !== activePort) candidates.push(p);
  }
  for (const p of candidates) {
    try {
      const ctrl = new AbortController();
      const tm = setTimeout(() => ctrl.abort(), 900);
      const res = await fetch(`http://127.0.0.1:${p}/api/health`, { signal: ctrl.signal });
      clearTimeout(tm);
      if (res.ok) {
        activePort = p;
        return `http://127.0.0.1:${p}`;
      }
    } catch (_) {}
  }
  return null;
}

function isMediaResponse(details) {
  const url = (details.url || "").toLowerCase();
  if (!url.startsWith("http")) return false;
  if (url.includes("googlevideo.com/videoplayback") || url.includes("range=")) return false;
  if (url.includes("127.0.0.1") || url.includes("localhost")) return false;
  if (/\.(mp4|m3u8|mpd|webm|mov)(\?|$)/i.test(url)) return true;
  const ctHeader = (details.responseHeaders || []).find(h => h.name.toLowerCase() === "content-type");
  const ct = (ctHeader?.value || "").toLowerCase();
  return ct.startsWith("video/") || ct.includes("mpegurl") || ct.includes("dash+xml");
}

chrome.webRequest.onHeadersReceived.addListener(
  (details) => {
    if (details.tabId < 0) return;
    if (!isMediaResponse(details)) return;
    const list = tabStreams.get(details.tabId) || [];
    if (!list.some(item => item.url === details.url)) {
      list.unshift({
        url: details.url,
        type: details.url.includes(".m3u8") ? "HLS" : details.url.includes(".mpd") ? "DASH" : "MP4",
        ts: Date.now()
      });
      if (list.length > 10) list.length = 10;
      tabStreams.set(details.tabId, list);
      chrome.action.setBadgeText({ tabId: details.tabId, text: String(list.length) });
      chrome.action.setBadgeBackgroundColor({ tabId: details.tabId, color: "#2563eb" });
    }
  },
  { urls: ["<all_urls>"], types: ["media", "xmlhttprequest", "other"] },
  ["responseHeaders"]
);

chrome.tabs.onRemoved.addListener((tabId) => {
  tabStreams.delete(tabId);
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.status === "loading" && changeInfo.url) {
    tabStreams.delete(tabId);
    chrome.action.setBadgeText({ tabId, text: "" });
  }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.action === "startDownload") {
    (async () => {
      const base = await findDownloaderBaseUrl();
      if (!base) {
        sendResponse({
          ok: false,
          error: "StreamMix Downloader is not running. Start RUN_DOWNLOADER.bat first."
        });
        return;
      }
      try {
        const res = await fetch(`${base}/api/downloads/start`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: msg.url,
            quality: msg.quality || "1080p",
            full_video: msg.full_video !== false,
            start_seconds: Number(msg.start_seconds || 0),
            slice_seconds: msg.slice_seconds ? Number(msg.slice_seconds) : null
          })
        });
        const data = await res.json();
        if (!res.ok) {
          sendResponse({ ok: false, error: data.detail || "Failed to queue download." });
          return;
        }
        sendResponse({ ok: true, download_id: data.download_id, base });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    })();
    return true;
  }

  if (msg?.action === "getStatus") {
    (async () => {
      const base = await findDownloaderBaseUrl();
      let jobs = [];
      let downloadsDir = "";
      if (base) {
        try {
          const [jr, hr] = await Promise.all([
            fetch(`${base}/api/downloads/jobs`),
            fetch(`${base}/api/health`)
          ]);
          if (jr.ok) jobs = (await jr.json()).jobs || [];
          if (hr.ok) downloadsDir = (await hr.json()).downloads_dir || "";
        } catch (_) {}
      }
      sendResponse({
        online: Boolean(base),
        base,
        downloadsDir,
        jobs: jobs.slice(0, 6),
        streams: tabStreams.get(msg.tabId) || []
      });
    })();
    return true;
  }
});
