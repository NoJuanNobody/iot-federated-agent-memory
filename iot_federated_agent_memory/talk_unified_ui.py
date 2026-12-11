"""TinCan Mesh OS: Unified Aeonik Celadon & Ink Talk + WebRTC Video UI.

Exports:
- ``render_talk_unified_styles() -> str``: raw CSS (no ``<style>`` tags) scoped
  under ``#win-comms`` and ``#win-call`` with Aeonik Celadon & Ink light/default
  tokens and ``html[data-theme="dark"]`` / ``body.tc-dark`` dark-mode overrides.
- ``render_talk_unified_html() -> str``: HTML markup for ``#win-call`` (Pop-Out
  PiP shell) and ``#win-comms`` (3-column unified Talk shell), preserving all
  24+ frozen DOM IDs and single-line ``<!--TC_TITLEBAR {...}-->`` placeholders.
- ``render_talk_unified_script() -> str``: raw JS (no ``<script>`` tags) passing
  ``node --check`` and compatible with both live Mesh OS and minimal Node VM
  unit tests.
"""

from __future__ import annotations

import json

_COMMS_TITLEBAR_SPEC = json.dumps(
    {
        "id": "win-comms",
        "title": "TinCan Talk · #main",
        "meta_html": (
            '<button type="button" id="talkSealedPillBtn" class="tc-talk-sealed-pill" '
            'onclick="toggleTalkTofuPopover()" title="Inspect Ed25519 TOFU Fingerprint">'
            '<span class="tc-talk-dot tc-talk-dot--green"></span>'
            '<span>ED25519 SEALED</span></button>'
            '<span id="chatCounterBadge" class="tc-talk-counter-pill">0 messages</span>'
        ),
        "extra_controls_html": (
            '<button type="button" id="talkPopOutPipBtn" class="tc-talk-pip-btn" '
            'onclick="toggleTalkPopOutPiP()" title="Pop out live video stage into PiP window">'
            '&#x2197; Pop Out PiP</button>'
        ),
    }
)

_CALL_TITLEBAR_SPEC = json.dumps(
    {
        "id": "win-call",
        "title": "TinCan Talk · Video PiP",
        "badge": "POP-OUT PIP",
        "extra_controls_html": (
            '<button type="button" id="talkDockBackBtn" class="tc-ctl tc-ctl--pop" '
            'onclick="dockTalkPiP()" title="Dock video stage back into TinCan Talk">'
            '&#x2199; Dock in Talk</button>'
        ),
    }
)


def render_talk_unified_styles() -> str:
    """Return raw CSS (no <style> tags) for #win-comms and #win-call."""
    return r"""
    /* =====================================================================
       TinCan Talk Unified — Aeonik Celadon & Ink + Dark Mode Compatibility
       ===================================================================== */
    #win-comms,
    #win-call {
      --tc-talk-bg: var(--tc-bg, #ecf1e6);
      --tc-talk-card: var(--tc-card, #f4f8f0);
      --tc-talk-paper: var(--tc-paper, #ffffff);
      --tc-talk-ink: var(--tc-ink, #111111);
      --tc-talk-muted: #525252;
      --tc-talk-faint: #737373;
      --tc-talk-hair: var(--tc-hair, 1px solid #111111);
      --tc-talk-hair-soft: var(--tc-hair-soft, 1px solid rgba(17, 17, 17, 0.15));
      --tc-talk-green: #16a34a;
      --tc-talk-red: #dc2626;
      --tc-talk-amber: #f59e0b;
      --tc-talk-stage-bg: #141715;
      --tc-talk-tile-bg: #1c211e;
      font-family: var(--tc-font, "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
      color: var(--tc-talk-ink);
    }

    #win-comms.mesh-window,
    #win-call.mesh-window {
      border-radius: 24px !important;
      background: var(--tc-talk-bg) !important;
      border: var(--tc-talk-hair) !important;
    }

    #win-comms .tc-titlebar,
    #win-call .tc-titlebar {
      min-height: 52px;
      background: var(--tc-talk-bg) !important;
      border-bottom: var(--tc-talk-hair) !important;
    }

    /* Titlebar pills */
    #win-comms .tc-talk-sealed-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 24px;
      padding: 0 10px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      border: 1px solid var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.04em;
      cursor: pointer;
      white-space: nowrap;
      transition: opacity 120ms;
    }
    #win-comms .tc-talk-sealed-pill:hover { opacity: 0.88; }
    #win-comms .tc-talk-counter-pill {
      display: inline-flex;
      align-items: center;
      height: 22px;
      padding: 0 8px;
      border-radius: 9999px;
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: var(--tc-talk-hair-soft);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 600;
      white-space: nowrap;
    }
    #win-comms .tc-titlebar #talkPopOutPipBtn,
    #win-comms .tc-talk-pip-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 28px !important;
      padding: 0 12px !important;
      border-radius: 9999px !important;
      background: var(--tc-talk-paper, #ffffff) !important;
      color: var(--tc-talk-ink, #111111) !important;
      border: 1px solid var(--tc-talk-ink, #111111) !important;
      font-family: var(--tc-mono, "JetBrains Mono", monospace) !important;
      font-size: 11px !important;
      font-weight: 600 !important;
      line-height: 1 !important;
      cursor: pointer;
      white-space: nowrap;
      transition: background 120ms, color 120ms, border-color 120ms;
    }
    #win-comms .tc-titlebar #talkPopOutPipBtn:hover,
    #win-comms .tc-titlebar #talkPopOutPipBtn.is-active,
    #win-comms .tc-talk-pip-btn:hover,
    #win-comms .tc-talk-pip-btn.is-active {
      background: var(--tc-talk-ink, #111111) !important;
      color: var(--tc-talk-bg, #ecf1e6) !important;
      border-color: var(--tc-talk-ink, #111111) !important;
    }

    #win-comms .tc-talk-dot,
    #win-call .tc-talk-dot {
      display: inline-block;
      width: 7px;
      height: 7px;
      border-radius: 9999px;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-dot--green,
    #win-call .tc-talk-dot--green { background: var(--tc-talk-green); }
    #win-comms .tc-talk-dot--amber { background: var(--tc-talk-amber); }
    #win-comms .tc-talk-dot--red { background: var(--tc-talk-red); }
    #win-comms .tc-talk-dot--idle {
      background: var(--tc-talk-card);
      border: 1.5px solid var(--tc-talk-muted);
    }
    #win-comms .tc-talk-dot--agent { background: var(--tc-talk-ink); }

    /* TOFU Fingerprint Popover */
    #win-comms .tc-talk-tofu-popover {
      position: absolute;
      top: 56px;
      left: 190px;
      z-index: 60;
      width: 310px;
      max-width: calc(100% - 32px);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 16px;
      padding: 12px 14px;
      box-shadow: 0 16px 36px rgba(0, 0, 0, 0.14);
      font-size: 12px;
    }
    #win-comms .tc-talk-tofu-popover.hidden,
    #win-comms .tc-talk-dev-popover.hidden,
    #win-comms .tc-talk-stats-popover.hidden,
    #win-comms #unmuteScreenBtn.hidden,
    #win-call #unmuteScreenBtn.hidden,
    #win-comms #chatDirectPeerInput.hidden,
    #win-comms .tc-talk-reply-banner.hidden {
      display: none !important;
    }
    #win-comms .tc-talk-tofu-emojis {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      padding: 8px;
      margin: 8px 0;
      background: var(--tc-talk-card);
      border: var(--tc-talk-hair-soft);
      border-radius: 12px;
      font-size: 20px;
      letter-spacing: 0.08em;
    }

    /* 3-Column Body Grid */
    #win-comms .tc-talk-body {
      display: grid;
      grid-template-columns: 228px minmax(0, 1fr) auto;
      gap: 16px;
      padding: 16px;
      height: 736px;
      max-height: calc(100vh - 110px);
      min-height: 480px;
      overflow: hidden;
      background: var(--tc-talk-bg) !important;
      position: relative;
    }
    @media (max-width: 900px) {
      #win-comms .tc-talk-body {
        grid-template-columns: 1fr;
        height: auto;
        max-height: calc(100vh - 96px);
        overflow-y: auto;
      }
    }

    #win-comms .tc-talk-card,
    #win-call .tc-talk-card {
      background: var(--tc-talk-card);
      border: var(--tc-talk-hair);
      border-radius: 16px;
      color: var(--tc-talk-ink);
    }

    /* Left Rail */
    #win-comms .tc-talk-rail {
      display: flex;
      flex-direction: column;
      gap: 12px;
      min-height: 0;
      width: 228px;
    }
    @media (max-width: 900px) {
      #win-comms .tc-talk-rail { width: 100%; }
    }
    #win-comms .tc-talk-roster-card {
      flex: 1 1 auto;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 12px;
      overflow: hidden;
    }
    #win-comms .tc-talk-section-hdr {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--tc-talk-muted);
      margin-bottom: 6px;
    }
    #win-comms .tc-talk-icon-circle {
      width: 20px;
      height: 20px;
      border-radius: 9999px;
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: 1px solid var(--tc-talk-ink);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      line-height: 1;
      cursor: pointer;
    }
    #win-comms .tc-talk-icon-circle:hover {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms #chatChannelsList {
      display: flex;
      flex-direction: column;
      gap: 4px;
      max-height: 185px;
      overflow-y: auto;
    }
    #win-comms .tc-talk-chan-btn {
      width: 100%;
      height: 34px;
      padding: 0 10px;
      border-radius: 9999px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--tc-talk-ink);
      font-family: var(--tc-font, "Inter", sans-serif);
      font-size: 13px;
      font-weight: 500;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      cursor: pointer;
      text-align: left;
      transition: background 120ms, color 120ms;
    }
    #win-comms .tc-talk-chan-btn:hover {
      background: rgba(17, 17, 17, 0.06);
    }
    #win-comms .tc-talk-chan-btn.is-active {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-weight: 600;
    }
    #win-comms .tc-talk-chan-live {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      height: 18px;
      padding: 0 7px;
      border-radius: 9999px;
      background: var(--tc-talk-bg);
      color: var(--tc-talk-ink);
      border: 1px solid var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-unread-pill {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 20px;
      height: 18px;
      padding: 0 6px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-divider {
      height: 1px;
      background: rgba(17, 17, 17, 0.15);
      flex-shrink: 0;
    }
    #win-comms .tc-talk-people-wrap {
      flex: 1 1 auto;
      min-height: 0;
      display: flex;
      flex-direction: column;
    }
    #win-comms #chatPeopleList {
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    #win-comms .tc-talk-peer-row {
      width: 100%;
      padding: 5px 8px;
      border-radius: 10px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--tc-talk-ink);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      cursor: pointer;
      font-size: 12px;
      text-align: left;
      position: relative;
    }
    #win-comms .tc-talk-peer-row:hover {
      background: rgba(17, 17, 17, 0.06);
    }
    #win-comms .tc-talk-peer-row.is-active {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-weight: 600;
    }
    #win-comms .tc-talk-peer-left {
      display: flex;
      align-items: center;
      gap: 7px;
      min-width: 0;
      flex: 1;
    }
    #win-comms .tc-talk-peer-name {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    #win-comms .tc-talk-peer-pill {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      height: 18px;
      padding: 0 7px;
      border-radius: 9999px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-peer-pill--cam,
    #win-comms .tc-talk-peer-pill--agent {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms .tc-talk-peer-pill--mic {
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: 1px solid var(--tc-talk-ink);
    }
    #win-comms .tc-talk-peer-pill--idle {
      color: var(--tc-talk-faint);
      font-weight: 500;
    }
    #win-comms .tc-talk-peer-call-btn {
      display: none;
      height: 18px;
      padding: 0 7px;
      border-radius: 9999px;
      background: var(--tc-talk-green);
      color: #ffffff;
      border: none;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      cursor: pointer;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-peer-row:hover .tc-talk-peer-call-btn { display: inline-flex; align-items: center; }
    #win-comms .tc-talk-peer-row:hover .tc-talk-peer-pill { display: none; }

    #win-comms .tc-talk-tofu-footer {
      background: var(--tc-talk-bg);
      border: 1px solid rgba(17, 17, 17, 0.2);
      border-radius: 10px;
      padding: 8px 10px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      line-height: 1.45;
      flex-shrink: 0;
    }

    /* Docked Huddle Mini-Bar */
    #win-comms .tc-talk-huddle-dock {
      background: var(--tc-talk-paper);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 16px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      position: relative;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-huddle-dock.hidden { display: none !important; }
    #win-comms .tc-talk-dock-status {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.04em;
    }
    #win-comms .tc-talk-dock-title {
      font-size: 14px;
      font-weight: 600;
      line-height: 1.2;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    #win-comms .tc-talk-dock-sub {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      color: var(--tc-talk-muted);
    }
    #win-comms .tc-talk-dock-btns {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      margin-top: 2px;
    }
    #win-comms .tc-talk-circ-btn {
      width: 36px;
      height: 36px;
      border-radius: 9999px;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-card);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background 120ms, color 120ms;
      padding: 0;
    }
    #win-comms .tc-talk-circ-btn.is-active {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms .tc-talk-circ-btn.is-muted {
      background: var(--tc-talk-amber);
      color: #111111;
      border-color: #111111;
    }
    #win-comms .tc-talk-circ-btn--end {
      background: var(--tc-talk-red);
      color: #ffffff;
      border-color: var(--tc-talk-red);
    }
    #win-comms .tc-talk-dev-btn {
      height: 22px;
      padding: 0 7px;
      border-radius: 9999px;
      border: var(--tc-talk-hair-soft);
      background: var(--tc-talk-card);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      cursor: pointer;
    }
    #win-comms .tc-talk-dev-popover {
      position: absolute;
      bottom: calc(100% + 8px);
      left: 0;
      width: 248px;
      background: var(--tc-talk-paper);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 14px;
      padding: 10px 12px;
      z-index: 60;
      box-shadow: 0 14px 32px rgba(0, 0, 0, 0.16);
      font-size: 11px;
    }

    /* Center Pane */
    #win-comms .tc-talk-center {
      display: flex;
      flex-direction: column;
      gap: 12px;
      min-width: 0;
      min-height: 0;
    }
    #win-comms .tc-talk-ctx-header {
      min-height: 46px;
      padding: 7px 12px;
      display: flex;
      flex-wrap: nowrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-ctx-left {
      display: flex;
      flex-wrap: nowrap;
      align-items: center;
      gap: 8px;
      min-width: 0;
      flex: 1 1 auto;
      overflow: hidden;
    }
    #win-comms #chatActiveTargetBanner {
      font-size: 14px;
      font-weight: 700;
      letter-spacing: -0.01em;
      color: var(--tc-talk-ink);
      white-space: nowrap;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-ctx-sub {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      color: var(--tc-talk-muted);
      white-space: nowrap;
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      flex-shrink: 1;
    }
    #win-comms #chatChannelSelect {
      height: 26px;
      padding: 0 24px 0 9px !important;
      max-width: 152px;
      flex-shrink: 0;
      border-radius: 9999px !important;
      border: var(--tc-talk-hair-soft);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
    }
    #win-comms #chatDirectPeerInput {
      height: 26px;
      padding: 0 10px;
      width: 150px;
      border-radius: 9999px !important;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      font-size: 11px;
    }
    #win-comms .tc-talk-ctx-actions {
      display: flex;
      align-items: center;
      gap: 5px;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-ctx-actions .tc-talk-pill-btn {
      padding: 0 10px;
    }
    @media (max-width: 1180px) {
      #win-comms .tc-talk-ctx-header,
      #win-comms .tc-talk-ctx-left {
        flex-wrap: wrap;
      }
    }
    #win-comms .tc-talk-pill-btn,
    #win-call .tc-talk-pill-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 28px;
      padding: 0 12px;
      border-radius: 9999px;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background 120ms, color 120ms;
    }
    #win-comms .tc-talk-pill-btn--ink,
    #win-call .tc-talk-pill-btn--ink {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms .tc-talk-pill-btn--amber,
    #win-call .tc-talk-pill-btn--amber {
      background: var(--tc-talk-amber);
      color: #111111;
      border-color: #111111;
    }
    #win-comms .tc-talk-pill-btn--sm,
    #win-call .tc-talk-pill-btn--sm {
      height: 24px;
      padding: 0 10px;
      font-size: 10px;
    }

    /* Collapsible Video / Screen Stage */
    #win-comms #talkVideoStageMount.hidden { display: none !important; }
    #win-comms .tc-talk-stage-card,
    #win-call .tc-talk-stage-card {
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      position: relative;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-stage-hdr,
    #win-call .tc-talk-stage-hdr {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    #win-comms .tc-talk-stage-title,
    #win-call .tc-talk-stage-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      font-weight: 700;
      min-width: 0;
    }
    #win-comms .tc-talk-stage-body.is-screen-focus {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 188px;
      gap: 10px;
      align-items: stretch;
    }
    #win-call .tc-talk-stage-body.is-screen-focus {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 198px;
      gap: 10px;
      align-items: stretch;
    }
    #win-comms .tc-talk-stage-body.is-cam-grid,
    #win-call .tc-talk-stage-body.is-cam-grid {
      display: block;
    }
    #win-comms .tc-talk-stage-body.is-cam-grid #talkCamTiles,
    #win-call .tc-talk-stage-body.is-cam-grid #talkCamTiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 10px;
    }
    #win-comms .tc-talk-stage-body.is-screen-focus #talkCamTiles {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 224px;
      overflow-y: auto;
    }
    #win-call .tc-talk-stage-body.is-screen-focus #talkCamTiles {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 290px;
      overflow-y: auto;
    }
    @media (max-width: 760px) {
      #win-comms .tc-talk-stage-body.is-screen-focus,
      #win-call .tc-talk-stage-body.is-screen-focus {
        grid-template-columns: 1fr;
      }
    }

    #win-comms #screenShareStage.hidden,
    #win-call #screenShareStage.hidden { display: none !important; }

    #win-comms #screenShareContainer,
    #win-call #screenShareContainer {
      position: relative;
      background: var(--tc-talk-stage-bg);
      border: 1px solid var(--tc-talk-ink);
      border-radius: 12px;
      overflow: hidden;
      aspect-ratio: 16 / 9;
      max-height: 290px;
      width: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    #win-comms #screenShareContainer {
      max-height: 224px;
    }
    #win-comms #remoteScreenVideo,
    #win-call #remoteScreenVideo {
      width: 100%;
      height: 100%;
      object-fit: contain;
    }
    #win-comms #screenPointerOverlay,
    #win-call #screenPointerOverlay {
      position: absolute;
      inset: 0;
      z-index: 20;
      cursor: crosshair;
      pointer-events: auto;
    }
    #win-comms #talkInkCanvas,
    #win-call #talkInkCanvas {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: 25;
      pointer-events: none;
    }
    #win-comms #talkInkCanvas.is-drawing,
    #win-call #talkInkCanvas.is-drawing {
      pointer-events: auto;
      cursor: crosshair;
    }
    #win-comms .tc-talk-stage-reactlayer,
    #win-call .tc-talk-stage-reactlayer {
      position: absolute;
      inset: 0;
      z-index: 30;
      pointer-events: none;
      overflow: hidden;
    }
    #win-comms .tc-talk-float-emoji,
    #win-call .tc-talk-float-emoji {
      position: absolute;
      bottom: 42px;
      font-size: 22px;
      animation: tcTalkFloatUp 1.8s ease-out forwards;
      pointer-events: none;
    }
    @keyframes tcTalkFloatUp {
      0% { opacity: 1; transform: translateY(0) scale(0.9); }
      100% { opacity: 0; transform: translateY(-110px) scale(1.25); }
    }
    #win-comms .tc-talk-stage-reactbar,
    #win-call .tc-talk-stage-reactbar {
      position: absolute;
      left: 10px;
      bottom: 8px;
      z-index: 32;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 3px 6px;
      border-radius: 9999px;
      background: rgba(236, 241, 230, 0.92);
      border: 1px solid #111111;
    }
    #win-comms .tc-talk-stage-reactbtn,
    #win-call .tc-talk-stage-reactbtn {
      border: none;
      background: transparent;
      color: #111111;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      font-weight: 700;
      padding: 2px 5px;
      border-radius: 9999px;
      cursor: pointer;
    }
    #win-comms .tc-talk-stage-reactbtn:hover,
    #win-call .tc-talk-stage-reactbtn:hover {
      background: #111111;
      color: #ecf1e6;
    }

    /* Camera Tiles + Active Speaker Ring + Volume Slider */
    #win-comms .tc-talk-cam-tile,
    #win-call .tc-talk-cam-tile {
      position: relative;
      background: var(--tc-talk-tile-bg);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 12px;
      overflow: hidden;
      min-height: 88px;
      aspect-ratio: 16 / 9;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: border-color 140ms, box-shadow 140ms;
    }
    #win-comms .tc-talk-cam-tile.is-speaking,
    #win-call .tc-talk-cam-tile.is-speaking {
      border: 2.5px solid var(--tc-talk-green);
      box-shadow: 0 0 0 2px rgba(22, 163, 74, 0.25);
    }
    #win-comms .tc-talk-cam-tile video,
    #win-call .tc-talk-cam-tile video {
      width: 100%;
      height: 100%;
      object-fit: cover;
      position: relative;
      z-index: 2;
    }
    #win-comms .tc-talk-avatar-badge,
    #win-call .tc-talk-avatar-badge {
      position: absolute;
      width: 38px;
      height: 38px;
      border-radius: 9999px;
      background: #ecf1e6;
      color: #111111;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 12px;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 1;
    }
    #win-comms .tc-talk-cam-tile.is-speaking .tc-talk-avatar-badge,
    #win-call .tc-talk-cam-tile.is-speaking .tc-talk-avatar-badge {
      background: var(--tc-talk-green);
      color: #ffffff;
    }
    #win-comms .tc-talk-tile-hud,
    #win-call .tc-talk-tile-hud {
      position: absolute;
      left: 6px;
      right: 6px;
      bottom: 6px;
      z-index: 5;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      pointer-events: none;
    }
    #win-comms .tc-talk-tile-name,
    #win-call .tc-talk-tile-name {
      padding: 2px 7px;
      border-radius: 9999px;
      background: rgba(17, 17, 17, 0.85);
      color: #ecf1e6;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      max-width: 120px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    #win-comms .tc-talk-speaking-pill,
    #win-call .tc-talk-speaking-pill {
      display: none;
      padding: 2px 6px;
      border-radius: 9999px;
      background: var(--tc-talk-green);
      color: #ffffff;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
    }
    #win-comms .tc-talk-cam-tile.is-speaking .tc-talk-speaking-pill,
    #win-call .tc-talk-cam-tile.is-speaking .tc-talk-speaking-pill {
      display: inline-flex;
    }
    #win-comms .tc-talk-gain-wrap,
    #win-call .tc-talk-gain-wrap {
      position: absolute;
      top: 6px;
      right: 6px;
      z-index: 6;
      display: none;
      align-items: center;
      gap: 4px;
      padding: 2px 7px;
      border-radius: 9999px;
      background: rgba(17, 17, 17, 0.88);
      color: #ecf1e6;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
    }
    #win-comms .tc-talk-cam-tile:hover .tc-talk-gain-wrap,
    #win-call .tc-talk-cam-tile:hover .tc-talk-gain-wrap {
      display: inline-flex;
    }

    #win-comms .tc-talk-stats-popover,
    #win-call .tc-talk-stats-popover {
      position: absolute;
      top: 40px;
      right: 12px;
      z-index: 60;
      width: 240px;
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 12px;
      padding: 10px 12px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.16);
    }

    /* Grouped Chat Stream */
    #win-comms .tc-talk-stream-card {
      flex: 1 1 auto;
      min-height: 0;
      display: flex;
      flex-direction: column;
      position: relative;
      overflow: hidden;
    }
    #win-comms #chatMessagesList {
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 2px;
      font-family: var(--tc-font, "Inter", sans-serif);
      font-size: 13px;
    }
    #win-comms .tc-talk-date-divider {
      display: flex;
      align-items: center;
      gap: 10px;
      margin: 6px 0 10px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--tc-talk-ink);
    }
    #win-comms .tc-talk-date-divider::before,
    #win-comms .tc-talk-date-divider::after {
      content: "";
      flex: 1;
      height: 1px;
      background: rgba(17, 17, 17, 0.2);
    }
    #win-comms .tc-talk-date-divider--unread {
      color: var(--tc-talk-red);
    }
    #win-comms .tc-talk-date-divider--unread::before,
    #win-comms .tc-talk-date-divider--unread::after {
      background: rgba(220, 38, 38, 0.45);
    }
    #win-comms .tc-talk-msg-row {
      position: relative;
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 6px 8px;
      border-radius: 10px;
      border: 1px solid transparent;
      transition: background 100ms, opacity 140ms;
    }
    #win-comms .tc-talk-msg-row:hover {
      background: rgba(17, 17, 17, 0.04);
    }
    #win-comms .tc-talk-msg-row.is-grouped {
      padding-top: 2px;
      padding-bottom: 2px;
    }
    #win-comms .tc-talk-msg-row.is-pending { opacity: 0.7; }
    #win-comms .tc-talk-msg-row.is-failed {
      border-color: var(--tc-talk-red);
      background: rgba(220, 38, 38, 0.06);
    }
    #win-comms .tc-talk-msg-avatar {
      width: 32px;
      height: 32px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-msg-gutter {
      width: 32px;
      flex-shrink: 0;
      text-align: right;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      color: var(--tc-talk-faint);
      opacity: 0;
      padding-top: 3px;
    }
    #win-comms .tc-talk-msg-row.is-grouped:hover .tc-talk-msg-gutter { opacity: 1; }
    #win-comms .tc-talk-msg-content {
      flex: 1;
      min-width: 0;
    }
    #win-comms .tc-talk-msg-meta {
      display: flex;
      align-items: baseline;
      gap: 8px;
      margin-bottom: 2px;
    }
    #win-comms .tc-talk-msg-author {
      font-size: 13px;
      font-weight: 700;
      color: var(--tc-talk-ink);
    }
    #win-comms .tc-talk-msg-time {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      color: var(--tc-talk-faint);
    }
    #win-comms .tc-talk-msg-text {
      font-size: 13px;
      line-height: 1.48;
      color: var(--tc-talk-ink);
      word-break: break-word;
      white-space: pre-wrap;
    }
    #win-comms .tc-talk-inline-code {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      padding: 1px 5px;
      border-radius: 5px;
      background: var(--tc-talk-paper);
      border: var(--tc-talk-hair-soft);
    }
    #win-comms .tc-talk-reply-spine {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      color: var(--tc-talk-muted);
      border-left: 2px solid var(--tc-talk-ink);
      padding-left: 7px;
      margin-bottom: 3px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    #win-comms .tc-talk-reactions-row {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 5px;
    }
    #win-comms .tc-talk-react-pill {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      height: 22px;
      padding: 0 8px;
      border-radius: 9999px;
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border: 1px solid var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 600;
      cursor: pointer;
    }
    #win-comms .tc-talk-react-pill.is-mine {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms .tc-talk-msg-actions {
      position: absolute;
      top: -10px;
      right: 8px;
      display: none;
      align-items: center;
      gap: 2px;
      padding: 2px 5px;
      border-radius: 9999px;
      background: var(--tc-talk-paper);
      border: 1px solid var(--tc-talk-ink);
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
      z-index: 10;
    }
    #win-comms .tc-talk-msg-row:hover .tc-talk-msg-actions { display: inline-flex; }
    #win-comms .tc-talk-msg-actbtn {
      border: none;
      background: transparent;
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 600;
      padding: 2px 6px;
      border-radius: 9999px;
      cursor: pointer;
    }
    #win-comms .tc-talk-msg-actbtn:hover {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }

    /* Inline HITL Accessibility Gate Card */
    #win-comms .tc-talk-hitl-card {
      margin: 6px 8px;
      padding: 10px 12px;
      background: var(--tc-talk-paper);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 12px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    #win-comms .tc-talk-hitl-badge {
      display: inline-flex;
      align-items: center;
      height: 22px;
      padding: 0 9px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.04em;
    }

    #win-comms .tc-talk-jump-btn {
      position: absolute;
      right: 14px;
      bottom: 30px;
      z-index: 15;
      height: 26px;
      padding: 0 11px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      border: 1px solid var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 6px 16px rgba(0, 0, 0, 0.16);
    }
    #win-comms .tc-talk-jump-btn.hidden { display: none !important; }

    #win-comms #talkTypingBar {
      height: 22px;
      padding: 0 14px;
      display: flex;
      align-items: center;
      gap: 6px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
      color: var(--tc-talk-muted);
      flex-shrink: 0;
      border-top: 1px solid rgba(17, 17, 17, 0.07);
    }
    #win-comms .tc-talk-typing-dots {
      display: inline-flex;
      align-items: center;
      gap: 3px;
    }
    #win-comms .tc-talk-typing-dots span {
      width: 5px;
      height: 5px;
      border-radius: 9999px;
      background: var(--tc-talk-muted);
      animation: tcTalkPulse 1.1s infinite ease-in-out;
    }
    #win-comms .tc-talk-typing-dots span:nth-child(2) { animation-delay: 0.18s; }
    #win-comms .tc-talk-typing-dots span:nth-child(3) { animation-delay: 0.36s; }
    @keyframes tcTalkPulse {
      0%, 80%, 100% { opacity: 0.3; transform: scale(0.85); }
      40% { opacity: 1; transform: scale(1.1); }
    }

    /* Multiline Composer */
    #win-comms .tc-talk-composer-card {
      background: var(--tc-talk-paper);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 16px;
      padding: 8px 10px 8px 14px;
      position: relative;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-composer-row {
      display: flex;
      align-items: flex-end;
      gap: 8px;
    }
    #win-comms .tc-talk-reply-banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 4px;
      padding: 4px 8px;
      border-radius: 8px;
      background: var(--tc-talk-card);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
    }
    #win-comms #chatInput {
      flex: 1;
      min-width: 0;
      border: none !important;
      background: transparent !important;
      color: var(--tc-talk-ink) !important;
      font-family: var(--tc-font, "Inter", sans-serif) !important;
      font-size: 13px;
      line-height: 1.4;
      resize: none;
      max-height: 120px;
      padding: 6px 0;
      outline: none !important;
      box-shadow: none !important;
    }
    #win-comms .tc-talk-composer-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-composer-tip {
      margin-top: 4px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      color: var(--tc-talk-faint);
      line-height: 1.35;
    }
    #win-comms .tc-talk-send-btn {
      height: 32px;
      padding: 0 16px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      border: 1px solid var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    #win-comms .tc-talk-palette {
      position: absolute;
      left: 12px;
      bottom: calc(100% + 6px);
      width: 320px;
      max-width: calc(100% - 24px);
      background: var(--tc-talk-paper);
      border: 1.5px solid var(--tc-talk-ink);
      border-radius: 12px;
      padding: 6px;
      z-index: 50;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.14);
    }
    #win-comms .tc-talk-palette.hidden { display: none !important; }
    #win-comms .tc-talk-palette-item {
      width: 100%;
      text-align: left;
      padding: 6px 9px;
      border-radius: 8px;
      border: none;
      background: transparent;
      color: var(--tc-talk-ink);
      font-size: 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      cursor: pointer;
    }
    #win-comms .tc-talk-palette-item:hover,
    #win-comms .tc-talk-palette-item.is-selected {
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
    }
    #win-comms .tc-talk-palette-badge {
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      padding: 1px 6px;
      border-radius: 9999px;
      border: 1px solid currentColor;
      flex-shrink: 0;
    }
    #win-comms .tc-talk-mention-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-bottom: 4px;
    }
    #win-comms .tc-talk-mention-chips.hidden { display: none !important; }
    #win-comms .tc-talk-mention-chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 8px;
      border-radius: 9999px;
      background: var(--tc-talk-card);
      border: 1px solid var(--tc-talk-green);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 600;
    }
    #win-comms .tc-talk-mention-chip-rm {
      border: none;
      background: transparent;
      color: var(--tc-talk-ink);
      cursor: pointer;
      padding: 0 2px;
      font-size: 11px;
      line-height: 1;
    }
    #win-comms .tc-talk-mention-val {
      margin-bottom: 4px;
      padding: 6px 8px;
      border-radius: 10px;
      border: 1px solid var(--tc-talk-red);
      background: rgba(220, 38, 38, 0.06);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    #win-comms .tc-talk-mention-val.hidden { display: none !important; }
    #win-comms .tc-talk-mention-val.is-warning {
      border-color: var(--tc-talk-ink);
      background: var(--tc-talk-card);
    }
    #win-comms .tc-talk-bad-tok {
      text-decoration: underline wavy var(--tc-talk-red);
      color: var(--tc-talk-red);
      font-weight: 700;
    }
    #win-comms .tc-talk-cand-row {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      align-items: center;
    }
    #win-comms .tc-talk-cand-btn {
      padding: 2px 8px;
      border-radius: 9999px;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 600;
      cursor: pointer;
    }
    #win-comms .tc-talk-cand-btn:hover {
      background: var(--tc-talk-green);
      border-color: var(--tc-talk-green);
      color: #ffffff;
    }
    #win-comms .tc-talk-arena-card {
      margin: 8px 0;
      padding: 10px;
      border-radius: 14px;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    #win-comms .tc-talk-arena-hdr {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      padding-bottom: 6px;
      border-bottom: 1px solid rgba(17, 17, 17, 0.12);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
    }
    #win-comms .tc-talk-arena-grid {
      display: grid;
      grid-template-columns: repeat(var(--tc-talk-arena-cols, 2), minmax(0, 1fr));
      gap: 8px;
    }
    @media (max-width: 680px) {
      #win-comms .tc-talk-arena-grid {
        grid-template-columns: 1fr;
      }
    }
    #win-comms .tc-talk-arena-col {
      background: var(--tc-talk-card);
      border: 1px solid rgba(17, 17, 17, 0.25);
      border-radius: 10px;
      padding: 8px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-width: 0;
    }
    #win-comms .tc-talk-arena-col.is-winner {
      border: 2px solid var(--tc-talk-green);
      background: rgba(22, 163, 74, 0.08);
    }
    #win-comms .tc-talk-arena-col-hdr {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      font-weight: 700;
      color: var(--tc-talk-ink);
    }
    #win-comms .tc-talk-arena-col-body {
      font-size: 12px;
      line-height: 1.45;
      color: var(--tc-talk-ink);
      white-space: pre-wrap;
      word-break: break-word;
      min-height: 44px;
    }
    #win-comms .tc-talk-arena-col-body.is-error {
      color: var(--tc-talk-red);
    }
    #win-comms .tc-talk-arena-col-foot {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      padding-top: 6px;
      border-top: 1px solid rgba(17, 17, 17, 0.1);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      color: var(--tc-talk-muted);
    }
    #win-comms .tc-talk-arena-refund {
      padding: 1px 6px;
      border-radius: 9999px;
      border: 1px solid var(--tc-talk-red);
      color: var(--tc-talk-red);
      font-size: 9px;
      font-weight: 700;
    }
    #win-comms .tc-talk-arena-errbar {
      padding: 6px 8px;
      border-radius: 8px;
      border: 1px solid var(--tc-talk-red);
      background: rgba(220, 38, 38, 0.08);
      color: var(--tc-talk-red);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
    }
    #win-comms .tc-talk-arena-swap {
      max-width: 145px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 10px;
      padding: 2px 6px;
      border-radius: 9999px;
      border: 1px solid rgba(17, 17, 17, 0.28);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
    }

    /* Right Collapsible Huddle Thread Drawer */
    #win-comms #talkThreadDrawer {
      width: 264px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 12px;
      min-height: 0;
    }
    #win-comms #talkThreadDrawer.hidden { display: none !important; }
    @media (max-width: 900px) {
      #win-comms #talkThreadDrawer { width: 100%; }
    }
    #win-comms .tc-talk-thread-summary {
      background: var(--tc-talk-paper);
      border: 1px solid var(--tc-talk-ink);
      border-radius: 12px;
      padding: 10px;
      font-size: 12px;
    }
    #win-comms #talkThreadList {
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    #win-comms .tc-talk-thread-item {
      display: flex;
      align-items: flex-start;
      gap: 8px;
      font-size: 12px;
    }
    #win-comms .tc-talk-thread-av {
      width: 24px;
      height: 24px;
      border-radius: 9999px;
      background: var(--tc-talk-ink);
      color: var(--tc-talk-bg);
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 9px;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    #win-comms #talkThreadInput {
      width: 100%;
      min-height: 38px;
      max-height: 90px;
      padding: 8px 10px;
      border-radius: 10px !important;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      font-family: var(--tc-font, "Inter", sans-serif) !important;
      font-size: 12px;
      resize: none;
    }

    /* #win-call Pop-Out PiP Shell */
    #win-call .tc-talk-pip-body {
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      max-height: 760px;
      overflow-y: auto;
      background: var(--tc-talk-bg) !important;
    }
    #win-call .tc-talk-pip-toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      padding: 8px 10px;
      background: var(--tc-talk-card);
      border: var(--tc-talk-hair);
      border-radius: 12px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
    }
    #win-call #roomInput {
      width: 92px;
      height: 26px;
      padding: 0 8px;
      border: 1px solid var(--tc-talk-ink);
      background: var(--tc-talk-paper);
      color: var(--tc-talk-ink);
      border-radius: 9999px !important;
      font-size: 11px;
    }
    #win-call #roomPeersGrid {
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 8px 10px;
      background: var(--tc-talk-card);
      border: var(--tc-talk-hair);
      border-radius: 12px;
      font-family: var(--tc-mono, "JetBrains Mono", monospace);
      font-size: 11px;
    }

    /* =====================================================================
       Dark Mode Overrides (html[data-theme="dark"] & body.tc-dark)
       ===================================================================== */
    html[data-theme="dark"] #win-comms,
    body.tc-dark #win-comms,
    html[data-theme="dark"] #win-call,
    body.tc-dark #win-call {
      --tc-talk-bg: var(--tc-bg, #0e0e0e);
      --tc-talk-card: var(--tc-card, #151515);
      --tc-talk-paper: var(--tc-paper, #1a1a1a);
      --tc-talk-ink: var(--tc-ink, #f5f5f5);
      --tc-talk-muted: var(--tc-muted, #a3a3a3);
      --tc-talk-faint: var(--tc-faint, #737373);
      --tc-talk-hair: var(--tc-hair, 1px solid #2e2e2e);
      --tc-talk-hair-soft: var(--tc-hair-soft, 1px solid rgba(255, 255, 255, 0.14));
      --tc-talk-stage-bg: #080808;
      --tc-talk-tile-bg: #121212;
      background: var(--tc-bg, #0e0e0e) !important;
      color: var(--tc-ink, #f5f5f5) !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-body,
    body.tc-dark #win-comms .tc-talk-body,
    html[data-theme="dark"] #win-call .tc-talk-pip-body,
    body.tc-dark #win-call .tc-talk-pip-body {
      background: var(--tc-bg, #0e0e0e) !important;
      color: var(--tc-ink, #f5f5f5) !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-card,
    body.tc-dark #win-comms .tc-talk-card,
    html[data-theme="dark"] #win-call .tc-talk-card,
    body.tc-dark #win-call .tc-talk-card,
    html[data-theme="dark"] #win-call .tc-talk-pip-toolbar,
    body.tc-dark #win-call .tc-talk-pip-toolbar,
    html[data-theme="dark"] #win-call #roomPeersGrid,
    body.tc-dark #win-call #roomPeersGrid {
      background: var(--tc-card, #151515) !important;
      border-color: #2e2e2e !important;
      color: var(--tc-ink, #f5f5f5) !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-composer-card,
    body.tc-dark #win-comms .tc-talk-composer-card,
    html[data-theme="dark"] #win-comms .tc-talk-huddle-dock,
    body.tc-dark #win-comms .tc-talk-huddle-dock,
    html[data-theme="dark"] #win-comms .tc-talk-hitl-card,
    body.tc-dark #win-comms .tc-talk-hitl-card,
    html[data-theme="dark"] #win-comms .tc-talk-thread-summary,
    body.tc-dark #win-comms .tc-talk-thread-summary,
    html[data-theme="dark"] #win-comms .tc-talk-tofu-popover,
    body.tc-dark #win-comms .tc-talk-tofu-popover,
    html[data-theme="dark"] #win-comms .tc-talk-dev-popover,
    body.tc-dark #win-comms .tc-talk-dev-popover,
    html[data-theme="dark"] #win-comms .tc-talk-palette,
    body.tc-dark #win-comms .tc-talk-palette {
      background: var(--tc-paper, #1a1a1a) !important;
      border-color: #2e2e2e !important;
      color: var(--tc-ink, #f5f5f5) !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-chan-btn.is-active,
    body.tc-dark #win-comms .tc-talk-chan-btn.is-active,
    html[data-theme="dark"] #win-comms .tc-talk-peer-row.is-active,
    body.tc-dark #win-comms .tc-talk-peer-row.is-active,
    html[data-theme="dark"] #win-comms .tc-talk-send-btn,
    body.tc-dark #win-comms .tc-talk-send-btn,
    html[data-theme="dark"] #win-comms .tc-talk-pill-btn--ink,
    body.tc-dark #win-comms .tc-talk-pill-btn--ink,
    html[data-theme="dark"] #win-call .tc-talk-pill-btn--ink,
    body.tc-dark #win-call .tc-talk-pill-btn--ink,
    html[data-theme="dark"] #win-comms .tc-talk-circ-btn.is-active,
    body.tc-dark #win-comms .tc-talk-circ-btn.is-active {
      background: #ffffff !important;
      color: #000000 !important;
      border-color: #ffffff !important;
    }
    html[data-theme="dark"] #win-comms #chatInput,
    body.tc-dark #win-comms #chatInput {
      background: transparent !important;
      color: #f5f5f5 !important;
      border: none !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-divider,
    body.tc-dark #win-comms .tc-talk-divider {
      background: rgba(255, 255, 255, 0.14);
    }
    html[data-theme="dark"] #win-comms .tc-talk-date-divider::before,
    html[data-theme="dark"] #win-comms .tc-talk-date-divider::after,
    body.tc-dark #win-comms .tc-talk-date-divider::before,
    body.tc-dark #win-comms .tc-talk-date-divider::after {
      background: rgba(255, 255, 255, 0.18);
    }
    html[data-theme="dark"] #win-comms .tc-talk-tofu-footer,
    body.tc-dark #win-comms .tc-talk-tofu-footer {
      background: #0e0e0e !important;
      border-color: #2e2e2e !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-cam-tile,
    body.tc-dark #win-comms .tc-talk-cam-tile,
    html[data-theme="dark"] #win-call .tc-talk-cam-tile,
    body.tc-dark #win-call .tc-talk-cam-tile,
    html[data-theme="dark"] #win-comms #screenShareContainer,
    body.tc-dark #win-comms #screenShareContainer,
    html[data-theme="dark"] #win-call #screenShareContainer,
    body.tc-dark #win-call #screenShareContainer {
      border-color: #2e2e2e !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-cam-tile.is-speaking,
    body.tc-dark #win-comms .tc-talk-cam-tile.is-speaking,
    html[data-theme="dark"] #win-call .tc-talk-cam-tile.is-speaking,
    body.tc-dark #win-call .tc-talk-cam-tile.is-speaking {
      border-color: #16a34a !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-chan-btn:hover,
    body.tc-dark #win-comms .tc-talk-chan-btn:hover,
    html[data-theme="dark"] #win-comms .tc-talk-peer-row:hover,
    body.tc-dark #win-comms .tc-talk-peer-row:hover,
    html[data-theme="dark"] #win-comms .tc-talk-msg-row:hover,
    body.tc-dark #win-comms .tc-talk-msg-row:hover {
      background: rgba(255, 255, 255, 0.08);
    }
    html[data-theme="dark"] #win-comms .tc-titlebar #talkPopOutPipBtn,
    body.tc-dark #win-comms .tc-titlebar #talkPopOutPipBtn,
    html[data-theme="dark"] #win-comms .tc-talk-pip-btn,
    body.tc-dark #win-comms .tc-talk-pip-btn {
      background: #1a1a1a !important;
      color: #f5f5f5 !important;
      border: 1px solid #f5f5f5 !important;
    }
    html[data-theme="dark"] #win-comms .tc-titlebar #talkPopOutPipBtn:hover,
    body.tc-dark #win-comms .tc-titlebar #talkPopOutPipBtn:hover,
    html[data-theme="dark"] #win-comms .tc-titlebar #talkPopOutPipBtn.is-active,
    body.tc-dark #win-comms .tc-titlebar #talkPopOutPipBtn.is-active,
    html[data-theme="dark"] #win-comms .tc-talk-pip-btn:hover,
    body.tc-dark #win-comms .tc-talk-pip-btn:hover,
    html[data-theme="dark"] #win-comms .tc-talk-pip-btn.is-active,
    body.tc-dark #win-comms .tc-talk-pip-btn.is-active {
      background: #ffffff !important;
      color: #000000 !important;
      border-color: #ffffff !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-stage-reactbar,
    body.tc-dark #win-comms .tc-talk-stage-reactbar,
    html[data-theme="dark"] #win-call .tc-talk-stage-reactbar,
    body.tc-dark #win-call .tc-talk-stage-reactbar {
      background: rgba(26, 26, 26, 0.92) !important;
      border-color: #2e2e2e !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-stage-reactbtn,
    body.tc-dark #win-comms .tc-talk-stage-reactbtn,
    html[data-theme="dark"] #win-call .tc-talk-stage-reactbtn,
    body.tc-dark #win-call .tc-talk-stage-reactbtn {
      color: #f5f5f5 !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-stage-reactbtn:hover,
    body.tc-dark #win-comms .tc-talk-stage-reactbtn:hover,
    html[data-theme="dark"] #win-call .tc-talk-stage-reactbtn:hover,
    body.tc-dark #win-call .tc-talk-stage-reactbtn:hover {
      background: #ffffff !important;
      color: #000000 !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-chan-btn.is-active:hover,
    body.tc-dark #win-comms .tc-talk-chan-btn.is-active:hover,
    html[data-theme="dark"] #win-comms .tc-talk-peer-row.is-active:hover,
    body.tc-dark #win-comms .tc-talk-peer-row.is-active:hover {
      background: #ffffff !important;
      color: #000000 !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-arena-card,
    body.tc-dark #win-comms .tc-talk-arena-card,
    html[data-theme="dark"] #win-comms .tc-talk-mention-val,
    body.tc-dark #win-comms .tc-talk-mention-val,
    html[data-theme="dark"] #win-comms .tc-talk-arena-errbar,
    body.tc-dark #win-comms .tc-talk-arena-errbar {
      background: #151515 !important;
      color: #f5f5f5 !important;
      border-color: #2e2e2e !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-mention-chip,
    body.tc-dark #win-comms .tc-talk-mention-chip,
    html[data-theme="dark"] #win-comms .tc-talk-cand-btn,
    body.tc-dark #win-comms .tc-talk-cand-btn,
    html[data-theme="dark"] #win-comms .tc-talk-arena-col,
    body.tc-dark #win-comms .tc-talk-arena-col,
    html[data-theme="dark"] #win-comms .tc-talk-arena-swap,
    body.tc-dark #win-comms .tc-talk-arena-swap {
      background: #1a1a1a !important;
      color: #f5f5f5 !important;
      border-color: #2e2e2e !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-arena-col.is-winner,
    body.tc-dark #win-comms .tc-talk-arena-col.is-winner {
      border-color: #ffffff !important;
      background: rgba(255, 255, 255, 0.08) !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-cand-btn:hover,
    body.tc-dark #win-comms .tc-talk-cand-btn:hover {
      background: #ffffff !important;
      color: #000000 !important;
      border-color: #ffffff !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-mention-chip-rm,
    body.tc-dark #win-comms .tc-talk-mention-chip-rm,
    html[data-theme="dark"] #win-comms .tc-talk-arena-col-hdr,
    body.tc-dark #win-comms .tc-talk-arena-col-hdr,
    html[data-theme="dark"] #win-comms .tc-talk-arena-col-body,
    body.tc-dark #win-comms .tc-talk-arena-col-body {
      color: #f5f5f5 !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-bad-tok,
    body.tc-dark #win-comms .tc-talk-bad-tok {
      color: #f5f5f5 !important;
      text-decoration-color: #ffffff !important;
    }
    html[data-theme="dark"] #win-comms .tc-talk-composer-tip,
    body.tc-dark #win-comms .tc-talk-composer-tip {
      color: #a3a3a3 !important;
    }
    """


