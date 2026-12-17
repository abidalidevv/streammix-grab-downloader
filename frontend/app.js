const urlInput = document.getElementById('dl-url');
const modeSel = document.getElementById('dl-mode');
const sliceFields = document.querySelectorAll('.slice-only');
const saveDirInput = document.getElementById('save-dir-input');
const knownDoneIds = new Set();

const PLATFORM_META = {
  Youtube: {
    label: 'YouTube',
    color: '#ef4444',
    svg: '<svg viewBox="0 0 24 24" fill="#ef4444"><path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5A3 3 0 0 0 .5 6.2 31.2 31.2 0 0 0 0 12a31.2 31.2 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1A31.2 31.2 0 0 0 24 12a31.2 31.2 0 0 0-.5-5.8zM9.6 15.6V8.4l6.3 3.6-6.3 3.6z"/></svg>'
  },
  Twitch: {
    label: 'Twitch',
    color: '#9146ff',
    svg: '<svg viewBox="0 0 24 24" fill="#9146ff"><path d="M4.3 2 2 6v14h5v2h3l2-2h4l6-6V2H4.3zm15.7 11-3 3h-5l-2 2v-2H6V4h14v9zm-4-6h-2v5h2V7zm-5 0H9v5h2V7z"/></svg>'
  },
  Instagram: {
    label: 'Instagram',
    color: '#ec4899',
    svg: '<svg viewBox="0 0 24 24" fill="#ec4899"><path d="M7.5 2h9A5.5 5.5 0 0 1 22 7.5v9a5.5 5.5 0 0 1-5.5 5.5h-9A5.5 5.5 0 0 1 2 16.5v-9A5.5 5.5 0 0 1 7.5 2zm0 2A3.5 3.5 0 0 0 4 7.5v9A3.5 3.5 0 0 0 7.5 20h9a3.5 3.5 0 0 0 3.5-3.5v-9A3.5 3.5 0 0 0 16.5 4h-9zm4.5 3.5A4.5 4.5 0 1 1 7.5 12 4.5 4.5 0 0 1 12 7.5zm0 2A2.5 2.5 0 1 0 14.5 12 2.5 2.5 0 0 0 12 9.5zm4.8-3.3a1.1 1.1 0 1 1-1.1 1.1 1.1 1.1 0 0 1 1.1-1.1z"/></svg>'
  },
  Facebook: {
    label: 'Facebook',
    color: '#3b82f6',
    svg: '<svg viewBox="0 0 24 24" fill="#3b82f6"><path d="M22 12a10 10 0 1 0-11.6 9.9v-7h-2.1V12h2.1V9.8c0-2.1 1.2-3.2 3.1-3.2.9 0 1.8.2 1.8.2v2h-1c-1 0-1.3.6-1.3 1.3V12h2.3l-.4 2.9h-1.9v7A10 10 0 0 0 22 12z"/></svg>'
  },
  Twitter: {
    label: 'Twitter / X',
    color: '#e2e8f0',
    svg: '<svg viewBox="0 0 24 24" fill="#e2e8f0"><path d="M18.9 2H22l-6.8 7.8L23 22h-6.1l-4.8-6.3L6.6 22H3.5l7.2-8.3L1 2h6.3l4.3 5.7L18.9 2zm-1.1 18h1.7L6.3 3.9H4.5L17.8 20z"/></svg>'
  },
  Web: {
    label: 'Web Video',
    color: '#06b6d4',
    svg: '<svg viewBox="0 0 24 24" fill="#06b6d4"><path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm6.9 6h-3.1a15 15 0 0 0-1.3-3.5A8 8 0 0 1 18.9 8zM12 4.1A13 13 0 0 1 13.7 8h-3.4A13 13 0 0 1 12 4.1zM4.3 14a8.2 8.2 0 0 1 0-4h3.5a16.5 16.5 0 0 0 0 4zm.8 2h3.1a15 15 0 0 0 1.3 3.5A8 8 0 0 1 5.1 16zM8.2 8H5.1a8 8 0 0 1 4.4-3.5A15 15 0 0 0 8.2 8zM12 19.9A13 13 0 0 1 10.3 16h3.4A13 13 0 0 1 12 19.9zm2.2-5.9H9.8a14.4 14.4 0 0 1 0-4h4.4a14.4 14.4 0 0 1 0 4zm.3 5.5A15 15 0 0 0 15.8 16h3.1a8 8 0 0 1-4.4 3.5zM16.2 14a16.5 16.5 0 0 0 0-4h3.5a8.2 8.2 0 0 1 0 4z"/></svg>'
  }
};

