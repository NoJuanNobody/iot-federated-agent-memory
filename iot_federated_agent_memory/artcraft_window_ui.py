"""TinCan Mesh OS: Plain Edge-to-Edge ArtCraft WASM Browser Window (#win-artcraft).

Moves all 15 ArtCraft creative apps out of Workstation into first-class searchable
TinCan OS apps that open in a clean, minimal, full-bleed WASM browser frame served
from `/wasm/<app>/index.html?host=parent` and wired directly to TinCan's `.space` VFS.
"""

from __future__ import annotations

import json
from typing import Dict, Tuple

# (id, display_name, short_desc, gate_phrase)
ARTCRAFT_APPS: Tuple[Tuple[str, str, str, str], ...] = (
    ("artcraft", "ArtCraft", "2D/3D multi-layer studio & Gaussian splat staging (WASM)", "open ArtCraft"),
    ("cadcraft", "CadCraft", "3D CAD drafting, DXF/DWG & NURBS modeling (WASM)", "open CadCraft"),
    ("deckcraft", "DeckCraft", "Presentation & slide deck studio (WASM)", "open DeckCraft"),
    ("designcraft", "DesignCraft", "Page layout, print & editorial design (WASM)", "open DesignCraft"),
    ("effectcraft", "EffectCraft", "Motion graphics, compositing & visual effects (WASM)", "open EffectCraft"),
    ("figcraft", "FigCraft", "UI/UX interface design & interactive prototyping (WASM)", "open FigCraft"),
    ("filmcraft", "FilmCraft", "Nonlinear video editing & timeline studio (WASM)", "open FilmCraft"),
    ("gridcraft", "GridCraft", "Spreadsheets, formulas & data tables (WASM)", "open GridCraft"),
    ("lightcraft", "LightCraft", "RAW photo cataloging & color grading (WASM)", "open LightCraft"),
    ("pdfcraft", "PdfCraft", "PDF viewer, annotation, forms & redaction (WASM)", "open PdfCraft"),
    ("photocraft", "PhotoCraft", "Raster photo editing, layers & retouching (WASM)", "open PhotoCraft"),
    ("scriptcraft", "ScriptCraft", "Screenplay & Fountain script editor (WASM)", "open ScriptCraft"),
    ("soundcraft", "SoundCraft", "Digital audio workstation, stems & mixing (WASM)", "open SoundCraft"),
    ("vectorcraft", "VectorCraft", "Vector illustration, paths & SVG design (WASM)", "open VectorCraft"),
    ("wordcraft", "WordCraft", "Rich document & word processor (WASM)", "open WordCraft"),
)

ARTCRAFT_APP_IDS: Tuple[str, ...] = tuple(a[0] for a in ARTCRAFT_APPS)
ARTCRAFT_ROUTES: Tuple[str, ...] = tuple(f"/{a[0]}" for a in ARTCRAFT_APPS)
ARTCRAFT_APP_META: Dict[str, Dict[str, str]] = {
    app_id: {"id": app_id, "name": name, "desc": desc, "gate": gate}
    for app_id, name, desc, gate in ARTCRAFT_APPS
}


