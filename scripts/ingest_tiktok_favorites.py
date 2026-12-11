#!/usr/bin/env python3
"""
Scrape TikTok Favorites links from the active logged-in Google Chrome session
and paste/ingest each new video URL into TinCan Watch Party (`+ Ingest MP4`).

Requirements:
  - macOS Google Chrome with View -> Developer -> Allow JavaScript from Apple Events enabled
  - An open TikTok tab on your Favorites (or Collection) page
  - An open TinCan Mesh OS Watch Party tab (`#newVideoInput` / `+ Ingest MP4`)

Examples:
  python3 scripts/ingest_tiktok_favorites.py --dry-run
  python3 scripts/ingest_tiktok_favorites.py --limit 10
  python3 scripts/ingest_tiktok_favorites.py --mode modal --limit 5
  python3 scripts/ingest_tiktok_favorites.py --from-file favorites.txt
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

VIDEO_URL_RE = re.compile(r"(https?://(?:www\.)?tiktok\.com/@[^/?#]+/video/(\d{15,22}))")
PHOTO_URL_RE = re.compile(r"(https?://(?:www\.)?tiktok\.com/@[^/?#]+/photo/(\d{15,22}))")


@dataclass(frozen=True)
class ChromeTab:
    """Represents a Google Chrome window/tab pair."""

    window_index: int
    tab_index: int
    url: str
    title: str
    window_id: Optional[int] = None
    tab_id: Optional[int] = None

    @property
    def label(self) -> str:
        return f"{self.window_index}:{self.tab_index}"


def run_osascript(script: str, args: Optional[List[str]] = None) -> str:
    """Run an AppleScript snippet with argv and return stripped stdout."""
    cmd = ["osascript", "-e", script]
    if args:
        cmd.extend(args)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"AppleScript error: {err}")
    return proc.stdout.strip()


def list_chrome_tabs() -> List[ChromeTab]:
    """Return all open Google Chrome tabs across windows."""
    script = """
    set sep to character id 9
    tell application "Google Chrome"
      set out to ""
      repeat with w from 1 to count of windows
        set winId to id of window w
        repeat with t from 1 to count of tabs of window w
          set tabId to id of tab t of window w
          set out to out & w & sep & t & sep & (URL of tab t of window w) & sep & (title of tab t of window w) & sep & winId & sep & tabId & linefeed
        end repeat
      end repeat
      return out
    end tell
    """
    raw = run_osascript(script)
    tabs: List[ChromeTab] = []
    for line in raw.splitlines():
        parts = line.split("\t", 5)
        if len(parts) < 3:
            continue
        win_id = int(parts[4]) if len(parts) > 4 and parts[4].strip().isdigit() else None
        tab_id = int(parts[5]) if len(parts) > 5 and parts[5].strip().isdigit() else None
        tabs.append(
            ChromeTab(
                window_index=int(parts[0]),
                tab_index=int(parts[1]),
                url=parts[2],
                title=parts[3] if len(parts) > 3 else "",
                window_id=win_id,
                tab_id=tab_id,
            )
        )
    return tabs


def eval_tab_js(tab: ChromeTab, js_expr: str) -> Any:
    """Execute a JavaScript expression inside a specific Chrome tab and parse JSON output."""
    wrapped = f"(() => {{ try {{ return JSON.stringify({js_expr}); }} catch (err) {{ return JSON.stringify({{__js_error: String(err)}}); }} }})()"
    if tab.tab_id is not None:
        script = """
        on run argv
          set targetTabId to (item 1 of argv) as text
          set jsCode to item 2 of argv
          tell application "Google Chrome"
            repeat with w in windows
              repeat with t in tabs of w
                if ((id of t) as text) is targetTabId then
                  return execute t javascript jsCode
                end if
              end repeat
            end repeat
            error "Chrome tab id " & targetTabId & " not found"
          end tell
        end run
        """
        raw = run_osascript(script, [str(tab.tab_id), wrapped])
    else:
        script = """
        on run argv
          set winIdx to (item 1 of argv) as integer
          set tabIdx to (item 2 of argv) as integer
          set jsCode to item 3 of argv
          tell application "Google Chrome"
            execute tab tabIdx of window winIdx javascript jsCode
          end tell
        end run
        """
        raw = run_osascript(script, [str(tab.window_index), str(tab.tab_index), wrapped])
    if not raw or raw == "missing value":
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(parsed, dict) and "__js_error" in parsed:
        raise RuntimeError(f"Browser JS error on tab {tab.label}: {parsed['__js_error']}")
    return parsed


def parse_tab_override(spec: Optional[str], tabs: List[ChromeTab]) -> Optional[ChromeTab]:
    """Resolve an explicit `W:T` tab override if provided."""
    if not spec:
        return None
    m = re.match(r"^(\d+):(\d+)$", spec.strip())
    if not m:
        raise ValueError(f"Invalid tab format '{spec}'. Expected W:T (e.g. 3:1).")
    w_idx, t_idx = int(m.group(1)), int(m.group(2))
    for tab in tabs:
        if tab.window_index == w_idx and tab.tab_index == t_idx:
            return tab
    raise RuntimeError(f"Chrome tab {spec} not found.")


def find_target_tabs(
    tiktok_override: Optional[str] = None,
    watchparty_override: Optional[str] = None,
) -> Tuple[Optional[ChromeTab], ChromeTab]:
    """Locate the TikTok Favorites tab (if needed) and the Watch Party tab."""
    tabs = list_chrome_tabs()
    tt_tab = parse_tab_override(tiktok_override, tabs)
    wp_tab = parse_tab_override(watchparty_override, tabs)

    if wp_tab is None:
        for tab in tabs:
            try:
                has_wp = eval_tab_js(
                    tab,
                    "Boolean(document.getElementById('newVideoInput') && document.querySelector('button[onclick*=\"addVideoToPlaylist\"]'))",
                )
            except Exception:
                has_wp = False
            if has_wp:
                wp_tab = tab
                break

    if wp_tab is None:
        raise RuntimeError(
            "Could not find an open Watch Party tab containing #newVideoInput in Google Chrome."
        )

    if tt_tab is None:
        tiktok_candidates = [t for t in tabs if "tiktok.com" in t.url.lower()]
        for tab in tiktok_candidates:
            try:
                has_favs = eval_tab_js(
                    tab,
                    "Boolean(document.querySelector('[data-e2e=\"favorites-item-list\"], [data-e2e=\"favorites-tab\"]'))",
                )
            except Exception:
                has_favs = False
            if has_favs:
                tt_tab = tab
                break
        if tt_tab is None and tiktok_candidates:
            tt_tab = tiktok_candidates[0]

    return tt_tab, wp_tab


def open_tiktok_tab_in_chrome() -> ChromeTab:
    """Open a new TikTok tab in Google Chrome using the active logged-in profile."""
    script = """
    tell application "Google Chrome"
      if (count of windows) = 0 then make new window
      set newTab to make new tab at end of tabs of window 1 with properties {URL:"https://www.tiktok.com"}
      return "1:" & (count of tabs of window 1)
    end tell
    """
    spec = run_osascript(script)
    time.sleep(3.5)
    tabs = list_chrome_tabs()
    resolved = parse_tab_override(spec, tabs)
    if not resolved:
        raise RuntimeError("Failed to open TikTok tab in Google Chrome.")
    return resolved


def ensure_on_favorites_tab(tt_tab: ChromeTab, wait_timeout: float = 12.0) -> Dict[str, Any]:
    """Ensure the TikTok tab is navigated to the logged-in user's Profile -> Favorites tab."""
    prep_js = """
    (() => {
      const closeBtn = document.querySelector('[data-e2e="browse-close"]');
      let closedModal = false;
      if (closeBtn) {
        closeBtn.click();
        closedModal = true;
      }
      const hasItems = Boolean(document.querySelector('[data-e2e="favorites-item"], [data-e2e="collection-item-list"]'));
      const favTab = document.querySelector('[data-e2e="favorites-tab"]');
      const navProfile = document.querySelector('[data-e2e="nav-profile"]');
      return {
        closedModal,
        hasItems,
        hasFavTab: Boolean(favTab),
        favSelected: Boolean(favTab && favTab.getAttribute('aria-selected') === 'true'),
        hasNavProfile: Boolean(navProfile),
        pathname: location.pathname
      };
    })()
    """
    state = eval_tab_js(tt_tab, prep_js) or {}
    if state.get("closedModal"):
        time.sleep(0.9)
        state = eval_tab_js(tt_tab, prep_js) or {}

    if not state.get("hasItems") and not state.get("hasFavTab") and "/collection/" not in str(state.get("pathname", "")):
        # Navigate to the logged-in user's profile via [data-e2e="nav-profile"]
        clicked_profile = eval_tab_js(
            tt_tab,
            """
            (() => {
              const nav = document.querySelector('[data-e2e="nav-profile"]');
              if (nav) {
                const a = nav.tagName === 'A' ? nav : nav.querySelector('a[href]');
                if (a && a.href) { location.href = a.href; return true; }
                nav.click();
                return true;
              }
              return false;
            })()
            """,
        )
        if clicked_profile:
            deadline = time.time() + wait_timeout
            while time.time() < deadline:
                time.sleep(0.8)
                has_fav = eval_tab_js(
                    tt_tab,
                    "Boolean(document.querySelector('[data-e2e=\"favorites-tab\"]'))",
                )
                if has_fav:
                    break

    click_fav_res = eval_tab_js(
        tt_tab,
        """
        (() => {
          const hasItems = Boolean(document.querySelector('[data-e2e="favorites-item"]'));
          const favTab = document.querySelector('[data-e2e="favorites-tab"]');
          if (!hasItems && favTab && favTab.getAttribute('aria-selected') !== 'true' && !location.pathname.includes('/collection/')) {
            favTab.click();
            return true;
          }
          return false;
        })()
        """,
    )
    if click_fav_res:
        deadline = time.time() + wait_timeout
        while time.time() < deadline:
            time.sleep(0.8)
            ready = eval_tab_js(
                tt_tab,
                "Boolean(document.querySelector('[data-e2e=\"favorites-item-list\"], [data-e2e=\"favorites-item\"]'))",
            )
            if ready:
                break
    return state