function detectLocalDomain(rawUrl) {
  const s = (rawUrl || '').trim();
  if (!/^https?:\/\//i.test(s)) return null;
  let host = '';
  try {
    host = new URL(s).hostname.toLowerCase();
  } catch (_) {
    const low = s.toLowerCase();
    if (low.includes('youtube.com') || low.includes('youtu.be')) return 'Youtube';
    if (low.includes('twitch.tv')) return 'Twitch';
    if (low.includes('instagram.com') || low.includes('instagr.am')) return 'Instagram';
    if (low.includes('facebook.com') || low.includes('fb.watch') || low.includes('fb.com')) return 'Facebook';
    if (low.includes('twitter.com') || low.includes('x.com')) return 'Twitter';
    return 'Web';
  }
  if (host.includes('youtube.com') || host.includes('youtu.be')) return 'Youtube';
  if (host.includes('twitch.tv')) return 'Twitch';
  if (host.includes('instagram.com') || host.includes('instagr.am')) return 'Instagram';
  if (host.includes('facebook.com') || host.includes('fb.watch') || host.includes('fb.com')) return 'Facebook';
  if (host.includes('twitter.com') || host === 'x.com' || host.endsWith('.x.com') || host === 't.co') return 'Twitter';
  return 'Web';
}

function updateInstantPlatformIcon() {
  const key = detectLocalDomain(urlInput.value);
  const badge = document.getElementById('instant-platform-badge');
  const iconBox = document.getElementById('instant-platform-icon');
  const textBox = document.getElementById('instant-platform-text');
  if (!key) {
    badge.classList.add('hidden');
    return;
  }
  const meta = PLATFORM_META[key] || PLATFORM_META.Web;
  iconBox.innerHTML = meta.svg;
  textBox.textContent = meta.label;
  textBox.style.color = meta.color;
  badge.style.borderColor = meta.color;
  badge.classList.remove('hidden');
}

let autoProbeTimer = null;
urlInput.addEventListener('input', updateInstantPlatformIcon);
urlInput.addEventListener('paste', () => {
  setTimeout(() => {
    updateInstantPlatformIcon();
    clearTimeout(autoProbeTimer);
    autoProbeTimer = setTimeout(() => {
      if (/^https?:\/\//i.test(urlInput.value.trim())) runProbe(true);
    }, 120);
  }, 15);
});

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

function fmtDur(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h > 0
    ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
    : `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.remove('hidden');
  clearTimeout(showToast._tm);
  showToast._tm = setTimeout(() => t.classList.add('hidden'), 3200);
}

modeSel.addEventListener('change', () => {
  const isSlice = modeSel.value === 'slice';
  sliceFields.forEach(el => el.classList.toggle('hidden', !isSlice));
});

async function loadDownloadDir() {
  try {
    const res = await fetch('/api/settings/download-dir');
    if (!res.ok) return;
    const d = await res.json();
    saveDirInput.value = d.download_dir || d.default_dir || '';
  } catch (e) {}
}

document.getElementById('btn-browse-folder').addEventListener('click', async () => {
  const res = await fetch('/api/settings/pick-folder', { method: 'POST' });
  const d = await res.json();
  if (!d.cancelled && d.download_dir) {
    saveDirInput.value = d.download_dir;
    showToast(`Save folder updated: ${d.download_dir}`);
    refreshLibrary();
  }
});

document.getElementById('btn-save-folder').addEventListener('click', async () => {
  const val = saveDirInput.value.trim();
  const res = await fetch('/api/settings/download-dir', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ download_dir: val })
  });
  const d = await res.json();
  if (!res.ok) {
    showToast(d.detail || 'Invalid folder path.');
    return;
  }
  saveDirInput.value = d.download_dir;
  showToast(`Save folder set: ${d.download_dir}`);
  refreshLibrary();
});

document.getElementById('btn-reset-folder').addEventListener('click', async () => {
  const res = await fetch('/api/settings/download-dir', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ download_dir: '' })
  });
  const d = await res.json();
  saveDirInput.value = d.download_dir;
  showToast(`Reset to default: ${d.download_dir}`);
  refreshLibrary();
});

async function runProbe(silent = false) {
  const url = urlInput.value.trim();
  if (!/^https?:\/\//i.test(url)) {
    if (!silent) showToast('Enter a valid URL first.');
    return;
  }
  const btn = document.getElementById('btn-probe');
  btn.disabled = true;
  btn.textContent = 'Checking...';
  try {
    const res = await fetch('/api/probe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || 'Could not inspect URL.');
      return;
    }
    document.getElementById('probe-card').classList.remove('hidden');
    document.getElementById('probe-platform').textContent = data.platform || 'Web';
    document.getElementById('probe-duration').textContent = data.duration ? fmtDur(data.duration) : 'Live/Clip';
    document.getElementById('probe-title').textContent = data.title || url;
    document.getElementById('probe-uploader').textContent = data.uploader || '';
    const th = document.getElementById('probe-thumb');
    if (data.thumbnail) {
      th.src = data.thumbnail;
      th.classList.remove('hidden');
    } else {
      th.classList.add('hidden');
    }
  } catch (e) {
    if (!silent) showToast(`Probe error: ${e.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Inspect';
  }
}

document.getElementById('btn-probe').addEventListener('click', () => runProbe(false));

document.getElementById('dl-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;
  const quality = document.getElementById('dl-quality').value;
  const isFull = modeSel.value === 'full';
  const startSec = parseFloat(document.getElementById('dl-start').value || '0') || 0;
  const sliceSec = parseFloat(document.getElementById('dl-slice-sec').value || '45') || 45;

  try {
    const res = await fetch('/api/downloads/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url,
        quality,
        full_video: isFull,
        start_seconds: isFull ? 0 : startSec,
        slice_seconds: isFull ? null : sliceSec
      })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || 'Download failed to queue');
      return;
    }
    urlInput.value = '';
    updateInstantPlatformIcon();
    document.getElementById('probe-card').classList.add('hidden');
    showToast(`Queued download #${data.download_id}`);
    fetchJobs();
  } catch (err) {
    showToast(`Error: ${err.message}`);
  }
});

