"""TinCan Mesh OS — Unified Workflow Docs Hub & Interactive Tutorials Window (`#win-docs`).

Exports:
- ``WORKFLOW_DOCS_DIR``: path to ``docs/workflows/``.
- ``list_workflow_docs()``: loads all sorted workflow Markdown guides.
- ``render_docs_window_html() -> str``: Aeonik Celadon & Ink ``#win-docs`` window markup
  with a Docs tab (instant search, rendered guide, Launch Workflow CTA) and an
  Interactive Tutorials tab (4 tracks, step stepper, live ``/api/tutorials/verify``
  checks, and verification receipt drawer).
"""

from __future__ import annotations

import html as _html
import json
import pathlib
import re
from typing import Any, Dict, List

from .tutorials_engine import TUTORIAL_TRACKS

WORKFLOW_DOCS_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parents[1] / "docs" / "workflows"

_TARGET_WINDOW_RE = re.compile(r"^>\s*Target\s+Window:\s*`?([a-zA-Z0-9_-]+)`?", re.IGNORECASE)


def _parse_workflow_markdown(path: pathlib.Path) -> Dict[str, str]:
    slug = path.stem
    content = path.read_text(encoding="utf-8")
    title = slug.replace("-", " ").title()
    target_window = "win-ai-home"
    summary = ""

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# ") and title == slug.replace("-", " ").title():
            title = line[2:].strip()
            continue
        m_win = _TARGET_WINDOW_RE.match(line)
        if m_win:
            target_window = m_win.group(1).strip()
            continue
        if not summary and not line.startswith("#") and not line.startswith(">") and not line.startswith("```"):
            summary = re.sub(r"[`*_\[\]]", "", line)
            if len(summary) > 180:
                summary = summary[:177].rstrip() + "..."

    return {
        "slug": slug,
        "title": title,
        "summary": summary or f"Workflow guide for {title}.",
        "target_window": target_window,
        "content": content,
    }


def list_workflow_docs() -> List[Dict[str, str]]:
    """Load all ``*.md`` workflow guides sorted lexicographically by filename."""
    if not WORKFLOW_DOCS_DIR.is_dir():
        return []
    docs: List[Dict[str, str]] = []
    for md_path in sorted(WORKFLOW_DOCS_DIR.glob("*.md"), key=lambda p: p.name):
        docs.append(_parse_workflow_markdown(md_path))
    return docs


