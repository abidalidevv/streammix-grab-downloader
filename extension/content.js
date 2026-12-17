(() => {
  if (window.__streamMixIdmInjected) return;
  window.__streamMixIdmInjected = true;

  const SOCIAL_HOSTS = [
    "youtube.com", "youtu.be",
    "twitch.tv",
    "instagram.com", "instagr.am",
    "facebook.com", "fb.watch", "fb.com",
    "twitter.com", "x.com"
  ];

  function isKnownSocialPage() {
    const h = window.location.hostname.toLowerCase();
    return SOCIAL_HOSTS.some(d => h === d || h.endsWith("." + d));
  }

  function isTwitchPage() {
    const h = window.location.hostname.toLowerCase();
    return h === "twitch.tv" || h.endsWith(".twitch.tv");
  }

  function resolveDownloadUrl(videoEl) {
    if (isKnownSocialPage()) {
      return window.location.href;
    }
    const src = videoEl?.currentSrc || videoEl?.src || "";
    if (src.startsWith("http") && !src.startsWith("blob:")) {
      return src;
    }
    return window.location.href;
  }

  let activeVideo = null;
  let trayEl = null;
  let hideTimer = null;

  function ensureTray() {
    if (trayEl && document.body.contains(trayEl)) return trayEl;
    trayEl = document.createElement("div");
    trayEl.id = "streammix-idm-tray";
    trayEl.className = "sm-idm-tray sm-idm-hidden";
    trayEl.innerHTML = `
      <button type="button" class="sm-idm-btn" id="sm-idm-dl-btn">
        <span class="sm-idm-arrow">&#11015;</span>
        <span id="sm-idm-label">Download Video</span>
      </button>
      <select class="sm-idm-sel" id="sm-idm-quality" title="Quality">
        <option value="1080p">1080p</option>
        <option value="720p">720p</option>
        <option value="best">Best</option>
        <option value="audio">Audio</option>
        <option value="slice45">45s Slice</option>
      </select>
    `;
    document.documentElement.appendChild(trayEl);

    trayEl.addEventListener("mouseenter", () => clearTimeout(hideTimer));
    trayEl.addEventListener("mouseleave", () => scheduleHide());

    const btn = trayEl.querySelector("#sm-idm-dl-btn");
    const label = trayEl.querySelector("#sm-idm-label");
    const sel = trayEl.querySelector("#sm-idm-quality");

    if (isTwitchPage()) {
      sel.value = "slice45";
    }

    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (!activeVideo) return;
      const targetUrl = resolveDownloadUrl(activeVideo);
      const val = sel.value;
      const isSlice = val === "slice45";
      label.textContent = "Queueing...";
      btn.disabled = true;

      chrome.runtime.sendMessage(
        {
          action: "startDownload",
          url: targetUrl,
          quality: isSlice ? "1080p" : val,
          full_video: !isSlice,
          start_seconds: Math.max(0, Math.floor(activeVideo.currentTime || 0)),
          slice_seconds: isSlice ? 45 : null
        },
        (resp) => {
          btn.disabled = false;
          if (chrome.runtime.lastError || !resp?.ok) {
            label.textContent = resp?.error?.includes("not running")
              ? "Open Downloader App!"
              : "Failed (Check App)";
            trayEl.classList.add("sm-idm-err");
            setTimeout(() => {
              trayEl.classList.remove("sm-idm-err");
              label.textContent = "Download Video";
            }, 3000);
            return;
          }
          label.textContent = `Queued #${resp.download_id}`;
          trayEl.classList.add("sm-idm-ok");
          setTimeout(() => {
            trayEl.classList.remove("sm-idm-ok");
            label.textContent = "Download Video";
          }, 2600);
        }
      );
    });

    return trayEl;
  }

  function positionTray(videoEl) {
    if (!videoEl || !document.contains(videoEl)) return hideTray();
    const rect = videoEl.getBoundingClientRect();
    if (rect.width < 180 || rect.height < 100 || rect.bottom < 0 || rect.top > window.innerHeight) {
      return hideTray();
    }
    const tray = ensureTray();
    const top = Math.max(8, rect.top + 10);
    const right = Math.max(8, window.innerWidth - rect.right + 10);
    tray.style.top = `${top}px`;
    tray.style.right = `${right}px`;
    tray.classList.remove("sm-idm-hidden");
  }

  function hideTray() {
    if (trayEl) trayEl.classList.add("sm-idm-hidden");
  }

  function scheduleHide() {
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => {
      if (activeVideo && activeVideo.paused) hideTray();
    }, 1800);
  }

  function attachVideo(v) {
    if (v.__smAttached) return;
    v.__smAttached = true;

    const showForVideo = () => {
      clearTimeout(hideTimer);
      activeVideo = v;
      positionTray(v);
    };

    v.addEventListener("play", showForVideo);
    v.addEventListener("playing", showForVideo);
    v.addEventListener("mouseenter", showForVideo);
    v.addEventListener("pause", scheduleHide);
    if (!v.paused && v.readyState >= 2) {
      showForVideo();
    }
  }

  function scanVideos() {
    document.querySelectorAll("video").forEach(attachVideo);
    if (activeVideo && !activeVideo.paused) {
      positionTray(activeVideo);
    }
  }

  let scanTimer = null;
  function scheduleScan() {
    if (scanTimer) return;
    scanTimer = setTimeout(() => {
      scanTimer = null;
      scanVideos();
    }, 400);
  }

  const obs = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.target && m.target.id === "streammix-idm-tray") continue;
      scheduleScan();
      break;
    }
  });
  obs.observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("scroll", () => {
    if (activeVideo && trayEl && !trayEl.classList.contains("sm-idm-hidden")) {
      positionTray(activeVideo);
    }
  }, { passive: true });
  window.addEventListener("resize", () => {
    if (activeVideo && trayEl && !trayEl.classList.contains("sm-idm-hidden")) {
      positionTray(activeVideo);
    }
  }, { passive: true });

  scanVideos();
})();