async function fetchJobs() {
  try {
    const res = await fetch('/api/downloads/jobs');
    if (!res.ok) return;
    const data = await res.json();
    const jobs = data.jobs || [];
    const box = document.getElementById('jobs-list');
    if (jobs.length === 0) {
      box.innerHTML = '<div class="empty">No download jobs yet. Paste any link above to begin.</div>';
      return;
    }
    let hasNewDone = false;
    box.innerHTML = jobs.map(j => {
      if (j.status === 'COMPLETED' && !knownDoneIds.has(j.id)) {
        knownDoneIds.add(j.id);
        hasNewDone = true;
      }
      const cls = j.status === 'COMPLETED' ? 'st-done' : j.status === 'FAILED' ? 'st-fail' : j.status === 'CANCELLED' ? 'st-cancel' : 'st-active';
      const pct = Math.min(100, Math.max(0, Number(j.pct || 0)));
      const meta = PLATFORM_META[j.platform] || PLATFORM_META.Web;
      return `
        <div class="job-row">
          <div class="job-top">
            <span class="job-title" style="display:inline-flex; align-items:center; gap:6px;">
              <span style="width:16px;height:16px;display:inline-block;">${meta.svg}</span>
              [${esc(meta.label)}] ${esc(j.title || j.url)}
            </span>
            <span class="status-badge ${cls}">${esc(j.status)}</span>
          </div>
          <div class="bar-bg"><div class="bar-fill" style="width:${pct}%"></div></div>
          <div class="job-sub">
            <span>${esc(j.stage)}</span>
            <div>
              ${(j.status === 'ACTIVE' || j.status === 'QUEUED') ? `<button class="btn-danger btn-sm" onclick="cancelJob('${j.id}')">Cancel</button>` : ''}
              ${j.status === 'COMPLETED' && j.filename ? `<button class="btn-secondary btn-sm" onclick="previewFile('${encodeURIComponent(j.filename)}')">Play</button>` : ''}
            </div>
          </div>
        </div>
      `;
    }).join('');
    if (hasNewDone) refreshLibrary();
  } catch (e) {}
}