def _docs_css() -> str:
    return r"""      <style id="docsUiCss">
        /* TinCan Docs & Tutorials: Aeonik Celadon & Ink (#ecf1e6 / #f4f8f0 / #ffffff / #111111) */
        #win-docs {
          --dc-bg: #ecf1e6;
          --dc-card: #f4f8f0;
          --dc-paper: #ffffff;
          --dc-ink: #111111;
          --dc-muted: #4a4a4a;
          --dc-faint: #5c5c5c;
          --dc-pos: #107a47;
          --dc-pos-bg: rgba(16, 122, 71, 0.10);
          --dc-err: #8a1c1c;
          --dc-err-bg: rgba(138, 28, 28, 0.09);
          --dc-hair: 1px solid #111111;
          --dc-hair-soft: 1px solid rgba(17, 17, 17, 0.16);
          --dc-font: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          --dc-mono: "JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace;
        }
        #win-docs .hidden { display: none !important; }
        #win-docs .dc-body {
          display: flex;
          flex-direction: column;
          flex: 1 1 auto;
          height: min(720px, calc(100vh - 132px));
          min-height: 380px;
          overflow: hidden;
          padding: 0;
          background: var(--dc-bg);
          color: var(--dc-ink);
          font-family: var(--dc-font);
          font-size: 12px;
        }
        #win-docs[data-resized="true"] .dc-body,
        #win-docs.maximized .dc-body,
        #win-docs.popout-fullscreen .dc-body {
          height: auto;
          max-height: none;
          flex: 1 1 auto;
        }
        #win-docs .dc-topbar {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 8px 12px;
          background: var(--dc-card);
          border-bottom: var(--dc-hair);
          flex: 0 0 auto;
        }
        #win-docs .dc-tabs {
          display: inline-flex;
          border: var(--dc-hair);
          border-radius: 9999px;
          overflow: hidden;
          background: var(--dc-paper);
        }
        #win-docs .dc-tab {
          border: 0;
          background: transparent;
          color: var(--dc-muted);
          padding: 5px 14px;
          font-family: var(--dc-font);
          font-size: 11px;
          font-weight: 600;
          cursor: pointer;
        }
        #win-docs .dc-tab.is-active {
          background: var(--dc-ink);
          color: var(--dc-bg);
        }
        #win-docs .dc-meta-row {
          display: inline-flex;
          align-items: center;
          gap: 8px;
          font-family: var(--dc-mono);
          font-size: 10px;
          color: var(--dc-muted);
        }
        #win-docs .dc-pill {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 3px 9px;
          border: var(--dc-hair-soft);
          border-radius: 9999px;
          background: var(--dc-paper);
          color: var(--dc-ink);
          font-family: var(--dc-mono);
          font-size: 10px;
          font-weight: 600;
        }
        #win-docs .dc-pill--pass {
          border-color: var(--dc-pos);
          background: var(--dc-pos-bg);
          color: var(--dc-pos);
        }
        #win-docs .dc-pill--fail {
          border-color: var(--dc-err);
          background: var(--dc-err-bg);
          color: var(--dc-err);
        }
        #win-docs .dc-btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 5px;
          padding: 5px 12px;
          border: var(--dc-hair);
          border-radius: 9999px;
          background: var(--dc-paper);
          color: var(--dc-ink);
          font-family: var(--dc-font);
          font-size: 11px;
          font-weight: 600;
          cursor: pointer;
          white-space: nowrap;
        }
        #win-docs .dc-btn:hover { background: var(--dc-ink); color: var(--dc-bg); }
        #win-docs .dc-btn:disabled { opacity: 0.48; cursor: not-allowed; }
        #win-docs .dc-btn--solid { background: var(--dc-ink); color: var(--dc-bg); }
        #win-docs .dc-btn--solid:hover { opacity: 0.88; }
        #win-docs .dc-btn--pos { border-color: var(--dc-pos); color: var(--dc-pos); }
        #win-docs .dc-btn--pos:hover { background: var(--dc-pos); color: var(--dc-paper); }
        #win-docs .dc-pane {
          flex: 1 1 auto;
          min-height: 0;
          display: flex;
          overflow: hidden;
        }
        /* Docs Split Layout */
        #win-docs .dc-docs-grid {
          display: grid;
          grid-template-columns: 270px minmax(0, 1fr);
          width: 100%;
          height: 100%;
          min-height: 0;
        }
        #win-docs .dc-sidebar {
          display: flex;
          flex-direction: column;
          min-height: 0;
          background: var(--dc-card);
          border-right: var(--dc-hair);
          padding: 10px;
          gap: 8px;
        }
        #win-docs .dc-search {
          width: 100%;
          padding: 6px 10px;
          border: var(--dc-hair);
          border-radius: 9999px;
          background: var(--dc-paper);
          color: var(--dc-ink);
          font-family: var(--dc-font);
          font-size: 11px;
          outline: none;
        }
        #win-docs .dc-doc-list {
          flex: 1 1 auto;
          overflow-y: auto;
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        #win-docs .dc-doc-item {
          text-align: left;
          padding: 8px 10px;
          border: var(--dc-hair-soft);
          border-radius: 10px;
          background: var(--dc-paper);
          color: var(--dc-ink);
          cursor: pointer;
          display: flex;
          flex-direction: column;
          gap: 3px;
        }
        #win-docs .dc-doc-item:hover { border-color: var(--dc-ink); }
        #win-docs .dc-doc-item.is-active {
          background: var(--dc-ink);
          color: var(--dc-bg);
          border-color: var(--dc-ink);
        }
        #win-docs .dc-doc-item-slug {
          font-family: var(--dc-mono);
          font-size: 9px;
          opacity: 0.72;
        }
        #win-docs .dc-doc-item-title {
          font-size: 11.5px;
          font-weight: 600;
          line-height: 1.3;
        }
        #win-docs .dc-reader {
          display: flex;
          flex-direction: column;
          min-height: 0;
          background: var(--dc-paper);
        }
        #win-docs .dc-reader-head {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 12px 16px;
          background: var(--dc-card);
          border-bottom: var(--dc-hair-soft);
          flex: 0 0 auto;
        }
        #win-docs .dc-reader-title {
          margin: 0;
          font-size: 15px;
          font-weight: 700;
          color: var(--dc-ink);
        }
        #win-docs .dc-reader-sub {
          margin: 2px 0 0;
          font-family: var(--dc-mono);
          font-size: 10px;
          color: var(--dc-muted);
        }
        #win-docs .dc-reader-body {
          flex: 1 1 auto;
          overflow-y: auto;
          padding: 16px 20px 24px;
          line-height: 1.62;
          font-size: 12.5px;
          color: var(--dc-ink);
        }
        #win-docs .dc-reader-body h1 { font-size: 18px; margin: 0 0 10px; }
        #win-docs .dc-reader-body h2 { font-size: 14px; margin: 18px 0 8px; border-bottom: var(--dc-hair-soft); padding-bottom: 4px; }
        #win-docs .dc-reader-body h3 { font-size: 12.5px; margin: 14px 0 6px; }
        #win-docs .dc-reader-body p { margin: 8px 0; }
        #win-docs .dc-reader-body ul, #win-docs .dc-reader-body ol { margin: 8px 0; padding-left: 20px; }
        #win-docs .dc-reader-body li { margin: 4px 0; }
        #win-docs .dc-reader-body code {
          font-family: var(--dc-mono);
          font-size: 11px;
          padding: 1px 5px;
          border-radius: 4px;
          background: var(--dc-bg);
          border: var(--dc-hair-soft);
        }
        #win-docs .dc-reader-body pre {
          margin: 10px 0;
          padding: 10px 12px;
          border-radius: 8px;
          background: var(--dc-bg);
          border: var(--dc-hair-soft);
          overflow-x: auto;
        }
        #win-docs .dc-reader-body pre code { border: 0; padding: 0; background: transparent; }
        #win-docs .dc-reader-body blockquote {
          margin: 8px 0;
          padding: 6px 10px;
          border-left: 3px solid var(--dc-ink);
          background: var(--dc-card);
          font-family: var(--dc-mono);
          font-size: 11px;
        }
        #win-docs .dc-reader-body table {
          width: 100%;
          border-collapse: collapse;
          margin: 10px 0;
          font-size: 11.5px;
        }
        #win-docs .dc-reader-body th, #win-docs .dc-reader-body td {
          text-align: left;
          padding: 6px 8px;
          border: var(--dc-hair-soft);
        }
        #win-docs .dc-reader-body th { background: var(--dc-card); font-weight: 700; }
        /* Tutorials Layout */
        #win-docs .dc-tut-wrap {
          display: grid;
          grid-template-columns: 310px minmax(0, 1fr);
          width: 100%;
          height: 100%;
          min-height: 0;
        }
        #win-docs .dc-track-list {
          display: flex;
          flex-direction: column;
          gap: 8px;
          padding: 10px;
          background: var(--dc-card);
          border-right: var(--dc-hair);
          overflow-y: auto;
        }
        #win-docs .dc-track-card {
          text-align: left;
          padding: 10px 12px;
          border: var(--dc-hair-soft);
          border-radius: 10px;
          background: var(--dc-paper);
          color: var(--dc-ink);
          cursor: pointer;
          display: flex;
          flex-direction: column;
          gap: 5px;
        }
        #win-docs .dc-track-card:hover { border-color: var(--dc-ink); }
        #win-docs .dc-track-card.is-active {
          border-color: var(--dc-ink);
          box-shadow: inset 3px 0 0 var(--dc-ink);
        }
        #win-docs .dc-track-title { font-size: 12px; font-weight: 700; }
        #win-docs .dc-track-summary { font-size: 11px; color: var(--dc-muted); line-height: 1.4; }
        #win-docs .dc-track-foot {
          display: flex;
          align-items: center;
          justify-content: space-between;
          font-family: var(--dc-mono);
          font-size: 10px;
          color: var(--dc-faint);
        }
        #win-docs .dc-stepper-col {
          display: flex;
          flex-direction: column;
          min-height: 0;
          background: var(--dc-paper);
        }
        #win-docs .dc-stepper-head {
          padding: 12px 16px;
          background: var(--dc-card);
          border-bottom: var(--dc-hair-soft);
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
        }
        #win-docs .dc-steps {
          flex: 1 1 auto;
          overflow-y: auto;
          padding: 12px 16px;
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        #win-docs .dc-step-card {
          border: var(--dc-hair-soft);
          border-radius: 10px;
          padding: 11px 13px;
          background: var(--dc-card);
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        #win-docs .dc-step-card.is-passed {
          border-color: var(--dc-pos);
          background: var(--dc-pos-bg);
        }
        #win-docs .dc-step-top {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
        }
        #win-docs .dc-step-title { font-size: 12.5px; font-weight: 700; }
        #win-docs .dc-step-desc { font-size: 11.5px; color: var(--dc-muted); margin: 0; }
        #win-docs .dc-step-hint {
          font-family: var(--dc-mono);
          font-size: 10.5px;
          padding: 5px 8px;
          border-radius: 6px;
          background: var(--dc-paper);
          border: var(--dc-hair-soft);
          color: var(--dc-ink);
        }
        #win-docs .dc-step-actions {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 8px;
          margin-top: 2px;
        }
        #win-docs .dc-receipt {
          flex: 0 0 auto;
          border-top: var(--dc-hair);
          background: var(--dc-bg);
          padding: 10px 14px;
          font-family: var(--dc-mono);
          font-size: 10.5px;
          color: var(--dc-ink);
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        #win-docs .dc-receipt-head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          font-weight: 700;
        }
        @media (max-width: 820px) {
          #win-docs .dc-docs-grid,
          #win-docs .dc-tut-wrap {
            grid-template-columns: 1fr;
          }
          #win-docs .dc-sidebar,
          #win-docs .dc-track-list {
            max-height: 200px;
            border-right: 0;
            border-bottom: var(--dc-hair);
          }
        }
        /* Monochrome Dark Mode */
        html[data-theme="dark"] #win-docs,
        body.tc-dark #win-docs {
          --dc-bg: #0e0e0e;
          --dc-card: #141414;
          --dc-paper: #1a1a1a;
          --dc-ink: #f5f5f5;
          --dc-muted: #a3a3a3;
          --dc-faint: #737373;
          --dc-pos: #d4f5e1;
          --dc-pos-bg: rgba(212, 245, 225, 0.09);
          --dc-err: #f5b8b8;
          --dc-err-bg: rgba(245, 184, 184, 0.10);
          --dc-hair: 1px solid #2e2e2e;
          --dc-hair-soft: 1px solid #262626;
        }
      </style>"""