def normalize_tiktok_url(raw_url: str) -> Tuple[Optional[str], Optional[str], str]:
    """Return (clean_video_url, video_id, kind) for a TikTok link."""
    cleaned = raw_url.strip().split("?")[0].split("#")[0]
    m_vid = VIDEO_URL_RE.match(cleaned)
    if m_vid:
        return m_vid.group(1), m_vid.group(2), "video"
    m_photo = PHOTO_URL_RE.match(cleaned)
    if m_photo:
        return m_photo.group(1), m_photo.group(2), "photo"
    return None, None, "other"


def extract_visible_grid_links(tt_tab: ChromeTab) -> Dict[str, Any]:
    """Extract currently mounted favorite/collection links from the TikTok page DOM."""
    js = """
    (() => {
      const container =
        document.querySelector('[data-e2e="favorites-item-list"]') ||
        document.querySelector('[data-e2e="collection-item-list"]') ||
        document.querySelector('[data-e2e="user-post-item-list"]') ||
        document.querySelector('main');
      if (!container) return { urls: [], itemCount: 0, scrollY: window.scrollY, scrollHeight: document.documentElement.scrollHeight, innerHeight: window.innerHeight };

      const cards = container.querySelectorAll('[data-e2e="favorites-item"], [data-e2e="user-post-item"]');
      const anchors = cards.length
        ? Array.from(cards).flatMap(c => Array.from(c.querySelectorAll('a[href]')))
        : Array.from(container.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]'));

      const seen = new Set();
      const urls = [];
      for (const a of anchors) {
        if (a.closest('[data-e2e="inbox-notifications"], [data-e2e="inbox-list"], nav, header')) continue;
        const href = a.href || '';
        if (!href.includes('/video/') && !href.includes('/photo/')) continue;
        if (!seen.has(href)) {
          seen.add(href);
          urls.push(href);
        }
      }
      return {
        urls,
        itemCount: cards.length || urls.length,
        scrollY: window.scrollY,
        scrollHeight: document.documentElement.scrollHeight,
        innerHeight: window.innerHeight
      };
    })()
    """
    return eval_tab_js(tt_tab, js) or {}