window.cancelJob = async (id) => {
  await fetch(`/api/downloads/jobs/${id}/cancel`, { method: 'POST' });
  fetchJobs();
};

document.getElementById('btn-clear-jobs').addEventListener('click', async () => {
  await fetch('/api/downloads/jobs/clear', { method: 'POST' });
  fetchJobs();
});

async function refreshLibrary() {
  try {
    const res = await fetch('/api/downloads/library');
    if (!res.ok) return;
    const data = await res.json();
    const files = data.files || [];
    document.getElementById('lib-count').textContent = files.length;
    const box = document.getElementById('lib-list');
    if (files.length === 0) {
      box.innerHTML = '<div class="empty">No downloaded files yet in this folder.</div>';
      return;
    }
    box.innerHTML = files.map(f => `
      <div class="lib-row">
        <div>
          <div class="job-title">${esc(f.filename)}</div>
          <div class="hint">${f.size_mb} MB</div>
        </div>
        <div style="display:flex; gap:6px;">
          <button class="btn-secondary btn-sm" onclick="previewFile('${encodeURIComponent(f.filename)}')">Play</button>
          <button class="btn-danger btn-sm" onclick="deleteFile('${encodeURIComponent(f.filename)}')">Delete</button>
        </div>
      </div>
    `).join('');
  } catch (e) {}
}

window.previewFile = (encName) => {
  const name = decodeURIComponent(encName);
  const modal = document.getElementById('modal-player');
  const vid = document.getElementById('player-video');
  document.getElementById('player-title').textContent = name;
  vid.src = `/api/downloads/file/${encName}`;
  modal.classList.remove('hidden');
  vid.play().catch(() => {});
};

window.deleteFile = async (encName) => {
  await fetch(`/api/downloads/library/${encName}`, { method: 'DELETE' });
  refreshLibrary();
};

document.getElementById('btn-close-player').addEventListener('click', () => {
  const vid = document.getElementById('player-video');
  vid.pause();
  vid.src = '';
  document.getElementById('modal-player').classList.add('hidden');
});

document.getElementById('btn-refresh-lib').addEventListener('click', refreshLibrary);
document.getElementById('btn-open-folder').addEventListener('click', () => {
  fetch('/api/downloads/open-folder', { method: 'POST' });
});

async function refreshCookies() {
  const res = await fetch('/api/settings/cookies');
  if (!res.ok) return;
  const d = await res.json();
  document.getElementById('cookies-pill').textContent = d.exists ? 'Active' : 'Optional';
  document.getElementById('btn-del-cookies').classList.toggle('hidden', !d.exists);
  document.getElementById('cookies-info').textContent = d.exists ? `Active cookies.txt (${Math.round(d.size_bytes / 1024)} KB)` : 'No cookies.txt uploaded.';
}

document.getElementById('btn-cookies-modal').addEventListener('click', () => {
  document.getElementById('modal-cookies').classList.remove('hidden');
  refreshCookies();
});
document.getElementById('btn-close-cookies').addEventListener('click', () => {
  document.getElementById('modal-cookies').classList.add('hidden');
});
document.getElementById('btn-upload-cookies').addEventListener('click', async () => {
  const f = document.getElementById('cookies-file').files[0];
  if (!f) return showToast('Select a cookies.txt file first.');
  const fd = new FormData();
  fd.append('file', f);
  const res = await fetch('/api/settings/cookies', { method: 'POST', body: fd });
  if (res.ok) {
    showToast('cookies.txt uploaded!');
    refreshCookies();
  } else {
    showToast('Invalid cookies.txt file.');
  }
});
document.getElementById('btn-del-cookies').addEventListener('click', async () => {
  await fetch('/api/settings/cookies', { method: 'DELETE' });
  refreshCookies();
});

document.getElementById('btn-logs-modal').addEventListener('click', async () => {
  document.getElementById('modal-logs').classList.remove('hidden');
  const res = await fetch('/api/logs');
  const d = await res.json();
  document.getElementById('logs-pre').textContent = d.logs || 'No errors logged.';
});
document.getElementById('btn-close-logs').addEventListener('click', () => {
  document.getElementById('modal-logs').classList.add('hidden');
});

loadDownloadDir();
refreshLibrary();
refreshCookies();
fetchJobs();
setInterval(fetchJobs, 1500);