def _docs_js(initial_docs: List[Dict[str, str]], initial_tracks: List[Dict[str, Any]]) -> str:
    docs_json = json.dumps(initial_docs, ensure_ascii=True).replace("</", "<\\/")
    tracks_json = json.dumps(initial_tracks, ensure_ascii=True).replace("</", "<\\/")
    return f"""      <script id="docsUiScript">
      (function () {{
        if (typeof window === 'undefined' || typeof document === 'undefined') return;

        const el = (id) => document.getElementById(id);
        const state = {{
          tab: 'docs',
          docs: {docs_json},
          activeSlug: '',
          search: '',
          tracks: {tracks_json},
          activeTrackId: '',
          completedMap: {{}},
          completedSteps: 0,
          totalSteps: 0,
        }};

        function getPeerId() {{
          if (typeof window.myPeerId === 'string' && window.myPeerId.trim()) return window.myPeerId.trim();
          try {{
            const stored = typeof localStorage !== 'undefined' ? localStorage.getItem('tincan_peer_id') : '';
            if (stored && stored.trim()) return stored.trim();
          }} catch (e) {{}}
          return 'local-peer';
        }}

        function escHtml(s) {{
          return String(s == null ? '' : s)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
        }}

        function renderInlineMd(line) {{
          let out = escHtml(line);
          out = out.replace(/`([^`]+)`/g, '<code>$1</code>');
          out = out.replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>');
          return out;
        }}

        function renderMarkdownToHtml(md) {{
          const lines = String(md || '').split(/\\r?\\n/);
          const out = [];
          let inCode = false;
          let inUl = false;
          let inOl = false;
          let inTable = false;

          function closeLists() {{
            if (inUl) {{ out.push('</ul>'); inUl = false; }}
            if (inOl) {{ out.push('</ol>'); inOl = false; }}
          }}
          function closeTable() {{
            if (inTable) {{ out.push('</tbody></table>'); inTable = false; }}
          }}

          for (let i = 0; i < lines.length; i += 1) {{
            const raw = lines[i];
            const trimmed = raw.trim();
            if (trimmed.startsWith('```')) {{
              closeLists();
              closeTable();
              if (!inCode) {{
                out.push('<pre><code>');
                inCode = true;
              }} else {{
                out.push('</code></pre>');
                inCode = false;
              }}
              continue;
            }}
            if (inCode) {{
              out.push(escHtml(raw) + '\\n');
              continue;
            }}
            if (!trimmed) {{
              closeLists();
              closeTable();
              continue;
            }}
            if (trimmed.startsWith('|') && trimmed.endsWith('|')) {{
              closeLists();
              const cells = trimmed.slice(1, -1).split('|').map((c) => c.trim());
              const isSep = cells.every((c) => /^:?-{2,}:?$/.test(c));
              if (isSep) continue;
              if (!inTable) {{
                out.push('<table><thead><tr>' + cells.map((c) => '<th>' + renderInlineMd(c) + '</th>').join('') + '</tr></thead><tbody>');
                inTable = true;
              }} else {{
                out.push('<tr>' + cells.map((c) => '<td>' + renderInlineMd(c) + '</td>').join('') + '</tr>');
              }}
              continue;
            }}
            closeTable();
            if (trimmed.startsWith('### ')) {{
              closeLists();
              out.push('<h3>' + renderInlineMd(trimmed.slice(4)) + '</h3>');
            }} else if (trimmed.startsWith('## ')) {{
              closeLists();
              out.push('<h2>' + renderInlineMd(trimmed.slice(3)) + '</h2>');
            }} else if (trimmed.startsWith('# ')) {{
              closeLists();
              out.push('<h1>' + renderInlineMd(trimmed.slice(2)) + '</h1>');
            }} else if (trimmed.startsWith('> ')) {{
              closeLists();
              out.push('<blockquote>' + renderInlineMd(trimmed.slice(2)) + '</blockquote>');
            }} else if (/^[-*]\\s+/.test(trimmed)) {{
              if (inOl) {{ out.push('</ol>'); inOl = false; }}
              if (!inUl) {{ out.push('<ul>'); inUl = true; }}
              out.push('<li>' + renderInlineMd(trimmed.replace(/^[-*]\\s+/, '')) + '</li>');
            }} else if (/^\\d+\\.\\s+/.test(trimmed)) {{
              if (inUl) {{ out.push('</ul>'); inUl = false; }}
              if (!inOl) {{ out.push('<ol>'); inOl = true; }}
              out.push('<li>' + renderInlineMd(trimmed.replace(/^\\d+\\.\\s+/, '')) + '</li>');
            }} else {{
              closeLists();
              out.push('<p>' + renderInlineMd(trimmed) + '</p>');
            }}
          }}
          if (inCode) out.push('</code></pre>');
          closeLists();
          closeTable();
          return out.join('\\n');
        }}

        function launchTargetWindow(winId) {{
          const target = String(winId || '').trim();
          if (!target) return;
          if (target === 'win-artcraft' && typeof window.launchArtCraftWasmApp === 'function') {{
            window.launchArtCraftWasmApp('artcraft');
            return;
          }}
          const node = document.getElementById(target);
          if (node) {{
            if (document.documentElement.classList.contains('zen-boot')) {{
              document.documentElement.classList.remove('zen-boot');
            }}
            const hidden = node.classList.contains('hidden') || node.style.display === 'none';
            if (hidden && typeof window.toggleWindow === 'function') {{
              window.toggleWindow(target);
            }} else {{
              node.classList.remove('hidden');
              node.style.display = '';
              if (typeof window.focusWindow === 'function') window.focusWindow(target);
            }}
          }}
        }}

        function renderDocList() {{
          const listEl = el('docsSidebarList');
          if (!listEl) return;
          const q = state.search.trim().toLowerCase();
          const filtered = state.docs.filter((d) => {{
            if (!q) return true;
            return (
              String(d.title || '').toLowerCase().includes(q) ||
              String(d.slug || '').toLowerCase().includes(q) ||
              String(d.summary || '').toLowerCase().includes(q) ||
              String(d.content || '').toLowerCase().includes(q)
            );
          }});
          if (!filtered.length) {{
            listEl.innerHTML = '<div class="dc-pill">No matching guides</div>';
            return;
          }}
          if (!filtered.some((d) => d.slug === state.activeSlug)) {{
            state.activeSlug = filtered[0].slug;
          }}
          listEl.innerHTML = filtered.map((d) => {{
            const active = d.slug === state.activeSlug ? ' is-active' : '';
            return (
              '<button type="button" class="dc-doc-item' + active + '" data-doc-slug="' + escHtml(d.slug) + '">' +
              '<span class="dc-doc-item-slug">' + escHtml(d.slug) + '</span>' +
              '<span class="dc-doc-item-title">' + escHtml(d.title) + '</span>' +
              '</button>'
            );
          }}).join('');
          listEl.querySelectorAll('[data-doc-slug]').forEach((btn) => {{
            btn.addEventListener('click', () => {{
              state.activeSlug = btn.getAttribute('data-doc-slug') || '';
              renderDocList();
              renderActiveDoc();
            }});
          }});
          renderActiveDoc();
        }}

        function renderActiveDoc() {{
          const doc = state.docs.find((d) => d.slug === state.activeSlug) || state.docs[0];
          if (!doc) return;
          const titleEl = el('docsReaderTitle');
          const metaEl = el('docsReaderMeta');
          const bodyEl = el('docsReaderContent');
          const launchBtn = el('docsLaunchWorkflowBtn');
          if (titleEl) titleEl.textContent = doc.title || doc.slug;
          if (metaEl) metaEl.textContent = doc.slug + '.md · target #' + (doc.target_window || 'win-ai-home');
          if (bodyEl) bodyEl.innerHTML = renderMarkdownToHtml(doc.content || '');
          if (launchBtn) {{
            launchBtn.setAttribute('data-target-window', doc.target_window || 'win-ai-home');
            launchBtn.textContent = 'Launch Workflow →';
          }}
        }}

        function isStepPassed(trackId, stepId) {{
          const tmap = state.completedMap && state.completedMap[trackId];
          return Boolean(tmap && tmap[stepId] && tmap[stepId].passed);
        }}

        function updateProgressPill() {{
          const total = state.tracks.reduce((acc, t) => acc + (Array.isArray(t.steps) ? t.steps.length : 0), 0);
          let done = 0;
          state.tracks.forEach((t) => {{
            (t.steps || []).forEach((s) => {{
              if (isStepPassed(t.id, s.id)) done += 1;
            }});
          }});
          state.completedSteps = done;
          state.totalSteps = total;
          const pill = el('docsProgressBadge');
          if (pill) pill.textContent = done + ' / ' + total + ' Steps Verified';
        }}

        function renderTracks() {{
          const listEl = el('docsTrackList');
          if (!listEl) return;
          if (!state.activeTrackId && state.tracks.length) {{
            state.activeTrackId = state.tracks[0].id;
          }}
          listEl.innerHTML = state.tracks.map((t) => {{
            const steps = Array.isArray(t.steps) ? t.steps : [];
            const passedCount = steps.filter((s) => isStepPassed(t.id, s.id)).length;
            const active = t.id === state.activeTrackId ? ' is-active' : '';
            return (
              '<button type="button" class="dc-track-card' + active + '" data-track-id="' + escHtml(t.id) + '">' +
              '<span class="dc-track-title">' + escHtml(t.title) + '</span>' +
              '<span class="dc-track-summary">' + escHtml(t.summary || '') + '</span>' +
              '<span class="dc-track-foot"><span>' + escHtml(t.id) + '</span><span>' + passedCount + '/' + steps.length + ' verified</span></span>' +
              '</button>'
            );
          }}).join('');
          listEl.querySelectorAll('[data-track-id]').forEach((btn) => {{
            btn.addEventListener('click', () => {{
              state.activeTrackId = btn.getAttribute('data-track-id') || '';
              renderTracks();
              renderActiveTrackStepper();
            }});
          }});
          renderActiveTrackStepper();
          updateProgressPill();
        }}

        function renderActiveTrackStepper() {{
          const track = state.tracks.find((t) => t.id === state.activeTrackId) || state.tracks[0];
          if (!track) return;
          const headTitle = el('docsTrackTitle');
          const headSub = el('docsTrackSub');
          const stepsEl = el('docsTutorialStepper');
          if (headTitle) headTitle.textContent = track.title;
          if (headSub) headSub.textContent = track.id + ' · ' + (track.steps || []).length + ' live verification steps';
          if (!stepsEl) return;

          stepsEl.innerHTML = (track.steps || []).map((step, idx) => {{
            const passed = isStepPassed(track.id, step.id);
            const rec = (state.completedMap[track.id] && state.completedMap[track.id][step.id]) || null;
            const badge = passed
              ? '<span class="dc-pill dc-pill--pass">VERIFIED' + (rec && rec.latency_ms != null ? ' · ' + rec.latency_ms + 'ms' : '') + '</span>'
              : '<span class="dc-pill">PENDING</span>';
            return (
              '<div class="dc-step-card' + (passed ? ' is-passed' : '') + '" data-step-id="' + escHtml(step.id) + '">' +
              '<div class="dc-step-top">' +
              '<span class="dc-step-title">' + (idx + 1) + '. ' + escHtml(step.title) + '</span>' +
              badge +
              '</div>' +
              '<p class="dc-step-desc">' + escHtml(step.description || '') + '</p>' +
              '<div class="dc-step-hint">Hint: ' + escHtml(step.action_hint || '') + '</div>' +
              '<div class="dc-step-actions">' +
              '<button type="button" class="dc-btn dc-btn--solid" data-verify-track="' + escHtml(track.id) + '" data-verify-step="' + escHtml(step.id) + '">Run Step Verification</button>' +
              '<button type="button" class="dc-btn" data-open-win="' + escHtml(step.target_window || track.target_window || 'win-ai-home') + '">Open #' + escHtml(step.target_window || track.target_window || 'win-ai-home') + '</button>' +
              '</div>' +
              '</div>'
            );
          }}).join('');

          stepsEl.querySelectorAll('[data-verify-step]').forEach((btn) => {{
            btn.addEventListener('click', () => {{
              const tid = btn.getAttribute('data-verify-track') || '';
              const sid = btn.getAttribute('data-verify-step') || '';
              runStepVerification(tid, sid, btn);
            }});
          }});
          stepsEl.querySelectorAll('[data-open-win]').forEach((btn) => {{
            btn.addEventListener('click', () => {{
              launchTargetWindow(btn.getAttribute('data-open-win') || '');
            }});
          }});
        }}

        function setReceipt(statusLabel, passFlag, detail, meta) {{
          const statusEl = el('docsReceiptStatus');
          const msgEl = el('docsReceiptMsg');
          const metaEl = el('docsReceiptMeta');
          if (statusEl) {{
            statusEl.textContent = statusLabel;
            statusEl.className = 'dc-pill ' + (passFlag === true ? 'dc-pill--pass' : passFlag === false ? 'dc-pill--fail' : '');
          }}
          if (msgEl) msgEl.textContent = detail;
          if (metaEl) metaEl.textContent = meta || '';
        }}

        async function runStepVerification(trackId, stepId, btn) {{
          if (!trackId || !stepId || typeof fetch !== 'function') return;
          if (btn) btn.disabled = true;
          setReceipt('VERIFYING…', null, 'Running live check for ' + trackId + ' / ' + stepId + '…', '');
          try {{
            const resp = await fetch('/api/tutorials/verify', {{
              method: 'POST',
              headers: {{ 'Content-Type': 'application/json' }},
              body: JSON.stringify({{
                peer_id: getPeerId(),
                track_id: trackId,
                step_id: stepId,
              }}),
            }});
            const data = await resp.json();
            if (data && data.passed) {{
              if (!state.completedMap[trackId]) state.completedMap[trackId] = {{}};
              state.completedMap[trackId][stepId] = {{
                passed: true,
                latency_ms: data.latency_ms,
                checked_at: data.checked_at,
                message: data.message,
              }};
              setReceipt(
                'PASSED · ' + (data.latency_ms != null ? data.latency_ms + 'ms' : 'OK'),
                true,
                data.message || 'Verification succeeded.',
                trackId + ' / ' + stepId + (data.checked_at ? ' · ' + data.checked_at : '')
              );
              renderTracks();
            }} else {{
              setReceipt(
                'FAILED',
                false,
                (data && data.message) || 'Verification check did not pass.',
                trackId + ' / ' + stepId
              );
            }}
          }} catch (err) {{
            setReceipt('ERROR', false, 'Request failed: ' + String(err && err.message ? err.message : err), trackId + ' / ' + stepId);
          }} finally {{
            if (btn) btn.disabled = false;
          }}
        }}

        function switchTab(nextTab) {{
          state.tab = nextTab === 'tutorials' ? 'tutorials' : 'docs';
          const docsBtn = el('docsTabDocsBtn');
          const tutBtn = el('docsTabTutorialsBtn');
          const docsPane = el('docsTabDocsPane');
          const tutPane = el('docsTabTutorialsPane');
          if (docsBtn) docsBtn.classList.toggle('is-active', state.tab === 'docs');
          if (tutBtn) tutBtn.classList.toggle('is-active', state.tab === 'tutorials');
          if (docsPane) docsPane.classList.toggle('hidden', state.tab !== 'docs');
          if (tutPane) tutPane.classList.toggle('hidden', state.tab !== 'tutorials');
        }}

        async function hydrateFromApi() {{
          if (typeof fetch !== 'function') return;
          try {{
            const rDocs = await fetch('/api/docs', {{ cache: 'no-store' }});
            if (rDocs.ok) {{
              const d = await rDocs.json();
              if (d && Array.isArray(d.docs) && d.docs.length) {{
                state.docs = d.docs;
                renderDocList();
              }}
            }}
          }} catch (e) {{}}
          try {{
            const rTut = await fetch('/api/tutorials?peer_id=' + encodeURIComponent(getPeerId()), {{ cache: 'no-store' }});
            if (rTut.ok) {{
              const t = await rTut.json();
              if (t && Array.isArray(t.tracks) && t.tracks.length) {{
                state.tracks = t.tracks;
              }}
              if (t && t.progress && t.progress.completed_map) {{
                state.completedMap = t.progress.completed_map;
              }}
              renderTracks();
            }}
          }} catch (e) {{}}
        }}

        function init() {{
          const docsBtn = el('docsTabDocsBtn');
          const tutBtn = el('docsTabTutorialsBtn');
          const searchEl = el('docsSearchInput');
          const launchBtn = el('docsLaunchWorkflowBtn');

          if (docsBtn) docsBtn.addEventListener('click', () => switchTab('docs'));
          if (tutBtn) tutBtn.addEventListener('click', () => switchTab('tutorials'));
          if (searchEl) {{
            searchEl.addEventListener('input', () => {{
              state.search = searchEl.value || '';
              renderDocList();
            }});
          }}
          if (launchBtn) {{
            launchBtn.addEventListener('click', () => {{
              launchTargetWindow(launchBtn.getAttribute('data-target-window') || 'win-ai-home');
            }});
          }}

          renderDocList();
          renderTracks();
          hydrateFromApi();
        }}

        window.TinCanDocsHub = {{
          switchTab,
          openDoc: (slug) => {{
            state.activeSlug = String(slug || '');
            switchTab('docs');
            renderDocList();
          }},
          openTrack: (trackId) => {{
            state.activeTrackId = String(trackId || '');
            switchTab('tutorials');
            renderTracks();
          }},
          runStepVerification,
        }};

        if (document.readyState === 'loading') {{
          document.addEventListener('DOMContentLoaded', init);
        }} else {{
          init();
        }}
      }})();
      </script>"""