def collect_favorites_grid(
    tt_tab: ChromeTab,
    existing_ids: Optional[Set[str]] = None,
    new_limit: Optional[int] = None,
    max_scrolls: int = 200,
    scroll_pause: float = 1.2,
    stagnant_limit: int = 6,
) -> Tuple[List[str], int]:
    """Ensure Favorites tab is active and scroll through TikTok Favorites collecting video URLs."""
    ensure_on_favorites_tab(tt_tab)

    ordered_urls: List[str] = []
    seen_ids: Set[str] = set()
    skipped_photos: Set[str] = set()
    known_ids = existing_ids or set()
    new_found = 0
    stagnant_rounds = 0

    for _ in range(max_scrolls):
        snapshot = extract_visible_grid_links(tt_tab)
        new_in_step = 0
        for raw in snapshot.get("urls", []):
            clean_url, item_id, kind = normalize_tiktok_url(raw)
            if not clean_url or not item_id:
                continue
            if kind == "photo":
                skipped_photos.add(item_id)
                continue
            if item_id not in seen_ids:
                seen_ids.add(item_id)
                ordered_urls.append(clean_url)
                new_in_step += 1
                if item_id not in known_ids:
                    new_found += 1
                    if new_limit is not None and new_found >= new_limit:
                        return ordered_urls, len(skipped_photos)

        if new_in_step > 0:
            stagnant_rounds = 0
        else:
            stagnant_rounds += 1

        scroll_y = float(snapshot.get("scrollY") or 0)
        inner_h = float(snapshot.get("innerHeight") or 900)
        scroll_h = float(snapshot.get("scrollHeight") or 0)
        at_bottom = (scroll_y + inner_h) >= (scroll_h - 40)

        if stagnant_rounds >= stagnant_limit and at_bottom:
            break
        if stagnant_rounds >= stagnant_limit + 4:
            break

        eval_tab_js(
            tt_tab,
            """
            (() => {
              const items = document.querySelectorAll('[data-e2e="favorites-item"], [data-e2e="user-post-item"]');
              if (items.length) {
                items[items.length - 1].scrollIntoView({ behavior: 'instant', block: 'center' });
              }
              window.scrollBy(0, Math.max(600, window.innerHeight * 0.85));
              return true;
            })()
            """,
        )
        time.sleep(scroll_pause)

    return ordered_urls, len(skipped_photos)


