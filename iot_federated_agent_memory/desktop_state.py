"""Per-browser TinCan desktop layout, stored in the account SQLite database.

The browser also keeps a copy in localStorage. The database copy is what
survives a Railway redeploy when the container disk is replaced and the
account DB is restored from the persistent volume or snapshot.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, Mapping, Optional

VIEWPORTS = ("wide", "narrow")
LAYOUTS = ("free", "tile2x2", "split2col")
WINDOW_IDS = (
    "win-terminal",
    "win-tv",
    "win-arena",
    "win-call",
    "win-comms",
    "win-quests",
    "win-moderator",
    "win-billing",
    "win-admin-treasury",
    "win-board",
    "win-network",
    "win-agentspace",
    "win-workstation",
    "win-browser",
    "win-localhost",
    "win-copilot",
    "win-ai-home",
    "win-nodes",
    "win-artcraft",
    "win-docs",
    "win-perf",
)
_PX = re.compile(r"^\d{1,5}(?:\.\d+)?px$")
_PEER = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
MAX_INSTANCES = 12
MAX_JSON_BYTES = 48_000


def normalize_peer_id(peer_id: str) -> str:
    peer = (peer_id or "").strip()
    if not _PEER.match(peer):
        raise ValueError("peer_id is missing or invalid")
    return peer


def normalize_viewport(viewport: str) -> str:
    view = (viewport or "").strip().lower()
    if view not in VIEWPORTS:
        raise ValueError("viewport must be wide or narrow")
    return view


def _px(value: object) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    return text if _PX.match(text) else ""


def _window_entry(raw: object) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, Mapping):
        return None
    return {
        "open": bool(raw.get("open")),
        "minimized": bool(raw.get("minimized")),
        "maximized": bool(raw.get("maximized")),
        "left": _px(raw.get("left")),
        "top": _px(raw.get("top")),
        "width": _px(raw.get("width")),
        "height": _px(raw.get("height")),
        "z": max(0, min(100000, int(raw.get("z") or 0))),
    }


def normalize_desktop_state(raw: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Return a bounded layout document. Unknown windows are dropped."""
    src = raw if isinstance(raw, Mapping) else {}
    layout = src.get("layout") if src.get("layout") in LAYOUTS else "free"
    windows: Dict[str, Dict[str, Any]] = {}
    raw_windows = src.get("windows")
    if isinstance(raw_windows, Mapping):
        for win_id in WINDOW_IDS:
            entry = _window_entry(raw_windows.get(win_id))
            if entry is not None:
                windows[win_id] = entry

    instances = []
    raw_instances = src.get("instances")
    if isinstance(raw_instances, list):
        for item in raw_instances[:MAX_INSTANCES]:
            if not isinstance(item, Mapping):
                continue
            base = item.get("base")
            if base not in WINDOW_IDS:
                continue
            opts = item.get("opts") if isinstance(item.get("opts"), Mapping) else {}
            clean_opts = {}
            for key, val in list(opts.items())[:24]:
                if isinstance(key, str) and isinstance(val, (str, int, float, bool)) and len(key) <= 32:
                    clean_opts[key] = val if not isinstance(val, str) else val[:240]
            instances.append({
                "base": base,
                "opts": clean_opts,
                "left": _px(item.get("left")),
                "top": _px(item.get("top")),
                "width": _px(item.get("width")),
                "height": _px(item.get("height")),
                "z": max(0, min(100000, int(item.get("z") or 0))),
            })

    try:
        saved_at = int(src.get("savedAt") or 0)
    except (TypeError, ValueError):
        saved_at = 0
    if saved_at <= 0:
        saved_at = int(time.time() * 1000)

    state = {
        "v": 1,
        "layout": layout,
        "windows": windows,
        "instances": instances,
        "savedAt": saved_at,
    }
    encoded = json.dumps(state, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_JSON_BYTES:
        state["instances"] = []
    return state