def render_talk_unified_html() -> str:
    """Return HTML markup for #win-call (Pop-Out PiP) and #win-comms (Unified Talk)."""
    return f"""
    <!-- ===================================================================== -->
    <!-- Window 4A: TinCan Talk Video Pop-Out PiP Shell                        -->
    <!-- ===================================================================== -->
    <div id="win-call" class="mesh-window tc-talk-pip-window hidden w-[760px] max-w-[96vw]" data-zen-window="true" data-window-id="win-call" style="top: 84px; right: 24px; z-index: 23;">
      <!--TC_TITLEBAR {_CALL_TITLEBAR_SPEC}-->
      <div id="call" class="window-body tc-talk-pip-body">
        <div class="tc-talk-pip-toolbar">
          <span>Room:</span>
          <input id="roomInput" type="text" value="main" aria-label="WebRTC room name">
          <button type="button" onclick="copyInviteLink()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Copy Link</button>
          <span id="callStatusBadge" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Idle</span>
          <span id="cursorSyncBadge" class="tc-talk-pill-btn tc-talk-pill-btn--sm" title="Live peer cursor synchronization transport">&#x1F5B1;&#xFE0F; Cursors: LAN</span>
          <button type="button" onclick="startCall('video')" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">&#x1F3A5; Video</button>
          <button type="button" onclick="startCall('voice')" class="tc-talk-pill-btn tc-talk-pill-btn--sm">&#x1F399;&#xFE0F; Voice</button>
          <button type="button" id="shareScreenBtn" onclick="startScreenShare()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">&#x1F5A5;&#xFE0F; Share Screen</button>
          <button type="button" id="stopScreenBtn" onclick="stopScreenShare()" class="hidden tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--amber">&#x23F9; Stop Screen</button>
          <button type="button" id="muteBtn" onclick="toggleMute()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">&#x1F507; Mute Mic</button>
          <button type="button" id="camBtn" onclick="toggleCamera()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">&#x1F4F7; Toggle Cam</button>
          <button type="button" onclick="hangupCall()" class="tc-talk-pill-btn tc-talk-pill-btn--sm" style="background:#dc2626;color:#ffffff;border-color:#dc2626;">&#x23F9; End</button>
        </div>

        <div id="talkPipStageHost"></div>

        <div>
          <div class="tc-talk-section-hdr" style="margin-bottom:4px;"><span>Active Room &amp; UDP Streams</span></div>
          <div id="roomPeersGrid">
            <div style="opacity:0.7;text-align:center;">No active peers connected to this room yet.</div>
          </div>
        </div>
      </div>
    </div>

    <!-- ===================================================================== -->
    <!-- Window 4B: TinCan Talk Unified (3-Column Aeonik Celadon & Ink Shell)  -->
    <!-- ===================================================================== -->
    <div id="win-comms" class="mesh-window tc-talk-window w-[1360px] max-w-[96vw]" data-zen-window="true" data-window-id="win-comms" style="top: 64px; left: 48px; z-index: 23;">
      <!--TC_TITLEBAR {_COMMS_TITLEBAR_SPEC}-->
      <div id="talkTofuPopover" class="tc-talk-tofu-popover hidden" role="dialog" aria-label="Ed25519 TOFU Safety Fingerprint">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <strong style="font-size:12px;">Ed25519 TOFU Safety Fingerprint</strong>
          <button type="button" onclick="toggleTalkTofuPopover(false)" class="tc-talk-icon-circle" title="Close">&#x2715;</button>
        </div>
        <div id="talkTofuEmojiGrid" class="tc-talk-tofu-emojis">&#x1F332; &#x1F510; &#x26A1; &#x1F6F0;&#xFE0F;</div>
        <div id="talkTofuKeyMeta" style="font-family:var(--tc-mono);font-size:10px;word-break:break-all;color:var(--tc-talk-muted);">tc:ed25519:local-session</div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:8px;">
          <span id="talkTofuPinState" style="font-family:var(--tc-mono);font-size:10px;">Pinned via TOFU</span>
          <button type="button" onclick="reverifyTalkTofuPin()" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">Pin / Re-verify</button>
        </div>
      </div>

      <div class="window-body tc-talk-body">
        <!-- Left Rail (228px) -->
        <aside class="tc-talk-rail">
          <div class="tc-talk-card tc-talk-roster-card">
            <div>
              <div class="tc-talk-section-hdr">
                <span>Channels</span>
                <button type="button" onclick="promptNewChatChannel()" class="tc-talk-icon-circle" title="Create channel">+</button>
              </div>
              <div id="chatChannelsList">
                <button type="button" data-channel="main" onclick="selectChatTarget('channel', 'main', '#main')" class="tc-talk-chan-btn is-active"><span>#main</span></button>
                <button type="button" data-channel="architecture" onclick="selectChatTarget('channel', 'architecture', '#architecture')" class="tc-talk-chan-btn"><span>#architecture</span></button>
                <button type="button" data-channel="cyberspace" onclick="selectChatTarget('channel', 'cyberspace', '#cyberspace')" class="tc-talk-chan-btn"><span>#cyberspace</span></button>
                <button type="button" data-channel="arena" onclick="selectChatTarget('channel', 'arena', '#arena')" class="tc-talk-chan-btn"><span>#arena</span></button>
              </div>
            </div>

            <div class="tc-talk-divider"></div>

            <div class="tc-talk-people-wrap">
              <div class="tc-talk-section-hdr">
                <span>People in Room</span>
                <button type="button" onclick="refreshCommsPeopleRoster()" class="tc-talk-icon-circle" title="Refresh people roster">&#x21BB;</button>
              </div>
              <div id="chatPeopleList">
                <div style="font-family:var(--tc-mono);font-size:10px;color:var(--tc-talk-faint);">Loading room people...</div>
              </div>
            </div>

            <div id="talkTofuFooter" class="tc-talk-tofu-footer">
              <div id="talkTofuPinnedCount" style="font-weight:600;">TOFU Pinned: 0 peers</div>
              <div style="color:var(--tc-talk-muted);">Relay: Online &middot; Blind E2EE</div>
            </div>
          </div>

          <!-- Docked Huddle Mini-Bar -->
          <div id="talkHuddleMiniDock" class="tc-talk-card tc-talk-huddle-dock hidden">
            <div class="tc-talk-dock-status">
              <span style="display:inline-flex;align-items:center;gap:6px;">
                <span id="talkDockConnDot" class="tc-talk-dot tc-talk-dot--green"></span>
                <span id="talkDockConnTxt">CONNECTED &middot; LAN</span>
              </span>
              <button type="button" id="talkDevicePickerBtn" onclick="toggleTalkDevicePopover()" class="tc-talk-dev-btn" title="Switch mic or camera">&#x2699; Dev</button>
            </div>
            <div>
              <div id="talkDockRoomTitle" class="tc-talk-dock-title">#main Huddle</div>
              <div id="talkDockRoomSub" class="tc-talk-dock-sub">0 peers &middot; X25519 UDP</div>
            </div>
            <div class="tc-talk-dock-btns">
              <button type="button" id="talkDockMicBtn" onclick="talkDockToggleMic()" class="tc-talk-circ-btn" title="Mute / Unmute Mic">MIC</button>
              <button type="button" id="talkDockEarBtn" onclick="toggleTalkDeafen()" class="tc-talk-circ-btn" title="Deafen / Undeafen">EAR</button>
              <button type="button" id="talkDockCamBtn" onclick="talkDockToggleCam()" class="tc-talk-circ-btn" title="Toggle Camera">CAM</button>
              <button type="button" id="talkDockScrBtn" onclick="toggleTalkScreenShare()" class="tc-talk-circ-btn" title="Share / Stop Screen">SCR</button>
              <button type="button" id="talkDockEndBtn" onclick="leaveTalkHuddle()" class="tc-talk-circ-btn tc-talk-circ-btn--end" title="End Huddle">END</button>
            </div>
            <div id="talkDevicePopover" class="tc-talk-dev-popover hidden">
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
                <strong>Audio &amp; Video Devices</strong>
                <button type="button" onclick="toggleTalkDevicePopover(false)" class="tc-talk-icon-circle">&#x2715;</button>
              </div>
              <label style="display:block;font-family:var(--tc-mono);font-size:10px;margin-bottom:3px;">Microphone</label>
              <select id="talkMicDeviceSelect" style="width:100%;margin-bottom:8px;font-size:11px;"></select>
              <label style="display:block;font-family:var(--tc-mono);font-size:10px;margin-bottom:3px;">Camera</label>
              <select id="talkCamDeviceSelect" style="width:100%;margin-bottom:8px;font-size:11px;"></select>
              <button type="button" onclick="applyTalkDeviceSelection()" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink" style="width:100%;justify-content:center;">Apply Devices</button>
            </div>
          </div>
        </aside>

        <!-- Center Pane -->
        <section class="tc-talk-center">
          <!-- Context Header -->
          <div class="tc-talk-card tc-talk-ctx-header">
            <div class="tc-talk-ctx-left">
              <span id="chatActiveTargetBanner">#main · Broadcast</span>
              <span id="talkCtxSub" class="tc-talk-ctx-sub">Encrypted Mesh Room</span>
              <select id="chatChannelSelect" onchange="onChatModeSelectChange(this.value)" aria-label="Chat routing mode">
                <option value="room">Room Channel</option>
                <option value="direct">Direct Sealed P2P</option>
              </select>
              <input id="chatDirectPeerInput" type="text" placeholder="Peer ID or @handle" class="hidden" oninput="onChatDirectPeerInputChange(this.value)" onchange="onChatDirectPeerInputChange(this.value)">
            </div>
            <div class="tc-talk-ctx-actions">
              <button type="button" id="talkCtxHuddleBtn" onclick="toggleTalkHuddle()" class="tc-talk-pill-btn tc-talk-pill-btn--ink">
                <span class="tc-talk-dot tc-talk-dot--green"></span>
                <span>Huddle</span>
              </button>
              <button type="button" id="talkCtxShareBtn" onclick="toggleTalkScreenShare()" class="tc-talk-pill-btn">Share Screen</button>
              <button type="button" id="talkCtxThreadBtn" onclick="toggleTalkThreadDrawer()" class="tc-talk-pill-btn">Thread (0)</button>
            </div>
          </div>

          <!-- Collapsible Video / Screen Stage Mount -->
          <div id="talkVideoStageMount" class="hidden">
            <div id="talkLiveStageRoot" class="tc-talk-card tc-talk-stage-card">
              <div class="tc-talk-stage-hdr">
                <div class="tc-talk-stage-title">
                  <span class="tc-talk-dot tc-talk-dot--green"></span>
                  <span id="screenSharerLabel">LIVE STAGE &middot; Ready</span>
                </div>
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:6px;">
                  <button type="button" id="talkStatsBtn" onclick="toggleTalkStatsPopover()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">RTT: --ms</button>
                  <button type="button" id="togglePeerClicksBtn" onclick="toggleAllowPeerClicks()" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">&#x1F5B1;&#xFE0F; Peer Clicks: ON</button>
                  <button type="button" id="talkInkBtn" onclick="toggleTalkInkMode()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Ink: OFF</button>
                  <button type="button" id="talkFullscreenBtn" onclick="toggleScreenFullscreen()" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Fullscreen</button>
                </div>
              </div>

              <div id="talkStatsPopover" class="tc-talk-stats-popover hidden">
                <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">
                  <strong>WebRTC Link Stats</strong>
                  <button type="button" onclick="toggleTalkStatsPopover(false)" class="tc-talk-icon-circle">&#x2715;</button>
                </div>
                <div id="talkStatsBody">No active RTCPeerConnection.</div>
              </div>

              <div id="talkStageBody" class="tc-talk-stage-body is-cam-grid">
                <div id="screenShareStage" class="hidden">
                  <div id="screenShareContainer">
                    <video id="remoteScreenVideo" autoplay playsinline muted></video>
                    <div id="screenPointerOverlay"></div>
                    <canvas id="talkInkCanvas"></canvas>
                    <div id="talkStageReactionsLayer" class="tc-talk-stage-reactlayer"></div>
                    <button type="button" id="unmuteScreenBtn" onclick="unmuteRemoteScreen()" class="hidden tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--amber" style="position:absolute;top:10px;right:10px;z-index:35;">&#x1F50A; Unmute</button>
                    <div class="tc-talk-stage-reactbar">
                      <button type="button" onclick="sendTalkReaction('', '👍', true)" class="tc-talk-stage-reactbtn" title="Thumbs up">&#x1F44D;</button>
                      <button type="button" onclick="sendTalkReaction('', '🔥', true)" class="tc-talk-stage-reactbtn" title="Fire">&#x1F525;</button>
                      <button type="button" onclick="sendTalkReaction('', '😂', true)" class="tc-talk-stage-reactbtn" title="Laugh">&#x1F602;</button>
                      <button type="button" onclick="sendTalkReaction('', '👏', true)" class="tc-talk-stage-reactbtn" title="Clap">&#x1F44F;</button>
                      <button type="button" onclick="sendTalkReaction('', '✋', true)" class="tc-talk-stage-reactbtn" title="Raise Hand">&#x270B;</button>
                    </div>
                  </div>
                </div>

                <div id="talkCamTiles">
                  <div id="talkLocalTile" class="tc-talk-cam-tile">
                    <div id="talkLocalAvatar" class="tc-talk-avatar-badge">YO</div>
                    <video id="localVideo" autoplay playsinline muted></video>
                    <div class="tc-talk-tile-hud">
                      <span class="tc-talk-tile-name">You (<span id="localPeerLabel">you</span>)</span>
                      <span class="tc-talk-speaking-pill">SPEAKING</span>
                    </div>
                  </div>
                  <div id="talkRemoteTile" class="tc-talk-cam-tile">
                    <div id="talkRemoteAvatar" class="tc-talk-avatar-badge">PR</div>
                    <video id="remoteVideo" autoplay playsinline></video>
                    <div class="tc-talk-gain-wrap">
                      <span>Vol</span>
                      <input id="talkRemoteGainSlider" type="range" min="0" max="200" value="100" oninput="setTalkPeerGain('remote', this.value)" style="width:62px;" aria-label="Remote peer volume">
                      <span id="talkRemoteGainVal">100%</span>
                    </div>
                    <div class="tc-talk-tile-hud">
                      <span class="tc-talk-tile-name"><span id="remotePeerLabel">waiting for peer...</span></span>
                      <span class="tc-talk-speaking-pill">SPEAKING</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Grouped Chat Stream -->
          <div class="tc-talk-card tc-talk-stream-card">
            <div id="chatMessagesList">
              <div style="font-family:var(--tc-mono);font-size:11px;color:var(--tc-talk-faint);">No messages yet. Select a #channel or a person on the left to chat.</div>
            </div>
            <button type="button" id="talkJumpLatestBtn" onclick="scrollTalkToBottom(true)" class="tc-talk-jump-btn hidden">&#x2193; 0 new messages</button>
            <div id="talkTypingBar"></div>
          </div>

          <!-- Multiline Composer -->
          <div class="tc-talk-card tc-talk-composer-card">
            <div id="talkSlashPalette" class="tc-talk-palette hidden" role="listbox" aria-label="Slash commands"></div>
            <div id="talkMentionPalette" class="tc-talk-palette hidden" role="listbox" aria-label="Mention peer"></div>
            <div id="talkReplyBanner" class="tc-talk-reply-banner hidden">
              <span id="talkReplyText" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"></span>
              <button type="button" onclick="clearTalkReply()" class="tc-talk-icon-circle">&#x2715;</button>
            </div>
            <div id="talkMentionChips" class="tc-talk-mention-chips hidden" aria-label="Bound model chips"></div>
            <div id="talkMentionValidation" class="tc-talk-mention-val hidden" aria-live="polite"></div>
            <div class="tc-talk-composer-row">
              <textarea id="chatInput" rows="1" aria-autocomplete="list" aria-expanded="false" aria-controls="talkMentionPalette" placeholder="Message #main · type / for commands, @ to mention..." oninput="onTalkComposerInput(this)" onkeydown="onTalkComposerKeydown(event)"></textarea>
              <div class="tc-talk-composer-actions">
                <button type="button" onclick="toggleTalkSlashPalette()" class="tc-talk-pill-btn tc-talk-pill-btn--sm" title="Slash commands">/cmd</button>
                <button type="button" id="talkTtsToggleBtn" onclick="toggleTalkTts()" class="tc-talk-pill-btn tc-talk-pill-btn--sm" title="Speak outgoing messages via TTS">TTS</button>
                <button type="button" id="talkSendBtn" onclick="sendChatMessage()" class="tc-talk-send-btn"><span>Send</span><span>&#x21B5;</span></button>
              </div>
            </div>
            <div id="talkComposerTip" class="tc-talk-composer-tip">Tip: tag @model @model in any prompt to run an Arena match.</div>
          </div>
        </section>

        <!-- Right Collapsible Huddle Thread Drawer (264px) -->
        <aside id="talkThreadDrawer" class="tc-talk-card hidden">
          <div class="tc-talk-section-hdr" style="margin-bottom:0;">
            <span style="font-size:11px;color:var(--tc-talk-ink);">Huddle Thread</span>
            <button type="button" onclick="toggleTalkThreadDrawer(false)" class="tc-talk-icon-circle" title="Close thread">&#x2715;</button>
          </div>
          <div class="tc-talk-divider"></div>
          <div id="talkThreadSummaryCard" class="tc-talk-thread-summary">
            <div style="display:flex;align-items:center;gap:6px;font-weight:600;">
              <span class="tc-talk-dot tc-talk-dot--green"></span>
              <span id="talkThreadSummaryTitle">Huddle Ready</span>
            </div>
            <div id="talkThreadSummarySub" style="font-family:var(--tc-mono);font-size:10px;color:var(--tc-talk-muted);margin-top:3px;">0 peers &middot; #main</div>
          </div>
          <div id="talkThreadList">
            <div style="font-family:var(--tc-mono);font-size:11px;color:var(--tc-talk-faint);">Click Thread on any message or start a Huddle to collaborate here.</div>
          </div>
          <textarea id="talkThreadInput" rows="1" placeholder="Reply in thread..." onkeydown="onTalkThreadKeydown(event)"></textarea>
        </aside>
      </div>
    </div>
    """