def render_docs_window_html() -> str:
    """Render the complete ``#win-docs`` Aeonik Celadon Docs & Interactive Tutorials window."""
    docs = list_workflow_docs()
    tracks = TUTORIAL_TRACKS
    first_doc = docs[0] if docs else {
        "slug": "01-getting-started-cmdk",
        "title": "Getting Started",
        "summary": "TinCan Mesh OS workflow guide.",
        "target_window": "win-ai-home",
        "content": "# TinCan Mesh OS\n",
    }
    first_track = tracks[0] if tracks else {"id": "vfs-localhost-app", "title": "Tutorials", "steps": []}
    total_steps = sum(len(t.get("steps", [])) for t in tracks)

    doc_items_html = "".join(
        f'<button type="button" class="dc-doc-item{" is-active" if i == 0 else ""}" '
        f'data-doc-slug="{_html.escape(d["slug"], quote=True)}">'
        f'<span class="dc-doc-item-slug">{_html.escape(d["slug"])}</span>'
        f'<span class="dc-doc-item-title">{_html.escape(d["title"])}</span>'
        f"</button>"
        for i, d in enumerate(docs)
    )

    track_cards_html = "".join(
        f'<button type="button" class="dc-track-card{" is-active" if i == 0 else ""}" '
        f'data-track-id="{_html.escape(t["id"], quote=True)}">'
        f'<span class="dc-track-title">{_html.escape(t["title"])}</span>'
        f'<span class="dc-track-summary">{_html.escape(t.get("summary", ""))}</span>'
        f'<span class="dc-track-foot"><span>{_html.escape(t["id"])}</span>'
        f'<span>0/{len(t.get("steps", []))} verified</span></span>'
        f"</button>"
        for i, t in enumerate(tracks)
    )

    initial_steps_html = "".join(
        f'<div class="dc-step-card" data-step-id="{_html.escape(s["id"], quote=True)}">'
        f'<div class="dc-step-top">'
        f'<span class="dc-step-title">{idx + 1}. {_html.escape(s["title"])}</span>'
        f'<span class="dc-pill">PENDING</span>'
        f"</div>"
        f'<p class="dc-step-desc">{_html.escape(s["description"])}</p>'
        f'<div class="dc-step-hint">Hint: {_html.escape(s["action_hint"])}</div>'
        f'<div class="dc-step-actions">'
        f'<button type="button" class="dc-btn dc-btn--solid" '
        f'data-verify-track="{_html.escape(first_track["id"], quote=True)}" '
        f'data-verify-step="{_html.escape(s["id"], quote=True)}">Run Step Verification</button>'
        f'<button type="button" class="dc-btn" '
        f'data-open-win="{_html.escape(s["target_window"], quote=True)}">Open #{_html.escape(s["target_window"])}</button>'
        f"</div>"
        f"</div>"
        for idx, s in enumerate(first_track.get("steps", []))
    )

    css_block = _docs_css()
    js_block = _docs_js(docs, tracks)

    return f"""<section id="win-docs" class="mesh-window w-[1080px] max-w-full hidden" data-zen-window="true" data-window-id="win-docs" style="top: 64px; left: 84px; z-index: 41;">
      <!--TC_TITLEBAR {{"id": "win-docs", "title": "Docs & Tutorials", "badge": "WORKFLOWS · LIVE VERIFY"}}-->
{css_block}
      <div class="window-body dc-body aeonik-scope" data-docs-root="true">
        <div class="dc-topbar">
          <div class="dc-tabs" role="tablist" aria-label="Docs and Tutorials Tabs">
            <button id="docsTabDocsBtn" type="button" class="dc-tab is-active" role="tab" aria-selected="true">Docs ({len(docs)})</button>
            <button id="docsTabTutorialsBtn" type="button" class="dc-tab" role="tab" aria-selected="false">Interactive Tutorials ({len(tracks)})</button>
          </div>
          <div class="dc-meta-row">
            <span id="docsProgressBadge" class="dc-pill">0 / {total_steps} Steps Verified</span>
          </div>
        </div>

        <div id="docsTabDocsPane" class="dc-pane" role="tabpanel">
          <div class="dc-docs-grid">
            <aside class="dc-sidebar">
              <input id="docsSearchInput" type="search" class="dc-search" placeholder="Search workflow guides…" aria-label="Search workflow guides">
              <div id="docsSidebarList" class="dc-doc-list">
                {doc_items_html}
              </div>
            </aside>
            <article class="dc-reader">
              <header class="dc-reader-head">
                <div>
                  <h2 id="docsReaderTitle" class="dc-reader-title">{_html.escape(first_doc["title"])}</h2>
                  <p id="docsReaderMeta" class="dc-reader-sub">{_html.escape(first_doc["slug"])}.md · target #{_html.escape(first_doc["target_window"])}</p>
                </div>
                <button id="docsLaunchWorkflowBtn" type="button" class="dc-btn dc-btn--solid" data-target-window="{_html.escape(first_doc["target_window"], quote=True)}">Launch Workflow →</button>
              </header>
              <div id="docsReaderContent" class="dc-reader-body">
                <p>{_html.escape(first_doc["summary"])}</p>
              </div>
            </article>
          </div>
        </div>

        <div id="docsTabTutorialsPane" class="dc-pane hidden" role="tabpanel">
          <div class="dc-tut-wrap">
            <aside id="docsTrackList" class="dc-track-list" aria-label="Tutorial Tracks">
              {track_cards_html}
            </aside>
            <div class="dc-stepper-col">
              <div class="dc-stepper-head">
                <div>
                  <h2 id="docsTrackTitle" class="dc-reader-title">{_html.escape(first_track["title"])}</h2>
                  <p id="docsTrackSub" class="dc-reader-sub">{_html.escape(first_track["id"])} · {len(first_track.get("steps", []))} live verification steps</p>
                </div>
              </div>
              <div id="docsTutorialStepper" class="dc-steps">
                {initial_steps_html}
              </div>
              <div id="docsVerifyReceipt" class="dc-receipt" aria-live="polite">
                <div class="dc-receipt-head">
                  <span>Live Verification Receipt</span>
                  <span id="docsReceiptStatus" class="dc-pill">READY</span>
                </div>
                <div id="docsReceiptMsg">Select any tutorial step and click Run Step Verification to execute a live non-destructive check.</div>
                <div id="docsReceiptMeta"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
{js_block}
    </section>"""
