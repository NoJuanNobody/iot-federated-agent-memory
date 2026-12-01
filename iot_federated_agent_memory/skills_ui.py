"""TinCan Skill Scanner & Mesh Sharing Web UI (/skills)."""

from __future__ import annotations


def render_skills_html() -> str:
    """Return the standalone HTML page for scanning local skills and sharing them."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>TinCan — Skill Scanner &amp; Mesh Sharing</title>
<style>
  :root {
    --bg: #0c0f12;
    --surface: #14191f;
    --surface-2: #1b222a;
    --border: #26303b;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #34d399;
    --accent-dim: rgba(52, 211, 153, 0.14);
    --warn: #fbbf24;
    --warn-dim: rgba(251, 191, 36, 0.14);
    --danger: #f87171;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 16px 24px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
    position: sticky;
    top: 0;
    z-index: 10;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
    font-size: 16px;
  }
  .pill {
    font-size: 12px;
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--accent-dim);
    color: var(--accent);
    border: 1px solid rgba(52, 211, 153, 0.35);
  }
  main {
    max-width: 1120px;
    margin: 0 auto;
    padding: 24px;
  }
  .tabs {
    display: flex;
    gap: 8px;
    margin-bottom: 20px;
  }
  .tab {
    background: var(--surface);
    color: var(--muted);
    border: 1px solid var(--border);
    padding: 8px 16px;
    border-radius: var(--radius);
    cursor: pointer;
    font-size: 14px;
    font-weight: 500;
  }
  .tab.active {
    background: var(--accent-dim);
    color: var(--accent);
    border-color: rgba(52, 211, 153, 0.45);
  }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px;
    margin-bottom: 18px;
  }
  input[type="text"] {
    background: var(--surface-2);
    border: 1px solid var(--border);
    color: var(--text);
    padding: 8px 12px;
    border-radius: 8px;
    font-size: 14px;
    min-width: 220px;
    flex: 1;
  }
  label.check {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    color: var(--muted);
    cursor: pointer;
    user-select: none;
  }
  button.btn {
    background: var(--surface-2);
    color: var(--text);
    border: 1px solid var(--border);
    padding: 8px 14px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 500;
  }
  button.btn:hover { border-color: var(--muted); }
  button.btn.primary {
    background: var(--accent);
    color: #07130e;
    border-color: var(--accent);
    font-weight: 600;
  }
  button.btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .status-bar {
    font-size: 13px;
    color: var(--muted);
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 14px;
  }
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .card.selected {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px rgba(52, 211, 153, 0.35);
  }
  .card-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }
  .card-title {
    font-weight: 600;
    font-size: 15px;
    display: flex;
    align-items: center;
    gap: 8px;
    word-break: break-word;
  }
  .meta {
    font-size: 12px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .desc {
    font-size: 13px;
    color: #c9d1d9;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .warn-box {
    font-size: 12px;
    background: var(--warn-dim);
    color: var(--warn);
    border: 1px solid rgba(251, 191, 36, 0.35);
    border-radius: 6px;
    padding: 6px 8px;
  }
  .card-actions {
    margin-top: auto;
    padding-top: 8px;
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
  .toast {
    position: fixed;
    bottom: 20px;
    right: 20px;
    background: var(--surface-2);
    border: 1px solid var(--accent);
    color: var(--text);
    padding: 10px 16px;
    border-radius: 8px;
    font-size: 13px;
    display: none;
    z-index: 50;
  }
  .hidden { display: none; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <span>TinCan Skill Scanner</span>
    <span class="pill">Hard Drive &rarr; Mesh Share</span>
  </div>
  <div style="display:flex; gap:10px; align-items:center;">
    <a href="/mesh" style="color:var(--muted); text-decoration:none; font-size:13px;">&larr; Mesh OS</a>
  </div>
</header>

<main>
  <div class="tabs">
    <button class="tab active" id="tabLocal" onclick="switchTab('local')">Local Hard Drive</button>
    <button class="tab" id="tabCatalog" onclick="switchTab('catalog')">Shared Mesh Catalog</button>
  </div>

  <!-- LOCAL SCAN TAB -->
  <section id="panelLocal">
    <div class="toolbar">
      <input type="text" id="localQuery" placeholder="Filter scanned skills by name or description..." oninput="renderLocal()" />
      <input type="text" id="customRoot" placeholder="Optional custom root path (e.g. ~/dev)" />
      <label class="check"><input type="checkbox" id="deepScan" /> Deep ~/dev scan</label>
      <label class="check"><input type="checkbox" id="includeBuiltin" /> Include built-in</label>
      <button class="btn primary" id="btnScan" onclick="scanDrive()">Scan Hard Drive</button>
    </div>

    <div class="status-bar">
      <div id="localStatus">Click "Scan Hard Drive" to discover skills across ~/.agents, ~/.claude, ~/.gemini, ~/.cursor, and project folders.</div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn" onclick="selectAllLocal(true)">Select All</button>
        <button class="btn" onclick="selectAllLocal(false)">Clear</button>
        <button class="btn" id="btnPack" disabled onclick="packSelected()">Export Bundle (.json)</button>
        <button class="btn primary" id="btnPublish" disabled onclick="publishSelected()">Share Selected to Mesh</button>
      </div>
    </div>

    <div class="grid" id="localGrid"></div>
  </section>

  <!-- SHARED CATALOG TAB -->
  <section id="panelCatalog" class="hidden">
    <div class="toolbar">
      <input type="text" id="catalogQuery" placeholder="Search shared skills by name, author, or tag..." onkeydown="if(event.key==='Enter') loadCatalog()" />
      <button class="btn primary" onclick="loadCatalog()">Refresh Catalog</button>
    </div>
    <div class="status-bar">
      <div id="catalogStatus">Browse skills shared by peers on this TinCan relay.</div>
    </div>
    <div class="grid" id="catalogGrid"></div>
  </section>
</main>

<div class="toast" id="toast"></div>

<script>
let localSkills = [];
let selectedPaths = new Set();
let catalogSkills = [];

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => { el.style.display = 'none'; }, 3500);
}

function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function switchTab(tab) {
  document.getElementById('tabLocal').classList.toggle('active', tab === 'local');
  document.getElementById('tabCatalog').classList.toggle('active', tab === 'catalog');
  document.getElementById('panelLocal').classList.toggle('hidden', tab !== 'local');
  document.getElementById('panelCatalog').classList.toggle('hidden', tab !== 'catalog');
  if (tab === 'catalog') loadCatalog();
}

function updateSelectionButtons() {
  const n = selectedPaths.size;
  document.getElementById('btnPack').disabled = n === 0;
  document.getElementById('btnPublish').disabled = n === 0;
  document.getElementById('btnPublish').textContent = n ? `Share ${n} to Mesh` : 'Share Selected to Mesh';
}

async function scanDrive() {
  const btn = document.getElementById('btnScan');
  btn.disabled = true;
  btn.textContent = 'Scanning...';
  const params = new URLSearchParams();
  if (document.getElementById('deepScan').checked) params.set('deep', '1');
  if (document.getElementById('includeBuiltin').checked) params.set('include_builtin', '1');
  const root = document.getElementById('customRoot').value.trim();
  if (root) params.set('root', root);
  try {
    const resp = await fetch('/api/skills/scan?' + params.toString());
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) {
      document.getElementById('localStatus').textContent = data.error || 'Local disk scan unavailable on remote server.';
      localSkills = [];
      selectedPaths.clear();
    } else {
      localSkills = data.skills || [];
      selectedPaths.clear();
      document.getElementById('localStatus').textContent =
        `Found ${data.count} skill(s) in ${data.elapsed_ms}ms across ${(data.scanned_roots || []).length} root(s).`;
    }
    renderLocal();
  } catch (err) {
    document.getElementById('localStatus').textContent = 'Scan failed: ' + err.message;
    localSkills = [];
    selectedPaths.clear();
    renderLocal();
  } finally {
    btn.disabled = false;
    btn.textContent = 'Scan Hard Drive';
  }
}

function matchesLocalQuery(sk, q) {
  if (!q) return true;
  const name = (sk.name || '').toLowerCase();
  const desc = (sk.description || '').toLowerCase();
  const src = (sk.source || '').toLowerCase();
  const tags = Array.isArray(sk.tags) ? sk.tags.map(t => String(t || '').toLowerCase()) : [];
  return name.includes(q) || desc.includes(q) || src.includes(q) || tags.some(t => t.includes(q));
}

function toggleSelect(path) {
  if (selectedPaths.has(path)) selectedPaths.delete(path);
  else selectedPaths.add(path);
  renderLocal();
}

function selectAllLocal(checked) {
  selectedPaths.clear();
  if (checked) {
    const q = document.getElementById('localQuery').value.trim().toLowerCase();
    for (const sk of localSkills) {
      if (matchesLocalQuery(sk, q)) {
        selectedPaths.add(sk.path);
      }
    }
  }
  renderLocal();
}

function renderLocal() {
  const q = document.getElementById('localQuery').value.trim().toLowerCase();
  const grid = document.getElementById('localGrid');
  const filtered = localSkills.filter(sk => matchesLocalQuery(sk, q));
  updateSelectionButtons();
  if (!filtered.length) {
    grid.innerHTML = '<div style="color:var(--muted); font-size:13px;">No matching skills.</div>';
    return;
  }
  grid.innerHTML = filtered.map(sk => {
    const sel = selectedPaths.has(sk.path);
    const kb = Math.max(0.1, (Number(sk.total_bytes) || 0) / 1024).toFixed(1);
    const warns = (sk.warnings || []).length
      ? `<div class="warn-box">${sk.warnings.slice(0, 2).map(esc).join('<br>')}</div>`
      : '';
    return `
      <div class="card ${sel ? 'selected' : ''}">
        <div class="card-head">
          <label class="card-title" style="cursor:pointer;">
            <input type="checkbox" data-path="${esc(sk.path)}" ${sel ? 'checked' : ''} onchange="toggleSelect(this.dataset.path)" />
            <span>${esc(sk.name)}</span>
          </label>
          <span class="pill">${esc(sk.source)}</span>
        </div>
        <div class="meta">
          <span>${Number(sk.file_count) || 0} files</span>
          <span>${kb} KB</span>
          <span>#${esc((sk.sha256 || '').slice(0, 8))}</span>
        </div>
        <div class="desc">${esc(sk.description || 'No description.')}</div>
        ${warns}
      </div>
    `;
  }).join('');
}

async function packSelected() {
  const paths = Array.from(selectedPaths);
  if (!paths.length) return;
  const btn = document.getElementById('btnPack');
  btn.disabled = true;
  btn.textContent = 'Exporting...';
  try {
    const resp = await fetch('/api/skills/pack', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({paths})
    });
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) { toast(data.error || 'Pack failed'); return; }
    const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tincan-skills-${Date.now()}.tincan-skills.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast(`Exported ${data.count} skill(s)`);
  } catch (err) {
    toast('Pack failed: ' + err.message);
  } finally {
    btn.textContent = 'Export Bundle (.json)';
    updateSelectionButtons();
  }
}

async function publishSelected() {
  const paths = Array.from(selectedPaths);
  if (!paths.length) return;
  const btn = document.getElementById('btnPublish');
  btn.disabled = true;
  btn.textContent = 'Sharing...';
  try {
    const resp = await fetch('/api/skills/publish', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({paths})
    });
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) { toast(data.error || 'Publish failed'); return; }
    toast(`Shared ${(data.published || []).length} skill(s) to TinCan Mesh!`);
  } catch (err) {
    toast('Publish failed: ' + err.message);
  } finally {
    updateSelectionButtons();
  }
}

async function loadCatalog() {
  const q = document.getElementById('catalogQuery').value.trim();
  const url = '/api/skills/catalog' + (q ? '?q=' + encodeURIComponent(q) : '');
  const grid = document.getElementById('catalogGrid');
  try {
    const resp = await fetch(url);
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) {
      catalogSkills = [];
      document.getElementById('catalogStatus').textContent = data.error || 'Failed to load shared catalog.';
      grid.innerHTML = '<div style="color:var(--muted); font-size:13px;">Could not load catalog.</div>';
      return;
    }
    catalogSkills = data.skills || [];
    document.getElementById('catalogStatus').textContent = `${catalogSkills.length} shared skill(s) available on this relay.`;
    if (!catalogSkills.length) {
      grid.innerHTML = '<div style="color:var(--muted); font-size:13px;">No skills shared yet. Scan your hard drive and share one!</div>';
      return;
    }
    grid.innerHTML = catalogSkills.map(sk => {
      const kb = Math.max(0.1, (Number(sk.total_bytes) || 0) / 1024).toFixed(1);
      return `
        <div class="card">
          <div class="card-head">
            <div class="card-title">${esc(sk.name)}</div>
            <span class="pill">by ${esc(sk.author)}</span>
          </div>
          <div class="meta">
            <span>${Number(sk.file_count) || 0} files</span>
            <span>${kb} KB</span>
            <span>${Number(sk.downloads) || 0} pulls</span>
            <span>${esc(sk.id)}</span>
          </div>
          <div class="desc">${esc(sk.description || 'No description.')}</div>
          <div class="card-actions">
            <button class="btn primary" data-id="${esc(sk.id)}" onclick="installShared(this.dataset.id, this)">Install to Drive</button>
            <a class="btn" style="text-decoration:none;" href="/api/skills/download/${encodeURIComponent(sk.id)}" download="${esc(sk.name)}.tincan-skills.json">Download JSON</a>
          </div>
        </div>
      `;
    }).join('');
  } catch (err) {
    catalogSkills = [];
    document.getElementById('catalogStatus').textContent = 'Catalog load failed: ' + err.message;
    grid.innerHTML = '<div style="color:var(--muted); font-size:13px;">Could not load catalog.</div>';
  }
}

async function installShared(id, btn) {
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Installing...';
  }
  try {
    const resp = await fetch('/api/skills/install', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id, overwrite: true})
    });
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) { toast(data.error || 'Install failed'); return; }
    toast(`Installed ${data.name} -> ${data.installed_path}`);
    await loadCatalog();
  } catch (err) {
    toast('Install failed: ' + err.message);
  } finally {
    if (btn && btn.isConnected) {
      btn.disabled = false;
      btn.textContent = 'Install to Drive';
    }
  }
}

// Auto-scan on load
scanDrive();
</script>
</body>
</html>
"""
