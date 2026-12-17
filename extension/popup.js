let currentTabUrl = "";

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function sendDownload(url, qualityVal) {
  const msgEl = document.getElementById("pop-msg");
  const isSlice = qualityVal === "slice45";
  msgEl.textContent = "Queueing download...";
  chrome.runtime.sendMessage(
    {
      action: "startDownload",
      url,
      quality: isSlice ? "1080p" : qualityVal,
      full_video: !isSlice,
      slice_seconds: isSlice ? 45 : null
    },
    (resp) => {
      if (chrome.runtime.lastError || !resp?.ok) {
        msgEl.textContent = resp?.error || "Start RUN_DOWNLOADER.bat first.";
        msgEl.style.color = "#f87171";
        return;
      }
      msgEl.textContent = `Queued #${resp.download_id} in StreamMix Downloader!`;
      msgEl.style.color = "#34d399";
      loadPopup();
    }
  );
}

function loadPopup() {
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    const tab = tabs[0];
    currentTabUrl = tab?.url || "";
    document.getElementById("tab-url").textContent = currentTabUrl || "No active URL";

    chrome.runtime.sendMessage({ action: "getStatus", tabId: tab?.id }, (st) => {
      const badge = document.getElementById("conn-badge");
      const btnPage = document.getElementById("btn-dl-page");
      if (!st || !st.online) {
        badge.textContent = "App Offline";
        badge.className = "status off";
        btnPage.disabled = true;
        document.getElementById("pop-msg").textContent = "Run RUN_DOWNLOADER.bat to connect.";
        return;
      }
      badge.textContent = "Connected";
      badge.className = "status on";
      btnPage.disabled = !/^https?:\/\//i.test(currentTabUrl);

      const streams = st.streams || [];
      document.getElementById("stream-cnt").textContent = streams.length;
      const sBox = document.getElementById("streams-list");
      sBox.innerHTML = streams.length
        ? streams.map((s, i) => `
            <div class="item">
              <span class="item-title">[${esc(s.type)}] ${esc(s.url)}</span>
              <button class="mini-btn" data-stream-idx="${i}">Get</button>
            </div>
          `).join("")
        : "Play a video on this page to capture direct streams.";

      sBox.querySelectorAll("[data-stream-idx]").forEach(b => {
        b.addEventListener("click", () => {
          const item = streams[Number(b.getAttribute("data-stream-idx"))];
          if (item) sendDownload(item.url, document.getElementById("pop-quality").value);
        });
      });

      const jobs = st.jobs || [];
      const jBox = document.getElementById("jobs-list");
      jBox.innerHTML = jobs.length
        ? jobs.map(j => `
            <div class="item">
              <span class="item-title">${esc(j.title || j.url)}</span>
              <span>${esc(j.status)} (${Math.round(j.pct || 0)}%)</span>
            </div>
          `).join("")
        : "No recent downloads.";
    });
  });
}

document.getElementById("btn-dl-page").addEventListener("click", () => {
  if (!currentTabUrl) return;
  sendDownload(currentTabUrl, document.getElementById("pop-quality").value);
});

loadPopup();
