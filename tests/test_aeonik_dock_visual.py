"""QA & Visual Verification suite for the Aeonik Apple Dock & Zen Shell (Issue #33).

Covers:
  1. Fast static HTML/CSS/JS checks:
     - Classic `#meshOsDock` contains zero legacy `bg-slate-`, `bg-indigo-`, or `bg-cyan-` classes.
     - Embedded `<script>` blocks in `zen_shell.py` pass `node --check`.
  2. Live headless Chromium verification (via `playwright.sync_api` when available,
     falling back to Node `playwright` + cached Chromium if installed, skipping only
     when neither Playwright nor Chromium is available):
     - Zero console errors and zero uncaught page errors across load and interactions.
     - Zero overlap between `#zenCaption` and `#zenDockShell` / `#zenDockTrigger` in
       both dock-open (`body.zen-dock-open`) and dock-hidden states across Desktop
       (1440x900), Laptop (1280x800), Tablet (768x1024), and Mobile (375x812).
     - Zero overlap between `#zenTopControls` and `#zenMark`, and between `#zenFrame`
       and top chrome (`#zenTopControls`, `#zenMark`) on Desktop/Laptop.
     - Apple Dock Genie hide/show interactions: `#zenDockTrigger` click + `aria-expanded`,
       scroll wheel Genie-hide, bottom-edge mouse Genie-show, and `window.TinCanZen` API.
     - Aeonik Celadon & Ink Light Mode and Sumi & Washi Dark Mode tokens.
     - Visual verification screenshots saved to the coordinator screenshots directory.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import pytest

import server
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from iot_federated_agent_memory.zen_shell import ZEN_BODY, ZEN_HEAD


SCREENSHOT_DIR = Path(
    "/Users/alejandrolondono/.gemini/antigravity-cli/brain/"
    "f92a36b0-a49b-47f2-9438-b10e0c89042d/screenshots"
)

VIEWPORTS = [
    ("desktop", 1440, 900),
    ("laptop", 1280, 800),
    ("tablet", 768, 1024),
    ("mobile", 375, 812),
]

_DESKTOP_LABELS = {"desktop", "laptop"}

_EXTERNAL_CDN_RE = re.compile(
    r"^https://(cdn\.tailwindcss\.com|esm\.sh|cdn\.jsdelivr\.net|unpkg\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)/"
)


# ---------------------------------------------------------------------------
# Geometry, color, and static HTML/JS helpers
# ---------------------------------------------------------------------------


def rects_overlap(
    a: dict[str, Any] | None,
    b: dict[str, Any] | None,
    pad: float = 2.0,
) -> bool:
    """Return True if two visible DOMRect dicts intersect (with `pad` px margin)."""
    if not a or not b:
        return False
    if a.get("visible") is False or b.get("visible") is False:
        return False
    if float(a.get("width", 0)) <= 0 or float(a.get("height", 0)) <= 0:
        return False
    if float(b.get("width", 0)) <= 0 or float(b.get("height", 0)) <= 0:
        return False
    return not (
        float(a["right"]) + pad <= float(b["left"])
        or float(b["right"]) + pad <= float(a["left"])
        or float(a["bottom"]) + pad <= float(b["top"])
        or float(b["bottom"]) + pad <= float(a["top"])
    )


def _parse_rgba(css_color: str) -> tuple[int, int, int, float]:
    """Parse a computed CSS `rgb(...)` or `rgba(...)` string into (r, g, b, a)."""
    match = re.match(
        r"rgba?\(\s*(\d+(?:\.\d+)?)\s*[,\s]\s*(\d+(?:\.\d+)?)\s*[,\s]\s*(\d+(?:\.\d+)?)"
        r"(?:\s*[,/]\s*(\d+(?:\.\d+)?))?\s*\)",
        (css_color or "").strip(),
    )
    if not match:
        return (0, 0, 0, 0.0)
    r = int(round(float(match.group(1))))
    g = int(round(float(match.group(2))))
    b = int(round(float(match.group(3))))
    a = float(match.group(4)) if match.group(4) is not None else 1.0
    return (r, g, b, a)


def _luminance(css_color: str) -> float:
    """Return perceptual 0..255 luminance of a computed CSS RGB(A) color."""
    r, g, b, _ = _parse_rgba(css_color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _extract_mesh_os_dock(html_text: str) -> str:
    """Return the `<footer id="meshOsDock">...</footer>` slice from MESH_OS_HTML_UI."""
    start = html_text.index('<footer id="meshOsDock"')
    end = html_text.index("</footer>", start) + len("</footer>")
    return html_text[start:end]


def _extract_script_blocks(html_text: str) -> list[str]:
    """Extract all inline `<script>...</script>` bodies from an HTML fragment."""
    return [
        m.group(1)
        for m in re.finditer(
            r"<script(?:\s[^>]*)?>(.*?)</script>",
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if m.group(1).strip()
    ]


# ---------------------------------------------------------------------------
# Ephemeral local server fixture (no hardcoded ports)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def live_server_url() -> Iterator[str]:
    """Boot an ephemeral ThreadingHTTPServer on port 0 and tear down cleanly."""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address
    try:
        yield f"http://{host}:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------------------------------------------------------------------------
# Playwright Discovery (playwright.sync_api primary, Node playwright fallback)
# ---------------------------------------------------------------------------


def _find_cached_chromium_executable() -> str | None:
    cache_roots = [
        Path.home() / "Library" / "Caches" / "ms-playwright",
        Path.home() / ".cache" / "ms-playwright",
    ]
    for root in cache_roots:
        if not root.is_dir():
            continue
        for pattern in (
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
            "chromium_headless_shell-*/chrome-linux/headless_shell",
            "chromium-*/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
            "chromium-*/chrome-linux/chrome",
        ):
            matches = sorted(root.glob(pattern), reverse=True)
            for match in matches:
                if match.is_file() and os.access(match, os.X_OK):
                    return str(match)
    return None


def _discover_node_playwright() -> tuple[str | None, str | None]:
    node_bin = shutil.which("node")
    if not node_bin:
        return None, None

    candidates: list[str] = []
    for env_key in ("TINCAN_PLAYWRIGHT_NODE_PATH", "NODE_PATH"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            candidates.extend(p for p in raw.split(os.pathsep) if p)

    cli_nm = Path.home() / ".local" / "lib" / "node_modules" / "@playwright" / "cli" / "node_modules"
    if cli_nm.is_dir():
        candidates.append(str(cli_nm))

    npx_root = Path.home() / ".npm" / "_npx"
    if npx_root.is_dir():
        for nm in sorted(npx_root.glob("*/node_modules")):
            if str(nm) not in candidates:
                candidates.append(str(nm))

    candidates.append("")
    seen: set[str] = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        if cand and not Path(cand).exists():
            continue
        env = os.environ.copy()
        if cand:
            env["NODE_PATH"] = cand
        try:
            proc = subprocess.run(
                [node_bin, "-e", "require.resolve('playwright')"],
                env=env,
                capture_output=True,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0:
                return node_bin, cand
        except Exception:
            continue
    return node_bin, None


_HAS_PY_PLAYWRIGHT = False
try:
    from playwright.sync_api import sync_playwright  # type: ignore

    _HAS_PY_PLAYWRIGHT = True
except Exception:
    sync_playwright = None  # type: ignore[assignment]
    _HAS_PY_PLAYWRIGHT = False

_NODE_BIN, _PW_NODE_PATH = _discover_node_playwright()
_CACHED_CHROMIUM_EXE = _find_cached_chromium_executable()
_BROWSER_AVAILABLE = _HAS_PY_PLAYWRIGHT or bool(_NODE_BIN and _PW_NODE_PATH is not None)

requires_playwright_browser = pytest.mark.skipif(
    not _BROWSER_AVAILABLE,
    reason="Playwright/Chromium is unavailable (neither playwright.sync_api nor Node playwright found)",
)


# ---------------------------------------------------------------------------
# Shared DOM measurement JS snippets (used by both sync_api and Node runners)
# ---------------------------------------------------------------------------

_ENSURE_CAPTION_JS = r"""
() => {
  const title = document.getElementById('zenTitle');
  const meta = document.getElementById('zenMeta');
  if (title && !title.textContent.trim()) {
    title.textContent = 'Aeonik Celadon Zen Sanctuary — Featured Clip';
  }
  if (meta && !meta.textContent.trim()) {
    meta.textContent = '1 / 4 · Relay TV · @tincan';
  }
}
"""

_MEASURE_RECTS_JS = r"""
() => {
  const ids = [
    'zenCaption',
    'zenDockShell',
    'zenDockTrigger',
    'zenTopControls',
    'zenMark',
    'zenFrame',
  ];
  const out = {};
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  for (const id of ids) {
    const el = document.getElementById(id);
    if (!el) {
      out[id] = null;
      continue;
    }
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);
    const opacity = parseFloat(cs.opacity || '1');
    const inViewport = r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;
    const visible = (
      cs.display !== 'none' &&
      cs.visibility !== 'hidden' &&
      opacity > 0.05 &&
      r.width > 0 &&
      r.height > 0 &&
      inViewport
    );
    out[id] = {
      left: r.left,
      top: r.top,
      right: r.right,
      bottom: r.bottom,
      width: r.width,
      height: r.height,
      opacity,
      display: cs.display,
      visibility: cs.visibility,
      visible,
    };
  }
  return {
    viewport: { width: vw, height: vh },
    dockOpen: document.body.classList.contains('zen-dock-open'),
    theme: document.documentElement.getAttribute('data-theme') || 'light',
    rects: out,
  };
}
"""

_INSPECT_TOKENS_JS = r"""
() => {
  const dock = document.getElementById('zenDockShell');
  const stage = document.getElementById('zenStage');
  const quickBtns = Array.from(document.querySelectorAll('#zenQuick button'));
  const firstBtn = quickBtns[0] || null;
  const dockCs = dock ? window.getComputedStyle(dock) : null;
  const bodyCs = window.getComputedStyle(document.body);
  const stageCs = stage ? window.getComputedStyle(stage) : null;
  const btnCs = firstBtn ? window.getComputedStyle(firstBtn) : null;
  return {
    dataTheme: document.documentElement.getAttribute('data-theme'),
    bodyDarkClass: document.body.classList.contains('tc-dark'),
    dockOpen: document.body.classList.contains('zen-dock-open'),
    dockBg: dockCs ? dockCs.backgroundColor : null,
    dockColor: dockCs ? dockCs.color : null,
    dockBorder: dockCs ? dockCs.borderColor : null,
    bodyBg: bodyCs.backgroundColor,
    bodyColor: bodyCs.color,
    stageBg: stageCs ? stageCs.backgroundColor : null,
    quickBtnCount: quickBtns.length,
    quickBtnBg: btnCs ? btnCs.backgroundColor : null,
    quickBtnColor: btnCs ? btnCs.color : null,
    quickBtnFont: btnCs ? btnCs.fontFamily : null,
    quickBtnBorderRadius: btnCs ? btnCs.borderRadius : null,
    hasThemeToggleBtn: !!document.getElementById('zenThemeToggleBtn'),
  };
}
"""


# ---------------------------------------------------------------------------
# Node Playwright fallback runner
# ---------------------------------------------------------------------------

_NODE_RUNNER_SCRIPT = r"""
const { chromium } = require('playwright');
const payload = JSON.parse(process.env.TINCAN_QA_PAYLOAD || '{}');