def render_talk_unified_script() -> str:
    """Return raw JavaScript (no <script> tags) for unified TinCan Talk + Video."""
    return r"""
    // =========================================================================
    // TinCan Talk Unified — Grouped Chat, HITL, Audio Analyser, Ink & PiP
    // =========================================================================
    let chatMsgCount = 0;
    const seenChatIds = new Set();
    const chatStreamsByTarget = new Map();
    const customChatChannels = ['main', 'architecture', 'cyberspace', 'arena'];
    let activeChatTarget = { mode: 'channel', id: 'main', label: '#main', peerId: '' };

    const talkUnreadByTarget = new Map();
    const talkFirstUnreadMsgId = new Map();
    const talkReactionsByMsg = new Map(); // msg_id -> Map<emoji, { serverCount: number, liveOps: Map<string, number>, mine: boolean }>
    const talkTypingPeers = new Map(); // targetKey -> Map<peer, expiresAt>
    let talkLatestRoster = [];
    let talkActiveReplyTo = null;
    let talkActiveThreadId = null;
    let talkThreadDrawerOpen = false;
    let talkTtsEnabled = false;
    let talkIsDeafened = false;
    let talkHuddleActive = false;
    let talkHuddleStartedAt = null;
    let talkStageExpanded = false;
    let talkIsPoppedOut = false;
    let talkInkMode = false;
    let talkInkStrokes = [];
    let talkInkAnimating = false;
    let talkLastTypingSent = 0;
    let talkHitlActions = [];
    let talkJumpNewCount = 0;
    let talkPinnedToBottom = true;
    let talkSlashIdx = 0;
    let talkMentionIdx = 0;
    let talkSlashMatches = [];
    let talkMentionMatches = [];
    let talkArenaModels = [];
    let talkMentionBindings = Object.create(null);
    const talkArenaCardsById = new Map();
    const TALK_ARENA_SIDES = ['A', 'B', 'C', 'D'];
    const TALK_FALLBACK_MODELS = [
      { id: 'gemini-brain', name: 'Gemini 2.5 Flash (Configured)', model: 'google/gemini-2.5-flash', kind: 'configured' },
      { id: 'claude-brain', name: 'Claude 3.7 Sonnet (Configured)', model: 'anthropic/claude-3.7-sonnet', kind: 'configured' },
      { id: 'openai-brain', name: 'GPT-4o (Configured)', model: 'openai/gpt-4o', kind: 'configured' },
      { id: 'anthropic/claude-3.7-sonnet', name: 'Anthropic Claude 3.7 Sonnet', gateway: 'openrouter' },
      { id: 'openai/gpt-4o', name: 'OpenAI GPT-4o', gateway: 'openrouter' },
      { id: 'deepseek/deepseek-r1', name: 'DeepSeek R1', gateway: 'openrouter' },
      { id: 'nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic', name: 'DeepSeek V4.1 Flash Heretic', gateway: 'heretic', uncensored: true },
      { id: 'nanogpt/TEE/deepseek-v4.1-flash', name: 'DeepSeek V4.1 Flash TEE', gateway: 'tee', tee: true },
    ];

    const talkAudioState = {
      ctx: null,
      analysers: new Map(), // peerKey -> { analyser, gainNode, source, streamId, timer }
      gains: new Map(),     // peerKey -> number (0..2)
    };

    const TALK_SLASH_CMDS = [
      { cmd: '/call', desc: 'Start video + audio call in active room' },
      { cmd: '/huddle', desc: 'Start audio-first huddle in active channel' },
      { cmd: '/screen', desc: 'Share desktop screen in stage' },
      { cmd: '/say', desc: 'Send & speak message via TTS' },
      { cmd: '/ask', desc: 'Query Gemini Brain directly into chat' },
      { cmd: '/hand', desc: 'Raise hand for Mentor review' },
      { cmd: '/skill', desc: 'Inspect or run a SKILL.md bundle (/skill <name> [prompt])' },
      { cmd: '/loop', desc: 'Plan or run Skill Graph Loop (/loop plan|run <graph_id> --budget N --hitl #ch)' },
    ];

    function _talkEsc(str) {
      if (typeof escapeHtml === 'function') return escapeHtml(str);
      if (str === null || str === undefined) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }

    function _talkNormalizeTs(raw, fallback = null) {
      if (raw === undefined || raw === null || raw === '') {
        return fallback !== null ? fallback : Date.now();
      }
      const n = Number(raw);
      if (!Number.isFinite(n) || n <= 0) {
        return fallback !== null ? fallback : Date.now();
      }
      return n < 1e12 ? Math.round(n * 1000) : n;
    }

    function _talkDataAttr(el, name) {
      if (!el) return '';
      if (typeof el.getAttribute === 'function') {
        const v = el.getAttribute(name);
        if (v !== null && v !== undefined) return String(v);
      }
      if (el.dataset) {
        const camel = name.replace(/^data-/, '').replace(/-([a-z])/g, (_, c) => c.toUpperCase());
        if (el.dataset[camel] !== undefined) return String(el.dataset[camel]);
      }
      return '';
    }

    function _talkElAction(el, ev) {
      const act = _talkDataAttr(el, 'data-talk-action');
      if (!act) return false;
      if (act === 'call-peer' && ev && typeof ev.stopPropagation === 'function') {
        ev.stopPropagation();
      }
      if (act === 'react') {
        sendTalkReaction(_talkDataAttr(el, 'data-msg-id'), _talkDataAttr(el, 'data-emoji') || '👍', false);
      } else if (act === 'retry') {
        retryTalkMessage(_talkDataAttr(el, 'data-msg-id'));
      } else if (act === 'delete') {
        deleteTalkMessage(_talkDataAttr(el, 'data-msg-id'));
      } else if (act === 'reply') {
        setTalkReply(_talkDataAttr(el, 'data-msg-id'));
      } else if (act === 'thread') {
        openTalkThread(_talkDataAttr(el, 'data-msg-id'));
      } else if (act === 'speak') {
        talkSpeakMessage(_talkDataAttr(el, 'data-msg-id'));
      } else if (act === 'select-channel') {
        const ch = _talkDataAttr(el, 'data-channel') || 'main';
        const lbl = _talkDataAttr(el, 'data-channel-label') || ('#' + ch);
        selectChatTarget('channel', ch, lbl);
      } else if (act === 'select-dm') {
        const pid = _talkDataAttr(el, 'data-dm-peer');
        const lbl = _talkDataAttr(el, 'data-peer-label') || pid;
        selectChatTarget('direct', pid, lbl);
      } else if (act === 'call-peer') {
        const pid = _talkDataAttr(el, 'data-dm-peer');
        const lbl = _talkDataAttr(el, 'data-peer-label') || pid;
        talkCallPeer(pid, lbl);
      } else if (act === 'slash-cmd') {
        applyTalkSlashCmd(_talkDataAttr(el, 'data-slash-cmd'));
      } else if (act === 'mention') {
        applyTalkMention(_talkDataAttr(el, 'data-handle'), _talkDataAttr(el, 'data-model-id'));
      } else if (act === 'rm-chip') {
        _talkRemoveMentionChip(_talkDataAttr(el, 'data-short-low'));
      } else if (act === 'pick-cand') {
        _talkReplaceMentionToken(_talkDataAttr(el, 'data-raw-handle'), _talkDataAttr(el, 'data-model-id'), _talkDataAttr(el, 'data-short-name'));
      } else if (act === 'arena-blind') {
        const card = talkArenaCardsById.get(_talkDataAttr(el, 'data-card-id'));
        if (card) { card.blind = !card.blind; _renderActiveChatStream(); }
      } else if (act === 'arena-rerun') {
        const card = talkArenaCardsById.get(_talkDataAttr(el, 'data-card-id'));
        if (card && !card.running) {
          _talkRunInlineArena(card.models, card.prompt, card.targetKey, card.overflow || [], card.cardId);
        }
      } else if (act === 'arena-vote') {
        _talkVoteArenaCard(_talkDataAttr(el, 'data-card-id'), _talkDataAttr(el, 'data-side'));
      } else if (act === 'arena-swap') {
        const card = talkArenaCardsById.get(_talkDataAttr(el, 'data-card-id'));
        const idx = Number(_talkDataAttr(el, 'data-side-idx'));
        const nextId = el && el.value ? String(el.value) : '';
        if (card && nextId && Number.isFinite(idx) && !card.running) {
          if (card.models.some((m, i) => i !== idx && m.id === nextId)) {
            _renderActiveChatStream();
            return false;
          }
          const chosen = _talkGetArenaModels().find((m) => m.id === nextId);
          if (chosen) {
            const nextModels = card.models.slice();
            nextModels[idx] = chosen;
            _talkRunInlineArena(nextModels, card.prompt, card.targetKey, card.overflow || [], card.cardId);
          }
        }
      } else if (act === 'hitl') {
        const seqRaw = _talkDataAttr(el, 'data-hitl-seq');
        const idRaw = _talkDataAttr(el, 'data-hitl-id');
        const hitlAct = _talkDataAttr(el, 'data-hitl-action');
        const target = (seqRaw !== '' && Number.isFinite(Number(seqRaw))) ? Number(seqRaw) : idRaw;
        actOnTalkHitl(target, hitlAct);
      } else if (act === 'sgl-hitl') {
        const runId = _talkDataAttr(el, 'data-sgl-run-id');
        const decision = _talkDataAttr(el, 'data-sgl-decision') || 'approve';
        const seqRaw = _talkDataAttr(el, 'data-hitl-seq');
        const idRaw = _talkDataAttr(el, 'data-hitl-id');
        const target = (seqRaw !== '' && Number.isFinite(Number(seqRaw))) ? Number(seqRaw) : idRaw;
        actOnTalkSglHitl(runId, decision, target);
      }
      return false;
    }
    if (typeof window !== 'undefined') window._talkElAction = _talkElAction;

    function _talkUuid() {
      if (typeof crypto !== 'undefined' && crypto && typeof crypto.randomUUID === 'function') {
        return crypto.randomUUID();
      }
      return 'msg-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
    }

    function _talkStorageGet(key) {
      try {
        if (typeof localStorage !== 'undefined' && localStorage) return localStorage.getItem(key);
      } catch (e) {}
      return null;
    }

    function _talkStorageSet(key, val) {
      try {
        if (typeof localStorage !== 'undefined' && localStorage) localStorage.setItem(key, val);
      } catch (e) {}
    }

    function _talkRoomName() {
      const rEl = document.getElementById('roomInput');
      const v = rEl && rEl.value ? String(rEl.value).trim() : '';
      return v || (typeof currentRoom !== 'undefined' && currentRoom ? currentRoom : 'main');
    }

    function _talkSelfId() {
      return typeof myPeerId !== 'undefined' && myPeerId ? myPeerId : 'peer-self';
    }

    function _talkSenderName() {
      if (typeof getVerifiedDisplayName === 'function') return getVerifiedDisplayName();
      return _talkSelfId();
    }

    function _talkInitials(name) {
      const clean = String(name || '?').replace(/^@+/, '').trim();
      if (!clean) return '??';
      const parts = clean.split(/[\s._-]+/).filter(Boolean);
      if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
      return clean.slice(0, 2).toUpperCase();
    }

    function _talkFormatInlineCode(text) {
      const escaped = _talkEsc(text);
      return escaped.replace(/`([^`\n]+)`/g, '<code class="tc-talk-inline-code">$1</code>');
    }

    function _talkSaveCache(targetKey = null) {
      const key = targetKey || _activeChatKey();
      const rows = (chatStreamsByTarget.get(key) || []).slice(-80);
      _talkStorageSet('tincan_talk_cache_' + _talkRoomName() + '_' + key, JSON.stringify(rows));
    }

    function _talkLoadCache(key) {
      const raw = _talkStorageGet('tincan_talk_cache_' + _talkRoomName() + '_' + key);
      if (!raw) return;
      try {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length && !(chatStreamsByTarget.get(key) || []).length) {
          chatStreamsByTarget.set(key, parsed.slice(-150));
          for (const m of parsed) {
            if (m && m.msg_id) seenChatIds.add(`${key}::${m.msg_id}`);
          }
        }
      } catch (e) {}
    }

    function _activeChatKey() {
      return activeChatTarget.mode === 'direct'
        ? `dm:${activeChatTarget.peerId || activeChatTarget.id}`
        : `channel:${activeChatTarget.id || 'main'}`;
    }

    function _talkIsNearBottom(list) {
      if (!list || typeof list.scrollHeight !== 'number') return true;
      return (list.scrollHeight - list.scrollTop - (list.clientHeight || 0)) <= 80;
    }

    function scrollTalkToBottom(force = false) {
      const list = document.getElementById('chatMessagesList');
      if (!list) return;
      if (force || _talkIsNearBottom(list)) {
        list.scrollTop = list.scrollHeight;
        talkPinnedToBottom = true;
        talkJumpNewCount = 0;
        const jBtn = document.getElementById('talkJumpLatestBtn');
        if (jBtn) jBtn.classList.add('hidden');
      }
    }
    if (typeof window !== 'undefined') window.scrollTalkToBottom = scrollTalkToBottom;

    function _talkUpdateTitlebarLabel() {
      if (typeof document.querySelector !== 'function') return;
      const tEl = document.querySelector('#win-comms .tc-titlebar__title');
      if (tEl) {
        const suffix = activeChatTarget.mode === 'direct'
          ? ('DM ' + (activeChatTarget.label || activeChatTarget.peerId || 'peer'))
          : ('#' + (activeChatTarget.id || 'main'));
        tEl.innerText = 'TinCan Talk · ' + suffix;
      }
    }

    function _getTalkReactionCount(entry) {
      if (!entry) return 0;
      let delta = 0;
      if (entry.liveOps && typeof entry.liveOps.values === 'function') {
        for (const d of entry.liveOps.values()) delta += Number(d || 0);
      }
      return Math.max(0, Number(entry.serverCount || 0) + delta);
    }

    function _talkReactionHtml(msgId) {
      const rMap = talkReactionsByMsg.get(msgId);
      if (!rMap || !rMap.size) return '';
      const pills = [];
      const msgIdAttr = _talkEsc(msgId);
      for (const [emoji, entry] of rMap.entries()) {
        const count = _getTalkReactionCount(entry);
        if (count <= 0) continue;
        const emojiEsc = _talkEsc(emoji);
        pills.push(
          `<button type="button" data-talk-action="react" data-msg-id="${msgIdAttr}" data-emoji="${emojiEsc}" onclick="return _talkElAction(this, event);" class="tc-talk-react-pill${entry.mine ? ' is-mine' : ''}">${emojiEsc} <span>${count}</span></button>`
        );
      }
      if (!pills.length) return '';
      return `<div class="tc-talk-reactions-row">${pills.join('')}</div>`;
    }

    function _talkIsSglHitlAction(a) {
      if (!a) return false;
      if (a.action_type === 'sgl_hitl') return true;
      if (String(a.sender || '').startsWith('sgl:')) return true;
      if (String(a.sender_alias || '').startsWith('sgl:')) return true;
      return /^SGL\s+HITL\s+\[/i.test(String(a.command || ''));
    }

    function _talkExtractSglRunId(a) {
      if (!a) return '';
      if (a.sgl_run_id) return String(a.sgl_run_id).trim();
      const alias = String(a.sender_alias || '').trim();
      if (alias.startsWith('sgl:')) return alias.slice(4).trim();
      const cmdMatch = String(a.command || '').match(/^SGL\s+HITL\s+\[([^\]]+)\]/i);
      if (cmdMatch && cmdMatch[1]) return cmdMatch[1].trim();
      return '';
    }

    function _talkHitlCardsHtml() {
      const pending = (talkHitlActions || []).filter((a) => !a.status || a.status === 'pending_approval');
      if (!pending.length) return '';
      return pending.map((a) => {
        const who = _talkEsc(String(a.sender_alias || a.sender || 'peer').replace(/^@+/, '') || 'peer');
        const cmd = _talkEsc(a.command || a.action_type || 'Remote Action');
        const hasSeq = a.seq !== undefined && a.seq !== null && a.seq !== '';
        const seqNum = hasSeq ? Number(a.seq) : Number(a.id);
        const seq = Number.isFinite(seqNum) ? seqNum : 0;
        const hitlId = a.id != null ? String(a.id) : String(seq);
        const seqAttr = _talkEsc(String(seq));
        const idAttr = _talkEsc(hitlId);
        if (_talkIsSglHitlAction(a)) {
          const runId = _talkExtractSglRunId(a);
          if (runId) {
            const runIdAttr = _talkEsc(runId);
            return `
              <div class="tc-talk-hitl-card" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}" data-sgl-run-id="${runIdAttr}">
                <div style="display:flex;align-items:center;gap:10px;min-width:0;flex:1;">
                  <span class="tc-talk-hitl-badge">HITL GATE</span>
                  <span style="font-size:12px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${who} &mdash; ${cmd}</span>
                </div>
                <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
                  <button type="button" data-talk-action="sgl-hitl" data-sgl-decision="approve" data-sgl-run-id="${runIdAttr}" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">Approve &amp; Resume</button>
                  <button type="button" data-talk-action="sgl-hitl" data-sgl-decision="abort" data-sgl-run-id="${runIdAttr}" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Abort</button>
                </div>
              </div>
            `;
          }
        }
        return `
          <div class="tc-talk-hitl-card" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}">
            <div style="display:flex;align-items:center;gap:10px;min-width:0;flex:1;">
              <span class="tc-talk-hitl-badge">HITL GATE</span>
              <span style="font-size:12px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">Peer Action from @${who} &mdash; ${cmd}</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
              <button type="button" data-talk-action="hitl" data-hitl-action="trigger" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">Approve &amp; Run</button>
              <button type="button" data-talk-action="hitl" data-hitl-action="dismiss" data-hitl-seq="${seqAttr}" data-hitl-id="${idAttr}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Dismiss</button>
            </div>
          </div>
        `;
      }).join('');
    }

    function _renderActiveChatStream() {
      const list = document.getElementById('chatMessagesList');
      if (!list) return;
      const key = _activeChatKey();
      const rows = chatStreamsByTarget.get(key) || [];
      const counter = document.getElementById('chatCounterBadge');
      if (counter) counter.innerText = `${rows.length} message${rows.length === 1 ? '' : 's'}`;

      const wasNearBottom = _talkIsNearBottom(list);
      const hitlHtml = _talkHitlCardsHtml();

      if (!rows.length && !hitlHtml) {
        const emptyLabel = activeChatTarget.mode === 'direct'
          ? `No direct sealed messages with ${activeChatTarget.label || activeChatTarget.peerId} yet.`
          : `No messages in #${activeChatTarget.id || 'main'} yet. Say hello to peers in the room.`;
        list.innerHTML = `<div style="font-family:var(--tc-mono);font-size:11px;color:var(--tc-talk-faint);">${_talkEsc(emptyLabel)}</div>`;
        return;
      }

      const byId = new Map();
      for (const r of rows) {
        if (r && r.msg_id) byId.set(r.msg_id, r);
      }

      const firstUnreadId = talkFirstUnreadMsgId.get(key) || null;
      const parts = ['<div class="tc-talk-date-divider">TODAY &middot; ENCRYPTED STREAM</div>'];
      let prevSender = null;
      let prevTs = 0;

      for (const m of rows) {
        if (m && m.kind === 'arena_card') {
          const card = talkArenaCardsById.get(m.cardId);
          if (card) parts.push(_talkRenderInlineArenaCardHtml(card));
          prevSender = null;
          continue;
        }
        const ts = _talkNormalizeTs(m.timestamp);
        if (firstUnreadId && m.msg_id === firstUnreadId) {
          parts.push('<div class="tc-talk-date-divider tc-talk-date-divider--unread">TODAY &middot; NEW MESSAGES</div>');
          prevSender = null;
        }
        const grouped = prevSender === m.sender && (ts - prevTs) < 300000 && !m.reply_to;
        prevSender = m.sender;
        prevTs = ts;

        const timeStr = new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        const statusCls = m.status === 'pending' ? ' is-pending' : (m.status === 'failed' ? ' is-failed' : '');
        const msgId = _talkEsc(m.msg_id || '');
        const senderEsc = _talkEsc(m.sender || 'Peer');
        let replyPreviewText = m.reply_to_preview || '';
        if (!replyPreviewText && m.reply_to) {
          const isObjReply = typeof m.reply_to === 'object' && m.reply_to !== null;
          const replyObj = isObjReply ? m.reply_to : null;
          const replyId = isObjReply ? (replyObj.msg_id ? String(replyObj.msg_id) : '') : String(m.reply_to);
          let parentMsg = replyId ? byId.get(replyId) : null;
          if (!parentMsg && replyId) {
            for (const streamArr of chatStreamsByTarget.values()) {
              parentMsg = streamArr.find((x) => x.msg_id === replyId);
              if (parentMsg) break;
            }
          }
          if (replyObj && (replyObj.sender || replyObj.snippet || replyObj.text)) {
            const rSender = String(replyObj.sender || (parentMsg && parentMsg.sender) || 'Peer');
            const rSnippet = String(replyObj.snippet || replyObj.text || (parentMsg && parentMsg.text) || '').slice(0, 48);
            replyPreviewText = rSnippet ? `${rSender}: ${rSnippet}` : rSender;
          } else if (parentMsg) {
            const pSender = parentMsg.sender || 'Peer';
            const pSnippet = String(parentMsg.text || '').slice(0, 48);
            replyPreviewText = pSnippet ? `${pSender}: ${pSnippet}` : pSender;
          } else if (replyId) {
            replyPreviewText = `message ${replyId.slice(0, 10)}`;
          }
        }
        const replyHtml = replyPreviewText
          ? `<div class="tc-talk-reply-spine">Replying to ${_talkEsc(replyPreviewText)}</div>`
          : '';
        const pendingBadge = m.status === 'pending' ? ' <span title="Sending">&#x25F7;</span>' : '';
        const failedControls = m.status === 'failed'
          ? `<div style="display:flex;gap:6px;margin-top:4px;">
               <button type="button" data-talk-action="retry" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm tc-talk-pill-btn--ink">Retry</button>
               <button type="button" data-talk-action="delete" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm">Delete</button>
             </div>`
          : '';
        const threadCount = rows.filter((x) => x.thread_id && x.thread_id === m.msg_id).length;
        const threadPill = threadCount > 0
          ? `<button type="button" data-talk-action="thread" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-react-pill" style="margin-top:4px;">&#x1F9F5; ${threadCount} repl${threadCount === 1 ? 'y' : 'ies'}</button>`
          : '';

        const avatarOrGutter = grouped
          ? `<div class="tc-talk-msg-gutter">${_talkEsc(timeStr)}</div>`
          : `<div class="tc-talk-msg-avatar">${_talkEsc(_talkInitials(m.sender))}</div>`;
        const metaRow = grouped
          ? ''
          : `<div class="tc-talk-msg-meta"><span class="tc-talk-msg-author">${senderEsc}${m.isMe ? ' (you)' : ''}</span><span class="tc-talk-msg-time">${_talkEsc(timeStr)}${pendingBadge}</span></div>`;

        parts.push(`
          <div class="tc-talk-msg-row${grouped ? ' is-grouped' : ''}${statusCls}" data-msg-id="${msgId}">
            ${avatarOrGutter}
            <div class="tc-talk-msg-content">
              ${metaRow}
              ${replyHtml}
              <div class="tc-talk-msg-text">${_talkFormatInlineCode(m.text || '')}</div>
              ${_talkReactionHtml(m.msg_id)}
              ${threadPill}
              ${failedControls}
            </div>
            <div class="tc-talk-msg-actions">
              <button type="button" data-talk-action="react" data-msg-id="${msgId}" data-emoji="👍" onclick="return _talkElAction(this, event);" class="tc-talk-msg-actbtn" title="React">React</button>
              <button type="button" data-talk-action="reply" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-msg-actbtn" title="Reply">Reply</button>
              <button type="button" data-talk-action="thread" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-msg-actbtn" title="Open Thread">Thread</button>
              <button type="button" data-talk-action="speak" data-msg-id="${msgId}" onclick="return _talkElAction(this, event);" class="tc-talk-msg-actbtn" title="Speak aloud">Speak</button>
            </div>
          </div>
        `);
      }

      if (hitlHtml) parts.push(hitlHtml);
      list.innerHTML = parts.join('');

      if (wasNearBottom) {
        list.scrollTop = list.scrollHeight;
        talkPinnedToBottom = true;
        talkJumpNewCount = 0;
        const jBtn = document.getElementById('talkJumpLatestBtn');
        if (jBtn) jBtn.classList.add('hidden');
      } else if (talkJumpNewCount > 0) {
        const jBtn = document.getElementById('talkJumpLatestBtn');
        if (jBtn) {
          jBtn.innerText = `↓ ${talkJumpNewCount} new message${talkJumpNewCount === 1 ? '' : 's'}`;
          jBtn.classList.remove('hidden');
        }
      }
      _renderTalkThreadDrawer();
    }

    function _renderChatChannelsSidebar() {
      const host = document.getElementById('chatChannelsList');
      if (!host) return;
      const curKey = _activeChatKey();
      const activeRoom = _talkRoomName();
      const inLiveCall = talkHuddleActive || Boolean(
        (typeof pc !== 'undefined' && pc) ||
        (typeof localCameraStream !== 'undefined' && localCameraStream) ||
        (typeof localScreenStream !== 'undefined' && localScreenStream) ||
        (typeof remoteCameraStream !== 'undefined' && remoteCameraStream) ||
        (typeof remoteScreenStream !== 'undefined' && remoteScreenStream)
      );
      const livePeersCount = Math.max(1, talkLatestRoster.filter((p) => p.has_media).length + (inLiveCall ? 1 : 0));

      host.innerHTML = customChatChannels.map((ch) => {
        const chKey = `channel:${ch}`;
        const active = curKey === chKey;
        const unread = talkUnreadByTarget.get(chKey) || 0;
        const showLive = inLiveCall && ch === activeRoom;
        const liveHtml = showLive
          ? `<span class="tc-talk-chan-live"><span class="tc-talk-dot tc-talk-dot--green"></span>LIVE ${livePeersCount}</span>`
          : '';
        const unreadHtml = (!active && unread > 0)
          ? `<span class="tc-talk-unread-pill">${unread}</span>`
          : '';
        const chEsc = _talkEsc(ch);
        return `<button type="button" data-talk-action="select-channel" data-channel="${chEsc}" data-channel-label="#${chEsc}" onclick="return _talkElAction(this, event);" class="tc-talk-chan-btn${active ? ' is-active' : ''}"><span>#${chEsc}</span><span style="display:inline-flex;align-items:center;gap:4px;">${liveHtml}${unreadHtml}</span></button>`;
      }).join('');
    }

    function onChatModeSelectChange(mode) {
      const dmInput = document.getElementById('chatDirectPeerInput');
      if (mode === 'direct') {
        if (dmInput) dmInput.classList.remove('hidden');
        const targetPeer = (dmInput && dmInput.value.trim()) || activeChatTarget.peerId || '';
        activeChatTarget = { mode: 'direct', id: targetPeer, peerId: targetPeer, label: targetPeer || 'Direct Peer' };
      } else {
        if (dmInput) dmInput.classList.add('hidden');
        const ch = activeChatTarget.mode === 'channel' ? (activeChatTarget.id || 'main') : 'main';
        activeChatTarget = { mode: 'channel', id: ch, label: '#' + ch, peerId: '' };
      }
      clearTalkReply();
      talkActiveThreadId = null;
      talkJumpNewCount = 0;
      const jBtn = document.getElementById('talkJumpLatestBtn');
      if (jBtn) jBtn.classList.add('hidden');
      const key = _activeChatKey();
      talkUnreadByTarget.set(key, 0);
      _talkLoadCache(key);
      _updateChatBannerAndInputs();
      _renderChatChannelsSidebar();
      _renderActiveChatStream();
    }

    function onChatDirectPeerInputChange(rawVal) {
      const modeSel = document.getElementById('chatChannelSelect');
      const isDirect = (modeSel && modeSel.value === 'direct') || activeChatTarget.mode === 'direct';
      if (!isDirect) return;
      const dmInput = document.getElementById('chatDirectPeerInput');
      const targetPeer = String(rawVal !== undefined ? rawVal : (dmInput ? dmInput.value : '')).trim();
      if (activeChatTarget.mode === 'direct' && activeChatTarget.peerId === targetPeer) return;
      clearTalkReply();
      talkActiveThreadId = null;
      talkJumpNewCount = 0;
      const jBtn = document.getElementById('talkJumpLatestBtn');
      if (jBtn) jBtn.classList.add('hidden');
      activeChatTarget = {
        mode: 'direct',
        id: targetPeer,
        peerId: targetPeer,
        label: targetPeer || 'Direct Peer',
      };
      const key = _activeChatKey();
      talkUnreadByTarget.set(key, 0);
      _talkLoadCache(key);
      _updateChatBannerAndInputs();
      _renderChatChannelsSidebar();
      _renderActiveChatStream();
    }

    function _updateChatBannerAndInputs() {
      const banner = document.getElementById('chatActiveTargetBanner');
      const sel = document.getElementById('chatChannelSelect');
      const dmInput = document.getElementById('chatDirectPeerInput');
      const chatInput = document.getElementById('chatInput');
      const subEl = document.getElementById('talkCtxSub');
      const isDirect = activeChatTarget.mode === 'direct';
      if (sel) sel.value = isDirect ? 'direct' : 'room';
      if (dmInput) {
        dmInput.classList.toggle('hidden', !isDirect);
        if (isDirect && activeChatTarget.peerId && String(dmInput.value || '').trim() !== activeChatTarget.peerId) {
          dmInput.value = activeChatTarget.peerId;
        }
      }
      if (banner) {
        banner.innerText = isDirect
          ? `🔒 DM · ${activeChatTarget.label || activeChatTarget.peerId || 'Select person'}`
          : `#${activeChatTarget.id || 'main'} · Broadcast`;
      }
      if (subEl) {
        subEl.innerText = isDirect ? 'Direct Sealed P2P' : 'Encrypted Mesh Room';
      }
      if (chatInput) {
        chatInput.placeholder = isDirect
          ? `Sealed DM to ${activeChatTarget.label || activeChatTarget.peerId || 'peer'}...`
          : `Message #${activeChatTarget.id || 'main'} · type / for commands, @ to mention...`;
      }
      _talkUpdateTitlebarLabel();
      _renderTalkTypingBar();
    }

    function selectChatTarget(mode, id, label) {
      if (mode === 'direct') {
        activeChatTarget = { mode: 'direct', id, peerId: id, label: label || id };
      } else {
        const clean = String(id || 'main').replace(/^#+/, '').toLowerCase() || 'main';
        if (!customChatChannels.includes(clean)) customChatChannels.push(clean);
        activeChatTarget = { mode: 'channel', id: clean, label: '#' + clean, peerId: '' };
      }
      clearTalkReply();
      talkActiveThreadId = null;
      talkJumpNewCount = 0;
      const jBtn = document.getElementById('talkJumpLatestBtn');
      if (jBtn) jBtn.classList.add('hidden');
      const key = _activeChatKey();
      talkUnreadByTarget.set(key, 0);
      _talkLoadCache(key);
      _updateChatBannerAndInputs();
      _renderChatChannelsSidebar();
      _renderActiveChatStream();
      if (activeChatTarget.mode === 'channel') {
        hydrateTalkHistory(activeChatTarget.id);
      }
      if (typeof notifyParentInstanceTitle === 'function') {
        notifyParentInstanceTitle(activeChatTarget.mode === 'direct' ? ('DM ' + (activeChatTarget.label || activeChatTarget.peerId)) : ('#' + activeChatTarget.id));
      }
    }
    if (typeof window !== 'undefined') {
      window.selectChatTarget = selectChatTarget;
      window.onChatModeSelectChange = onChatModeSelectChange;
      window.onChatDirectPeerInputChange = onChatDirectPeerInputChange;
    }

    function promptNewChatChannel() {
      const name = typeof window !== 'undefined' && typeof window.prompt === 'function'
        ? window.prompt('Create encrypted mesh channel (e.g. research, ops):', 'research')
        : '';
      if (!name) return;
      const slug = name.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-').replace(/^-+|-+$/g, '');
      if (!slug) return;
      selectChatTarget('channel', slug, '#' + slug);
    }
    if (typeof window !== 'undefined') window.promptNewChatChannel = promptNewChatChannel;

    async function refreshCommsPeopleRoster() {
      const host = document.getElementById('chatPeopleList');
      if (!host) return;
      try {
        const [meshRes, rosterRes] = await Promise.all([
          fetch(`/api/mesh/state?room=${encodeURIComponent(_talkRoomName())}`).catch(() => null),
          fetch('/api/board/roster').catch(() => null),
        ]);
        const merged = new Map();
        if (meshRes && meshRes.ok) {
          const st = await meshRes.json();
          const liveList = Array.isArray(st && st.online_peers)
            ? st.online_peers
            : [
                ...(Array.isArray(st && st.active_webrtc_streams) ? st.active_webrtc_streams : []),
                ...(Array.isArray(st && st.cursors) ? st.cursors : []),
              ];
          for (const info of liveList) {
            const pid = String((info && info.peer_id) || '').trim();
            if (!pid) continue;
            merged.set(pid, {
              peer_id: pid,
              label: (info && (info.display_name || info.name || info.username)) || pid,
              online: info.is_online !== false,
              has_video: Boolean(info.has_video || info.has_screen),
              has_screen: Boolean(info.has_screen),
              has_audio: Boolean(info.has_audio),
              has_media: Boolean(info.has_live_media || info.has_video || info.has_screen || info.has_audio),
              role: (info && info.role) || 'Peer',
            });
          }
          const peersObj = (st && st.peers) || {};
          for (const [pid, info] of Object.entries(peersObj)) {
            if (!pid || merged.has(pid)) continue;
            merged.set(pid, {
              peer_id: pid,
              label: (info && (info.display_name || info.name || info.username)) || pid,
              online: info.is_online !== false,
              has_video: Boolean(info && (info.has_video || info.has_screen)),
              has_screen: Boolean(info && info.has_screen),
              has_audio: Boolean(info && info.has_audio),
              has_media: Boolean(info && (info.has_live_media || info.has_video || info.has_screen || info.has_audio)),
              role: (info && info.role) || 'Peer',
            });
          }
        }
        if (rosterRes && rosterRes.ok) {
          const rd = await rosterRes.json();
          for (const u of (rd.users || [])) {
            const id = String(u.peer_id || u.username || '').trim();
            if (!id) continue;
            const handle = String(u.username || id).replace(/^@+/, '');
            if (!merged.has(id)) {
              merged.set(id, {
                peer_id: id,
                label: '@' + handle,
                online: false,
                has_video: false,
                has_screen: false,
                has_audio: false,
                has_media: false,
                role: u.role || 'Peer',
              });
            }
          }
        }
        const selfId = _talkSelfId();
        const entries = Array.from(merged.values()).filter((p) => p.peer_id !== selfId);
        talkLatestRoster = entries;

        const tofuCountEl = document.getElementById('talkTofuPinnedCount');
        if (tofuCountEl) tofuCountEl.innerText = `TOFU Pinned: ${entries.length} peer${entries.length === 1 ? '' : 's'}`;

        if (!entries.length) {
          host.innerHTML = '<div style="font-family:var(--tc-mono);font-size:10px;color:var(--tc-talk-faint);">No other peers in room yet.</div>';
          return;
        }
        const curKey = _activeChatKey();
        host.innerHTML = entries.map((p) => {
          const active = curKey === `dm:${p.peer_id}`;
          const isAgent = /agent|bot|brain|ai/i.test(String(p.role || '') + ' ' + String(p.peer_id));
          const dotCls = isAgent
            ? 'tc-talk-dot--agent'
            : (p.online || p.has_media ? 'tc-talk-dot--green' : 'tc-talk-dot--idle');
          let pillLabel = 'IDLE';
          let pillCls = 'tc-talk-peer-pill--idle';
          if (p.has_video || p.has_screen) {
            pillLabel = 'CAM';
            pillCls = 'tc-talk-peer-pill--cam';
          } else if (p.has_audio) {
            pillLabel = 'MIC';
            pillCls = 'tc-talk-peer-pill--mic';
          } else if (p.has_media) {
            pillLabel = 'CAM';
            pillCls = 'tc-talk-peer-pill--cam';
          } else if (isAgent) {
            pillLabel = 'AGENT';
            pillCls = 'tc-talk-peer-pill--agent';
          }
          const pidEsc = _talkEsc(p.peer_id);
          const lblEsc = _talkEsc(p.label);
          return `
            <div class="tc-talk-peer-row${active ? ' is-active' : ''}" data-talk-action="select-dm" data-dm-peer="${pidEsc}" data-peer-label="${lblEsc}" onclick="return _talkElAction(this, event);" title="Direct sealed chat with ${pidEsc}">
              <span class="tc-talk-peer-left">
                <span class="tc-talk-dot ${dotCls}"></span>
                <span class="tc-talk-peer-name">${lblEsc}</span>
              </span>
              <span class="tc-talk-peer-pill ${pillCls}">${pillLabel}</span>
              <button type="button" class="tc-talk-peer-call-btn" data-talk-action="call-peer" data-dm-peer="${pidEsc}" data-peer-label="${lblEsc}" onclick="return _talkElAction(this, event);" title="Call ${lblEsc}">Call</button>
            </div>
          `;
        }).join('');
      } catch (e) {}
    }
    if (typeof window !== 'undefined') window.refreshCommsPeopleRoster = refreshCommsPeopleRoster;

    function appendChatMessage(sender, text, isMe = false, timestamp = null, targetKey = null, extra = null) {
      chatMsgCount++;
      const key = targetKey || _activeChatKey();
      _talkLoadCache(key);
      const opts = extra && typeof extra === 'object' ? extra : {};
      const msgId = opts.msg_id || _talkUuid();
      const arr = chatStreamsByTarget.get(key) || [];
      const existingIdx = arr.findIndex((m) => m.msg_id && m.msg_id === msgId);
      const record = {
        msg_id: msgId,
        sender: sender || 'Peer',
        text: text || '',
        isMe: Boolean(isMe),
        timestamp: _talkNormalizeTs(timestamp),
        status: opts.status || 'delivered',
        reply_to: opts.reply_to || null,
        reply_to_preview: opts.reply_to_preview || null,
        thread_id: opts.thread_id || null,
      };

      if (existingIdx >= 0) {
        arr[existingIdx] = Object.assign({}, arr[existingIdx], record);
      } else {
        arr.push(record);
      }
      chatStreamsByTarget.set(key, arr.slice(-150));
      seenChatIds.add(`${key}::${msgId}`);

      if (key === _activeChatKey()) {
        const list = document.getElementById('chatMessagesList');
        if (list && !_talkIsNearBottom(list) && !isMe) {
          talkJumpNewCount++;
        }
        _renderActiveChatStream();
      } else if (!isMe) {
        talkUnreadByTarget.set(key, (talkUnreadByTarget.get(key) || 0) + 1);
        if (!talkFirstUnreadMsgId.get(key)) talkFirstUnreadMsgId.set(key, msgId);
        _renderChatChannelsSidebar();
      }
      _talkSaveCache(key);
      return msgId;
    }
    if (typeof window !== 'undefined') window.appendChatMessage = appendChatMessage;

    async function _talkDeliverChatPayload(msgId, recipientPeer, channelId, room, senderLabel, text, replyTo, threadId, replyPreview = null) {
      const targetKey = recipientPeer !== '*' ? `dm:${recipientPeer}` : `channel:${channelId}`;
      try {
        const res = await fetch('/api/webrtc/signal', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            from: _talkSelfId(),
            to: recipientPeer || '*',
            type: 'chat',
            room: room,
            payload: {
              text: text,
              sender: senderLabel,
              channel: channelId,
              recipient: recipientPeer,
              timestamp: Date.now(),
              msg_id: msgId,
              reply_to: replyTo || null,
              reply_to_preview: replyPreview || null,
              thread_id: threadId || null,
            },
          }),
        });
        const arr = chatStreamsByTarget.get(targetKey) || [];
        const rec = arr.find((m) => m.msg_id === msgId);
        if (rec) {
          rec.status = (res && res.ok) ? 'delivered' : 'failed';
          _talkSaveCache(targetKey);
          if (targetKey === _activeChatKey()) _renderActiveChatStream();
        }
      } catch (err) {
        const arr = chatStreamsByTarget.get(targetKey) || [];
        const rec = arr.find((m) => m.msg_id === msgId);
        if (rec) {
          rec.status = 'failed';
          _talkSaveCache(targetKey);
          if (targetKey === _activeChatKey()) _renderActiveChatStream();
        }
      }
    }

    function _talkShortModelName(modelOrId) {
      if (typeof window !== 'undefined' && window.TinCanMentions && typeof window.TinCanMentions.shortModelName === 'function') {
        return window.TinCanMentions.shortModelName(modelOrId);
      }
      const raw = (modelOrId && typeof modelOrId === 'object') ? (modelOrId.id || modelOrId.model || '') : (modelOrId || '');
      const clean = String(raw).trim().replace(/^@+/, '').replace(/\/+$/, '');
      const idx = clean.lastIndexOf('/');
      return idx >= 0 ? clean.slice(idx + 1) : clean;
    }

    function _talkModelGatewayBadge(m) {
      if (!m || typeof m !== 'object') return 'POOLED';
      const mid = String(m.id || m.model || '').toLowerCase();
      const gw = String(m.gateway || '').toLowerCase();
      if (m.tee === true || gw === 'tee' || mid.indexOf('/tee/') !== -1) return 'ATTESTED';
      if (m.uncensored === true || gw === 'heretic' || mid.indexOf('heretic') !== -1) return 'UNCENSORED';
      if (m.kind === 'configured' || gw === 'configured') return 'CONFIGURED';
      return 'POOLED';
    }

    function _talkGetArenaModels() {
      const shared = (typeof window !== 'undefined' && Array.isArray(window.TinCanArenaModels)) ? window.TinCanArenaModels : [];
      if (typeof window !== 'undefined' && window.TinCanMentions && typeof window.TinCanMentions.mergeArenaModels === 'function') {
        return window.TinCanMentions.mergeArenaModels(talkArenaModels, shared, TALK_FALLBACK_MODELS);
      }
      const out = [];
      const seen = Object.create(null);
      [talkArenaModels, shared, TALK_FALLBACK_MODELS].forEach((arr) => {
        (arr || []).forEach((m) => {
          if (m && m.id && !seen[String(m.id).toLowerCase()]) {
            seen[String(m.id).toLowerCase()] = true;
            out.push(m);
          }
        });
      });
      return out;
    }

    async function _talkHydrateArenaModels() {
      if (typeof fetch !== 'function') return _talkGetArenaModels();
      try {
        const res = await fetch('/api/mesh/arena/models');
        if (res && res.ok) {
          const data = await res.json();
          const list = Array.isArray(data && data.models) ? data.models : [];
          if (list.length) {
            talkArenaModels = list;
            const merged = _talkGetArenaModels();
            if (typeof window !== 'undefined') window.TinCanArenaModels = merged;
            return merged;
          }
        }
      } catch (e) {}
      return _talkGetArenaModels();
    }

    function _talkKnownPeerHandles() {
      const out = ['skills', 'sgl', 'gemini-brain'];
      const seen = Object.create(null);
      out.forEach((h) => { seen[h] = true; });
      (talkLatestRoster || []).forEach((p) => {
        if (!p) return;
        [p.peer_id, p.label].forEach((raw) => {
          const clean = String(raw || '').trim().replace(/^@+/, '');
          const low = clean.toLowerCase();
          if (clean && !seen[low]) {
            seen[low] = true;
            out.push(clean);
          }
        });
      });
      return out;
    }

    function _talkMentionsApi() {
      if (typeof window !== 'undefined' && window.TinCanMentions && typeof window.TinCanMentions.resolvePromptMentions === 'function') {
        return window.TinCanMentions;
      }
      return {
        MAX_ARENA_MODELS: 4,
        shortModelName: _talkShortModelName,
        parseMentions(text) {
          const src = String(text || '');
          const re = /(?:^|(?<=[\s(\[{"'`,;]))@([\w.\-\/:]+)/g;
          const mentions = [];
          const tokens = [];
          const seen = Object.create(null);
          let m;
          while ((m = re.exec(src)) !== null) {
            const raw = m[1].replace(/[.:,;!?]+$/, '');
            if (!raw) continue;
            tokens.push({ raw, start: m.index, end: m.index + 1 + raw.length });
            const low = raw.toLowerCase();
            if (!seen[low]) { seen[low] = true; mentions.push(raw); }
          }
          return { mentions, tokens, prompt: src.replace(re, ' ').replace(/[ \t]{2,}/g, ' ').trim() };
        },
        resolvePromptMentions(text, models, opts) {
          const parsed = this.parseMentions(text);
          const list = Array.isArray(models) ? models : [];
          const peerSet = Object.create(null);
          ((opts && opts.knownPeerHandles) || []).forEach((h) => {
            peerSet[String(h || '').trim().replace(/^@+/, '').toLowerCase()] = true;
          });
          const bindings = (opts && opts.bindings) || {};
          const resolved = [];
          const overflow = [];
          const ambiguous = [];
          const unknown = [];
          const peer_mentions = [];
          const seenIds = Object.create(null);
          let cleaned = String(text || '');
          parsed.mentions.forEach((raw) => {
            const low = raw.toLowerCase();
            let chosen = null;
            if (bindings[low]) {
              chosen = list.find((m) => String(m.id || '').toLowerCase() === String(bindings[low]).toLowerCase()) || null;
            }
            if (!chosen) {
              const exact = list.filter((m) => String(m.id || '').toLowerCase() === low || String(m.model || '').toLowerCase() === low);
              const prefix = exact.length ? [] : list.filter((m) => _talkShortModelName(m).toLowerCase().indexOf(low) === 0);
              const sub = (exact.length || prefix.length) ? [] : list.filter((m) => _talkShortModelName(m).toLowerCase().indexOf(low) !== -1);
              const matches = exact.length ? exact : (prefix.length ? prefix : sub);
              if (matches.length === 1) chosen = matches[0];
              else if (matches.length > 1) { ambiguous.push({ raw, candidates: matches }); return; }
            }
            if (chosen) {
              const cid = String(chosen.id || '').toLowerCase();
              if (!seenIds[cid]) {
                seenIds[cid] = true;
                if (resolved.length < 4) resolved.push(chosen);
                else overflow.push(chosen);
              }
              cleaned = cleaned.replace(new RegExp('@' + raw.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'ig'), '');
            } else if (peerSet[low]) {
              peer_mentions.push(raw);
            } else {
              unknown.push({ raw });
            }
          });
          return {
            prompt: cleaned.replace(/[ \t]{2,}/g, ' ').trim(),
            mentions: parsed.mentions,
            resolved,
            model_ids: resolved.map((m) => String(m.id || '')),
            overflow,
            ambiguous,
            unknown,
            peer_mentions,
            has_unresolved: Boolean(ambiguous.length || unknown.length),
          };
        },
      };
    }

    function _talkRenderMentionChips() {
      const strip = document.getElementById('talkMentionChips');
      if (!strip) return;
      const keys = Object.keys(talkMentionBindings);
      if (!keys.length) {
        strip.classList.add('hidden');
        strip.innerHTML = '';
        return;
      }
      strip.innerHTML = keys.map((k) => {
        const fullId = talkMentionBindings[k];
        return `<span class="tc-talk-mention-chip" data-model-id="${_talkEsc(fullId)}"><span>@${_talkEsc(k)}</span><button type="button" class="tc-talk-mention-chip-rm" data-talk-action="rm-chip" data-short-low="${_talkEsc(k)}" onclick="return _talkElAction(this, event);" aria-label="Remove @${_talkEsc(k)}">&times;</button></span>`;
      }).join('');
      strip.classList.remove('hidden');
    }

    function _talkRemoveMentionChip(shortLow) {
      if (!shortLow) return;
      delete talkMentionBindings[shortLow];
      const inp = document.getElementById('chatInput');
      if (inp) {
        const escRe = shortLow.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        inp.value = String(inp.value || '').replace(new RegExp('(^|[\\s(\\[{"\'`,;])@' + escRe + '(?=$|[\\s.,;:!?\\])}"\'])', 'gi'), '$1').replace(/[ \t]{2,}/g, ' ').replace(/^\s+/, '');
      }
      _talkRenderMentionChips();
      _talkValidateMentions();
    }

    function _talkSyncMentionBindingsFromText() {
      const inp = document.getElementById('chatInput');
      if (!inp) return;
      const parsed = _talkMentionsApi().parseMentions(inp.value || '');
      const present = Object.create(null);
      (parsed.mentions || []).forEach((m) => { present[String(m).toLowerCase()] = true; });
      Object.keys(talkMentionBindings).forEach((k) => {
        if (!present[k]) delete talkMentionBindings[k];
      });
      _talkRenderMentionChips();
    }

    function _talkReplaceMentionToken(rawHandle, modelId, shortName) {
      const inp = document.getElementById('chatInput');
      if (!inp || !rawHandle || !modelId) return;
      const sn = shortName || _talkShortModelName(modelId);
      const escRe = String(rawHandle).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      inp.value = String(inp.value || '').replace(new RegExp('(^|[\\s(\\[{"\'`,;])@' + escRe + '(?=$|[\\s.,;:!?\\])}"\'])', 'i'), '$1@' + sn);
      talkMentionBindings[sn.toLowerCase()] = modelId;
      _talkRenderMentionChips();
      _talkValidateMentions();
      if (typeof inp.focus === 'function') inp.focus();
    }

    function _talkValidateMentions() {
      const inp = document.getElementById('chatInput');
      const box = document.getElementById('talkMentionValidation');
      const sendBtn = document.getElementById('talkSendBtn');
      const raw = String((inp && inp.value) || '');
      if (!raw || raw.trim().startsWith('/') || raw.indexOf('@') === -1) {
        if (box) { box.classList.add('hidden'); box.innerHTML = ''; }
        if (sendBtn) {
          sendBtn.disabled = false;
          if (typeof sendBtn.setAttribute === 'function') sendBtn.setAttribute('aria-disabled', 'false');
        }
        return null;
      }
      const res = _talkMentionsApi().resolvePromptMentions(raw, _talkGetArenaModels(), {
        knownPeerHandles: _talkKnownPeerHandles(),
        bindings: talkMentionBindings,
      });
      const hasAmbiguous = Boolean(res && res.ambiguous && res.ambiguous.length);
      if (sendBtn) {
        sendBtn.disabled = hasAmbiguous;
        if (typeof sendBtn.setAttribute === 'function') sendBtn.setAttribute('aria-disabled', hasAmbiguous ? 'true' : 'false');
      }
      if (!box) return res;
      if (!hasAmbiguous && (!res.overflow || !res.overflow.length)) {
        box.classList.add('hidden');
        box.innerHTML = '';
        return res;
      }
      const lines = [];
      (res.ambiguous || []).forEach((item) => {
        const pills = (item.candidates || []).slice(0, 4).map((c) => {
          const sn = _talkShortModelName(c);
          return `<button type="button" class="tc-talk-cand-btn" data-talk-action="pick-cand" data-raw-handle="${_talkEsc(item.raw)}" data-model-id="${_talkEsc(c.id)}" data-short-name="${_talkEsc(sn)}" onclick="return _talkElAction(this, event);">@${_talkEsc(sn)} (${_talkEsc(c.id)})</button>`;
        }).join('');
        lines.push(`<div><span class="tc-talk-bad-tok">@${_talkEsc(item.raw)}</span> is ambiguous. Did you mean:</div><div class="tc-talk-cand-row">${pills}</div>`);
      });
      if (!hasAmbiguous && res.overflow && res.overflow.length) {
        const ignored = res.overflow.map((m) => '@' + _talkShortModelName(m)).join(', ');
        lines.push(`<div>Arena capped at 4 models — extra mentions ignored: ${_talkEsc(ignored)}</div>`);
      }
      box.className = 'tc-talk-mention-val' + (hasAmbiguous ? '' : ' is-warning');
      box.innerHTML = lines.join('');
      box.classList.remove('hidden');
      return res;
    }

    function _talkComputeCardTotals(card) {
      let totalCost = 0;
      let totalToks = 0;
      (card.sides || []).forEach((s) => {
        const col = card.columns[s];
        if (col && col.status === 'done') {
          totalCost += Number(col.costUsd || 0);
          totalToks += Number(col.tokens || 0);
        }
      });
      return { totalCost, totalToks };
    }

    function _talkRenderInlineArenaCardHtml(card) {
      if (!card) return '';
      const totals = _talkComputeCardTotals(card);
      const colsCount = card.sides.length;
      const revealNames = !card.blind || Boolean(card.votedSide);
      const allSettled = card.sides.every((s) => {
        const c = card.columns[s];
        return c && (c.status === 'done' || c.status === 'error');
      });
      const doneCount = card.sides.filter((s) => {
        const c = card.columns[s];
        return c && c.status === 'done';
      }).length;
      const merged = _talkGetArenaModels();
      const errHtml = card.matchError
        ? `<div class="tc-talk-arena-errbar">${_talkEsc(card.matchError)}</div>`
        : '';
      const colsHtml = card.sides.map((side, idx) => {
        const m = card.models[idx];
        const col = card.columns[side] || { status: 'running', text: 'Running…', tokens: 0, elapsedMs: 0, costUsd: 0 };
        const title = revealNames ? (m.id || _talkShortModelName(m)) : `Blind: Model ${side}`;
        const isWin = card.votedSide === side;
        const swapOpts = revealNames ? merged.map((cand) =>
          `<option value="${_talkEsc(cand.id)}"${cand.id === m.id ? ' selected' : ''}>${_talkEsc(_talkShortModelName(cand) + ' · ' + cand.id)}</option>`
        ).join('') : '';
        const swapHtml = revealNames
          ? `<div><select class="tc-talk-arena-swap" aria-label="Swap model for side ${_talkEsc(side)}" data-talk-action="arena-swap" data-card-id="${_talkEsc(card.cardId)}" data-side-idx="${idx}" onchange="return _talkElAction(this, event);"${card.running ? ' disabled' : ''}>${swapOpts}</select></div>`
          : '<div><select class="tc-talk-arena-swap" aria-label="Swap model hidden during Blind Mode" disabled><option value="" selected>Blind — vote to reveal</option></select></div>';
        const badgeHtml = col.refunded
          ? '<span class="tc-talk-arena-refund">Refunded</span>'
          : (col.status === 'running'
              ? `<span>Running… ${Number(col.elapsedMs || 0)} ms</span>`
              : `<span>${_talkEsc(revealNames ? _talkModelGatewayBadge(m) : 'BLIND')}</span>`);
        const voteDisabled = Boolean(card.votedSide) || Boolean(card.matchError) || col.status !== 'done' || !allSettled || doneCount < 2;
        const voteLbl = isWin ? `Voted ${side} · +150 XP` : `Vote ${side} (+150 XP)`;
        return `
          <div class="tc-talk-arena-col${isWin ? ' is-winner' : ''}">
            <div class="tc-talk-arena-col-hdr">
              <span>${_talkEsc(side + ' · ' + title)}</span>
              ${badgeHtml}
            </div>
            ${swapHtml}
            <div class="tc-talk-arena-col-body${col.status === 'error' ? ' is-error' : ''}">${_talkEsc(col.text || (col.status === 'running' ? 'Dispatching…' : ''))}</div>
            <div class="tc-talk-arena-col-foot">
              <span>${Number(col.tokens || 0)} tok · ${Number(col.elapsedMs || 0)} ms · $${Number(col.costUsd || 0).toFixed(5)}</span>
              <button type="button" data-talk-action="arena-vote" data-card-id="${_talkEsc(card.cardId)}" data-side="${_talkEsc(side)}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm${isWin ? ' tc-talk-pill-btn--ink' : ''}"${voteDisabled ? ' disabled aria-disabled="true"' : ''}>${_talkEsc(voteLbl)}</button>
            </div>
          </div>
        `;
      }).join('');
      return `
        <div class="tc-talk-arena-card" data-talk-card-id="${_talkEsc(card.cardId)}">
          <div class="tc-talk-arena-hdr">
            <div style="display:flex;flex-wrap:wrap;align-items:center;gap:6px;">
              <strong>${colsCount}-Way Arena</strong>
              <span>Total: $${totals.totalCost.toFixed(5)} · ${totals.totalToks} tok</span>
              <span style="opacity:0.75;">${_talkEsc(String(card.prompt || '').slice(0, 60))}</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;">
              <button type="button" data-talk-action="arena-blind" data-card-id="${_talkEsc(card.cardId)}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm${card.blind ? ' tc-talk-pill-btn--ink' : ''}">${card.blind ? 'Blind: ON' : 'Blind Mode'}</button>
              <button type="button" data-talk-action="arena-rerun" data-card-id="${_talkEsc(card.cardId)}" onclick="return _talkElAction(this, event);" class="tc-talk-pill-btn tc-talk-pill-btn--sm"${card.running ? ' disabled' : ''}>Re-run</button>
            </div>
          </div>
          ${errHtml}
          <div class="tc-talk-arena-grid" style="--tc-talk-arena-cols:${colsCount};">
            ${colsHtml}
          </div>
        </div>
      `;
    }

    async function _talkPostChat(body, onChunk) {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const ct = (res.headers && typeof res.headers.get === 'function') ? String(res.headers.get('content-type') || '').toLowerCase() : '';
      if (res.ok && ct.indexOf('text/event-stream') !== -1 && res.body && typeof res.body.getReader === 'function') {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buf = '';
        let accText = '';
        let lastMeta = {};
        while (true) {
          const step = await reader.read();
          if (step.done) break;
          buf += decoder.decode(step.value, { stream: true });
          const lines = buf.split('\n');
          buf = lines.pop() || '';
          for (let i = 0; i < lines.length; i++) {
            const ln = lines[i].trim();
            if (!ln.startsWith('data:')) continue;
            const payload = ln.slice(5).trim();
            if (!payload || payload === '[DONE]') continue;
            try {
              const obj = JSON.parse(payload);
              const delta = (obj.choices && obj.choices[0] && obj.choices[0].delta && obj.choices[0].delta.content) || obj.delta || '';
              if (delta) { accText += delta; if (typeof onChunk === 'function') onChunk(accText); }
              if (obj.usage || obj.billing || obj.cost_usd !== undefined) lastMeta = obj;
            } catch (e) {}
          }
        }
        const toks = (lastMeta.usage && lastMeta.usage.total_tokens) || (lastMeta.billing && (lastMeta.billing.tokens_billed || lastMeta.billing.total_tokens)) || 0;
        const costUsd = Number((lastMeta.billing && lastMeta.billing.cost_usd != null ? lastMeta.billing.cost_usd : lastMeta.cost_usd) ?? 0);
        return { text: accText || '(empty response)', tokens: toks, costUsd };
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const err = new Error((data && (data.error || data.message)) || ('HTTP ' + res.status));
        err.status = res.status;
        err.data = data;
        throw err;
      }
      const text = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) ||
        data.content || data.reply || data.response || data.text || '(empty response)';
      const toks = (data.usage && data.usage.total_tokens) || (data.billing && (data.billing.tokens_billed || data.billing.total_tokens)) || 0;
      const costUsd = Number((data.billing && data.billing.cost_usd != null ? data.billing.cost_usd : data.cost_usd) ?? 0);
      return { text, tokens: toks, costUsd };
    }

    async function _talkRunInlineArena(models, cleanedPrompt, targetKey, overflow, replaceCardId) {
      const modelList = (models || []).slice(0, 4);
      if (modelList.length < 2) return;
      const sides = TALK_ARENA_SIDES.slice(0, modelList.length);
      const prompt = String(cleanedPrompt || '').trim() || 'Evaluate architectural trade-offs.';
      let card = replaceCardId ? talkArenaCardsById.get(replaceCardId) : null;
      if (!card) {
        const cardId = 'talk-arena-' + _talkUuid();
        card = {
          cardId,
          targetKey,
          prompt,
          models: modelList,
          sides,
          overflow: overflow || [],
          blind: false,
          votedSide: '',
          matchId: '',
          matchError: '',
          running: true,
          columns: Object.create(null),
        };
        talkArenaCardsById.set(cardId, card);
        if (!chatStreamsByTarget.has(targetKey)) chatStreamsByTarget.set(targetKey, []);
        chatStreamsByTarget.get(targetKey).push({
          msg_id: cardId,
          kind: 'arena_card',
          cardId,
          sender: 'Brain Arena',
          text: prompt,
          timestamp: Date.now(),
        });
      } else {
        card.prompt = prompt;
        card.models = modelList;
        card.sides = sides;
        card.overflow = overflow || [];
        card.votedSide = '';
        card.matchId = '';
        card.matchError = '';
        card.running = true;
        card.columns = Object.create(null);
      }
      sides.forEach((s) => {
        card.columns[s] = { status: 'running', text: 'Dispatching…', tokens: 0, elapsedMs: 0, costUsd: 0, refunded: false };
      });
      if (targetKey === _activeChatKey()) _renderActiveChatStream();

      const modelIds = modelList.map((m) => m.id);
      const matchBody = { models: modelIds, prompt, max_tokens: 512 };
      if (modelIds.length === 2) {
        matchBody.model_a = modelIds[0];
        matchBody.model_b = modelIds[1];
      }
      try {
        const mRes = await fetch('/api/mesh/arena/match', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(matchBody),
        });
        const mData = await mRes.json().catch(() => ({}));
        if (!mRes.ok) {
          const msg = (mData && (mData.error || mData.message)) || ('Match error HTTP ' + mRes.status);
          card.matchError = msg;
          card.running = false;
          sides.forEach((s) => {
            card.columns[s] = { status: 'error', text: msg, tokens: 0, elapsedMs: 0, costUsd: 0, refunded: false };
          });
          if (targetKey === _activeChatKey()) _renderActiveChatStream();
          return;
        }
        card.matchId = (mData.match && mData.match.match_id) || mData.match_id || '';
      } catch (err) {
        const msg = (err && err.message) || 'Arena match failed';
        card.matchError = msg;
        card.running = false;
        sides.forEach((s) => {
          card.columns[s] = { status: 'error', text: msg, tokens: 0, elapsedMs: 0, costUsd: 0, refunded: false };
        });
        if (targetKey === _activeChatKey()) _renderActiveChatStream();
        return;
      }

      await Promise.allSettled(sides.map(async (side, idx) => {
        const m = modelList[idx];
        const t0 = Date.now();
        let timer = setInterval(() => {
          if (!card.columns[side] || card.columns[side].status !== 'running') return;
          card.columns[side].elapsedMs = Math.max(1, Date.now() - t0);
        }, 100);
        try {
          const chatRes = await _talkPostChat({
            peer_id: _talkSelfId(),
            model: m.id,
            prompt,
            arena: true,
            match_id: card.matchId,
            arena_side: side,
          }, (partial) => {
            card.columns[side].text = partial;
            card.columns[side].elapsedMs = Math.max(1, Date.now() - t0);
            if (targetKey === _activeChatKey()) _renderActiveChatStream();
          });
          card.columns[side] = {
            status: 'done',
            text: chatRes.text,
            tokens: chatRes.tokens,
            elapsedMs: Math.max(1, Date.now() - t0),
            costUsd: chatRes.costUsd,
            refunded: false,
          };
        } catch (sideErr) {
          const errData = (sideErr && sideErr.data) || {};
          const isRefunded = Boolean(errData.refunded || sideErr.status === 502);
          card.columns[side] = {
            status: 'error',
            text: 'Error: ' + ((sideErr && sideErr.message) || 'Provider failed'),
            tokens: 0,
            elapsedMs: Math.max(1, Date.now() - t0),
            costUsd: 0,
            refunded: isRefunded,
          };
        } finally {
          if (timer) { clearInterval(timer); timer = null; }
          if (targetKey === _activeChatKey()) _renderActiveChatStream();
        }
      }));

      card.running = false;
      if (targetKey === _activeChatKey()) _renderActiveChatStream();
    }

    async function _talkVoteArenaCard(cardId, winnerSide) {
      const card = talkArenaCardsById.get(cardId);
      if (!card || card.votedSide || !winnerSide) return;
      const idx = card.sides.indexOf(winnerSide);
      if (idx < 0) return;
      const modelIds = card.models.map((m) => m.id);
      const body = {
        peer_id: _talkSelfId(),
        winner_side: winnerSide,
        winner_alias: modelIds[idx],
        models: modelIds,
        model_a: modelIds[0],
        model_b: modelIds[1],
        prompt_preview: String(card.prompt || '').slice(0, 40),
        display_name: _talkSenderName(),
      };
      if (card.matchId) body.match_id = card.matchId;
      try {
        const res = await fetch('/api/mesh/arena/vote', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
        if (!res.ok) return;
        card.votedSide = winnerSide;
        if (card.targetKey === _activeChatKey()) _renderActiveChatStream();
        if (typeof window !== 'undefined' && typeof window.playXpChime === 'function') {
          try { window.playXpChime(); } catch (e) {}
        }
        if (typeof window !== 'undefined' && typeof window.pollMeshState === 'function') {
          try { window.pollMeshState(); } catch (e) {}
        }
      } catch (e) {}
    }

    async function _talkSingleModelChat(model, cleanedPrompt, targetKey) {
      try {
        const res = await _talkPostChat({
          peer_id: _talkSelfId(),
          model: model.id,
          prompt: cleanedPrompt || 'Hello!',
        });
        if (res && res.text) {
          appendChatMessage('@' + _talkShortModelName(model), res.text, false, Date.now(), targetKey, {
            msg_id: _talkUuid(),
            status: 'delivered',
          });
        }
      } catch (err) {
        appendChatMessage('@' + _talkShortModelName(model), 'Error: ' + (err && err.message ? err.message : 'Chat failed'), false, Date.now(), targetKey, {
          msg_id: _talkUuid(),
          status: 'delivered',
        });
      }
    }

    async function sendChatMessage() {
      if (typeof requireVerifiedIdentity === 'function' && !requireVerifiedIdentity('send messages in the room chat')) return;
      const input = document.getElementById('chatInput');
      if (!input) return;
      const rawText = input.value.trim();
      if (!rawText) return;

      // Slash command dispatch
      if (rawText.startsWith('/')) {
        const parts = rawText.split(/\s+/);
        const cmd = parts[0].toLowerCase();
        const rest = rawText.slice(cmd.length).trim();
        if (cmd === '/call') {
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          const roomEl = document.getElementById('roomInput');
          if (roomEl && !String(roomEl.value || '').trim()) {
            roomEl.value = (typeof currentRoom !== 'undefined' && currentRoom) ? currentRoom : 'main';
          }
          talkHuddleActive = true;
          talkHuddleStartedAt = Date.now();
          talkStageExpanded = true;
          if (typeof startCall === 'function') {
            const targetPeer = activeChatTarget.mode === 'direct' ? (activeChatTarget.peerId || '*') : '*';
            startCall('video', targetPeer);
          }
          syncTalkCallUi();
          return;
        }
        if (cmd === '/huddle') {
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          toggleTalkHuddle(true);
          return;
        }
        if (cmd === '/screen') {
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          if (typeof startScreenShare === 'function') startScreenShare();
          return;
        }
        if (cmd === '/say' && rest) {
          if (_talkHasUnresolvedDirectPeer()) {
            await _sendPlainChat(rest);
            return;
          }
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          talkSpeakText(rest);
          await _sendPlainChat(rest);
          return;
        }
        if (cmd === '/ask' && rest) {
          if (_talkHasUnresolvedDirectPeer()) {
            await _sendPlainChat('/ask ' + rest);
            return;
          }
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          await _talkAskBrain(rest);
          return;
        }
        if (cmd === '/hand') {
          if (_talkHasUnresolvedDirectPeer()) {
            await _sendPlainChat('✋ Raised hand' + (rest ? `: ${rest}` : ' for Mentor review'));
            return;
          }
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          await _sendPlainChat('✋ Raised hand' + (rest ? `: ${rest}` : ' for Mentor review'));
          sendTalkReaction('', '✋', true);
          return;
        }
        if (cmd === '/skill') {
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          await _talkRunSkillCommand(rest);
          return;
        }
        if (cmd === '/loop') {
          input.value = '';
          _talkAutosize(input);
          hideTalkPalettes();
          await _talkRunLoopCommand(rest);
          return;
        }
      }

      const mRes = rawText.indexOf('@') !== -1 ? _talkValidateMentions() : null;
      if (mRes && mRes.ambiguous && mRes.ambiguous.length) {
        return;
      }
      if (_talkHasUnresolvedDirectPeer()) {
        await _sendPlainChat(rawText);
        return;
      }
      input.value = '';
      _talkAutosize(input);
      hideTalkPalettes();
      talkMentionBindings = Object.create(null);
      _talkRenderMentionChips();
      _talkValidateMentions();
      if (talkTtsEnabled) talkSpeakText(rawText);
      await _sendPlainChat(rawText);
      const tKey = _activeChatKey();
      if (mRes && mRes.resolved && mRes.resolved.length === 1) {
        await _talkSingleModelChat(mRes.resolved[0], mRes.prompt, tKey);
      } else if (mRes && mRes.resolved && mRes.resolved.length >= 2) {
        await _talkRunInlineArena(mRes.resolved, mRes.prompt, tKey, mRes.overflow || []);
      }
    }
    if (typeof window !== 'undefined') window.sendChatMessage = sendChatMessage;

    function _talkHasUnresolvedDirectPeer() {
      const modeSel = document.getElementById('chatChannelSelect');
      const dmInp = document.getElementById('chatDirectPeerInput');
      const isDirect = (modeSel && modeSel.value === 'direct') || activeChatTarget.mode === 'direct';
      const recipientPeer = isDirect ? ((dmInp && dmInp.value.trim()) || activeChatTarget.peerId || '*').trim() : '*';
      return isDirect && (!recipientPeer || recipientPeer === '*');
    }

    async function _sendPlainChat(text, threadId = null) {
      const modeSel = document.getElementById('chatChannelSelect');
      const dmInp = document.getElementById('chatDirectPeerInput');
      const isDirect = (modeSel && modeSel.value === 'direct') || activeChatTarget.mode === 'direct';
      const recipientPeer = isDirect ? ((dmInp && dmInp.value.trim()) || activeChatTarget.peerId || '*').trim() : '*';
      if (isDirect && (!recipientPeer || recipientPeer === '*')) {
        if (dmInp) {
          dmInp.classList.remove('hidden');
          if (typeof dmInp.focus === 'function') dmInp.focus();
        }
        const chatInput = document.getElementById('chatInput');
        if (!threadId && chatInput && !String(chatInput.value || '').trim() && text) {
          chatInput.value = text;
          _talkAutosize(chatInput);
        }
        const banner = document.getElementById('chatActiveTargetBanner');
        if (banner) {
          banner.innerText = '🔒 DM · Enter a Peer ID first';
        }
        const bar = document.getElementById('talkTypingBar');
        if (bar) {
          bar.innerText = 'Enter a Peer ID or pick a person on the left before sending a sealed DM.';
        }
        return false;
      }
      if (isDirect && recipientPeer !== '*' && (activeChatTarget.mode !== 'direct' || activeChatTarget.peerId !== recipientPeer)) {
        activeChatTarget = {
          mode: 'direct',
          id: recipientPeer,
          peerId: recipientPeer,
          label: (activeChatTarget.peerId === recipientPeer && activeChatTarget.label) ? activeChatTarget.label : recipientPeer,
        };
        _updateChatBannerAndInputs();
      }
      const channelId = isDirect ? 'direct' : (activeChatTarget.id || 'main');
      const targetKey = isDirect && recipientPeer !== '*' ? `dm:${recipientPeer}` : `channel:${channelId}`;
      const room = _talkRoomName();
      const senderLabel = _talkSenderName();
      const msgId = _talkUuid();
      const replyId = talkActiveReplyTo ? talkActiveReplyTo.msg_id : null;
      const replyPreview = talkActiveReplyTo ? `${talkActiveReplyTo.sender}: ${talkActiveReplyTo.text.slice(0, 48)}` : null;
      clearTalkReply();

      appendChatMessage(senderLabel, text, true, Date.now(), targetKey, {
        msg_id: msgId,
        status: 'pending',
        reply_to: replyId,
        reply_to_preview: replyPreview,
        thread_id: threadId,
      });
      if (typeof playXpChime === 'function') playXpChime();
      await _talkDeliverChatPayload(msgId, recipientPeer, channelId, room, senderLabel, text, replyId, threadId, replyPreview);
    }

    async function _talkAskBrain(prompt) {
      const targetKey = _activeChatKey();
      const sender = _talkSenderName();
      await _sendPlainChat('/ask ' + prompt);
      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ peer_id: _talkSelfId(), model: 'gemini-brain', prompt }),
        });
        if (res && res.ok) {
          const data = await res.json();
          const reply = (data && data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content)
            || data.content || data.reply || data.response || data.text || '';
          if (reply) {
            appendChatMessage('@gemini-brain', reply, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
          }
        }
      } catch (e) {}
    }

    async function _talkRunSkillCommand(rest) {
      const targetKey = _activeChatKey();
      const trimmed = String(rest || '').trim();
      if (!trimmed) {
        let extra = '';
        try {
          const listRes = await fetch('/api/skills').catch(() => null);
          if (listRes && listRes.ok) {
            const listData = await listRes.json().catch(() => null);
            const items = Array.isArray(listData && listData.skills) ? listData.skills : [];
            if (items.length) {
              extra = ' Available: ' + items.map((s) => s.name).filter(Boolean).slice(0, 12).join(', ');
            }
          }
        } catch (e) {}
        appendChatMessage(
          '@skills',
          'Usage: /skill <name> [prompt] — inspect or run a SKILL.md bundle.' + extra,
          false,
          Date.now(),
          targetKey,
          { msg_id: _talkUuid(), status: 'delivered' }
        );
        return;
      }
      const spIdx = trimmed.search(/\s+/);
      const skillName = spIdx === -1 ? trimmed : trimmed.slice(0, spIdx);
      const skillPrompt = spIdx === -1 ? '' : trimmed.slice(spIdx).trim();
      try {
        const res = await fetch('/api/skills/' + encodeURIComponent(skillName)).catch(() => null);
        const data = res ? await res.json().catch(() => null) : null;
        if (!res || !res.ok || (data && data.ok === false)) {
          const errMsg = (data && data.error) || (res ? ('HTTP ' + res.status) : 'network error');
          appendChatMessage(
            '@skills',
            `Skill "${skillName}" not found: ${errMsg}`,
            false,
            Date.now(),
            targetKey,
            { msg_id: _talkUuid(), status: 'delivered' }
          );
          return;
        }
        const skill = (data && data.skill) || data || {};
        const meta = skill.meta || skill;
        const nameOut = meta.name || skillName;
        const risk = meta.risk || 'SAFE';
        const trust = meta.trust || 'UNVERIFIED';
        const desc = meta.description || '';
        const sha = meta.sha256 ? String(meta.sha256).slice(0, 12) : '';
        const summary = `Skill ${nameOut} [${risk} · ${trust}]${sha ? ' sha256:' + sha : ''}${desc ? ' — ' + desc : ''}`;
        appendChatMessage('@skills', summary, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });

        if (skillPrompt) {
          const chatRes = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              peer_id: _talkSelfId(),
              model: 'gemini-brain',
              prompt: `[Skill ${nameOut}]\n${skill.body || ''}\n\nRequest: ${skillPrompt}`,
            }),
          }).catch(() => null);
          if (chatRes && chatRes.ok) {
            const chatData = await chatRes.json().catch(() => null);
            const reply = (chatData && chatData.choices && chatData.choices[0] && chatData.choices[0].message && chatData.choices[0].message.content)
              || (chatData && (chatData.content || chatData.reply || chatData.response || chatData.text)) || '';
            if (reply) {
              appendChatMessage('@gemini-brain', reply, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
            }
          }
        }
      } catch (e) {
        appendChatMessage('@skills', `Skill "${skillName}" error: ${e && e.message ? e.message : e}`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
      }
    }

    async function _talkRunLoopCommand(rest) {
      const targetKey = _activeChatKey();
      const trimmed = String(rest || '').trim();
      if (!trimmed) {
        appendChatMessage(
          '@sgl',
          'Usage: /loop <plan|run> <graph_id> [--budget N] [--hitl #channel]',
          false,
          Date.now(),
          targetKey,
          { msg_id: _talkUuid(), status: 'delivered' }
        );
        return;
      }
      const tokens = trimmed.split(/\s+/);
      let subcmd = 'run';
      if (tokens[0] && (tokens[0].toLowerCase() === 'plan' || tokens[0].toLowerCase() === 'run')) {
        subcmd = tokens.shift().toLowerCase();
      }
      let budgetCap = null;
      let hitlChannel = '#architecture';
      const positional = [];
      for (let i = 0; i < tokens.length; i++) {
        const tok = tokens[i];
        if (tok === '--budget') {
          if (i + 1 >= tokens.length) {
            appendChatMessage('@sgl', 'Invalid --budget value: missing number', false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
            return;
          }
          const rawB = tokens[++i];
          const n = Number(rawB);
          if (!Number.isFinite(n) || n < 0) {
            appendChatMessage('@sgl', `Invalid --budget value: "${rawB}"`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
            return;
          }
          budgetCap = n;
        } else if (tok.startsWith('--budget=')) {
          const rawB = tok.slice('--budget='.length);
          const n = Number(rawB);
          if (rawB === '' || !Number.isFinite(n) || n < 0) {
            appendChatMessage('@sgl', `Invalid --budget value: "${rawB}"`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
            return;
          }
          budgetCap = n;
        } else if (tok === '--hitl') {
          if (i + 1 < tokens.length) hitlChannel = tokens[++i];
        } else if (tok.startsWith('--hitl=')) {
          hitlChannel = tok.slice('--hitl='.length) || '#architecture';
        } else {
          positional.push(tok);
        }
      }
      const graphId = positional[0] || 'loop:talk-feature-ship';

      try {
        if (subcmd === 'plan') {
          const bodyObj = { graph_id: graphId, mutated_ids: [] };
          if (budgetCap !== null) bodyObj.budget_cap = budgetCap;
          const res = await fetch('/api/sgl/plan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(bodyObj),
          }).catch(() => null);
          const data = res ? await res.json().catch(() => null) : null;
          if (!res || !res.ok || (data && data.ok === false)) {
            const errMsg = (data && data.error) || (res ? ('HTTP ' + res.status) : 'network error');
            appendChatMessage('@sgl', `SGL plan error: ${errMsg}`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
            return;
          }
          const plan = (data && data.plan) || data || {};
          const dirtyCount = Array.isArray(plan.dirty_nodes) ? plan.dirty_nodes.length : 0;
          const hitCount = Array.isArray(plan.cache_hits) ? plan.cache_hits.length : 0;
          const mr = String(plan.merkle_root || '').slice(0, 12);
          appendChatMessage(
            '@sgl',
            `SGL Plan ${plan.graph_id || graphId}${mr ? ' merkle:' + mr : ''} · dirty:${dirtyCount} · cached:${hitCount} · est $${Number(plan.est_spend_tincan || 0).toFixed(2)}${plan.requires_hitl ? ' · HITL required' : ''}`,
            false,
            Date.now(),
            targetKey,
            { msg_id: _talkUuid(), status: 'delivered' }
          );
          return;
        }

        const runBody = {
          graph_id: graphId,
          budget_cap: budgetCap !== null ? budgetCap : 25,
          channel: hitlChannel,
        };
        const res = await fetch('/api/sgl/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(runBody),
        }).catch(() => null);
        const data = res ? await res.json().catch(() => null) : null;
        if (!res || !res.ok || (data && data.ok === false)) {
          const errMsg = (data && data.error) || (res ? ('HTTP ' + res.status) : 'network error');
          appendChatMessage('@sgl', `SGL error: ${errMsg}`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
          return;
        }
        const run = (data && data.run) || data || {};
        appendChatMessage(
          '@sgl',
          `Run ${run.run_id || ''} (${run.graph_id || graphId}): ${run.status || 'OK'}${run.paused_at_node ? ' @ ' + run.paused_at_node : ''} · spend $${Number(run.total_spend_tincan || 0).toFixed(2)}`,
          false,
          Date.now(),
          targetKey,
          { msg_id: _talkUuid(), status: 'delivered' }
        );
        if (run.status === 'PAUSED_HITL') {
          await refreshTalkHitlActions();
        }
      } catch (e) {
        appendChatMessage('@sgl', `SGL error: ${e && e.message ? e.message : e}`, false, Date.now(), targetKey, { msg_id: _talkUuid(), status: 'delivered' });
      }
    }

    function retryTalkMessage(msgId) {
      const key = _activeChatKey();
      const arr = chatStreamsByTarget.get(key) || [];
      const rec = arr.find((m) => m.msg_id === msgId);
      if (!rec) return;
      rec.status = 'pending';
      _renderActiveChatStream();
      const isDirect = activeChatTarget.mode === 'direct';
      const recipientPeer = isDirect ? (activeChatTarget.peerId || '*') : '*';
      const channelId = isDirect ? 'direct' : (activeChatTarget.id || 'main');
      _talkDeliverChatPayload(rec.msg_id, recipientPeer, channelId, _talkRoomName(), rec.sender, rec.text, rec.reply_to, rec.thread_id, rec.reply_to_preview);
    }
    if (typeof window !== 'undefined') window.retryTalkMessage = retryTalkMessage;

    function deleteTalkMessage(msgId) {
      const key = _activeChatKey();
      const arr = (chatStreamsByTarget.get(key) || []).filter((m) => m.msg_id !== msgId);
      chatStreamsByTarget.set(key, arr);
      seenChatIds.delete(`${key}::${msgId}`);
      _talkSaveCache(key);
      _renderActiveChatStream();
    }
    if (typeof window !== 'undefined') window.deleteTalkMessage = deleteTalkMessage;

    // Reply, Thread Drawer & TTS
    function setTalkReply(msgId) {
      const arr = chatStreamsByTarget.get(_activeChatKey()) || [];
      const rec = arr.find((m) => m.msg_id === msgId);
      if (!rec) return;
      talkActiveReplyTo = rec;
      const b = document.getElementById('talkReplyBanner');
      const t = document.getElementById('talkReplyText');
      if (t) t.innerText = `Replying to ${rec.sender}: ${String(rec.text || '').slice(0, 60)}`;
      if (b) b.classList.remove('hidden');
      const inp = document.getElementById('chatInput');
      if (inp && typeof inp.focus === 'function') inp.focus();
    }
    function clearTalkReply() {
      talkActiveReplyTo = null;
      const b = document.getElementById('talkReplyBanner');
      if (b) b.classList.add('hidden');
    }
    if (typeof window !== 'undefined') {
      window.setTalkReply = setTalkReply;
      window.clearTalkReply = clearTalkReply;
    }

    function openTalkThread(msgId) {
      talkActiveThreadId = msgId || null;
      toggleTalkThreadDrawer(true);
    }
    function toggleTalkThreadDrawer(force) {
      talkThreadDrawerOpen = typeof force === 'boolean' ? force : !talkThreadDrawerOpen;
      const drawer = document.getElementById('talkThreadDrawer');
      if (drawer) drawer.classList.toggle('hidden', !talkThreadDrawerOpen);
      _renderTalkThreadDrawer();
      if (talkThreadDrawerOpen && talkPinnedToBottom) {
        if (typeof requestAnimationFrame === 'function') {
          requestAnimationFrame(() => {
            if (talkPinnedToBottom) scrollTalkToBottom(true);
          });
        } else {
          scrollTalkToBottom(true);
        }
      }
    }
    function _renderTalkThreadDrawer() {
      const rows = chatStreamsByTarget.get(_activeChatKey()) || [];
      const threadRows = talkActiveThreadId
        ? rows.filter((m) => m.msg_id === talkActiveThreadId || m.thread_id === talkActiveThreadId)
        : rows.filter((m) => m.thread_id);
      const btn = document.getElementById('talkCtxThreadBtn');
      const replyCount = rows.filter((m) => m.thread_id && (!talkActiveThreadId || m.thread_id === talkActiveThreadId)).length;
      if (btn) btn.innerText = `Thread (${replyCount})`;

      const sumTitle = document.getElementById('talkThreadSummaryTitle');
      const sumSub = document.getElementById('talkThreadSummarySub');
      if (sumTitle) {
        if (talkHuddleActive && talkHuddleStartedAt) {
          const mins = Math.max(1, Math.round((Date.now() - talkHuddleStartedAt) / 60000));
          sumTitle.innerText = `Huddle Active · ${mins}m`;
        } else {
          sumTitle.innerText = talkHuddleActive ? 'Huddle Active' : 'Huddle Thread';
        }
      }
      if (sumSub) {
        const peerCount = Math.max(1, talkLatestRoster.filter((p) => p.online || p.has_media).length);
        sumSub.innerText = `${peerCount} peer${peerCount === 1 ? '' : 's'} · #${activeChatTarget.id || 'main'}`;
      }

      const host = document.getElementById('talkThreadList');
      if (!host) return;
      if (!threadRows.length) {
        host.innerHTML = '<div style="font-family:var(--tc-mono);font-size:11px;color:var(--tc-talk-faint);">No thread replies yet. Reply below to start one.</div>';
        return;
      }
      host.innerHTML = threadRows.map((m) => {
        const ts = new Date(_talkNormalizeTs(m.timestamp)).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        return `
          <div class="tc-talk-thread-item">
            <span class="tc-talk-thread-av">${_talkEsc(_talkInitials(m.sender))}</span>
            <div style="min-width:0;flex:1;">
              <div style="display:flex;gap:6px;align-items:baseline;">
                <strong style="font-size:12px;">${_talkEsc(m.sender)}</strong>
                <span style="font-family:var(--tc-mono);font-size:9px;color:var(--tc-talk-faint);">${_talkEsc(ts)}</span>
              </div>
              <div style="line-height:1.4;margin-top:2px;word-break:break-word;">${_talkFormatInlineCode(m.text || '')}</div>
            </div>
          </div>
        `;
      }).join('');
    }
    async function sendThreadReply() {
      const inp = document.getElementById('talkThreadInput');
      if (!inp) return;
      const text = inp.value.trim();
      if (!text) return;
      if (_talkHasUnresolvedDirectPeer()) {
        await _sendPlainChat(text, talkActiveThreadId || 'huddle-thread');
        return;
      }
      inp.value = '';
      if (!talkActiveThreadId) {
        const rows = chatStreamsByTarget.get(_activeChatKey()) || [];
        if (rows.length) talkActiveThreadId = rows[rows.length - 1].msg_id;
      }
      await _sendPlainChat(text, talkActiveThreadId || 'huddle-thread');
    }
    function onTalkThreadKeydown(e) {
      if (e && e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendThreadReply();
      }
    }
    if (typeof window !== 'undefined') {
      window.openTalkThread = openTalkThread;
      window.toggleTalkThreadDrawer = toggleTalkThreadDrawer;
      window.sendThreadReply = sendThreadReply;
      window.onTalkThreadKeydown = onTalkThreadKeydown;
    }

    function talkSpeakText(text) {
      if (!text || typeof window === 'undefined' || !window.speechSynthesis) return;
      try {
        const u = new SpeechSynthesisUtterance(String(text));
        window.speechSynthesis.speak(u);
      } catch (e) {}
    }
    function talkSpeakMessage(msgId) {
      const arr = chatStreamsByTarget.get(_activeChatKey()) || [];
      const rec = arr.find((m) => m.msg_id === msgId);
      if (rec && rec.text) talkSpeakText(rec.text);
    }
    function toggleTalkTts() {
      talkTtsEnabled = !talkTtsEnabled;
      const btn = document.getElementById('talkTtsToggleBtn');
      if (btn) btn.classList.toggle('tc-talk-pill-btn--ink', talkTtsEnabled);
    }
    if (typeof window !== 'undefined') {
      window.talkSpeakText = talkSpeakText;
      window.talkSpeakMessage = talkSpeakMessage;
      window.toggleTalkTts = toggleTalkTts;
    }

    // Composer autosize, slash commands, @mentions & typing indicator
    function _talkAutosize(el) {
      if (!el || !el.style) return;
      el.style.height = 'auto';
      el.style.height = Math.min(120, Math.max(30, el.scrollHeight || 30)) + 'px';
    }
    function hideTalkPalettes() {
      const sp = document.getElementById('talkSlashPalette');
      const mp = document.getElementById('talkMentionPalette');
      const inp = document.getElementById('chatInput');
      if (sp) sp.classList.add('hidden');
      if (mp) mp.classList.add('hidden');
      if (inp && typeof inp.setAttribute === 'function') {
        inp.setAttribute('aria-expanded', 'false');
        inp.setAttribute('aria-activedescendant', '');
      }
      talkSlashIdx = 0;
      talkMentionIdx = 0;
    }
    function toggleTalkSlashPalette() {
      const sp = document.getElementById('talkSlashPalette');
      if (!sp) return;
      if (sp.classList.contains('hidden')) {
        _renderSlashPalette('/');
      } else {
        sp.classList.add('hidden');
      }
    }
    function _renderSlashPalette(prefix) {
      const sp = document.getElementById('talkSlashPalette');
      if (!sp) return;
      const q = String(prefix || '/').toLowerCase();
      const matches = TALK_SLASH_CMDS.filter((c) => c.cmd.startsWith(q));
      talkSlashMatches = matches;
      if (!matches.length) {
        sp.classList.add('hidden');
        return;
      }
      talkSlashIdx = Math.max(0, Math.min(talkSlashIdx, matches.length - 1));
      sp.innerHTML = matches.map((c, i) => `
        <button type="button" data-talk-action="slash-cmd" data-slash-cmd="${_talkEsc(c.cmd)}" onclick="return _talkElAction(this, event);" class="tc-talk-palette-item${i === talkSlashIdx ? ' is-selected' : ''}">
          <strong style="font-family:var(--tc-mono);">${_talkEsc(c.cmd)}</strong>
          <span style="opacity:0.75;font-size:11px;">${_talkEsc(c.desc)}</span>
        </button>
      `).join('');
      sp.classList.remove('hidden');
    }
    function applyTalkSlashCmd(cmd) {
      const inp = document.getElementById('chatInput');
      if (!inp) return;
      inp.value = cmd + ' ';
      hideTalkPalettes();
      if (typeof inp.focus === 'function') inp.focus();
    }
    function _renderMentionPalette(query) {
      const mp = document.getElementById('talkMentionPalette');
      const inp = document.getElementById('chatInput');
      if (!mp) return;
      const q = String(query || '').toLowerCase();
      // Human peers in talkLatestRoster rank FIRST ahead of AI models
      const peerItems = talkLatestRoster.filter((p) =>
        String(p.label || p.peer_id).toLowerCase().includes(q)
      ).slice(0, 6).map((p) => {
        const handle = String(p.label || p.peer_id).replace(/^@+/, '');
        return { kind: 'peer', handle, label: handle, role: p.role || 'Peer', modelId: '', badge: 'PEER', fullId: '' };
      });
      const models = _talkGetArenaModels();
      const modelScored = [];
      for (let i = 0; i < models.length; i++) {
        const m = models[i];
        const sn = _talkShortModelName(m);
        const snLow = sn.toLowerCase();
        const idLow = String(m.id || '').toLowerCase();
        const nameLow = String(m.name || '').toLowerCase();
        const aliases = Array.isArray(m.aliases) ? m.aliases.map((a) => String(a).toLowerCase()) : [];
        let score = q ? -1 : 10;
        if (q) {
          if (snLow === q || idLow === q || aliases.indexOf(q) !== -1) score = 100;
          else if (snLow.indexOf(q) === 0 || aliases.some((a) => a.indexOf(q) === 0)) score = 80;
          else if (snLow.indexOf(q) !== -1 || idLow.indexOf(q) !== -1 || nameLow.indexOf(q) !== -1 || aliases.some((a) => a.indexOf(q) !== -1)) score = 40;
        }
        if (score > 0) {
          modelScored.push({
            score,
            idx: i,
            item: { kind: 'model', handle: sn, label: sn, role: _talkModelGatewayBadge(m), modelId: m.id, badge: _talkModelGatewayBadge(m), fullId: m.id },
          });
        }
      }
      modelScored.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
      const matches = peerItems.concat(modelScored.slice(0, Math.max(2, 8 - peerItems.length)).map((x) => x.item)).slice(0, 8);
      talkMentionMatches = matches;
      if (!matches.length) {
        mp.classList.add('hidden');
        if (inp && typeof inp.setAttribute === 'function') {
          inp.setAttribute('aria-expanded', 'false');
          inp.setAttribute('aria-activedescendant', '');
        }
        return;
      }
      talkMentionIdx = Math.max(0, Math.min(talkMentionIdx, matches.length - 1));
      mp.innerHTML = matches.map((item, i) => {
        const handleEsc = _talkEsc(item.handle);
        const modelIdEsc = _talkEsc(item.modelId || '');
        const optId = 'talkMentionOpt-' + i;
        const subHtml = item.fullId && item.fullId !== item.handle
          ? `<span style="font-family:var(--tc-mono);font-size:10px;opacity:0.72;">${_talkEsc(item.fullId)}</span>`
          : '';
        return `
          <button type="button" id="${optId}" role="option" aria-selected="${i === talkMentionIdx ? 'true' : 'false'}" data-talk-action="mention" data-handle="${handleEsc}" data-model-id="${modelIdEsc}" onclick="return _talkElAction(this, event);" class="tc-talk-palette-item${i === talkMentionIdx ? ' is-selected' : ''}">
            <span style="display:flex;flex-direction:column;min-width:0;">
              <strong>@${handleEsc}</strong>
              ${subHtml}
            </span>
            <span class="tc-talk-palette-badge">${_talkEsc(item.badge || item.role || 'PEER')}</span>
          </button>
        `;
      }).join('');
      mp.classList.remove('hidden');
      if (inp && typeof inp.setAttribute === 'function') {
        inp.setAttribute('aria-expanded', 'true');
        inp.setAttribute('aria-controls', 'talkMentionPalette');
        inp.setAttribute('aria-activedescendant', 'talkMentionOpt-' + talkMentionIdx);
      }
    }
    function applyTalkMention(handle, modelId) {
      const inp = document.getElementById('chatInput');
      if (!inp) return;
      const cleanHandle = String(handle || '').replace(/^@+/, '');
      inp.value = inp.value.replace(/@([^\s]*)$/, '@' + cleanHandle + ' ');
      if (modelId) {
        talkMentionBindings[cleanHandle.toLowerCase()] = String(modelId);
        _talkRenderMentionChips();
      }
      hideTalkPalettes();
      _talkValidateMentions();
      if (typeof inp.focus === 'function') inp.focus();
    }
    function _emitTalkTyping() {
      const now = Date.now();
      if (now - talkLastTypingSent < 2000) return;
      talkLastTypingSent = now;
      const isDirect = activeChatTarget.mode === 'direct';
      const to = isDirect ? (activeChatTarget.peerId || '*') : '*';
      const ch = isDirect ? 'direct' : (activeChatTarget.id || 'main');
      fetch('/api/webrtc/signal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          from: _talkSelfId(),
          to,
          type: 'typing',
          room: _talkRoomName(),
          payload: { channel: ch, recipient: to, sender: _talkSenderName(), is_typing: true },
        }),
      }).catch(() => {});
    }
    function onTalkComposerInput(el) {
      _talkAutosize(el);
      const val = String(el && el.value ? el.value : '');
      _talkSyncMentionBindingsFromText();
      if (val.startsWith('/') && !val.includes(' ')) {
        _renderSlashPalette(val);
      } else {
        const sp = document.getElementById('talkSlashPalette');
        if (sp) sp.classList.add('hidden');
      }
      const mMatch = val.match(/(?:^|[\s(\[{\"'`,;])@([^\s]*)$/);
      if (mMatch) {
        _renderMentionPalette(mMatch[1]);
      } else {
        const mp = document.getElementById('talkMentionPalette');
        if (mp) mp.classList.add('hidden');
        if (el && typeof el.setAttribute === 'function') {
          el.setAttribute('aria-expanded', 'false');
          el.setAttribute('aria-activedescendant', '');
        }
      }
      _talkValidateMentions();
      if (val.trim()) _emitTalkTyping();
    }
    function onTalkComposerKeydown(e) {
      if (!e) return;
      if (e.key === 'Escape') {
        hideTalkPalettes();
        return;
      }
      const sp = document.getElementById('talkSlashPalette');
      const mp = document.getElementById('talkMentionPalette');
      const slashOpen = Boolean(sp && sp.classList && !sp.classList.contains('hidden') && talkSlashMatches.length);
      const mentionOpen = Boolean(mp && mp.classList && !mp.classList.contains('hidden') && talkMentionMatches.length);

      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (slashOpen) {
          if (typeof e.preventDefault === 'function') e.preventDefault();
          const step = e.key === 'ArrowDown' ? 1 : -1;
          talkSlashIdx = (talkSlashIdx + step + talkSlashMatches.length) % talkSlashMatches.length;
          const inp = document.getElementById('chatInput');
          const prefix = inp && inp.value && inp.value.startsWith('/') && !inp.value.includes(' ') ? inp.value : '/';
          _renderSlashPalette(prefix);
          return;
        }
        if (mentionOpen) {
          if (typeof e.preventDefault === 'function') e.preventDefault();
          const step = e.key === 'ArrowDown' ? 1 : -1;
          talkMentionIdx = (talkMentionIdx + step + talkMentionMatches.length) % talkMentionMatches.length;
          const inp = document.getElementById('chatInput');
          const val = inp && inp.value ? String(inp.value) : '';
          const m = val.match(/(?:^|[\s(\[{\"'`,;])@([^\s]*)$/);
          _renderMentionPalette(m ? m[1] : '');
          return;
        }
      }

      if (e.key === 'Tab') {
        if (slashOpen) {
          if (typeof e.preventDefault === 'function') e.preventDefault();
          const sel = talkSlashMatches[Math.max(0, Math.min(talkSlashIdx, talkSlashMatches.length - 1))];
          if (sel) applyTalkSlashCmd(sel.cmd);
          return;
        }
        if (mentionOpen) {
          if (typeof e.preventDefault === 'function') e.preventDefault();
          const sel = talkMentionMatches[Math.max(0, Math.min(talkMentionIdx, talkMentionMatches.length - 1))];
          if (sel) {
            const handle = String(sel.handle || sel.label || sel.peer_id || '').replace(/^@+/, '');
            applyTalkMention(handle, sel.modelId || '');
          }
          return;
        }
      }

      if (e.key === 'Enter' && !e.shiftKey) {
        if (typeof e.preventDefault === 'function') e.preventDefault();
        if (mentionOpen) {
          const sel = talkMentionMatches[Math.max(0, Math.min(talkMentionIdx, talkMentionMatches.length - 1))];
          if (sel) {
            const handle = String(sel.handle || sel.label || sel.peer_id || '').replace(/^@+/, '');
            applyTalkMention(handle, sel.modelId || '');
            return;
          }
        }
        if (slashOpen) {
          const inp = document.getElementById('chatInput');
          const val = inp && inp.value ? String(inp.value).trim().toLowerCase() : '';
          const sel = talkSlashMatches[Math.max(0, Math.min(talkSlashIdx, talkSlashMatches.length - 1))];
          if (sel && val !== sel.cmd) {
            applyTalkSlashCmd(sel.cmd);
            return;
          }
        }
        sendChatMessage();
      }
    }
    if (typeof window !== 'undefined') {
      window.onTalkComposerInput = onTalkComposerInput;
      window.onTalkComposerKeydown = onTalkComposerKeydown;
      window.toggleTalkSlashPalette = toggleTalkSlashPalette;
      window.applyTalkSlashCmd = applyTalkSlashCmd;
      window.applyTalkMention = applyTalkMention;
      window.hideTalkPalettes = hideTalkPalettes;
    }

    function _renderTalkTypingBar() {
      const bar = document.getElementById('talkTypingBar');
      if (!bar) return;
      const key = _activeChatKey();
      const map = talkTypingPeers.get(key);
      if (!map || !map.size) {
        bar.innerHTML = '';
        return;
      }
      const now = Date.now();
      const activeNames = [];
      for (const [peer, exp] of map.entries()) {
        if (exp > now) activeNames.push(peer);
        else map.delete(peer);
      }
      if (!activeNames.length) {
        bar.innerHTML = '';
        return;
      }
      const txt = activeNames.length === 1
        ? `${activeNames[0]} is typing...`
        : `${activeNames.length} people are typing...`;
      bar.innerHTML = `<span class="tc-talk-typing-dots"><span></span><span></span><span></span></span><span>${_talkEsc(txt)}</span>`;
    }

    // Reactions + Stage Floating Emoji
    function _spawnStageReaction(emoji) {
      const layer = document.getElementById('talkStageReactionsLayer');
      if (!layer) return;
      const el = document.createElement('span');
      el.className = 'tc-talk-float-emoji';
      el.innerText = emoji;
      el.style.left = (15 + Math.round(Math.random() * 70)) + '%';
      layer.appendChild(el);
      setTimeout(() => { try { el.remove(); } catch (e) {} }, 1850);
    }

    function _applyTalkReaction(msgId, emoji, sender, isSelf = false) {
      if (!msgId || !emoji) return;
      let rMap = talkReactionsByMsg.get(msgId);
      if (!rMap) {
        rMap = new Map();
        talkReactionsByMsg.set(msgId, rMap);
      }
      let entry = rMap.get(emoji);
      if (!entry) {
        entry = { serverCount: 0, liveOps: new Map(), mine: false };
        rMap.set(emoji, entry);
      }
      const who = String(sender || _talkSenderName());
      const selfToggle = Boolean(isSelf || who === _talkSenderName() || who === _talkSelfId());
      if (selfToggle) {
        const nextMine = !entry.mine;
        entry.mine = nextMine;
        const prevOp = entry.liveOps.get('__self__') || 0;
        if (nextMine) {
          if (prevOp === -1) entry.liveOps.delete('__self__');
          else entry.liveOps.set('__self__', 1);
        } else {
          if (prevOp === 1) entry.liveOps.delete('__self__');
          else if (entry.serverCount > 0) entry.liveOps.set('__self__', -1);
          else entry.liveOps.delete('__self__');
        }
      } else {
        const prevOp = entry.liveOps.get(who) || 0;
        if (prevOp === 1) entry.liveOps.delete(who);
        else entry.liveOps.set(who, 1);
      }
      _renderActiveChatStream();
    }

    function sendTalkReaction(msgId, emoji, onStage = false) {
      const sender = _talkSenderName();
      if (onStage || !msgId) {
        _spawnStageReaction(emoji);
      }
      if (msgId) {
        _applyTalkReaction(msgId, emoji, sender, true);
      }
      const isDirect = activeChatTarget.mode === 'direct';
      fetch('/api/webrtc/signal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          from: _talkSelfId(),
          to: isDirect ? (activeChatTarget.peerId || '*') : '*',
          type: 'reaction',
          room: _talkRoomName(),
          payload: {
            msg_id: msgId || '',
            channel: isDirect ? 'direct' : (activeChatTarget.id || 'main'),
            emoji: emoji,
            action: 'toggle',
            sender: sender,
            stage: Boolean(onStage),
          },
        }),
      }).catch(() => {});
    }
    if (typeof window !== 'undefined') window.sendTalkReaction = sendTalkReaction;

    // HITL Accessibility Gate Polling & Actions
    async function refreshTalkHitlActions() {
      try {
        let res = await fetch('/api/actions').catch(() => null);
        if (!res || res.status === 404) {
          res = await fetch('/api/terminal/actions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: 'actions' }),
          }).catch(() => null);
        }
        if (res && res.ok) {
          const data = await res.json();
          const list = Array.isArray(data && data.actions) ? data.actions : [];
          if (JSON.stringify(list) !== JSON.stringify(talkHitlActions)) {
            talkHitlActions = list;
            _renderActiveChatStream();
          }
        }
      } catch (e) {}
    }

    async function actOnTalkHitl(seq, action) {
      try {
        const isNumeric = seq !== '' && seq !== null && seq !== undefined && Number.isFinite(Number(seq));
        const bodyPayload = isNumeric ? { action, seq: Number(seq) } : { action, id: String(seq) };
        let res = await fetch('/api/actions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(bodyPayload),
        }).catch(() => null);
        if (!res || res.status === 404) {
          res = await fetch('/api/terminal/actions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: `${action} ${seq}` }),
          }).catch(() => null);
        }
        talkHitlActions = talkHitlActions.filter((a) => {
          const aHasSeq = a.seq !== undefined && a.seq !== null && a.seq !== '';
          const aSeq = aHasSeq ? Number(a.seq) : Number(a.id);
          if (isNumeric && Number.isFinite(aSeq)) return aSeq !== Number(seq);
          return String(a.id || '') !== String(seq);
        });
        _renderActiveChatStream();
        await refreshTalkHitlActions();
      } catch (e) {}
    }

    async function actOnTalkSglHitl(runId, decision, seqOrId) {
      if (!runId) return;
      const dec = String(decision || '').toLowerCase() === 'abort' ? 'abort' : 'approve';
      try {
        const res = await fetch('/api/sgl/runs/' + encodeURIComponent(runId) + '/resume', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ decision: dec }),
        }).catch(() => null);
        const data = res ? await res.json().catch(() => null) : null;
        if (res && res.ok && (!data || data.ok !== false)) {
          talkHitlActions = (talkHitlActions || []).filter((a) => {
            const rid = _talkExtractSglRunId(a);
            if (rid && rid === String(runId)) return false;
            if (seqOrId !== undefined && seqOrId !== null && seqOrId !== '') {
              const aSeq = a.seq !== undefined && a.seq !== null ? String(a.seq) : '';
              if (aSeq && aSeq === String(seqOrId)) return false;
              if (String(a.id || '') === String(seqOrId)) return false;
            }
            return true;
          });
          const run = (data && data.run) || data || {};
          const status = run.status || (dec === 'abort' ? 'ABORTED' : 'COMPLETED');
          appendChatMessage(
            '@sgl',
            `SGL run ${runId} -> ${status}`,
            false,
            Date.now(),
            _activeChatKey(),
            { msg_id: _talkUuid(), status: 'delivered' }
          );
          _renderActiveChatStream();
          await refreshTalkHitlActions();
        } else {
          const errMsg = (data && data.error) || (res ? ('HTTP ' + res.status) : 'network error');
          appendChatMessage(
            '@sgl',
            `SGL resume failed (${runId}): ${errMsg}`,
            false,
            Date.now(),
            _activeChatKey(),
            { msg_id: _talkUuid(), status: 'delivered' }
          );
        }
      } catch (e) {}
    }
    if (typeof window !== 'undefined') {
      window.refreshTalkHitlActions = refreshTalkHitlActions;
      window.actOnTalkHitl = actOnTalkHitl;
      window.actOnTalkSglHitl = actOnTalkSglHitl;
    }

    // TOFU 4-Emoji Fingerprint Popover
    const TALK_TOFU_EMOJIS = ['🌲', '🔐', '⚡', '🛰️', '🧭', '🌿', '🪶', '🔮', '🛡️', '📡', '🔑', '🪐', '🪷', '🧪', '⚙️', '🧊'];
    function _computeTofuEmojis(keyStr) {
      const s = String(keyStr || 'tc:ed25519:default');
      let h = 2166136261;
      for (let i = 0; i < s.length; i++) {
        h ^= s.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      const out = [];
      for (let k = 0; k < 4; k++) {
        const idx = Math.abs((h >> (k * 7)) ^ (k * 5)) % TALK_TOFU_EMOJIS.length;
        out.push(TALK_TOFU_EMOJIS[idx]);
      }
      return out.join(' ');
    }
    function toggleTalkTofuPopover(force) {
      const pop = document.getElementById('talkTofuPopover');
      if (!pop) return;
      const show = typeof force === 'boolean' ? force : pop.classList.contains('hidden');
      pop.classList.toggle('hidden', !show);
      if (show) {
        const tcKey = _talkStorageGet('tincan_local_tc_address') || ('tc:ed25519:' + _talkSelfId());
        const targetSeed = activeChatTarget.mode === 'direct' && activeChatTarget.peerId
          ? (tcKey + ':' + activeChatTarget.peerId)
          : tcKey;
        const grid = document.getElementById('talkTofuEmojiGrid');
        const meta = document.getElementById('talkTofuKeyMeta');
        const pinEl = document.getElementById('talkTofuPinState');
        if (grid) grid.innerText = _computeTofuEmojis(targetSeed);
        if (meta) meta.innerText = activeChatTarget.mode === 'direct' && activeChatTarget.peerId
          ? `Peer: ${activeChatTarget.peerId} · Local: ${tcKey}`
          : tcKey;
        const verifiedAt = _talkStorageGet('tincan_tofu_verified_at');
        if (pinEl) pinEl.innerText = verifiedAt ? `Pinned ${verifiedAt}` : 'Pinned via TOFU';
      }
    }
    function reverifyTalkTofuPin() {
      const stamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      _talkStorageSet('tincan_tofu_verified_at', stamp);
      const pinEl = document.getElementById('talkTofuPinState');
      if (pinEl) pinEl.innerText = `Verified ${stamp}`;
    }
    if (typeof window !== 'undefined') {
      window.toggleTalkTofuPopover = toggleTalkTofuPopover;
      window.reverifyTalkTofuPin = reverifyTalkTofuPin;
    }

    // Huddle, Device Switcher, Deafen, Active Speaker WebAudio Analyser & GainNode
    function talkCallPeer(peerId, label) {
      selectChatTarget('direct', peerId, label || peerId);
      talkHuddleActive = true;
      talkHuddleStartedAt = talkHuddleStartedAt || Date.now();
      talkStageExpanded = true;
      if (typeof startDirectCall === 'function') {
        startDirectCall(peerId);
      } else if (typeof startCall === 'function') {
        startCall('video', peerId);
      }
      syncTalkCallUi();
    }

    function toggleTalkHuddle(forceOn = null) {
      const inCall = Boolean(
        (typeof pc !== 'undefined' && pc) ||
        (typeof localCameraStream !== 'undefined' && localCameraStream) ||
        (typeof localScreenStream !== 'undefined' && localScreenStream)
      );
      if (forceOn === false || (forceOn === null && (talkHuddleActive || inCall))) {
        leaveTalkHuddle();
        return;
      }
      const roomEl = document.getElementById('roomInput');
      if (roomEl && !String(roomEl.value || '').trim()) {
        roomEl.value = (typeof currentRoom !== 'undefined' && currentRoom) ? currentRoom : 'main';
      }
      talkHuddleActive = true;
      talkHuddleStartedAt = Date.now();
      talkStageExpanded = true;
      if (typeof startCall === 'function') {
        const targetPeer = activeChatTarget.mode === 'direct' ? (activeChatTarget.peerId || '*') : '*';
        startCall('voice', targetPeer);
      }
      syncTalkCallUi();
    }

    function leaveTalkHuddle() {
      talkHuddleActive = false;
      talkHuddleStartedAt = null;
      talkStageExpanded = false;
      if (typeof hangupCall === 'function') hangupCall();
      syncTalkCallUi();
    }

    function talkDockToggleMic() {
      const hasCam = typeof localCameraStream !== 'undefined' && localCameraStream;
      if (!hasCam && typeof startCall === 'function') {
        toggleTalkHuddle(true);
        return;
      }
      if (typeof toggleMute === 'function') toggleMute();
      syncTalkCallUi();
    }

    function talkDockToggleCam() {
      const hasCam = typeof localCameraStream !== 'undefined' && localCameraStream;
      if (!hasCam || (localCameraStream.getVideoTracks && !localCameraStream.getVideoTracks().length)) {
        if (typeof startCall === 'function') {
          talkStageExpanded = true;
          startCall('video', activeChatTarget.mode === 'direct' ? (activeChatTarget.peerId || '*') : '*');
        }
        syncTalkCallUi();
        return;
      }
      if (typeof toggleCamera === 'function') toggleCamera();
      syncTalkCallUi();
    }

    async function toggleTalkScreenShare() {
      const hasScr = typeof localScreenStream !== 'undefined' && Boolean(localScreenStream);
      if (hasScr) {
        if (typeof stopScreenShare === 'function') await stopScreenShare();
        syncTalkCallUi();
        return;
      }
      if (typeof startScreenShare === 'function') {
        await startScreenShare();
        const nowHasScr = typeof localScreenStream !== 'undefined' && Boolean(localScreenStream);
        if (nowHasScr) {
          talkStageExpanded = true;
        }
      }
      syncTalkCallUi();
    }

    function toggleTalkDeafen() {
      talkIsDeafened = !talkIsDeafened;
      const remoteVid = document.getElementById('remoteVideo');
      const remoteScr = document.getElementById('remoteScreenVideo');
      if (remoteVid) remoteVid.muted = talkIsDeafened;
      if (remoteScr && !(typeof localScreenStream !== 'undefined' && localScreenStream)) {
        remoteScr.muted = talkIsDeafened;
      }
      for (const rec of talkAudioState.analysers.values()) {
        if (rec.gainNode && rec.isRemote) {
          rec.gainNode.gain.value = talkIsDeafened ? 0 : (talkAudioState.gains.get(rec.peerKey) ?? 1);
        }
      }
      if (talkIsDeafened && typeof isMuted !== 'undefined' && !isMuted && typeof toggleMute === 'function') {
        toggleMute();
      }
      syncTalkCallUi();
    }

    async function toggleTalkDevicePopover(force) {
      const pop = document.getElementById('talkDevicePopover');
      if (!pop) return;
      const show = typeof force === 'boolean' ? force : pop.classList.contains('hidden');
      pop.classList.toggle('hidden', !show);
      if (show && typeof navigator !== 'undefined' && navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
        try {
          const devs = await navigator.mediaDevices.enumerateDevices();
          const micSel = document.getElementById('talkMicDeviceSelect');
          const camSel = document.getElementById('talkCamDeviceSelect');
          if (micSel) {
            const mics = devs.filter((d) => d.kind === 'audioinput');
            micSel.innerHTML = mics.map((d, i) => `<option value="${_talkEsc(d.deviceId)}">${_talkEsc(d.label || ('Microphone ' + (i + 1)))}</option>`).join('') || '<option value="">Default Microphone</option>';
          }
          if (camSel) {
            const cams = devs.filter((d) => d.kind === 'videoinput');
            camSel.innerHTML = cams.map((d, i) => `<option value="${_talkEsc(d.deviceId)}">${_talkEsc(d.label || ('Camera ' + (i + 1)))}</option>`).join('') || '<option value="">Default Camera</option>';
          }
        } catch (e) {}
      }
    }

    async function applyTalkDeviceSelection() {
      const micSel = document.getElementById('talkMicDeviceSelect');
      const camSel = document.getElementById('talkCamDeviceSelect');
      const audioId = micSel && micSel.value ? { deviceId: { exact: micSel.value } } : true;
      const videoId = camSel && camSel.value ? { deviceId: { exact: camSel.value } } : true;
      if (typeof navigator === 'undefined' || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
      try {
        const nextStream = await navigator.mediaDevices.getUserMedia({ audio: audioId, video: videoId });
        if (typeof localCameraStream !== 'undefined' && localCameraStream) {
          localCameraStream.getTracks().forEach((t) => t.stop());
        }
        if (typeof localCameraStream !== 'undefined') localCameraStream = nextStream;
        if (typeof localStream !== 'undefined') localStream = nextStream;
        const lv = document.getElementById('localVideo');
        if (lv) lv.srcObject = nextStream;
        if (typeof pc !== 'undefined' && pc) {
          const senders = pc.getSenders();
          for (const tr of nextStream.getTracks()) {
            const s = senders.find((x) => x.track && x.track.kind === tr.kind);
            if (s && s.replaceTrack) await s.replaceTrack(tr);
            else pc.addTrack(tr, nextStream);
          }
        }
        talkAttachAudioAnalyser(nextStream, 'local', lv);
        toggleTalkDevicePopover(false);
        syncTalkCallUi();
      } catch (e) {}
    }

    function talkAttachAudioAnalyser(stream, peerKey = 'remote', videoEl = null) {
      if (!stream || !stream.getAudioTracks || !stream.getAudioTracks().length) return;
      const AudioCtx = (typeof window !== 'undefined') && (window.AudioContext || window.webkitAudioContext);
      if (!AudioCtx) return;
      try {
        if (!talkAudioState.ctx) talkAudioState.ctx = new AudioCtx();
        const prev = talkAudioState.analysers.get(peerKey);
        if (prev && prev.streamId === stream.id) return;
        if (prev && prev.timer) clearInterval(prev.timer);

        const source = talkAudioState.ctx.createMediaStreamSource(stream);
        const analyser = talkAudioState.ctx.createAnalyser();
        analyser.fftSize = 256;
        const gainNode = talkAudioState.ctx.createGain();
        const isRemote = peerKey !== 'local';
        const gainVal = isRemote ? (talkIsDeafened ? 0 : (talkAudioState.gains.get(peerKey) ?? 1)) : 0;
        gainNode.gain.value = gainVal;
        source.connect(analyser);
        if (isRemote) {
          analyser.connect(gainNode);
          gainNode.connect(talkAudioState.ctx.destination);
          if (videoEl) videoEl.muted = true; // audio routed through GainNode
        }
        const buf = new Uint8Array(analyser.frequencyBinCount);
        const timer = setInterval(() => {
          analyser.getByteTimeDomainData(buf);
          let sum = 0;
          for (let i = 0; i < buf.length; i++) {
            const v = (buf[i] - 128) / 128;
            sum += v * v;
          }
          const rms = Math.sqrt(sum / buf.length);
          const tileId = peerKey === 'local' ? 'talkLocalTile' : 'talkRemoteTile';
          const tile = document.getElementById(tileId);
          if (tile) tile.classList.toggle('is-speaking', rms > 0.045);
        }, 120);
        talkAudioState.analysers.set(peerKey, { analyser, gainNode, source, streamId: stream.id, timer, isRemote, peerKey });
      } catch (e) {}
    }

    function setTalkPeerGain(peerKey, pct) {
      const val = Math.max(0, Math.min(200, Number(pct || 100))) / 100;
      talkAudioState.gains.set(peerKey, val);
      const lbl = document.getElementById('talkRemoteGainVal');
      if (lbl) lbl.innerText = Math.round(val * 100) + '%';
      const rec = talkAudioState.analysers.get(peerKey);
      if (rec && rec.gainNode && !talkIsDeafened) {
        rec.gainNode.gain.value = val;
      }
      const rv = document.getElementById('remoteVideo');
      if (rv && !rec) {
        rv.volume = Math.min(1, val);
      }
    }

    if (typeof window !== 'undefined') {
      window.talkCallPeer = talkCallPeer;
      window.toggleTalkHuddle = toggleTalkHuddle;
      window.leaveTalkHuddle = leaveTalkHuddle;
      window.talkDockToggleMic = talkDockToggleMic;
      window.talkDockToggleCam = talkDockToggleCam;
      window.toggleTalkScreenShare = toggleTalkScreenShare;
      window.toggleTalkDeafen = toggleTalkDeafen;
      window.toggleTalkDevicePopover = toggleTalkDevicePopover;
      window.applyTalkDeviceSelection = applyTalkDeviceSelection;
      window.talkAttachAudioAnalyser = talkAttachAudioAnalyser;
      window.setTalkPeerGain = setTalkPeerGain;
    }

    // WebRTC getStats() Popover
    async function toggleTalkStatsPopover(force) {
      const pop = document.getElementById('talkStatsPopover');
      if (!pop) return;
      const show = typeof force === 'boolean' ? force : pop.classList.contains('hidden');
      pop.classList.toggle('hidden', !show);
      if (show) await refreshTalkRtcStats();
    }
    async function refreshTalkRtcStats() {
      const btn = document.getElementById('talkStatsBtn');
      const body = document.getElementById('talkStatsBody');
      if (typeof pc === 'undefined' || !pc || typeof pc.getStats !== 'function') {
        if (btn) btn.innerText = 'RTT: --ms';
        if (body) body.innerText = 'No active RTCPeerConnection.';
        return;
      }
      try {
        const stats = await pc.getStats();
        let rttMs = null;
        let lossPct = 0;
        let iceType = 'LAN/Host';
        stats.forEach((r) => {
          if (r.type === 'candidate-pair' && r.state === 'succeeded' && r.currentRoundTripTime !== undefined) {
            rttMs = Math.round(r.currentRoundTripTime * 1000);
          }
          if (r.type === 'remote-candidate' && r.candidateType) {
            iceType = r.candidateType.toUpperCase();
          }
          if (r.type === 'inbound-rtp' && r.packetsReceived) {
            const lost = Number(r.packetsLost || 0);
            const total = lost + Number(r.packetsReceived || 1);
            lossPct = Math.max(0, Math.round((lost / total) * 1000) / 10);
          }
        });
        const rttStr = rttMs !== null ? `${rttMs}ms` : '--ms';
        if (btn) btn.innerText = `RTT: ${rttStr}`;
        if (body) {
          body.innerHTML = `
            <div>RTT: <strong>${rttStr}</strong></div>
            <div>Packet Loss: <strong>${lossPct}%</strong></div>
            <div>ICE Transport: <strong>${_talkEsc(iceType)}</strong></div>
            <div>State: <strong>${_talkEsc(pc.connectionState || pc.iceConnectionState || 'active')}</strong></div>
          `;
        }
        const dockTxt = document.getElementById('talkDockConnTxt');
        if (dockTxt && rttMs !== null) dockTxt.innerText = `CONNECTED · ${rttMs}MS ${iceType}`;
      } catch (e) {}
    }
    if (typeof window !== 'undefined') {
      window.toggleTalkStatsPopover = toggleTalkStatsPopover;
      window.refreshTalkRtcStats = refreshTalkRtcStats;
    }

    // Ephemeral Ink Mode over Shared Screen (3500ms fade)
    function toggleTalkInkMode(force) {
      talkInkMode = typeof force === 'boolean' ? force : !talkInkMode;
      const btn = document.getElementById('talkInkBtn');
      const canvas = document.getElementById('talkInkCanvas');
      if (btn) {
        btn.innerText = talkInkMode ? 'Ink: ON' : 'Ink: OFF';
        btn.classList.toggle('tc-talk-pill-btn--amber', talkInkMode);
      }
      if (canvas) canvas.classList.toggle('is-drawing', talkInkMode);
    }

    function _talkDrawInkFrame() {
      const canvas = document.getElementById('talkInkCanvas');
      if (!canvas || typeof canvas.getContext !== 'function') {
        talkInkAnimating = false;
        return;
      }
      const rect = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : { width: 640, height: 360 };
      const w = Math.max(1, Math.round(rect.width || canvas.clientWidth || 640));
      const h = Math.max(1, Math.round(rect.height || canvas.clientHeight || 360));
      const dpr = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 2);
      const targetW = Math.round(w * dpr);
      const targetH = Math.round(h * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      const ctx = canvas.getContext('2d');
      if (typeof ctx.setTransform === 'function') {
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
      ctx.clearRect(0, 0, w, h);
      const now = Date.now();
      talkInkStrokes = talkInkStrokes.filter((s) => (now - s.createdAt) < (s.ttl || 3500));

      for (const s of talkInkStrokes) {
        const age = now - s.createdAt;
        const ttl = s.ttl || 3500;
        const alpha = Math.max(0, Math.min(1, 1 - (age / ttl)));
        const pts = s.points || [];
        if (pts.length < 2) continue;
        ctx.save();
        ctx.globalAlpha = alpha;
        ctx.strokeStyle = s.color || '#f59e0b';
        ctx.lineWidth = 2.5;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.beginPath();
        ctx.moveTo(pts[0][0] * w, pts[0][1] * h);
        for (let i = 1; i < pts.length; i++) {
          ctx.lineTo(pts[i][0] * w, pts[i][1] * h);
        }
        ctx.stroke();
        ctx.restore();
      }

      if (talkInkStrokes.length && typeof requestAnimationFrame === 'function') {
        talkInkAnimating = true;
        requestAnimationFrame(_talkDrawInkFrame);
      } else {
        talkInkAnimating = false;
      }
    }

    function _talkPushInkStroke(points, color) {
      if (!Array.isArray(points) || points.length < 2) return;
      talkInkStrokes.push({ points, color: color || '#f59e0b', createdAt: Date.now(), ttl: 3500 });
      if (!talkInkAnimating) _talkDrawInkFrame();
    }

    function _talkBindInkCanvas() {
      const canvas = document.getElementById('talkInkCanvas');
      if (!canvas || (canvas.dataset && canvas.dataset.bound === '1') || typeof canvas.addEventListener !== 'function') return;
      if (canvas.dataset) canvas.dataset.bound = '1';
      let activeStroke = null;
      canvas.addEventListener('pointerdown', (e) => {
        if (!talkInkMode) return;
        const rect = canvas.getBoundingClientRect();
        const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
        const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / Math.max(1, rect.height)));
        activeStroke = { points: [[Number(nx.toFixed(4)), Number(ny.toFixed(4))]], color: '#f59e0b', createdAt: Date.now(), ttl: 3500 };
        talkInkStrokes.push(activeStroke);
        if (!talkInkAnimating) _talkDrawInkFrame();
      });
      canvas.addEventListener('pointermove', (e) => {
        if (!activeStroke || !talkInkMode) return;
        const rect = canvas.getBoundingClientRect();
        const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
        const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / Math.max(1, rect.height)));
        activeStroke.points.push([Number(nx.toFixed(4)), Number(ny.toFixed(4))]);
        activeStroke.createdAt = Date.now();
      });
      const finishStroke = () => {
        if (!activeStroke) return;
        const pts = activeStroke.points;
        activeStroke = null;
        if (pts.length >= 2) {
          fetch('/api/webrtc/signal', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              from: _talkSelfId(),
              to: '*',
              type: 'ink_stroke',
              room: _talkRoomName(),
              payload: { points: pts, color: '#f59e0b', sender: _talkSenderName(), ttl_ms: 3500 },
            }),
          }).catch(() => {});
        }
      };
      canvas.addEventListener('pointerup', finishStroke);
      canvas.addEventListener('pointerleave', finishStroke);
    }
    if (typeof window !== 'undefined') window.toggleTalkInkMode = toggleTalkInkMode;

    function _isStandaloneWinCall() {
      if (typeof singleWindowParam !== 'undefined' && singleWindowParam === 'win-call') return true;
      if (typeof window !== 'undefined' && window.location && window.location.pathname === '/call') return true;
      return false;
    }

    // Pop-Out PiP (Zero WebRTC Renegotiation via appendChild)
    function popOutTalkPiP() {
      const stageRoot = document.getElementById('talkLiveStageRoot');
      const pipHost = document.getElementById('talkPipStageHost');
      const winCall = document.getElementById('win-call');
      const mount = document.getElementById('talkVideoStageMount');
      if (!stageRoot || !pipHost || !winCall) return;
      pipHost.appendChild(stageRoot);
      talkIsPoppedOut = true;
      if (mount) mount.classList.add('hidden');
      winCall.classList.remove('hidden', 'minimized');
      if (winCall.style) winCall.style.display = 'flex';
      const dockBackBtn = document.getElementById('talkDockBackBtn');
      if (dockBackBtn) {
        const standalone = _isStandaloneWinCall();
        dockBackBtn.classList.toggle('hidden', standalone);
        if (dockBackBtn.style) dockBackBtn.style.display = standalone ? 'none' : '';
      }
      if (typeof bringToFront === 'function') bringToFront(winCall);
      const btn = document.getElementById('talkPopOutPipBtn');
      if (btn) btn.classList.add('is-active');
      syncTalkCallUi();
    }

    function dockTalkPiP() {
      const stageRoot = document.getElementById('talkLiveStageRoot');
      const mount = document.getElementById('talkVideoStageMount');
      const winCall = document.getElementById('win-call');
      if (_isStandaloneWinCall()) {
        const pipHost = document.getElementById('talkPipStageHost');
        if (stageRoot && pipHost && stageRoot.parentNode !== pipHost) {
          pipHost.appendChild(stageRoot);
        }
        talkIsPoppedOut = true;
        if (winCall) {
          winCall.classList.remove('hidden', 'minimized');
          if (winCall.style) winCall.style.display = 'flex';
        }
        const dockBackBtn = document.getElementById('talkDockBackBtn');
        if (dockBackBtn) {
          dockBackBtn.classList.add('hidden');
          if (dockBackBtn.style) dockBackBtn.style.display = 'none';
        }
        syncTalkCallUi();
        return;
      }
      if (!stageRoot || !mount) return;
      mount.appendChild(stageRoot);
      talkIsPoppedOut = false;
      if (winCall) {
        winCall.classList.add('hidden');
        if (winCall.style) winCall.style.display = 'none';
      }
      const btn = document.getElementById('talkPopOutPipBtn');
      if (btn) btn.classList.remove('is-active');
      syncTalkCallUi();
    }

    function toggleTalkPopOutPiP() {
      if (talkIsPoppedOut) dockTalkPiP();
      else popOutTalkPiP();
    }

    function expandTalkStage(opts = null) {
      talkStageExpanded = true;
      talkHuddleActive = true;
      talkHuddleStartedAt = talkHuddleStartedAt || Date.now();
      if (!talkIsPoppedOut && typeof focusChatWindow === 'function') {
        focusChatWindow();
      }
      if (opts && opts.mode === 'screen' && typeof startScreenShare === 'function') {
        startScreenShare();
      }
      syncTalkCallUi();
    }

    function syncTalkCallUi() {
      const hasLocalCam = typeof localCameraStream !== 'undefined' && Boolean(localCameraStream);
      const hasLocalScr = typeof localScreenStream !== 'undefined' && Boolean(localScreenStream);
      const hasRemoteCam = typeof remoteCameraStream !== 'undefined' && Boolean(remoteCameraStream);
      const hasRemoteScr = typeof remoteScreenStream !== 'undefined' && Boolean(remoteScreenStream);
      const hasPc = typeof pc !== 'undefined' && Boolean(pc);
      const isLive = hasLocalCam || hasLocalScr || hasRemoteCam || hasRemoteScr || hasPc || talkHuddleActive;
      const hasScreen = hasLocalScr || hasRemoteScr;

      const dock = document.getElementById('talkHuddleMiniDock');
      if (dock) dock.classList.toggle('hidden', !isLive);

      const dockBackBtn = document.getElementById('talkDockBackBtn');
      if (dockBackBtn) {
        const standalone = _isStandaloneWinCall();
        dockBackBtn.classList.toggle('hidden', standalone);
        if (dockBackBtn.style) dockBackBtn.style.display = standalone ? 'none' : '';
      }

      const mount = document.getElementById('talkVideoStageMount');
      const wasMountHidden = mount ? mount.classList.contains('hidden') : true;
      const nextMountHidden = talkIsPoppedOut || (!isLive && !talkStageExpanded);
      if (mount) mount.classList.toggle('hidden', nextMountHidden);

      const stageBody = document.getElementById('talkStageBody');
      const wasScreenFocus = stageBody ? stageBody.classList.contains('is-screen-focus') : false;
      if (stageBody) {
        stageBody.classList.toggle('is-screen-focus', hasScreen);
        stageBody.classList.toggle('is-cam-grid', !hasScreen);
      }

      if (((wasMountHidden && !nextMountHidden) || (!wasScreenFocus && hasScreen)) && talkPinnedToBottom) {
        scrollTalkToBottom(true);
        if (typeof requestAnimationFrame === 'function') {
          requestAnimationFrame(() => {
            if (talkPinnedToBottom) scrollTalkToBottom(true);
          });
        }
      }

      const mutedNow = typeof isMuted !== 'undefined' ? Boolean(isMuted) : false;
      const camOffNow = typeof isCamOff !== 'undefined' ? Boolean(isCamOff) : false;
      const micBtn = document.getElementById('talkDockMicBtn');
      const earBtn = document.getElementById('talkDockEarBtn');
      const camBtn = document.getElementById('talkDockCamBtn');
      const scrBtn = document.getElementById('talkDockScrBtn');
      if (micBtn) {
        micBtn.classList.toggle('is-muted', mutedNow);
        micBtn.classList.toggle('is-active', !mutedNow && hasLocalCam);
      }
      if (earBtn) earBtn.classList.toggle('is-muted', talkIsDeafened);
      if (camBtn) camBtn.classList.toggle('is-active', hasLocalCam && !camOffNow);
      if (scrBtn) scrBtn.classList.toggle('is-active', hasLocalScr);

      const dockTitle = document.getElementById('talkDockRoomTitle');
      const dockSub = document.getElementById('talkDockRoomSub');
      if (dockTitle) {
        dockTitle.innerText = activeChatTarget.mode === 'direct'
          ? `${activeChatTarget.label || 'DM'} Huddle`
          : `#${activeChatTarget.id || _talkRoomName()} Huddle`;
      }
      if (dockSub) {
        const peerCnt = Math.max(1, talkLatestRoster.filter((p) => p.has_media || p.online).length);
        dockSub.innerText = `${peerCnt} peer${peerCnt === 1 ? '' : 's'} · X25519 UDP`;
      }

      const hudBtn = document.getElementById('talkCtxHuddleBtn');
      const shrBtn = document.getElementById('talkCtxShareBtn');
      if (hudBtn) {
        hudBtn.innerHTML = `<span class="tc-talk-dot tc-talk-dot--green"></span><span>${isLive ? 'Huddle Live' : 'Huddle'}</span>`;
      }
      if (shrBtn) {
        shrBtn.innerText = hasLocalScr ? 'Stop Share' : 'Share Screen';
        shrBtn.classList.toggle('tc-talk-pill-btn--amber', hasLocalScr);
      }

      const lv = document.getElementById('localVideo');
      const rv = document.getElementById('remoteVideo');
      const la = document.getElementById('talkLocalAvatar');
      const ra = document.getElementById('talkRemoteAvatar');
      if (la) la.innerText = _talkInitials(_talkSenderName());
      const rLbl = document.getElementById('remotePeerLabel');
      if (ra && rLbl) ra.innerText = _talkInitials(rLbl.innerText || 'PR');
      if (lv) lv.style.opacity = (hasLocalCam && !camOffNow) ? '1' : '0';
      if (rv) rv.style.opacity = hasRemoteCam ? '1' : '0';

      if (hasLocalCam) talkAttachAudioAnalyser(localCameraStream, 'local', lv);
      if (hasRemoteCam) talkAttachAudioAnalyser(remoteCameraStream, 'remote', rv);

      _talkBindInkCanvas();
      _renderChatChannelsSidebar();
      _renderTalkThreadDrawer();
    }

    function handleTalkSignal(sig) {
      if (!sig || !sig.type) return false;
      const payload = sig.payload && typeof sig.payload === 'object' ? sig.payload : {};
      const isBroadcast = !sig.to || sig.to === '*' || sig.to === 'room';
      const key = isBroadcast
        ? `channel:${payload.channel || sig.room || 'main'}`
        : `dm:${sig.from === _talkSelfId() ? sig.to : sig.from}`;

      if (sig.type === 'typing') {
        if (sig.from === _talkSelfId()) return true;
        let tMap = talkTypingPeers.get(key);
        if (!tMap) {
          tMap = new Map();
          talkTypingPeers.set(key, tMap);
        }
        const who = payload.sender || sig.from || 'Peer';
        if (payload.is_typing === false) tMap.delete(who);
        else tMap.set(who, Date.now() + 4000);
        if (key === _activeChatKey()) _renderTalkTypingBar();
        return true;
      }

      if (sig.type === 'reaction') {
        if (sig.from === _talkSelfId()) return true;
        if (payload.stage) _spawnStageReaction(payload.emoji || '👍');
        if (payload.msg_id) _applyTalkReaction(payload.msg_id, payload.emoji || '👍', payload.sender || sig.from);
        return true;
      }

      if (sig.type === 'ink_stroke') {
        if (sig.from === _talkSelfId()) return true;
        _talkPushInkStroke(payload.points, payload.color || '#f59e0b');
        return true;
      }

      if (sig.type === 'chat' || sig.type === 'message') {
        const msgId = payload.msg_id || `sig-${sig.seq || ''}-${sig.from || ''}-${sig.timestamp || ''}`;
        const isSelf = sig.from === _talkSelfId();
        _talkLoadCache(key);
        if (isSelf && payload.msg_id) {
          const arr = chatStreamsByTarget.get(key) || [];
          const rec = arr.find((m) => m.msg_id === payload.msg_id);
          if (rec) {
            rec.status = 'delivered';
            _talkSaveCache(key);
            if (key === _activeChatKey()) _renderActiveChatStream();
            return true;
          }
        }
        const dedupKey = `${key}::${msgId}`;
        if (seenChatIds.has(dedupKey)) return true;
        seenChatIds.add(dedupKey);
        const txt = (payload && (payload.text || payload.message)) || (typeof sig.payload === 'string' ? sig.payload : '');
        const sender = (payload && payload.sender) || sig.from || 'Peer';
        if (txt) {
          const sigTs = _talkNormalizeTs(
            (payload && payload.timestamp != null) ? payload.timestamp : sig.timestamp
          );
          appendChatMessage(sender, txt, isSelf, sigTs, key, {
            msg_id: msgId,
            status: 'delivered',
            reply_to: payload.reply_to || null,
            reply_to_preview: payload.reply_to_preview || null,
            thread_id: payload.thread_id || null,
          });
          if (!isSelf && typeof playXpChime === 'function') playXpChime();
        }
        return true;
      }
      return false;
    }

    async function hydrateTalkHistory(channel) {
      const ch = String(channel || activeChatTarget.id || 'main').replace(/^#+/, '') || 'main';
      const key = `channel:${ch}`;
      _talkLoadCache(key);
      try {
        const res = await fetch(`/api/webrtc/chat/history?room=${encodeURIComponent(_talkRoomName())}&channel=${encodeURIComponent(ch)}&limit=100`).catch(() => null);
        if (!res || !res.ok) return;
        const data = await res.json();
        const msgs = Array.isArray(data && data.messages) ? data.messages : [];
        const reactions = (data && data.reactions) || {};
        const hydratedIds = new Set();
        for (const m of msgs) {
          const p = (m && m.payload) || m || {};
          const msgId = p.msg_id || m.msg_id || `hist-${m.seq || _talkUuid()}`;
          hydratedIds.add(msgId);
          const dedupKey = `${key}::${msgId}`;
          if (seenChatIds.has(dedupKey)) continue;
          seenChatIds.add(dedupKey);
          const arr = chatStreamsByTarget.get(key) || [];
          const rawTs = (p && p.timestamp != null && p.timestamp !== '') ? p.timestamp : (m && m.timestamp != null ? m.timestamp : null);
          arr.push({
            msg_id: msgId,
            sender: p.sender || m.from || 'Peer',
            text: p.text || '',
            isMe: (m.from === _talkSelfId()),
            timestamp: _talkNormalizeTs(rawTs),
            status: 'delivered',
            reply_to: p.reply_to || null,
            reply_to_preview: p.reply_to_preview || null,
            thread_id: p.thread_id || null,
          });
          chatStreamsByTarget.set(key, arr.slice(-150));
        }
        for (const mid of hydratedIds) {
          if (!reactions[mid]) {
            const existingMap = talkReactionsByMsg.get(mid);
            if (existingMap) {
              for (const entry of existingMap.values()) {
                entry.serverCount = 0;
                entry.liveOps.clear();
                entry.mine = false;
              }
            }
          }
        }
        for (const [mid, eMap] of Object.entries(reactions)) {
          if (!eMap || typeof eMap !== 'object') continue;
          const rMap = talkReactionsByMsg.get(mid) || new Map();
          for (const [oldEmoji, oldEntry] of rMap.entries()) {
            if (!(oldEmoji in eMap)) {
              oldEntry.serverCount = 0;
              oldEntry.liveOps.clear();
              oldEntry.mine = false;
            }
          }
          for (const [emoji, cntOrList] of Object.entries(eMap)) {
            const prev = rMap.get(emoji) || { serverCount: 0, liveOps: new Map(), mine: false };
            if (Array.isArray(cntOrList)) {
              prev.serverCount = cntOrList.length;
              prev.liveOps.clear();
              prev.mine = cntOrList.includes(_talkSenderName()) || cntOrList.includes(_talkSelfId());
            } else {
              const cnt = Math.max(0, Number(cntOrList || 0));
              prev.serverCount = cnt;
              prev.liveOps.clear();
              prev.mine = cnt > 0 ? Boolean(prev.mine) : false;
            }
            rMap.set(emoji, prev);
          }
          talkReactionsByMsg.set(mid, rMap);
        }
        if (key === _activeChatKey()) _renderActiveChatStream();
      } catch (e) {}
    }

    if (typeof window !== 'undefined') {
      window.popOutTalkPiP = popOutTalkPiP;
      window.dockTalkPiP = dockTalkPiP;
      window.toggleTalkPopOutPiP = toggleTalkPopOutPiP;
      window.expandTalkStage = expandTalkStage;
      window.syncTalkCallUi = syncTalkCallUi;
      window.handleTalkSignal = handleTalkSignal;
      window.hydrateTalkHistory = hydrateTalkHistory;
    }

    setTimeout(() => { refreshCommsPeopleRoster(); }, 900);

    // Runtime-only timers & scroll/resize listeners (skipped in minimal Node VM slice)
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      setTimeout(() => {
        hydrateTalkHistory('main');
        refreshTalkHitlActions();
        _talkHydrateArenaModels();
        syncTalkCallUi();
        if (typeof window.minimizeWindow === 'function' && !window.minimizeWindow._tcTalkWrapped) {
          const origMinimize = window.minimizeWindow;
          const wrappedMinimize = function (winId) {
            if (winId === 'win-call' && talkIsPoppedOut && !_isStandaloneWinCall()) {
              dockTalkPiP();
            }
            return origMinimize.apply(this, arguments);
          };
          wrappedMinimize._tcTalkWrapped = true;
          window.minimizeWindow = wrappedMinimize;
        }
      }, 650);
      const dmPeerEl = document.getElementById('chatDirectPeerInput');
      if (dmPeerEl && typeof dmPeerEl.addEventListener === 'function' && !(dmPeerEl.dataset && dmPeerEl.dataset.tcDirectBound)) {
        if (dmPeerEl.dataset) dmPeerEl.dataset.tcDirectBound = '1';
        dmPeerEl.addEventListener('input', () => onChatDirectPeerInputChange(dmPeerEl.value));
        dmPeerEl.addEventListener('change', () => onChatDirectPeerInputChange(dmPeerEl.value));
      }
      const winCallEl = document.getElementById('win-call');
      if (winCallEl && typeof winCallEl.addEventListener === 'function') {
        winCallEl.addEventListener('click', (ev) => {
          const t = ev && ev.target;
          const closeBtn = t && typeof t.closest === 'function' ? t.closest('.tc-ctl--close') : null;
          if (closeBtn && talkIsPoppedOut && !_isStandaloneWinCall()) {
            dockTalkPiP();
          }
        }, true);
      }
      setInterval(() => {
        const w = document.getElementById('win-comms');
        if (w && w.classList && !w.classList.contains('hidden')) {
          refreshCommsPeopleRoster();
          refreshTalkHitlActions();
          _renderTalkTypingBar();
          if (typeof pc !== 'undefined' && pc) refreshTalkRtcStats();
        }
      }, 6000);
      const streamEl = document.getElementById('chatMessagesList');
      if (streamEl && typeof streamEl.addEventListener === 'function') {
        streamEl.addEventListener('scroll', () => {
          talkPinnedToBottom = _talkIsNearBottom(streamEl);
          if (talkPinnedToBottom) {
            talkJumpNewCount = 0;
            const jBtn = document.getElementById('talkJumpLatestBtn');
            if (jBtn) jBtn.classList.add('hidden');
          }
        });
      }
    }
    """