def collect_favorites_modal(
    tt_tab: ChromeTab,
    existing_ids: Optional[Set[str]] = None,
    new_limit: Optional[int] = None,
    step_pause: float = 0.9,
) -> Tuple[List[str], int]:
    """Step through an open TikTok browse modal using the next-video button."""
    ordered_urls: List[str] = []
    seen_ids: Set[str] = set()
    skipped_photos: Set[str] = set()
    known_ids = existing_ids or set()
    new_found = 0
    max_steps = 500
    stagnant = 0

    for _ in range(max_steps):
        state = eval_tab_js(
            tt_tab,
            """
            (() => {
              const linkEl = document.querySelector('[data-e2e="browse-video-link"]');
              const raw = (linkEl && linkEl.innerText) ? linkEl.innerText.trim() : location.href;
              const nextBtn = document.querySelector('[data-e2e="arrow-right"]');
              const hasNext = Boolean(nextBtn && !nextBtn.disabled && nextBtn.getAttribute('aria-disabled') !== 'true');
              return { raw, hasNext };
            })()
            """,
        ) or {}
        raw = state.get("raw") or ""
        clean_url, item_id, kind = normalize_tiktok_url(raw)
        if clean_url and item_id:
            if kind == "photo":
                skipped_photos.add(item_id)
            elif item_id not in seen_ids:
                seen_ids.add(item_id)
                ordered_urls.append(clean_url)
                stagnant = 0
                if item_id not in known_ids:
                    new_found += 1
            else:
                stagnant += 1
        else:
            stagnant += 1

        if new_limit is not None and new_found >= new_limit:
            break
        if not state.get("hasNext") or stagnant >= 3:
            break

        eval_tab_js(
            tt_tab,
            "(() => { const b = document.querySelector('[data-e2e=\"arrow-right\"]'); if (b) b.click(); return Boolean(b); })()",
        )
        time.sleep(step_pause)

    return ordered_urls, len(skipped_photos)


def fetch_watchparty_playlist(wp_tab: ChromeTab) -> List[Dict[str, Any]]:
    """Fetch the full video items list from `/api/playlist` inside the open Watch Party tab."""
    sync_js = """
    (() => {
      try {
        const xhr = new XMLHttpRequest();
        xhr.open('GET', '/api/playlist', false);
        xhr.send(null);
        if (xhr.status >= 200 && xhr.status < 300) {
          const data = JSON.parse(xhr.responseText);
          return data.videos || [];
        }
      } catch (e) {}
      return [];
    })()
    """
    videos = eval_tab_js(wp_tab, sync_js)
    return videos if isinstance(videos, list) else []