const ENSURE_CAPTION = __ENSURE_CAPTION_JS__;
const MEASURE_RECTS = __MEASURE_RECTS_JS__;
const INSPECT_TOKENS = __INSPECT_TOKENS_JS__;

(async () => {
  const launchOpts = {
    headless: true,
    args: ['--disable-gpu-sandbox', '--no-sandbox'],
  };
  if (payload.executablePath) {
    launchOpts.executablePath = payload.executablePath;
  }
  const browser = await chromium.launch(launchOpts);
  const consoleErrors = [];
  const pageErrors = [];
  try {
    const context = await browser.newContext({
      viewport: { width: payload.width, height: payload.height },
      colorScheme: 'light',
      deviceScaleFactor: 2,
    });
    const page = await context.newPage();

    await page.route(
      /^https:\/\/(cdn\.tailwindcss\.com|esm\.sh|cdn\.jsdelivr\.net|unpkg\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)\//,
      (route) => {
        const u = route.request().url();
        if (u.includes('cdn.tailwindcss.com')) {
          return route.fulfill({
            status: 200,
            contentType: 'application/javascript',
            body: 'window.tailwind = window.tailwind || {};',
          });
        }
        if (u.includes('fonts.googleapis.com')) {
          return route.fulfill({ status: 200, contentType: 'text/css', body: '' });
        }
        return route.fulfill({ status: 200, contentType: 'application/javascript', body: 'export default {};' });
      }
    );

    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => {
      pageErrors.push(String(err && err.stack ? err.stack : err));
    });

    await page.goto(payload.url, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForTimeout(450);

    let result = {};
    if (payload.scenario === 'layout') {
      await page.evaluate(ENSURE_CAPTION);
      await page.evaluate(() => {
        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
          window.TinCanZen.setDockOpen(true);
        }
      });
      await page.waitForTimeout(550);
      const openState = await page.evaluate(MEASURE_RECTS);
      if (payload.screenshots && payload.screenshots.open) {
        await page.screenshot({ path: payload.screenshots.open, fullPage: false });
      }

      await page.evaluate(() => {
        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
          window.TinCanZen.setDockOpen(false);
        }
      });
      await page.waitForTimeout(550);
      const hiddenState = await page.evaluate(MEASURE_RECTS);
      if (payload.screenshots && payload.screenshots.hidden) {
        await page.screenshot({ path: payload.screenshots.hidden, fullPage: false });
      }
      result = { openState, hiddenState };
    } else if (payload.scenario === 'interactions') {
      const apiInfo = await page.evaluate(() => ({
        hasZen: !!window.TinCanZen,
        hasToggleDock: !!(window.TinCanZen && typeof window.TinCanZen.toggleDock === 'function'),
        hasSetDockOpen: !!(window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function'),
        hasTrigger: !!document.getElementById('zenDockTrigger'),
        hasShell: !!document.getElementById('zenDockShell'),
      }));

      // Ensure open first via API
      await page.evaluate(() => window.TinCanZen && window.TinCanZen.setDockOpen(true));
      await page.waitForTimeout(450);
      const beforeClick = await page.evaluate(() => {
        const trig = document.getElementById('zenDockTrigger');
        return {
          dockOpen: document.body.classList.contains('zen-dock-open'),
          ariaExpanded: trig ? trig.getAttribute('aria-expanded') : null,
        };
      });

      // Click #zenDockTrigger -> Genie hide
      await page.locator('#zenDockTrigger').click();
      await page.waitForTimeout(450);
      const afterFirstClick = await page.evaluate(() => {
        const trig = document.getElementById('zenDockTrigger');
        return {
          dockOpen: document.body.classList.contains('zen-dock-open'),
          ariaExpanded: trig ? trig.getAttribute('aria-expanded') : null,
        };
      });

      // Click #zenDockTrigger again -> Genie show
      await page.locator('#zenDockTrigger').click();
      await page.waitForTimeout(450);
      const afterSecondClick = await page.evaluate(() => {
        const trig = document.getElementById('zenDockTrigger');
        return {
          dockOpen: document.body.classList.contains('zen-dock-open'),
          ariaExpanded: trig ? trig.getAttribute('aria-expanded') : null,
        };
      });

      // Move pointer away from bottom edge, then wheel down -> Genie hide
      await page.mouse.move(Math.floor(payload.width / 2), Math.floor(payload.height / 2));
      await page.waitForTimeout(100);
      await page.mouse.wheel(0, 120);
      await page.waitForTimeout(450);
      const afterWheel = await page.evaluate(() => ({
        dockOpen: document.body.classList.contains('zen-dock-open'),
      }));

      // Move pointer to bottom edge (y = viewport_height - 8) -> Genie show
      await page.mouse.move(Math.floor(payload.width / 2), payload.height - 8);
      await page.waitForTimeout(450);
      const afterBottomEdge = await page.evaluate(() => ({
        dockOpen: document.body.classList.contains('zen-dock-open'),
      }));

      // Programmatic toggleDock / setDockOpen checks
      const apiTransitions = await page.evaluate(() => {
        window.TinCanZen.setDockOpen(false);
        const afterSetFalse = document.body.classList.contains('zen-dock-open');
        window.TinCanZen.setDockOpen(true);
        const afterSetTrue = document.body.classList.contains('zen-dock-open');
        window.TinCanZen.toggleDock();
        const afterToggle1 = document.body.classList.contains('zen-dock-open');
        window.TinCanZen.toggleDock();
        const afterToggle2 = document.body.classList.contains('zen-dock-open');
        return { afterSetFalse, afterSetTrue, afterToggle1, afterToggle2 };
      });

      result = {
        apiInfo,
        beforeClick,
        afterFirstClick,
        afterSecondClick,
        afterWheel,
        afterBottomEdge,
        apiTransitions,
      };
    } else if (payload.scenario === 'theme') {
      await page.evaluate(ENSURE_CAPTION);
      await page.evaluate(() => {
        if (window.TinCanTheme && typeof window.TinCanTheme.set === 'function') {
          window.TinCanTheme.set('light');
        }
        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
          window.TinCanZen.setDockOpen(true);
        }
      });
      await page.waitForTimeout(500);
      const lightTokens = await page.evaluate(INSPECT_TOKENS);

      await page.evaluate(() => {
        if (window.TinCanTheme && typeof window.TinCanTheme.set === 'function') {
          window.TinCanTheme.set('dark');
        } else {
          const btn = document.getElementById('zenThemeToggleBtn');
          if (btn) btn.click();
        }
        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
          window.TinCanZen.setDockOpen(true);
        }
      });
      await page.waitForTimeout(550);
      const darkTokens = await page.evaluate(INSPECT_TOKENS);
      if (payload.screenshots && payload.screenshots.dark_open) {
        await page.screenshot({ path: payload.screenshots.dark_open, fullPage: false });
      }
      result = { lightTokens, darkTokens };
    }

    process.stdout.write(
      '__QA_RESULT__' + JSON.stringify({ result, consoleErrors, pageErrors }) + '\n'
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  process.stderr.write(String(err && err.stack ? err.stack : err) + '\n');
  process.exit(1);
});
"""


def _run_via_py_playwright(
    scenario: str,
    url: str,
    width: int,
    height: int,
    screenshots: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a QA scenario directly via `playwright.sync_api.sync_playwright`."""
    assert sync_playwright is not None
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {
            "headless": True,
            "args": ["--disable-gpu-sandbox", "--no-sandbox"],
        }
        if _CACHED_CHROMIUM_EXE:
            launch_kwargs["executable_path"] = _CACHED_CHROMIUM_EXE
        try:
            browser = p.chromium.launch(**launch_kwargs)
        except Exception as exc:
            pytest.skip(f"Chromium failed to launch via playwright.sync_api: {exc}")

        try:
            context = browser.new_context(
                viewport={"width": width, "height": height},
                color_scheme="light",
                device_scale_factor=2,
            )
            page = context.new_page()

            def _handle_cdn(route: Any) -> None:
                req_url = route.request.url
                if "cdn.tailwindcss.com" in req_url:
                    route.fulfill(
                        status=200,
                        content_type="application/javascript",
                        body="window.tailwind = window.tailwind || {};",
                    )
                elif "fonts.googleapis.com" in req_url:
                    route.fulfill(status=200, content_type="text/css", body="")
                else:
                    route.fulfill(
                        status=200,
                        content_type="application/javascript",
                        body="export default {};",
                    )

            page.route(_EXTERNAL_CDN_RE, _handle_cdn)
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(450)

            result: dict[str, Any] = {}
            if scenario == "layout":
                page.evaluate(_ENSURE_CAPTION_JS)
                page.evaluate(
                    "() => window.TinCanZen && window.TinCanZen.setDockOpen && window.TinCanZen.setDockOpen(true)"
                )
                page.wait_for_timeout(550)
                open_state = page.evaluate(_MEASURE_RECTS_JS)
                if screenshots and screenshots.get("open"):
                    page.screenshot(path=screenshots["open"], full_page=False)

                page.evaluate(
                    "() => window.TinCanZen && window.TinCanZen.setDockOpen && window.TinCanZen.setDockOpen(false)"
                )
                page.wait_for_timeout(550)
                hidden_state = page.evaluate(_MEASURE_RECTS_JS)
                if screenshots and screenshots.get("hidden"):
                    page.screenshot(path=screenshots["hidden"], full_page=False)

                result = {"openState": open_state, "hiddenState": hidden_state}

            elif scenario == "interactions":
                api_info = page.evaluate(
                    """() => ({
                        hasZen: !!window.TinCanZen,
                        hasToggleDock: !!(window.TinCanZen && typeof window.TinCanZen.toggleDock === 'function'),
                        hasSetDockOpen: !!(window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function'),
                        hasTrigger: !!document.getElementById('zenDockTrigger'),
                        hasShell: !!document.getElementById('zenDockShell'),
                    })"""
                )
                page.evaluate("() => window.TinCanZen && window.TinCanZen.setDockOpen(true)")
                page.wait_for_timeout(450)
                read_trigger = """() => {
                    const trig = document.getElementById('zenDockTrigger');
                    return {
                        dockOpen: document.body.classList.contains('zen-dock-open'),
                        ariaExpanded: trig ? trig.getAttribute('aria-expanded') : null,
                    };
                }"""
                before_click = page.evaluate(read_trigger)

                page.locator("#zenDockTrigger").click()
                page.wait_for_timeout(450)
                after_first_click = page.evaluate(read_trigger)

                page.locator("#zenDockTrigger").click()
                page.wait_for_timeout(450)
                after_second_click = page.evaluate(read_trigger)

                page.mouse.move(width // 2, height // 2)
                page.wait_for_timeout(100)
                page.mouse.wheel(0, 120)
                page.wait_for_timeout(450)
                after_wheel = page.evaluate(
                    "() => ({ dockOpen: document.body.classList.contains('zen-dock-open') })"
                )

                page.mouse.move(width // 2, height - 8)
                page.wait_for_timeout(450)
                after_bottom_edge = page.evaluate(
                    "() => ({ dockOpen: document.body.classList.contains('zen-dock-open') })"
                )

                api_transitions = page.evaluate(
                    """() => {
                        window.TinCanZen.setDockOpen(false);
                        const afterSetFalse = document.body.classList.contains('zen-dock-open');
                        window.TinCanZen.setDockOpen(true);
                        const afterSetTrue = document.body.classList.contains('zen-dock-open');
                        window.TinCanZen.toggleDock();
                        const afterToggle1 = document.body.classList.contains('zen-dock-open');
                        window.TinCanZen.toggleDock();
                        const afterToggle2 = document.body.classList.contains('zen-dock-open');
                        return { afterSetFalse, afterSetTrue, afterToggle1, afterToggle2 };
                    }"""
                )
                result = {
                    "apiInfo": api_info,
                    "beforeClick": before_click,
                    "afterFirstClick": after_first_click,
                    "afterSecondClick": after_second_click,
                    "afterWheel": after_wheel,
                    "afterBottomEdge": after_bottom_edge,
                    "apiTransitions": api_transitions,
                }

            elif scenario == "theme":
                page.evaluate(_ENSURE_CAPTION_JS)
                page.evaluate(
                    """() => {
                        if (window.TinCanTheme && typeof window.TinCanTheme.set === 'function') {
                            window.TinCanTheme.set('light');
                        }
                        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
                            window.TinCanZen.setDockOpen(true);
                        }
                    }"""
                )
                page.wait_for_timeout(500)
                light_tokens = page.evaluate(_INSPECT_TOKENS_JS)

                page.evaluate(
                    """() => {
                        if (window.TinCanTheme && typeof window.TinCanTheme.set === 'function') {
                            window.TinCanTheme.set('dark');
                        } else {
                            const btn = document.getElementById('zenThemeToggleBtn');
                            if (btn) btn.click();
                        }
                        if (window.TinCanZen && typeof window.TinCanZen.setDockOpen === 'function') {
                            window.TinCanZen.setDockOpen(true);
                        }
                    }"""
                )
                page.wait_for_timeout(550)
                dark_tokens = page.evaluate(_INSPECT_TOKENS_JS)
                if screenshots and screenshots.get("dark_open"):
                    page.screenshot(path=screenshots["dark_open"], full_page=False)
                result = {"lightTokens": light_tokens, "darkTokens": dark_tokens}

            return {
                "result": result,
                "consoleErrors": console_errors,
                "pageErrors": page_errors,
            }
        finally:
            browser.close()


def _run_via_node_playwright(
    scenario: str,
    url: str,
    width: int,
    height: int,
    screenshots: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Fallback runner using Node `playwright` + cached Chromium."""
    if not _NODE_BIN or _PW_NODE_PATH is None:
        pytest.skip("Node playwright unavailable")

    payload: dict[str, Any] = {
        "scenario": scenario,
        "url": url,
        "width": width,
        "height": height,
        "screenshots": screenshots or {},
    }
    if _CACHED_CHROMIUM_EXE:
        payload["executablePath"] = _CACHED_CHROMIUM_EXE

    script = (
        _NODE_RUNNER_SCRIPT.replace("__ENSURE_CAPTION_JS__", _ENSURE_CAPTION_JS.strip())
        .replace("__MEASURE_RECTS_JS__", _MEASURE_RECTS_JS.strip())
        .replace("__INSPECT_TOKENS_JS__", _INSPECT_TOKENS_JS.strip())
    )

    env = os.environ.copy()
    env["HOME"] = str(Path.home())
    if _PW_NODE_PATH:
        env["NODE_PATH"] = _PW_NODE_PATH
    env["TINCAN_QA_PAYLOAD"] = json.dumps(payload)

    proc = subprocess.run(
        [_NODE_BIN, "-e", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, (
        f"Playwright Node runner failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    for line in proc.stdout.splitlines():
        if line.startswith("__QA_RESULT__"):
            return json.loads(line[len("__QA_RESULT__") :])
    raise AssertionError(f"Missing __QA_RESULT__ marker in stdout:\n{proc.stdout}")


def _run_browser_scenario(
    scenario: str,
    url: str,
    width: int,
    height: int,
    screenshots: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a browser QA scenario via `playwright.sync_api` or Node `playwright`."""
    if screenshots:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if _HAS_PY_PLAYWRIGHT:
        return _run_via_py_playwright(scenario, url, width, height, screenshots)
    return _run_via_node_playwright(scenario, url, width, height, screenshots)


# ---------------------------------------------------------------------------
# 1. Fast Static HTML / CSS / JS Checks
# ---------------------------------------------------------------------------


def test_rects_overlap_helper() -> None:
    """Verify bounding-rect intersection math including `pad=2` and visibility."""
    a = {"left": 10, "top": 10, "right": 100, "bottom": 50, "width": 90, "height": 40, "visible": True}
    b_touch = {"left": 101, "top": 10, "right": 200, "bottom": 50, "width": 99, "height": 40, "visible": True}
    b_clear = {"left": 105, "top": 10, "right": 200, "bottom": 50, "width": 95, "height": 40, "visible": True}
    b_hidden = {"left": 20, "top": 20, "right": 80, "bottom": 40, "width": 60, "height": 20, "visible": False}

    assert rects_overlap(a, b_touch, pad=2) is True
    assert rects_overlap(a, b_clear, pad=2) is False
    assert rects_overlap(a, b_hidden, pad=2) is False
    assert rects_overlap(a, None, pad=2) is False


def test_classic_mesh_os_dock_has_no_legacy_dark_slate_classes() -> None:
    """Classic `#meshOsDock` must have zero legacy bg-slate-, bg-indigo-, bg-cyan- classes."""
    dock_html = _extract_mesh_os_dock(MESH_OS_HTML_UI)
    for forbidden in ("bg-slate-", "bg-indigo-", "bg-cyan-"):
        assert forbidden not in dock_html, (
            f"Legacy class prefix {forbidden!r} still present in #meshOsDock"
        )


def test_zen_shell_embedded_js_passes_node_check(tmp_path: Path) -> None:
    """Every inline `<script>` block in `zen_shell.py` must pass `node --check`."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("Node.js binary unavailable for `node --check`")

    scripts = _extract_script_blocks(ZEN_HEAD) + _extract_script_blocks(ZEN_BODY)
    assert scripts, "Expected at least one embedded <script> block in zen_shell.py"

    for idx, js_src in enumerate(scripts):
        js_file = tmp_path / f"zen_shell_block_{idx}.js"
        js_file.write_text(js_src, encoding="utf-8")
        proc = subprocess.run(
            [node_bin, "--check", str(js_file)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, (
            f"zen_shell.py script block #{idx} failed `node --check`:\n{proc.stderr}"
        )


# ---------------------------------------------------------------------------
# 2. Live Headless Chromium QA & Visual Verification Tests
# ---------------------------------------------------------------------------


@requires_playwright_browser
@pytest.mark.parametrize("label,width,height", VIEWPORTS)
def test_zero_overlap_and_zero_errors_across_viewports(
    live_server_url: str,
    label: str,
    width: int,
    height: int,
) -> None:
    """Verify zero console/page errors and zero caption/dock/chrome overlap across 4 viewports."""
    screenshots: dict[str, str] = {}
    if label == "desktop":
        screenshots["open"] = str(SCREENSHOT_DIR / "desktop_light_dock_open.png")
        screenshots["hidden"] = str(SCREENSHOT_DIR / "desktop_light_dock_hidden.png")
    elif label == "mobile":
        screenshots["open"] = str(SCREENSHOT_DIR / "mobile_light_dock_open.png")
        screenshots["hidden"] = str(SCREENSHOT_DIR / "mobile_light_dock_hidden.png")

    payload = _run_browser_scenario(
        "layout",
        f"{live_server_url}/",
        width,
        height,
        screenshots=screenshots or None,
    )

    assert payload["pageErrors"] == [], f"[{label}] Uncaught page errors: {payload['pageErrors']}"
    assert payload["consoleErrors"] == [], f"[{label}] Console errors: {payload['consoleErrors']}"

    open_state = payload["result"]["openState"]
    hidden_state = payload["result"]["hiddenState"]

    assert open_state["dockOpen"] is True, f"[{label}] Expected body.zen-dock-open in open state"
    assert hidden_state["dockOpen"] is False, f"[{label}] Expected dock hidden state"

    for state_name, state in (("dock-open", open_state), ("dock-hidden", hidden_state)):
        rects = state["rects"]
        caption = rects["zenCaption"]
        dock_shell = rects["zenDockShell"]
        dock_trigger = rects["zenDockTrigger"]
        top_controls = rects["zenTopControls"]
        mark = rects["zenMark"]
        frame = rects["zenFrame"]

        assert caption is not None, f"[{label}/{state_name}] Missing #zenCaption"
        assert dock_shell is not None, f"[{label}/{state_name}] Missing #zenDockShell"
        assert dock_trigger is not None, f"[{label}/{state_name}] Missing #zenDockTrigger"
        assert top_controls is not None, f"[{label}/{state_name}] Missing #zenTopControls"
        assert mark is not None, f"[{label}/{state_name}] Missing #zenMark"
        assert frame is not None, f"[{label}/{state_name}] Missing #zenFrame"

        assert not rects_overlap(caption, dock_shell, pad=2), (
            f"[{label}/{state_name}] #zenCaption overlaps #zenDockShell: "
            f"caption={caption} dock={dock_shell}"
        )
        assert not rects_overlap(caption, dock_trigger, pad=2), (
            f"[{label}/{state_name}] #zenCaption overlaps #zenDockTrigger: "
            f"caption={caption} trigger={dock_trigger}"
        )
        assert not rects_overlap(top_controls, mark, pad=2), (
            f"[{label}/{state_name}] #zenTopControls overlaps #zenMark: "
            f"topControls={top_controls} mark={mark}"
        )

        if label in _DESKTOP_LABELS:
            assert not rects_overlap(frame, top_controls, pad=2), (
                f"[{label}/{state_name}] #zenFrame overlapped by #zenTopControls: "
                f"frame={frame} topControls={top_controls}"
            )
            assert not rects_overlap(frame, mark, pad=2), (
                f"[{label}/{state_name}] #zenFrame overlapped by #zenMark: "
                f"frame={frame} mark={mark}"
            )

    for shot_key, shot_path in screenshots.items():
        p = Path(shot_path)
        assert p.is_file() and p.stat().st_size > 1000, (
            f"[{label}] Expected non-empty screenshot ({shot_key}) at {shot_path}"
        )


@requires_playwright_browser
def test_apple_dock_genie_hide_show_interactions(live_server_url: str) -> None:
    """Verify #zenDockTrigger toggle, wheel Genie-hide, bottom-edge Genie-show, and TinCanZen API."""
    payload = _run_browser_scenario(
        "interactions",
        f"{live_server_url}/",
        1440,
        900,
    )

    assert payload["pageErrors"] == [], f"Uncaught page errors: {payload['pageErrors']}"
    assert payload["consoleErrors"] == [], f"Console errors: {payload['consoleErrors']}"

    res = payload["result"]
    api = res["apiInfo"]
    assert api["hasZen"] is True, "window.TinCanZen must exist"
    assert api["hasToggleDock"] is True, "window.TinCanZen.toggleDock must be a function"
    assert api["hasSetDockOpen"] is True, "window.TinCanZen.setDockOpen must be a function"
    assert api["hasTrigger"] is True, "#zenDockTrigger must exist"
    assert api["hasShell"] is True, "#zenDockShell must exist"

    # Clicking #zenDockTrigger toggles body.zen-dock-open and aria-expanded (Genie hide -> Genie show)
    assert res["beforeClick"]["dockOpen"] is True
    assert res["beforeClick"]["ariaExpanded"] == "true"

    assert res["afterFirstClick"]["dockOpen"] is False, "Clicking #zenDockTrigger should Genie-hide dock"
    assert res["afterFirstClick"]["ariaExpanded"] == "false"

    assert res["afterSecondClick"]["dockOpen"] is True, "Clicking #zenDockTrigger again should Genie-show dock"
    assert res["afterSecondClick"]["ariaExpanded"] == "true"

    # Wheel scroll Genie-hides dock
    assert res["afterWheel"]["dockOpen"] is False, "mouse.wheel(0, 120) should Genie-hide the dock"

    # Bottom-edge hover Genie-shows dock
    assert res["afterBottomEdge"]["dockOpen"] is True, (
        "Moving mouse to bottom edge (y = viewport_height - 8) should Genie-show the dock"
    )

    # Programmatic API transitions
    tr = res["apiTransitions"]
    assert tr["afterSetFalse"] is False
    assert tr["afterSetTrue"] is True
    assert tr["afterToggle1"] is False
    assert tr["afterToggle2"] is True


@requires_playwright_browser
def test_aeonik_celadon_ink_light_and_dark_mode_tokens(live_server_url: str) -> None:
    """Verify Aeonik Celadon light mode, Sumi/Washi dark mode tokens, and dark-mode screenshot."""
    dark_shot = str(SCREENSHOT_DIR / "desktop_dark_dock_open.png")
    payload = _run_browser_scenario(
        "theme",
        f"{live_server_url}/",
        1440,
        900,
        screenshots={"dark_open": dark_shot},
    )

    assert payload["pageErrors"] == [], f"Uncaught page errors: {payload['pageErrors']}"
    assert payload["consoleErrors"] == [], f"Console errors: {payload['consoleErrors']}"

    light = payload["result"]["lightTokens"]
    dark = payload["result"]["darkTokens"]

    # Light Mode: Celadon / paper dock background (high luminance, not dark slate)
    assert light["dockBg"], "Light mode #zenDockShell must have a computed background color"
    light_dock_lum = _luminance(light["dockBg"])
    assert light_dock_lum >= 180, (
        f"Expected light Celadon/paper #zenDockShell background (lum >= 180), "
        f"got {light['dockBg']!r} (lum={light_dock_lum:.1f})"
    )
    assert light["quickBtnCount"] >= 3, "Expected quick-launch buttons inside #zenQuick"
    assert light["quickBtnFont"], "#zenQuick button must have a computed font-family"
    assert _luminance(light["quickBtnColor"]) <= 110, (
        f"Expected dark ink text on light #zenQuick button, got {light['quickBtnColor']!r}"
    )

    # Dark Mode: html[data-theme="dark"] applies Sumi background & Washi ink cleanly
    assert dark["dataTheme"] == "dark", f"Expected html[data-theme='dark'], got {dark['dataTheme']!r}"
    assert dark["dockBg"], "Dark mode #zenDockShell must have a computed background color"
    dark_dock_lum = _luminance(dark["dockBg"])
    dark_body_lum = _luminance(dark["bodyBg"])
    dark_body_text_lum = _luminance(dark["bodyColor"])

    assert dark_body_lum <= 50, (
        f"Expected Sumi dark body background (lum <= 50), got {dark['bodyBg']!r} (lum={dark_body_lum:.1f})"
    )
    assert dark_dock_lum <= 75, (
        f"Expected Sumi dark #zenDockShell background (lum <= 75), got {dark['dockBg']!r} (lum={dark_dock_lum:.1f})"
    )
    assert dark_body_text_lum >= 175, (
        f"Expected Washi light body ink (lum >= 175), got {dark['bodyColor']!r} (lum={dark_body_text_lum:.1f})"
    )

    shot_path = Path(dark_shot)
    assert shot_path.is_file() and shot_path.stat().st_size > 1000, (
        f"Expected non-empty dark mode screenshot at {dark_shot}"
    )