def render_artcraft_window_html() -> str:
    """Return the plain, edge-to-edge #win-artcraft WASM browser window markup + VFS controller JS."""
    meta_json = json.dumps(ARTCRAFT_APP_META, ensure_ascii=True).replace("</", "<\\/")
    return f"""    <!-- ===================================================================== -->
    <!-- ArtCraft WASM App Browser Window (#win-artcraft — Plain Full-Bleed)    -->
    <!-- ===================================================================== -->
    <div id="win-artcraft" class="mesh-window hidden w-[1120px] max-w-[96vw]" data-zen-window="true" data-window-id="win-artcraft" style="top: 44px; left: 48px; z-index: 32; display: none;">
      <!--TC_TITLEBAR {{"id": "win-artcraft", "title": "ArtCraft", "meta_html": "<span id=\\"artcraftStatusPill\\" class=\\"font-mono text-[10px]\\">READY</span>", "extra_controls_html": "<select id=\\"artcraftVfsSelect\\" class=\\"tc-ctl\\" style=\\"max-width:190px;\\" title=\\"Open a file from your TinCan .space VFS\\" aria-label=\\"Open file from .space VFS\\" onchange=\\"openVfsFileInArtCraft(this.value)\\"><option value=\\"\\">.space VFS…</option></select><button type=\\"button\\" class=\\"tc-ctl\\" onclick=\\"reloadArtCraftWasmApp()\\" title=\\"Reload WASM app\\">Reload</button><a id=\\"artcraftExtLink\\" href=\\"/wasm/artcraft/index.html?host=parent\\" target=\\"_blank\\" rel=\\"noopener\\" class=\\"tc-ctl\\" title=\\"Open in new browser tab\\">Open ↗</a>"}}-->
      <div class="window-body p-0 bg-black" style="display: flex; flex-direction: column; height: min(760px, calc(100vh - 104px)); overflow: hidden;">
        <iframe id="artcraftWasmFrame" src="about:blank" title="ArtCraft WASM App" class="w-full h-full border-0 bg-black" style="flex: 1 1 auto; width: 100%; height: 100%; border: 0;" allow="clipboard-read; clipboard-write; fullscreen; microphone; camera"></iframe>
      </div>
    </div>
    <script>
      (function () {{
        const ARTCRAFT_META = {meta_json};
        let activeArtcraftApp = 'artcraft';

        async function refreshArtCraftVfsList() {{
          const sel = document.getElementById('artcraftVfsSelect');
          if (!sel || typeof fetch !== 'function') return;
          const scope = (typeof currentSpaceScope !== 'undefined' && currentSpaceScope) || 'user';
          const owner = (typeof currentSpaceOwner !== 'undefined' && currentSpaceOwner) || (typeof myPeerId !== 'undefined' && myPeerId) || 'default';
          try {{
            const r = await fetch('/api/space/ls?scope=' + encodeURIComponent(scope) + '&owner_id=' + encodeURIComponent(owner), {{ cache: 'no-store' }});
            if (!r.ok) return;
            const d = await r.json();
            const files = Array.isArray(d && d.files) ? d.files : [];
            const opts = ['<option value="">.space VFS (' + files.length + ')</option>'];
            files.forEach((f) => {{
              const p = String((f && f.path) || f || '');
              if (p) opts.push('<option value="' + p.replace(/"/g, '&quot;') + '">' + p.replace(/</g, '&lt;') + '</option>');
            }});
            sel.innerHTML = opts.join('');
          }} catch (e) {{}}
        }}

        window.openVfsFileInArtCraft = async function openVfsFileInArtCraft(filePath) {{
          if (!filePath) return;
          const scope = (typeof currentSpaceScope !== 'undefined' && currentSpaceScope) || 'user';
          const owner = (typeof currentSpaceOwner !== 'undefined' && currentSpaceOwner) || (typeof myPeerId !== 'undefined' && myPeerId) || 'default';
          const statusPill = document.getElementById('artcraftStatusPill');
          const frame = document.getElementById('artcraftWasmFrame');
          if (typeof currentSpaceFile !== 'undefined') currentSpaceFile = filePath;
          try {{
            const r = await fetch('/api/space/file?scope=' + encodeURIComponent(scope) + '&owner_id=' + encodeURIComponent(owner) + '&path=' + encodeURIComponent(filePath), {{ cache: 'no-store' }});
            if (!r.ok) return;
            const d = await r.json();
            if (frame && frame.contentWindow) {{
              frame.contentWindow.postMessage({{
                type: activeArtcraftApp + ':open',
                name: filePath.split('/').pop(),
                path: filePath,
                content: d.content != null ? d.content : '',
                is_base64: Boolean(d.is_base64),
                format: (filePath.split('.').pop() || '').toLowerCase()
              }}, '*');
              if (statusPill) statusPill.textContent = 'VFS: ' + filePath.split('/').pop();
            }}
          }} catch (e) {{}}
        }};

        window.launchArtCraftWasmApp = function launchArtCraftWasmApp(appId) {{
          const clean = String(appId || activeArtcraftApp || 'artcraft').trim().toLowerCase().replace(/^win-/, '').replace(/^artcraft-/, '');
          const meta = ARTCRAFT_META[clean] || ARTCRAFT_META.artcraft;
          activeArtcraftApp = meta.id;

          const win = document.getElementById('win-artcraft');
          const frame = document.getElementById('artcraftWasmFrame');
          const statusPill = document.getElementById('artcraftStatusPill');
          const extLink = document.getElementById('artcraftExtLink');

          if (win) {{
            if (typeof document !== 'undefined' && document.documentElement.classList.contains('zen-boot')) {{
              document.documentElement.classList.remove('zen-boot');
            }}
            const titleEl = win.querySelector('.tc-title, .tc-titlebar-title');
            if (titleEl) titleEl.textContent = meta.name;
            const isHidden = win.classList.contains('hidden') || win.style.display === 'none';
            if (isHidden && typeof toggleWindow === 'function') {{
              toggleWindow('win-artcraft');
            }} else {{
              win.classList.remove('hidden', 'minimized');
              win.style.display = 'flex';
              if (typeof bringToFront === 'function') bringToFront(win);
            }}
          }}

          const appUrl = '/wasm/' + encodeURIComponent(meta.id) + '/index.html?host=parent';
          if (extLink) extLink.href = appUrl;
          if (statusPill) statusPill.textContent = 'LOADING WASM';
          if (frame) frame.src = appUrl;
          refreshArtCraftVfsList();
        }};

        window.reloadArtCraftWasmApp = function reloadArtCraftWasmApp() {{
          window.launchArtCraftWasmApp(activeArtcraftApp);
        }};

        if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {{
          window.addEventListener('tincan:space-changed', refreshArtCraftVfsList);
        }}
      }})();
    </script>"""