def canonical_playlist_video_key(item: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """
    Return `(canonical_key, tiktok_video_id_or_none)` for a Watch Party playlist entry.
    Matches duplicates across raw TikTok IDs, `video-<id>`, `/videos/<id>.mp4`, and full URLs.
    """
    candidates = [
        str(item.get("video_id") or ""),
        str(item.get("id") or ""),
        str(item.get("embed_url") or ""),
        str(item.get("cite_url") or ""),
    ]
    for raw in candidates:
        m = re.search(r"(?<!\d)(\d{15,22})(?!\d)", raw)
        if m:
            tt_id = m.group(1)
            return f"tiktok:{tt_id}", tt_id

    for raw in (str(item.get("embed_url") or ""), str(item.get("cite_url") or "")):
        cleaned = raw.strip().split("?")[0].split("#")[0]
        if cleaned.endswith(".mp4") or "/videos/" in cleaned:
            stem = Path(cleaned).stem.lower()
            if stem:
                return f"mp4:{stem}", None

    vid = str(item.get("video_id") or item.get("id") or "").strip().lower()
    if vid.startswith("video-"):
        vid = vid[len("video-") :]
    return f"id:{vid}", None


def _playlist_item_score(item: Dict[str, Any]) -> Tuple[int, int, float]:
    """Score playlist items so deduplication keeps the richest metadata entry."""
    title = str(item.get("title") or "").strip()
    creator = str(item.get("creator") or "").strip()
    generic_title = (
        not title
        or title.startswith("S3 Stored Video")
        or title.startswith("TinCan Video (")
    )
    has_rich_title = 0 if generic_title else 1
    has_custom_creator = 1 if (creator and creator not in ("@nojuannobody", "@tincan")) else 0
    added_at = float(item.get("added_at") or 0.0)
    return (has_rich_title, has_custom_creator, -added_at)


def dedupe_watchparty_playlist(wp_tab: ChromeTab, dry_run: bool = False) -> Tuple[int, Set[str]]:
    """
    Inspect all videos currently in Watch Party (`/api/playlist`), remove duplicate entries
    while preserving one canonical copy of each video, and refresh the open Watch Party UI.
    Returns `(removed_duplicates_count, canonical_existing_ids)`.
    """
    videos = fetch_watchparty_playlist(wp_tab)
    groups: Dict[str, List[Dict[str, Any]]] = {}
    known_ids: Set[str] = set()

    for v in videos:
        ckey, tt_id = canonical_playlist_video_key(v)
        groups.setdefault(ckey, []).append(v)
        if tt_id:
            known_ids.add(tt_id)
        raw_vid = str(v.get("video_id") or "").strip()
        if raw_vid:
            known_ids.add(raw_vid)

    removed_count = 0
    for ckey, items in groups.items():
        if len(items) <= 1:
            continue

        # Sort so the best metadata entry is kept first
        ranked = sorted(items, key=_playlist_item_score, reverse=True)
        keep = ranked[0]
        dups = ranked[1:]

        keep_id = str(keep.get("id") or "")
        keep_vid = str(keep.get("video_id") or "")

        if dry_run:
            for d in dups:
                removed_count += 1
                print(
                    f"  [dedupe dry-run] Would remove duplicate {ckey}: "
                    f"id={d.get('id')} video_id={d.get('video_id')} title={d.get('title')!r} "
                    f"(keeping id={keep_id} title={keep.get('title')!r})"
                )
            continue

        same_id_collision = any(
            str(d.get("id") or "") in (keep_id, keep_vid)
            or str(d.get("video_id") or "") in (keep_id, keep_vid)
            for d in dups
        )

        # Remove duplicate IDs via /api/playlist/remove in the Watch Party tab
        targets_to_remove: List[str] = []
        for d in dups:
            target = str(d.get("id") or d.get("video_id") or "").strip()
            if target and target not in targets_to_remove:
                targets_to_remove.append(target)

        for target in targets_to_remove:
            eval_tab_js(
                wp_tab,
                f"""
                (() => {{
                  const xhr = new XMLHttpRequest();
                  xhr.open('POST', '/api/playlist/remove', false);
                  xhr.setRequestHeader('Content-Type', 'application/json');
                  xhr.send(JSON.stringify({{ id: {json.dumps(target)} }}));
                  return xhr.status;
                }})()
                """,
            )

        # If duplicate entries shared the exact same id/video_id as `keep`, `/api/playlist/remove`
        # removed all copies of that id, so re-add the single canonical `keep` item once.
        if same_id_collision:
            readd_payload = {
                "url": keep.get("video_id") or keep.get("cite_url") or keep.get("embed_url"),
                "title": keep.get("title"),
                "creator": keep.get("creator"),
                "category": keep.get("category", "spotlight"),
                "duration_seconds": keep.get("duration_seconds", 35),
            }
            eval_tab_js(
                wp_tab,
                f"""
                (() => {{
                  const xhr = new XMLHttpRequest();
                  xhr.open('POST', '/api/playlist/add', false);
                  xhr.setRequestHeader('Content-Type', 'application/json');
                  xhr.send(JSON.stringify({json.dumps(readd_payload)}));
                  return xhr.status;
                }})()
                """,
            )

        removed_count += len(dups)
        print(
            f"[+] Deduped {ckey}: removed {len(dups)} duplicate(s), kept id={keep_id} ({keep.get('title')!r})"
        )

    if removed_count > 0 and not dry_run:
        # Refresh Watch Party UI state in the open browser tab
        _run_page_script(
            wp_tab,
            """
            fetch('/api/playlist')
              .then(r => r.json())
              .then(data => {
                if (typeof playlistVideos !== 'undefined') {
                  playlistVideos = data.videos || [];
                  if (typeof currentVideoIdx !== 'undefined') {
                    currentVideoIdx = Math.min(currentVideoIdx, Math.max(0, playlistVideos.length - 1));
                  }
                }
                if (typeof renderPlaylistUI === 'function') renderPlaylistUI();
                if (typeof renderAdminCrudTables === 'function') renderAdminCrudTables();
              })
              .catch(() => {});
            """,
        )

    return removed_count, known_ids


def fetch_existing_watchparty_ids(wp_tab: ChromeTab) -> Set[str]:
    """Fetch existing canonical video IDs directly from Watch Party `/api/playlist` in the tab."""
    videos = fetch_watchparty_playlist(wp_tab)
    out: Set[str] = set()
    for v in videos:
        _, tt_id = canonical_playlist_video_key(v)
        if tt_id:
            out.add(tt_id)
        raw_vid = str(v.get("video_id") or "").strip()
        if raw_vid:
            out.add(raw_vid)
    return out


def ensure_watchparty_window_visible(wp_tab: ChromeTab) -> None:
    """Open Watch Party (`#win-tv`) in the UI without triggering pop-out confirm dialogs."""
    js = """
    (() => {
      const win = document.getElementById('win-tv');
      if (!win) return false;
      const isHidden = win.style.display === 'none' || win.classList.contains('hidden') || win.classList.contains('minimized');
      if (isHidden) {
        win.style.display = 'flex';
        win.classList.remove('hidden', 'minimized');
        win.style.zIndex = '999';
      }
      const inp = document.getElementById('newVideoInput');
      if (inp) inp.scrollIntoView({ behavior: 'instant', block: 'center' });
      return true;
    })()
    """
    eval_tab_js(wp_tab, js)


def _run_page_script(wp_tab: ChromeTab, page_js: str) -> None:
    """Inject a short script tag into the page's main JS context and remove it immediately."""
    wrapped = f"""
    (() => {{
      const s = document.createElement('script');
      s.textContent = {json.dumps(page_js)};
      (document.head || document.documentElement).appendChild(s);
      s.remove();
      return true;
    }})()
    """
    eval_tab_js(wp_tab, wrapped)


def ingest_url_via_watchparty_ui(wp_tab: ChromeTab, url: str, timeout_s: float = 60.0) -> Tuple[bool, str]:
    """Paste a URL into `#newVideoInput`, click `+ Ingest MP4`, and wait for completion."""
    _run_page_script(
        wp_tab,
        """
        if (!window.__tcOrigAlert) { window.__tcOrigAlert = window.alert; }
        delete document.documentElement.dataset.tcLastAlert;
        window.alert = function(msg) {
          document.documentElement.dataset.tcLastAlert = String(msg || 'Unknown error');
        };
        """,
    )

    trigger_js = f"""
    (() => {{
      const inp = document.getElementById('newVideoInput');
      const btn = document.querySelector('button[onclick*="addVideoToPlaylist"]');
      if (!inp || !btn) return {{ started: false, error: 'Missing Watch Party input or + Ingest MP4 button' }};
      delete document.documentElement.dataset.tcLastAlert;
      inp.focus();
      inp.value = {json.dumps(url)};
      inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
      inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
      btn.click();
      return {{ started: true }};
    }})()
    """
    start_res = eval_tab_js(wp_tab, trigger_js) or {}
    if not start_res.get("started"):
        _run_page_script(wp_tab, "if (window.__tcOrigAlert) { window.alert = window.__tcOrigAlert; }")
        return False, str(start_res.get("error") or "Failed to trigger Watch Party UI")

    deadline = time.time() + timeout_s

    while time.time() < deadline:
        time.sleep(0.4)
        poll_js = """
        (() => {
          const inp = document.getElementById('newVideoInput');
          const alertMsg = document.documentElement.dataset.tcLastAlert || null;
          const val = inp ? inp.value.trim() : '';
          const badge = document.getElementById('playlistCounterBadge');
          const badgeText = badge ? badge.innerText.trim() : null;
          if (alertMsg) {
            return { done: true, ok: false, error: alertMsg, badge: badgeText };
          }
          if (val === '') {
            return { done: true, ok: true, badge: badgeText };
          }
          return { done: false };
        })()
        """
        status = eval_tab_js(wp_tab, poll_js) or {}
        if status.get("done"):
            _run_page_script(wp_tab, "if (window.__tcOrigAlert) { window.alert = window.__tcOrigAlert; }")
            if status.get("ok"):
                return True, f"badge={status.get('badge')}"
            return False, str(status.get("error") or "Ingest failed")

    _run_page_script(wp_tab, "if (window.__tcOrigAlert) { window.alert = window.__tcOrigAlert; }")
    return False, f"Timed out after {timeout_s:.0f}s waiting for + Ingest MP4"


def load_urls_from_file(path: Path) -> List[str]:
    """Load TikTok video URLs from a newline-delimited text file or JSON array."""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if raw.startswith("["):
        items = json.loads(raw)
        urls = [str(u).strip() for u in items if str(u).strip()]
    else:
        urls = [line.strip() for line in raw.splitlines() if line.strip() and not line.strip().startswith("#")]

    deduped: List[str] = []
    seen: Set[str] = set()
    for u in urls:
        clean_url, vid, kind = normalize_tiktok_url(u)
        if clean_url and vid and kind == "video" and vid not in seen:
            seen.add(vid)
            deduped.append(clean_url)
    return deduped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copy TikTok Favorites links from Chrome and ingest them into TinCan Watch Party."
    )
    parser.add_argument(
        "--mode",
        choices=("grid", "modal"),
        default="grid",
        help="Scrape Favorites grid by scrolling (grid) or step through open video modal (modal).",
    )
    parser.add_argument("--dry-run", action="store_true", help="List collected links without clicking + Ingest MP4.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of new videos to process.")
    parser.add_argument("--max-scrolls", type=int, default=200, help="Maximum scroll steps in grid mode.")
    parser.add_argument("--scroll-pause", type=float, default=1.2, help="Seconds to wait between grid scrolls.")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds to wait between Watch Party ingests.")
    parser.add_argument("--timeout", type=float, default=60.0, help="Per-video timeout (seconds) for + Ingest MP4.")
    parser.add_argument("--include-existing", action="store_true", help="Also re-ingest videos already in Watch Party.")
    parser.add_argument("--tiktok-tab", default=None, help="Override Chrome TikTok tab as W:T (e.g. 3:1).")
    parser.add_argument("--watchparty-tab", default=None, help="Override Chrome Watch Party tab as W:T (e.g. 1:1).")
    parser.add_argument("--save-urls", type=Path, default=None, help="Write collected TikTok URLs to a file.")
    parser.add_argument("--from-file", type=Path, default=None, help="Ingest URLs from a file instead of scraping TikTok.")
    parser.add_argument("--no-open-tiktok", action="store_true", help="Do not open a TikTok tab if none is currently open.")
    parser.add_argument("--prestage-mp4", action="store_true", help="Also download MP4 locally via yt-dlp/TikWM and push to S3 before UI ingest.")
    parser.add_argument("--dedupe-only", action="store_true", help="Only deduplicate existing videos in Watch Party without scraping TikTok.")
    parser.add_argument("--no-dedupe", action="store_true", help="Skip deduplicating existing Watch Party playlist entries.")
    return parser.parse_args()


def prestage_local_mp4_to_s3(url: str) -> Optional[str]:
    """Optionally download the TikTok MP4 locally via yt-dlp/TikWM and upload to Railway S3."""
    repo_root = Path(__file__).resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        from iot_federated_agent_memory.video_playlist import download_tiktok_mp4

        _, vid, kind = normalize_tiktok_url(url)
        if not vid or kind != "video":
            return None
        return download_tiktok_mp4(vid, url, sync_s3=True)
    except Exception:
        return None


def main() -> int:
    args = parse_args()

    try:
        tt_tab, wp_tab = find_target_tabs(args.tiktok_tab, args.watchparty_tab)
    except Exception as exc:
        print(f"[-] Chrome tab lookup failed: {exc}", file=sys.stderr)
        return 1

    print(f"[+] Watch Party tab: {wp_tab.label} ({wp_tab.url})")
    if not args.no_dedupe:
        removed_dups, deduped_ids = dedupe_watchparty_playlist(wp_tab, dry_run=args.dry_run)
        print(f"[+] Watch Party playlist deduplication: {removed_dups} duplicate(s) {'found (dry-run)' if args.dry_run else 'removed'} ({len(deduped_ids)} unique video IDs active).")
    else:
        deduped_ids = fetch_existing_watchparty_ids(wp_tab)

    if args.dedupe_only:
        return 0

    existing_ids = set() if args.include_existing else deduped_ids

    if args.from_file:
        if not args.from_file.is_file():
            print(f"[-] File not found: {args.from_file}", file=sys.stderr)
            return 1
        urls = load_urls_from_file(args.from_file)
        skipped_photos = 0
        print(f"[+] Loaded {len(urls)} video URL(s) from {args.from_file}")
    else:
        if tt_tab is None and not args.no_open_tiktok:
            print("[*] No open TikTok tab found — opening https://www.tiktok.com in Google Chrome...")
            try:
                tt_tab = open_tiktok_tab_in_chrome()
            except Exception as exc:
                print(f"[-] Could not open TikTok tab: {exc}", file=sys.stderr)
                return 1
        if tt_tab is None:
            print("[-] No open TikTok tab found in Google Chrome.", file=sys.stderr)
            return 1
        print(f"[+] TikTok tab:      {tt_tab.label} ({tt_tab.url})")
        if args.mode == "modal":
            urls, skipped_photos = collect_favorites_modal(
                tt_tab,
                existing_ids=existing_ids,
                new_limit=args.limit,
            )
        else:
            urls, skipped_photos = collect_favorites_grid(
                tt_tab,
                existing_ids=existing_ids,
                new_limit=args.limit,
                max_scrolls=args.max_scrolls,
                scroll_pause=args.scroll_pause,
            )
        print(f"[+] Found {len(urls)} TikTok video link(s)" + (f" (skipped {skipped_photos} photo post(s))" if skipped_photos else ""))

    if args.save_urls:
        args.save_urls.parent.mkdir(parents=True, exist_ok=True)
        args.save_urls.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")
        print(f"[+] Saved URL list to {args.save_urls}")

    to_ingest: List[str] = []
    already_present = 0
    for url in urls:
        _, vid, _ = normalize_tiktok_url(url)
        if vid and vid in existing_ids:
            already_present += 1
            continue
        to_ingest.append(url)
        if args.limit is not None and len(to_ingest) >= args.limit:
            break

    print(f"[+] Already in Watch Party: {already_present} | Queued to ingest: {len(to_ingest)}")

    if args.dry_run:
        for idx, url in enumerate(to_ingest, 1):
            print(f"  [dry-run {idx}/{len(to_ingest)}] {url}")
        return 0

    if not to_ingest:
        print("[+] Nothing new to ingest.")
        return 0

    ensure_watchparty_window_visible(wp_tab)

    ok_count = 0
    fail_count = 0
    for idx, url in enumerate(to_ingest, 1):
        if args.prestage_mp4:
            prestage_local_mp4_to_s3(url)
        ok, detail = ingest_url_via_watchparty_ui(wp_tab, url, timeout_s=args.timeout)
        if not ok and not args.prestage_mp4:
            # Fallback: download MP4 locally + upload to S3, then retry Watch Party UI ingest once
            staged = prestage_local_mp4_to_s3(url)
            if staged:
                ok, detail = ingest_url_via_watchparty_ui(wp_tab, url, timeout_s=args.timeout)
        if ok:
            ok_count += 1
            print(f"[+{idx}/{len(to_ingest)}] Ingested {url} ({detail})")
        else:
            fail_count += 1
            print(f"[-{idx}/{len(to_ingest)}] Failed {url}: {detail}", file=sys.stderr)
        if idx < len(to_ingest) and args.delay > 0:
            time.sleep(args.delay)

    print(f"[+] Done: {ok_count} ingested, {fail_count} failed, {already_present} skipped (already present).")
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
