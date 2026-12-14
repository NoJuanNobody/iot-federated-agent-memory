"""TinCan Mesh OS: the reusable shell component (``window.TinCanShell``).

One command interpreter, two ways to use it:

* ``TinCanShell.run(line, opts?)`` runs a single command headlessly and
  resolves to ``{ok: boolean, text: string}`` (plain text, no HTML).
* ``TinCanShell.mount(containerEl, opts?)`` renders an interactive shell
  (transcript growing upward, input pinned at the bottom) into any element.
  Every instance has its own transcript, input and history, and every command
  goes through the same interpreter as ``run``.

Commands (all against the caller's own ``.space`` VFS): ``ls``, ``cat``,
``open``, ``tree``, ``run``, ``py``/``exec``, ``runs``, ``drive``, ``status``,
``brew``, ``ask`` (anything else goes to the AI gateway), ``help`` and
``clear``.

The JS lives inside the page's main script (``/*TC_SHELL_JS*/`` slot) so it can
read the Mesh OS globals (``currentSpaceScope``, ``currentSpaceOwner``,
``myPeerId``, ``driveState``); ``apply_shell_component`` fills the slot and adds
the shell CSS. Containers marked ``data-tc-shell-mount`` are mounted
automatically.
"""

from __future__ import annotations

SHELL_JS_SLOT = "/*TC_SHELL_JS*/"
SHELL_CSS_SLOT = "/*TC_SHELL_CSS*/"

SHELL_CSS = r"""
    /* TinCanShell (shell_component.py): a mountable terminal, Always-Dark Pitch-Black Monochrome B&W look */
    .tcsh { display: flex; flex-direction: column; min-height: 0; min-width: 0; height: 100%; background: #000000; color: #f5f5f5;
      border: 1.5px solid #ffffff; border-radius: 12px; overflow: hidden;
      font-family: "JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 12px; line-height: 1.5; }
    .tcsh-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 12px; background: #0c0c0c; color: #a3a3a3; border-bottom: 1px solid #242424;
      font-size: 10px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; flex: 0 0 auto; }
    .tcsh-dots { display: inline-flex; align-items: center; gap: 4px; margin-right: 4px; flex: 0 0 auto; }
    .tcsh-dot { display: inline-block; width: 8px; height: 8px; border-radius: 9999px; }
    .tcsh-dot--r { background: #525252; }
    .tcsh-dot--y { background: #a3a3a3; }
    .tcsh-dot--g { background: #ffffff; }
    .tcsh-title { color: #d4d4d4; margin-right: 4px; white-space: nowrap; }
    .tcsh-tabs { display: inline-flex; align-items: center; gap: 2px; padding: 2px; background: #000000; border: 1px solid #2c2c2c; border-radius: 9999px; }
    .tcsh-bar .tcsh-tab { border: 0; background: transparent; color: #9e9e9e; font-size: 10px; font-weight: 600; letter-spacing: 0; text-transform: none;
      padding: 3px 10px; border-radius: 9999px; cursor: pointer; white-space: nowrap; transition: all 0.15s ease; }
    .tcsh-bar .tcsh-tab:hover { color: #ffffff; background: #141414; border-color: transparent; }
    .tcsh-bar .tcsh-tab.is-active { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-bar .tcsh-spacer { flex: 1 1 8px; }
    .tcsh-bar button[data-act] { font: inherit; font-size: 10px; letter-spacing: 0; text-transform: none; padding: 3px 9px; border: 1px solid #2e2e2e; border-radius: 9999px;
      background: #141414; color: #f5f5f5; cursor: pointer; white-space: nowrap; transition: all 0.15s ease; }
    .tcsh-bar button[data-act]:hover, .tcsh-bar button[data-act].is-active { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-pill { display: inline-flex; align-items: center; gap: 5px; padding: 2px 9px; border: 1px solid #ffffff; border-radius: 9999px; background: #000000;
      color: #ffffff; font-size: 10px; font-weight: 600; text-transform: none; letter-spacing: 0.02em; white-space: nowrap; }
    .tcsh-tui { display: none; flex: 1 1 auto; min-height: 0; background: #000000; padding: 6px; overflow: hidden; gap: 6px; }
    .tcsh-tui-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 2px 4px 4px; border-bottom: 1px solid #1f1f1f; flex: 0 0 auto; }
    .tcsh-tui-tab { font: inherit; font-size: 10px; font-weight: 600; padding: 2px 10px; border-radius: 9999px; border: 1px solid #2e2e2e; background: #141414; color: #cfcfcf; cursor: pointer; white-space: nowrap; }
    .tcsh-tui-tab:hover, .tcsh-tui-tab.is-active { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-tui-host { position: relative; flex: 1 1 auto; width: 100%; height: 100%; min-height: 0; }
    .tcsh-tui-pane { display: none; width: 100%; height: 100%; min-height: 0; }
    .tcsh-tui-pane.is-active { display: block; }
    .tcsh.is-tui .tcsh-scroll, .tcsh.is-tui .tcsh-composer { display: none; }
    .tcsh.is-tui .tcsh-tui { display: flex; flex-direction: column; }
    .tcsh-scroll { display: flex; flex-direction: column; flex: 1 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; cursor: text; background: #000000; }

    /* Seamless embedded mode inside #win-terminal (no nested rounded frame or duplicate bar) */
    .tcsh.tcsh--seamless { border: 0 !important; border-radius: 0 !important; }
    .tcsh.tcsh--seamless .tcsh-bar { display: none; }

    /* Welcome / 2x2 starter cards */
    .tcsh-welcome { flex-shrink: 0; margin: auto; width: 100%; max-width: 720px; text-align: center; padding: 14px 16px;
      display: flex; flex-direction: column; align-items: center; gap: 16px; }
    .tcsh-welcome-head h2 { margin: 0 0 5px; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 19px; font-weight: 600; letter-spacing: -0.02em; color: #ffffff; }
    .tcsh-welcome-head p { margin: 0; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 12.5px; color: #9a9a9a; }
    .tcsh-starters { width: 100%; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .tcsh-starter { text-align: left; background: #0b0b0b; border: 1px solid #262626; border-radius: 12px; padding: 12px 14px;
      cursor: pointer; transition: all 0.15s ease; display: flex; flex-direction: column; gap: 5px; color: #f5f5f5; font: inherit; }
    .tcsh-starter:hover { border-color: #ffffff; background: #121212; transform: translateY(-1px); }
    .tcsh-starter-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .tcsh-starter-title { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 13px; font-weight: 600; color: #ffffff; }
    .tcsh-starter-arrow { font-size: 12px; color: #737373; }
    .tcsh-starter:hover .tcsh-starter-arrow { color: #ffffff; }
    .tcsh-starter-desc { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 11.5px; color: #9e9e9e; line-height: 1.4; }
    .tcsh-starter-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 2px; }
    .tcsh-tag { font-size: 10px; padding: 1px 6px; border-radius: 6px; background: #161616; border: 1px solid #2c2c2c; color: #cfcfcf; }

    /* Live Agents 3x2 grid */
    .tcsh-agents { display: none; flex-shrink: 0; margin: auto; width: 100%; max-width: 720px; flex-direction: column; gap: 14px; padding: 14px 16px; }
    .tcsh-agents.is-visible { display: flex; }
    .tcsh-agents-head { text-align: center; }
    .tcsh-agents-head h2 { margin: 0 0 4px; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 17px; font-weight: 600; color: #ffffff; }
    .tcsh-agents-head p { margin: 0; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 12px; color: #9a9a9a; }
    .tcsh-agents-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
    .tcsh-agent-card { background: #0c0c0c; border: 1px solid #282828; border-radius: 12px; padding: 12px; cursor: pointer;
      transition: all 0.15s ease; text-align: left; color: #f5f5f5; font: inherit; display: flex; flex-direction: column; gap: 4px; }
    .tcsh-agent-card:hover { border-color: #ffffff; background: #141414; }
    .tcsh-agent-name { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 13px; font-weight: 600; color: #ffffff; }
    .tcsh-agent-sub { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 11px; color: #969696; line-height: 1.35; }
    .tcsh-agent-badge { align-self: flex-start; margin-top: 4px; font-size: 9.5px; padding: 1px 7px; border-radius: 9999px; border: 1px solid #3a3a3a; color: #d4d4d4; }
    .tcsh-model-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 8px 10px; background: #0c0c0c; border: 1px solid #282828; border-radius: 10px; }
    .tcsh-model-bar-label { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #9a9a9a; }
    .tcsh-model-prov { font: inherit; font-size: 10px; padding: 2px 8px; border-radius: 9999px; border: 1px solid #2e2e2e; background: #141414; color: #cfcfcf; cursor: pointer; }
    .tcsh-model-prov.is-active, .tcsh-model-prov:hover { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-model-search { flex: 0 1 150px; min-width: 100px; background: #000000; color: #f5f5f5; border: 1px solid #2e2e2e; border-radius: 7px; padding: 4px 8px; font: inherit; font-size: 11px; outline: none; }
    .tcsh-model-search:focus { border-color: #ffffff; }
    .tcsh-model-select { flex: 1 1 220px; min-width: 160px; background: #000000; color: #f5f5f5; border: 1px solid #333333; border-radius: 7px; padding: 4px 8px; font: inherit; font-size: 11px; outline: none; }
    .tcsh-model-select:focus { border-color: #ffffff; }

    /* Toolbar Model Picker Popover (.tcsh-bar & slotted #termTopModelSlot) */
    .tcsh-model-wrap { position: relative; display: inline-flex; align-items: center; flex: 0 0 auto; }
    .tcsh-model-btn { font: inherit; font-size: 10px; font-weight: 600; letter-spacing: 0; text-transform: none;
      padding: 3px 9px; border: 1px solid #333333; border-radius: 9999px; background: #141414; color: #f5f5f5;
      cursor: pointer; white-space: nowrap; max-width: 210px; overflow: hidden; text-overflow: ellipsis; transition: all 0.15s ease; }
    .tcsh-model-btn:hover, .tcsh-model-btn.is-open { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-model-popover { display: none; box-sizing: border-box; position: absolute; top: calc(100% + 6px); left: 0; width: 340px; max-width: calc(100vw - 24px);
      max-height: 340px; overflow-y: auto; overscroll-behavior: contain; background: #0c0c0c; color: #f5f5f5;
      border: 1.5px solid #ffffff; border-radius: 12px; padding: 10px; z-index: 60; box-shadow: 0 18px 48px rgba(0, 0, 0, 0.9);
      text-transform: none; letter-spacing: 0; font-weight: 400; }
    .tcsh-model-popover.is-open { display: flex; flex-direction: column; gap: 7px; }
    .tcsh-model-popover.is-tight { padding: 5px 7px; gap: 4px; }
    .tcsh-model-popover.is-tight .tcsh-model-popover-head { font-size: 10px; line-height: 1.1; }
    .tcsh-model-popover.is-tight .tcsh-model-prov { padding: 1px 6px; font-size: 9.5px; }
    .tcsh-model-popover.is-tight .tcsh-model-search { padding: 2px 6px; font-size: 10px; }
    .tcsh-model-popover.is-tight .tcsh-model-listbox { padding: 2px; font-size: 10px; }
    .tcsh-model-popover-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex: 0 0 auto; }
    .tcsh-model-popover-title { display: inline-flex; align-items: center; gap: 6px; font-size: 11px; font-weight: 700; color: #ffffff; text-transform: uppercase; letter-spacing: 0.06em; }
    .tcsh-model-count { font-size: 10px; font-weight: 600; padding: 1px 7px; border-radius: 9999px; background: #161616; border: 1px solid #333333; color: #d4d4d4; }
    .tcsh-model-reset { font: inherit; font-size: 10px; padding: 2px 8px; border-radius: 9999px; border: 1px solid #333333; background: #141414; color: #d4d4d4; cursor: pointer; }
    .tcsh-model-reset:hover { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-model-provs { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; flex: 0 0 auto; }
    .tcsh-model-popover .tcsh-model-search { box-sizing: border-box; flex: 0 0 auto; width: 100%; max-width: none; background: #000000; color: #f5f5f5; }
    .tcsh-model-listbox { box-sizing: border-box; flex: 0 0 auto; width: 100%; min-width: 0; min-height: 0; max-height: 190px; background: #000000; color: #f5f5f5; padding: 4px; }
    .tcsh-model-listbox option { background: #000000; color: #f5f5f5; padding: 3px 6px; }
    .tcsh-model-listbox option:checked { background: #ffffff; color: #000000; }

    /* Scannable output cards */
    .tcsh-log { display: none; flex-direction: column; gap: 10px; padding: 12px 14px; user-select: text; width: 100%; }
    .tcsh-entry { background: #0b0b0b; border: 1px solid #242424; border-left: 2.5px solid #ffffff; border-radius: 10px; padding: 10px 13px;
      display: flex; flex-direction: column; gap: 6px; }
    .tcsh-entry-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
    .tcsh-cmd { margin: 0; word-break: break-word; color: #ffffff; font-weight: 600; flex: 1 1 auto; min-width: 0; }
    .tcsh-ps { font-weight: 700; color: #ffffff; }
    .tcsh-entry-acts { display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; opacity: 0.55; transition: opacity 0.15s ease; }
    .tcsh-entry:hover .tcsh-entry-acts, .tcsh-entry:focus-within .tcsh-entry-acts { opacity: 1; }
    .tcsh-entry-btn { font: inherit; font-size: 10px; padding: 1px 8px; border-radius: 9999px; border: 1px solid #2e2e2e; background: #141414; color: #bdbdbd; cursor: pointer; }
    .tcsh-entry-btn:hover { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-out { margin: 0; white-space: pre-wrap; word-break: break-word; font: inherit; color: #dedede; line-height: 1.5; }
    .tcsh-out.tcsh-err { color: #d4d4d4; }
    .tcsh-note { margin-top: 4px; padding: 6px 8px; border-radius: 8px; background: #101010; border: 1px solid #262626; color: #f5f5f5; word-break: break-word; }
    .tcsh-media { margin-top: 6px; padding: 8px; border: 1px solid #2e2e2e; border-radius: 6px; background: #0c0c0c; display: inline-block; max-width: 100%; }
    .tcsh-media img { display: block; max-width: 340px; max-height: 340px; width: auto; height: auto; border-radius: 4px; border: 1px solid #2e2e2e; }
    .tcsh-media-meta { margin-top: 6px; font-size: 11px; color: #a3a3a3; }
    .tcsh-media-meta a { color: #ffffff; text-decoration: underline; word-break: break-all; }

    /* Guided Composer + Categorized Slash Palette */
    .tcsh-composer { position: relative; background: #0c0c0c; border-top: 1px solid #242424; padding: 7px 12px 9px; flex: 0 0 auto; }
    .tcsh-palette { display: none; position: absolute; bottom: calc(100% + 6px); left: 12px; width: 440px; max-width: calc(100% - 24px);
      max-height: min(320px, 60vh); overflow-y: auto; overscroll-behavior: contain; background: #0c0c0c; border: 1.5px solid #ffffff;
      border-radius: 12px; padding: 8px; z-index: 35; box-shadow: 0 -16px 48px rgba(0, 0, 0, 0.85); }
    .tcsh-palette.is-open { display: block; }
    .tcsh-pal-group { margin-bottom: 8px; }
    .tcsh-pal-group:last-child { margin-bottom: 0; }
    .tcsh-pal-label { font-size: 9.5px; text-transform: uppercase; letter-spacing: 0.08em; color: #7a7a7a; padding: 2px 6px 4px; }
    .tcsh-pal-item { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 5px 8px;
      border: 0; border-radius: 7px; background: transparent; color: #f0f0f0; cursor: pointer; text-align: left; font: inherit; }
    .tcsh-pal-item:hover { background: #ffffff; color: #000000; }
    .tcsh-pal-cmd { font-size: 11.5px; font-weight: 700; white-space: nowrap; }
    .tcsh-pal-desc { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 11.5px; color: #9a9a9a; text-align: right; }
    .tcsh-pal-item:hover .tcsh-pal-desc { color: #333333; }
    .tcsh-hint { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 16px; margin-bottom: 6px;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 11px; color: #8c8c8c; }
    .tcsh-hint-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .tcsh-hint-text code { font-family: "JetBrains Mono", ui-monospace, monospace; color: #ffffff; background: #1a1a1a; padding: 1px 4px; border-radius: 4px; }
    .tcsh-reset-link { flex: 0 0 auto; border: 0; background: transparent; color: #d4d4d4; font: inherit; font-size: 11px; text-decoration: underline; cursor: pointer; padding: 0; }
    .tcsh-reset-link:hover { color: #ffffff; }
    .tcsh-row { display: flex; align-items: center; gap: 8px; padding: 5px 8px; border: 1px solid #333333; border-radius: 10px; background: #000000; flex: 0 0 auto; margin: 0; }
    .tcsh-row:focus-within { border-color: #ffffff; }
    .tcsh-slash-btn { flex: 0 0 auto; font: inherit; font-size: 10.5px; font-weight: 700; padding: 4px 9px; border-radius: 7px; border: 1px solid #3a3a3a;
      background: #141414; color: #ffffff; cursor: pointer; white-space: nowrap; }
    .tcsh-slash-btn:hover, .tcsh-slash-btn.is-open { background: #ffffff; color: #000000; border-color: #ffffff; }
    .tcsh-row .tcsh-ps { flex: 0 0 auto; }
    .tcsh form.tcsh-row input.tcsh-input { flex: 1 1 auto; min-width: 0; background: transparent !important; border: 0 !important; outline: 0 !important;
      box-shadow: none !important; color: #f5f5f5 !important; caret-color: #ffffff; font: inherit; padding: 3px 2px; border-radius: 0 !important; }
    .tcsh form.tcsh-row input.tcsh-input::placeholder { color: #737373 !important; }
    .tcsh-run { flex: 0 0 auto; font: inherit; font-size: 11px; font-weight: 700; padding: 4px 12px; border: 1px solid #ffffff; border-radius: 7px;
      background: #ffffff; color: #000000; cursor: pointer; white-space: nowrap; }
    .tcsh-run:hover { opacity: 0.88; }

    /* Compact variant for docked #idePanel / #ideTermMount (fits 210px height cleanly) */
    .tcsh.tcsh--compact .tcsh-bar { padding: 3px 8px; gap: 4px; }
    .tcsh.tcsh--compact .tcsh-model-btn { padding: 2px 7px; font-size: 10px; max-width: 150px; }
    .tcsh.tcsh--compact .tcsh-welcome { padding: 4px 8px; gap: 5px; }
    .tcsh.tcsh--compact .tcsh-welcome-head h2 { font-size: 13px; margin: 0; line-height: 1.25; }
    .tcsh.tcsh--compact .tcsh-welcome-head p,
    .tcsh.tcsh--compact .tcsh-starter-desc,
    .tcsh.tcsh--compact .tcsh-starter-tags,
    .tcsh.tcsh--compact .tcsh-hint-text,
    .tcsh.tcsh--compact .tcsh-agents-head p,
    .tcsh.tcsh--compact .tcsh-agent-sub,
    .tcsh.tcsh--compact .tcsh-agent-badge { display: none; }
    .tcsh.tcsh--compact .tcsh-starters { gap: 5px; }
    .tcsh.tcsh--compact .tcsh-starter { padding: 5px 8px; border-radius: 8px; gap: 0; }
    .tcsh.tcsh--compact .tcsh-starter-title { font-size: 11px; }
    .tcsh.tcsh--compact .tcsh-agents { padding: 6px 8px; gap: 6px; }
    .tcsh.tcsh--compact .tcsh-agents-head h2 { font-size: 13px; margin: 0; }
    .tcsh.tcsh--compact .tcsh-agents-grid { gap: 5px; }
    .tcsh.tcsh--compact .tcsh-agent-card { padding: 5px 8px; border-radius: 8px; }
    .tcsh.tcsh--compact .tcsh-agent-name { font-size: 11.5px; }
    .tcsh.tcsh--compact .tcsh-composer { padding: 4px 8px 5px; }
    .tcsh.tcsh--compact .tcsh-row { padding: 4px 7px; }
    .tcsh.tcsh--compact .tcsh-row .tcsh-ps { max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .tcsh.tcsh--compact .tcsh-hint { min-height: 0; margin-bottom: 0; justify-content: flex-end; }
    .tcsh.tcsh--compact .tcsh-reset-link { margin-bottom: 3px; font-size: 10px; }
    .tcsh.tcsh--compact .tcsh-palette { max-height: 150px; }

    @media (max-width: 640px) {
      .tcsh-agents-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 560px) {
      .tcsh-row { flex-wrap: wrap; gap: 6px; padding: 6px 8px; }
      .tcsh-row .tcsh-ps { max-width: calc(100% - 86px); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .tcsh form.tcsh-row input.tcsh-input { flex: 1 1 160px; min-width: 140px; }
      .tcsh-run { margin-left: auto; }
    }
    @media (max-width: 520px) {
      .tcsh-starters, .tcsh-agents-grid { grid-template-columns: 1fr; }
    }
"""

SHELL_JS = r"""
    // =========================================================================
    // TinCanShell (shell_component.py): one interpreter, headless run() + mountable UI
    // =========================================================================
    const termEsc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    let termSummary = null;
    let termDrive = { available: null, mirror: null };

    function termScope() { return (typeof currentSpaceScope !== 'undefined' && currentSpaceScope) || 'user'; }
    function termOwner() {
      return (typeof currentSpaceOwner !== 'undefined' && currentSpaceOwner) || myPeerId || 'default';
    }
    function termHandle() {
      const u = (localStorage.getItem('tincan_username') || '').trim().replace(/^@+/, '');
      return u || 'you';
    }
    function termBytes(n) {
      n = Number(n) || 0;
      if (n < 1024) return n + 'B';
      if (n < 1048576) return (n / 1024).toFixed(1) + 'K';
      return (n / 1048576).toFixed(1) + 'M';
    }
    function termPrompt() { return termHandle() + '@tincan:~/space$'; }

    // Scope/owner for one call: opts may pin them (string or function), else follow the Space window.
    function termCtx(o) {
      o = o || {};
      const pick = (v, d) => (typeof v === 'function' ? v() : (v != null && v !== '' ? v : d()));
      return { scope: pick(o.scope, termScope), owner: pick(o.owner, termOwner), pinned: o.scope != null || o.owner != null };
    }

    async function termFetchSummary(c) {
      c = c || termCtx();
      const r = await fetch(`/api/space/ls?scope=${encodeURIComponent(c.scope)}&owner_id=${encodeURIComponent(c.owner)}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const s = await r.json();
      if (!c.pinned) termSummary = s;
      return s;
    }

    async function termFetchDrive() {
      try {
        if (typeof driveState !== 'undefined' && driveState && driveState.mirror) {
          termDrive = { available: true, mirror: driveState.mirror };
          return termDrive;
        }
        const r = await fetch('/api/drive/status', { cache: 'no-store' });
        const st = r.ok ? await r.json() : { available: false };
        if (!st.available) { termDrive = { available: false, mirror: null, on_railway: !!st.on_railway }; return termDrive; }
        const m = await fetch('/api/drive/mirror?depth=2', { cache: 'no-store' });
        termDrive = { available: true, mirror: m.ok ? await m.json() : null };
      } catch (e) {
        termDrive = { available: false, mirror: null };
      }
      return termDrive;
    }

    async function termExec(body, o) {
      const c = termCtx(o);
      const r = await fetch('/api/space/exec', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.assign({ scope: c.scope, owner_id: c.owner }, body))
      });
      const d = await r.json();
      if (!r.ok || d.error) throw new Error(d.error || `HTTP ${r.status}`);
      return d;
    }

    function termBuildTree(files) {
      const root = {};
      files.forEach(f => {
        const parts = String(f.path || '').split('/').filter(Boolean);
        let node = root;
        parts.forEach((part, i) => {
          if (i === parts.length - 1) { node[part] = { __file: f }; return; }
          if (!node[part] || node[part].__file) node[part] = {};
          node = node[part];
        });
      });
      return root;
    }

    function termLinesOf(node, prefix, out) {
      const names = Object.keys(node).sort((a, b) => {
        const fa = !!node[a].__file, fb = !!node[b].__file;
        return fa === fb ? a.localeCompare(b) : (fa ? 1 : -1);
      });
      names.forEach((name, i) => {
        const last = i === names.length - 1;
        const child = node[name];
        if (child.__file) out.push(prefix + (last ? '└── ' : '├── ') + name + '  (' + termBytes(child.__file.size_bytes) + ')');
        else { out.push(prefix + (last ? '└── ' : '├── ') + name + '/'); termLinesOf(child, prefix + (last ? '    ' : '│   '), out); }
      });
      return out;
    }

    const TC_SHELL_HELP = [
      'ls [dir]      list files in your space',
      'cat <file>    print a file',
      'open <file>   open a file in the Space editor',
      'tree          show your space as a tree',
      'run [file]    run a file in the sandbox (default /src/main.py)',
      'py <code>     run Python in the sandbox',
      'runs          list recent runs',
      'drive         drive mirror status',
      'status        mesh room status',
      'brew <args>   TinCan Homebrew (brew install tincan context-palace)',
      'harnesses     list coding harnesses (Antigravity, Claude Code, OpenCode, DSX, Codex)',
      'harness <cmd> inspect or queue best harness / run `<agy|claude|opencode|dsx> <prompt>`',
      'tui [app]     launch full interactive TUI (claude, opencode, dsx, codex, goose, bash)',
      'os <cmd>      control TinCan windows & buttons (os windows | open | close | popout | inspect | click | type | select)',
      'ask <q>       ask the AI gateway or generate 2D/3D art (e.g. "make a picture of ...")',
      '/atlas <args> World Labs Atlas v2 (pose | splat | flythrough | mesh | chisel) -> .space/worlds/',
      '/image | /video | /audio | /3d | /rig | /text | /mux  omni-modal slash router (/api/omni/route)',
      '<cli> <task>  run a coding harness (goose, claude, opencode, dsx, codex; or `hey goose ...`)',
      'clear         clear the screen',
      'help          this list'
    ].join('\n');

    const TC_SHELL_INTRO = 'Commands run against your own .space: ls [dir], cat file, open file, tree, run [file], py code, runs, drive, status, ask question, /atlas, /image, /video, /audio, /3d, /rig, /text, /mux, help — or prompt naturally ("make a picture of pikachu", "hey goose summarize /src/main.py").';

    const TC_OMNI_SLASH_VERBS = ['/atlas', '/image', '/video', '/audio', '/3d', '/rig', '/text', '/mux'];

    function termDone(ok, text, extra) { return Object.assign({ ok: !!ok, text: String(text == null ? '' : text) }, extra || {}); }
    function termArtifactUrl(c, path) {
      return '/api/space/file?scope=' + encodeURIComponent(c.scope) +
        '&owner_id=' + encodeURIComponent(c.owner) +
        '&path=' + encodeURIComponent(path) + '&raw=1';
    }
    function termWantsMediaGen(prompt) {
      const p = String(prompt || '').trim();
      return /\b(?:make|create|generate|gen|draw|paint|sketch|render|illustrate|design|produce|visualize|show)\b.{0,56}\b(?:pictu?re|picutre|pciture|piture|pic|im(?:a)?ge|iamge|imgae|photo|photograph|illustration|portrait|artwork|drawing|wallpaper|poster|sprite|3d|mesh|glb|rodin|hyper3d)\b|\b(?:pictu?re|picutre|pciture|pic|im(?:a)?ge|iamge|photo|illustration|portrait|artwork|drawing)\s+(?:of|for)\b|\b(?:draw|paint|illustrate|sketch)\s+(?:(?:me|us)\s+)?(?:(?:a|an|the)\s+)?[a-zA-Z0-9]{2,}|\bpass\s+my\s+prompt\b/i.test(p);
    }
    function termWantsAgentAction(prompt) {
      const p = String(prompt || '').trim();
      return termWantsMediaGen(p) || /\b(?:edit|write|patch|modify|build|save|run|execute)\b.{0,48}\b(?:file|script|code|python|dxf|svg)\b|```(?:python|javascript|js)/i.test(p);
    }
    function termParseNaturalHarness(cmd) {
      const s = String(cmd || '').trim();
      let m = s.match(/^(?:(?:hey|hi|yo|ok)\s+|@)(goose|claude|claude-code|opencode|dsx|codex|aider|agy|antigravity|gemini|gemini-cli)\b[:,]?\s*(.*)$/i);
      if (!m) {
        m = s.match(/^(goose|claude-code|opencode|dsx|codex|aider|agy|antigravity|gemini-cli)\s*[:,]\s*(.+)$/i);
      }
      if (!m) return null;
      const cli = m[1].toLowerCase();
      const body = (m[2] || '').trim();
      if (body && termWantsMediaGen(body)) return null;
      return { verb: cli, cmd: body ? `${cli} ${body}` : `harness run ${cli}` };
    }
    function termRenderArtifactsHtml(c, d) {
      const blocks = [];
      const shown = new Set();
      (Array.isArray(d && d.image_assets) ? d.image_assets : []).forEach((img) => {
        if (!img || !img.ok || !img.path) return;
        shown.add(img.path);
        const url = termArtifactUrl(c, img.path);
        const meta = [img.path, img.model || '', img.size_bytes ? termBytes(img.size_bytes) : ''].filter(Boolean).join(' · ');
        blocks.push(
          '<div class="tcsh-media">' +
          '<a href="' + termEsc(url) + '" target="_blank" rel="noopener"><img src="' + termEsc(url) + '" alt="' + termEsc(img.path) + '" /></a>' +
          '<div class="tcsh-media-meta"><a href="' + termEsc(url) + '" target="_blank" rel="noopener">' + termEsc(meta) + '</a></div>' +
          '</div>'
        );
      });
      (Array.isArray(d && d.rodin_assets) ? d.rodin_assets : []).forEach((mesh) => {
        if (!mesh || !mesh.path) return;
        shown.add(mesh.path);
        const url = termArtifactUrl(c, mesh.path);
        blocks.push(
          '<div class="tcsh-media-meta">3D Mesh: <a href="' + termEsc(url) + '" target="_blank" rel="noopener">' +
          termEsc(mesh.path) + '</a>' + (mesh.size_bytes ? ' (' + termBytes(mesh.size_bytes) + ')' : '') + '</div>'
        );
      });
      (Array.isArray(d && d.files_mutated) ? d.files_mutated : []).forEach((fp) => {
        if (!fp || shown.has(fp)) return;
        const url = termArtifactUrl(c, fp);
        blocks.push(
          '<div class="tcsh-media-meta">Space File: <a href="' + termEsc(url) + '" target="_blank" rel="noopener">' + termEsc(fp) + '</a></div>'
        );
      });
      return blocks.join('');
    }
    function termChatReply(d) {
      if (!d || typeof d !== 'object') return String(d == null ? '' : d);
      if (d.error) return typeof d.error === 'string' ? d.error : (d.error.message || JSON.stringify(d.error));
      const choice = Array.isArray(d.choices) && d.choices[0];
      const msg = choice && (choice.message || choice.delta);
      if (msg && msg.content != null && msg.content !== '') return String(msg.content);
      if (choice && typeof choice.text === 'string' && choice.text) return choice.text;
      for (const k of ['content', 'reply', 'response', 'text']) {
        if (d[k] != null && d[k] !== '') return String(d[k]);
      }
      return JSON.stringify(d);
    }
    function termChatModelAlias(id) {
      const s = String(id || '').trim();
      if (!s) return 'gemini-brain';
      if (/^openrouter\//i.test(s)) return s.slice('openrouter/'.length);
      return s;
    }
    function normTuiApp(id) {
      const s = String(id || '').trim().toLowerCase();
      if (s === 'claude' || s === 'claude-code') return 'claude';
      if (s === 'bash' || s === 'sh' || s === 'zsh' || s === 'shell') return 'bash';
      if (s === 'gemini' || s === 'gemini-cli') return 'gemini';
      if (s === 'agy' || s === 'antigravity') return 'antigravity';
      return s;
    }
    function termSpaceChanged(c) {
      try { window.dispatchEvent(new CustomEvent('tincan:space-changed', { detail: { scope: c.scope, owner: c.owner } })); } catch (e) {}
    }

    // The one interpreter. Returns {ok, text, clear?}. Throws are caught by the callers.
    async function termInterpret(line, o) {
      o = o || {};
      const cmd = String(line || '').trim();
      if (!cmd) return termDone(true, '');
      const c = termCtx(o);
      const progress = typeof o.progress === 'function' ? o.progress : function () {};
      const [verb, ...rest] = cmd.split(/\s+/);
      const arg = rest.join(' ');
      const absPath = (p) => (p.startsWith('/') ? p : '/' + p);

      // Sandboxed TinCan OS window & button manipulation (`os ...` + natural shortcuts)
      if (typeof window !== 'undefined' && window.TinCanOS) {
        const vLow = verb.toLowerCase();
        if (vLow === 'os' || vLow === 'win' || vLow === 'window' || vLow === 'ui') {
          const res = window.TinCanOS.exec(arg || 'help');
          return termDone(res.ok, res.text);
        }
        if (/^(?:list|show)\s+(?:all\s+)?(?:tincan\s+)?(?:windows|apps)$/i.test(cmd)) {
          const res = window.TinCanOS.listWindows();
          return termDone(res.ok, res.text);
        }
        const popMatch = cmd.match(/^(?:pop\s*out|popout|detach)\s+(.+)$/i);
        if (popMatch && window.TinCanOS.resolveWindowId(popMatch[1])) {
          const res = window.TinCanOS.popout(popMatch[1]);
          return termDone(res.ok, res.text);
        }
        if ((vLow === 'close' || vLow === 'maximize' || vLow === 'inspect') && arg && window.TinCanOS.resolveWindowId(arg)) {
          const res = window.TinCanOS.exec(vLow + ' ' + arg);
          return termDone(res.ok, res.text);
        }
        if (vLow === 'open' && arg && !arg.includes('/') && !arg.includes('.') && window.TinCanOS.resolveWindowId(arg)) {
          const res = window.TinCanOS.open(arg);
          return termDone(res.ok, res.text);
        }
      }
      try {
        if (cmd === 'clear') return termDone(true, '', { clear: true });
        if (verb === 'help') return termDone(true, TC_SHELL_HELP);
        if (verb === 'theme' || cmd === '/dark' || cmd === '/light' || cmd === '/theme') {
          const sub = (cmd === '/dark' ? 'dark' : (cmd === '/light' ? 'light' : (rest[0] || 'status'))).toLowerCase();
          const th = (typeof window !== 'undefined' && window.TinCanTheme) || null;
          if (sub === 'dark' || sub === 'light') {
            if (th && typeof th.set === 'function') th.set(sub);
            return termDone(true, `[theme] Active: ${sub} (Terminal viewport: #000000 Pitch-Black always dark)`);
          }
          if (sub === 'toggle' || cmd === '/theme') {
            const next = th && typeof th.toggle === 'function' ? th.toggle() : 'dark';
            return termDone(true, `[theme] Toggled to: ${next} (Terminal viewport: #000000 Pitch-Black always dark)`);
          }
          const cur = (th && typeof th.get === 'function' ? th.get() : 'dark');
          return termDone(true, `[theme] Active: ${cur} (Monochrome B&W Dark Mode) · Terminal: #000000 Pitch-Black`);
        }
        const verbLower = String(verb || '').toLowerCase();
        if (TC_OMNI_SLASH_VERBS.includes(verbLower)) {
          progress('Routing omni-modal slash command via /api/omni/route (' + verbLower + ')…');
          const r = await fetch('/api/omni/route', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              command: line,
              prompt: line,
              scope: c.scope,
              owner_id: c.owner,
              peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || c.owner || 'terminal'
            })
          });
          const d = await r.json();
          if (!r.ok || d.ok === false || d.error) throw new Error(d.error || ('HTTP ' + r.status));
          const route = d.route || {};
          const resObj = d.result || {};
          const opId = resObj.operation_id || resObj.id || resObj.uuid || d.operation_id || ('op_' + verbLower.slice(1) + '_sim');
          const pillLabel = route.pill_label || ('● ' + verbLower + (route.subcommand ? (' ' + route.subcommand) : ''));
          const modelLabel = route.model || route.atlas_task || resObj.model || resObj.task || verbLower.slice(1);
          const simulated = Boolean(d.simulated || resObj.simulated || (resObj.response && resObj.response.simulated));
          const respFrames = resObj.response && Array.isArray(resObj.response.frames) ? resObj.response.frames : null;
          const firstFrame = respFrames && respFrames[0] ? respFrames[0] : null;
          const cam = resObj.rub_camera
            || (resObj.response && (resObj.response.rub_camera || resObj.response.camera))
            || (firstFrame && firstFrame.camera)
            || (firstFrame && (firstFrame.intrinsics || firstFrame.extrinsics)
              ? { intrinsics: firstFrame.intrinsics, extrinsics: firstFrame.extrinsics }
              : null);
          const rawFx = cam ? (cam.fx != null ? cam.fx : (cam.intrinsics && cam.intrinsics.fx)) : null;
          const rawFy = cam ? (cam.fy != null ? cam.fy : (cam.intrinsics && cam.intrinsics.fy)) : null;
          const hasCam = rawFx != null && rawFy != null && Number.isFinite(Number(rawFx)) && Number.isFinite(Number(rawFy));
          const fx = hasCam ? Number(rawFx).toFixed(1) : null;
          const fy = hasCam ? Number(rawFy).toFixed(1) : null;
          const rawConf = resObj.depth_confidence != null
            ? resObj.depth_confidence
            : (resObj.depthConfidence != null
              ? resObj.depthConfidence
              : ((resObj.response && resObj.response.depthConfidence != null)
                ? resObj.response.depthConfidence
                : (cam && cam.depthConfidence != null ? cam.depthConfidence : null)));
          const hasConf = rawConf != null && Number.isFinite(Number(rawConf));
          const confPct = hasConf ? (Number(rawConf) <= 1 ? Number(rawConf) * 100 : Number(rawConf)).toFixed(1) : null;
          const spark = resObj.sparkline || (route.modality === 'audio' || verbLower === '/audio' ? '│┃│┃┃│┃┃' : '');
          const lufs = resObj.lufs != null ? resObj.lufs : -14.0;
          const savedList = [];
          const pushSaved = (item) => {
            if (!item) return;
            const p = typeof item === 'string' ? item : (item.path || '');
            if (p && !savedList.includes(p)) savedList.push(p);
          };
          const collectSaved = (val) => {
            if (!val) return;
            if (Array.isArray(val)) val.forEach(pushSaved);
            else if (typeof val === 'object') {
              if (Array.isArray(val.files)) val.files.forEach(pushSaved);
              if (Array.isArray(val.saved_files)) val.saved_files.forEach(pushSaved);
              if (val.path) pushSaved(val.path);
            } else {
              pushSaved(val);
            }
          };
          collectSaved(d.saved_to_space);
          if (Array.isArray(resObj.saved_files)) resObj.saved_files.forEach(pushSaved);
          collectSaved(resObj.saved_to_space);
          if (Array.isArray(d.files_mutated)) d.files_mutated.forEach(pushSaved);
          if (savedList.length) termSpaceChanged(c);

          const outLines = [
            '+ ' + opId + ': SUCCEEDED (' + pillLabel + ' · ' + modelLabel + (simulated ? ' · SIMULATED — no World Labs key / no images' : '') + ')'
          ];
          if (hasCam || hasConf) {
            const camParts = [];
            if (hasCam) camParts.push('RUB Cam: fx=' + fx + ' fy=' + fy);
            if (hasConf) camParts.push('+' + confPct + '% Depth Confidence');
            outLines.push('  ' + camParts.join(' · '));
          }
          if (spark) {
            outLines.push('  Audio Sparkline: ' + spark + ' (' + lufs + ' LUFS)');
          }
          if (resObj.reply || resObj.text) {
            outLines.push('  ' + String(resObj.reply || resObj.text));
          }
          if (savedList.length) {
            outLines.push('+ staged: ' + savedList.join(' + '));
          }
          return termDone(true, outLines.join('\n'), {
            operation_id: opId,
            route: route,
            files_mutated: savedList
          });
        }
        if (verb === 'ls') {
          const s = await termFetchSummary(c);
          const dir = arg ? ('/' + arg.replace(/^\/+|\/+$/g, '') + '/') : '/';
          const names = new Set();
          (s.files || []).forEach(f => {
            if (!String(f.path).startsWith(dir)) return;
            const restPath = String(f.path).slice(dir.length);
            const first = restPath.split('/')[0];
            names.add(restPath.includes('/') ? first + '/' : first);
          });
          return names.size ? termDone(true, Array.from(names).sort().join('  ')) : termDone(false, `ls: ${dir}: no files`);
        }
        if ((verb === 'cat' || verb === 'open' || verb === 'edit' || verb === 'code') && !arg) {
          return termDone(false, `${verb}: usage: ${verb} <file>`);
        }
        if (verb === 'open' || verb === 'edit' || verb === 'code') {
          const p = absPath(arg);
          if (!c.pinned && typeof openAgentSpaceFile === 'function') {
            const win = document.getElementById('win-agentspace');
            if (win && win.classList.contains('hidden') && typeof toggleWindow === 'function') toggleWindow('win-agentspace');
            await openAgentSpaceFile(p);
            return termDone(true, 'Opened ' + p + ' in Space.');
          }
          // no editor to open it in: fall through to cat
        }
        if (verb === 'cat' || verb === 'open' || verb === 'edit' || verb === 'code') {
          const p = absPath(arg);
          const r = await fetch(`/api/space/file?scope=${encodeURIComponent(c.scope)}&owner_id=${encodeURIComponent(c.owner)}&path=${encodeURIComponent(p)}`, { cache: 'no-store' });
          const d = await r.json();
          if (!r.ok || d.error) throw new Error(d.error || `HTTP ${r.status}`);
          if (d.content != null) return termDone(true, d.content);
          return termDone(true, `${p}: ${d.mime_type || 'binary'} · ${termBytes(d.size_bytes)} · binary file (use "open ${p}" to preview it in Space)`);
        }
        if (verb === 'tree') {
          const s = await termFetchSummary(c);
          const files = s.files || [];
          if (!files.length) return termDone(true, '~/space · ' + c.owner + '\n(empty)');
          const lines = ['~/space · ' + c.owner];
          termLinesOf(termBuildTree(files), '', lines);
          const dirs = new Set();
          files.forEach(f => { const parts = String(f.path).split('/').filter(Boolean); for (let i = 1; i < parts.length; i++) dirs.add(parts.slice(0, i).join('/')); });
          lines.push('', `${dirs.size} director${dirs.size === 1 ? 'y' : 'ies'}, ${files.length} file${files.length === 1 ? '' : 's'}`);
          return termDone(true, lines.join('\n'));
        }
        if (verb === 'run') {
          const entry = arg ? absPath(arg) : '/src/main.py';
          const d = await termExec({ entrypoint: entry, runtime: 'auto' }, o);
          termSpaceChanged(c);
          return termDone(!Number(d.exit_code), ((d.stdout || '') + (d.stderr ? '\n' + d.stderr : '')) || `exit ${d.exit_code}`);
        }
        if (verb === 'py' || verb === 'exec') {
          if (!arg) return termDone(false, `${verb}: usage: ${verb} <code>`);
          const d = await termExec({ runtime: 'python', code_override: arg }, o);
          termSpaceChanged(c);
          return termDone(!Number(d.exit_code), ((d.stdout || '') + (d.stderr ? '\n' + d.stderr : '')) || `exit ${d.exit_code}`);
        }
        if (verb === 'runs') {
          const s = await termFetchSummary(c);
          return termDone(true, (s.recent_runs || []).map(r => `${r.created_at || ''}  ${r.runtime}  exit ${r.exit_code}  ${r.duration_ms}ms  ${r.entrypoint || '(inline)'}`).join('\n') || 'No runs yet.');
        }
        if (verb === 'drive') {
          await termFetchDrive();
          return termDone(true, termDrive.available ? `Mirroring ${termDrive.mirror ? termDrive.mirror.root : 'drive'} (read-only, never saved).` : 'Drive mirror is off here: it only runs when TinCan runs on this computer.');
        }
        if (verb === 'status' || cmd === 'tincan status') {
          const r = await fetch('/api/mesh/state');
          const d = await r.json();
          return termDone(true, `room ${d.room || 'main'} · ${Object.keys(d.peers || {}).length} peers · relay online`);
        }
        if (verb === 'brew' || cmd.startsWith('tincan brew')) {
          const cleanBrewCmd = cmd.replace(/^tincan\s+/i, '');
          progress('==> Contacting TinCan Homebrew Tap & Cellar...');
          const r = await fetch('/api/terminal/brew', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: cleanBrewCmd, peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || 'aeonik' })
          });
          const d = await r.json();
          if (typeof awardLocalXp === 'function' && cleanBrewCmd.includes('install')) {
            awardLocalXp(35, 'Installed package via TinCan Homebrew');
          }
          return termDone(r.ok, d.output || (Array.isArray(d.lines) ? d.lines.join('\n') : JSON.stringify(d)));
        }
        const harnessVerbs = ['harnesses', 'harness', 'agy', 'antigravity', 'claude', 'claude-code', 'opencode', 'dsx', 'codex', 'gemini', 'gemini-cli', 'aider', 'goose'];
        let effectiveCmd = cmd;
        let effectiveVerb = verb;
        const naturalHarness = !harnessVerbs.includes(verb) ? termParseNaturalHarness(cmd) : null;
        if (naturalHarness) {
          effectiveCmd = naturalHarness.cmd;
          effectiveVerb = naturalHarness.verb;
        } else if (verb === 'tincan') {
          const sub = (rest[0] || '').toLowerCase();
          if (['actions', 'trigger', 'dismiss'].includes(sub)) {
            progress('Checking TinCan HITL Accessibility Gate...');
            const r = await fetch('/api/terminal/actions', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ command: cmd })
            });
            const d = await r.json();
            return termDone(r.ok && d.status !== 'error', d.output || (Array.isArray(d.lines) ? d.lines.join('\n') : JSON.stringify(d)));
          }
          if (harnessVerbs.includes(sub)) {
            effectiveCmd = rest.join(' ');
            effectiveVerb = sub;
          } else if (sub === 'chat' || sub === 'ask') {
            if (rest.length < 2) return termDone(false, `tincan ${sub}: usage: tincan ${sub} <question>`);
          } else {
            return termDone(
              sub === 'help' || !sub,
              'TinCan web commands: tincan status, tincan brew ..., tincan actions, tincan trigger <seq>, tincan dismiss <seq>, tincan ask <question>, harnesses. Other `tincan` commands (whoami, connect, mcp) run in your local Mac terminal.'
            );
          }
        }
        const tuiApps = ['claude', 'claude-code', 'opencode', 'dsx', 'codex', 'goose', 'gemini', 'bash', 'sh', 'zsh'];
        if (verb === 'tui' || (tuiApps.includes(verb) && !arg)) {
          const targetTui = verb === 'tui' ? (rest[0] || 'bash') : verb;
          if (typeof o.openTui === 'function') {
            await o.openTui(targetTui);
            return termDone(true, `Launched interactive ${targetTui} TUI inside ${c.scope}:${c.owner}`);
          }
          if (verb === 'tui' || ['bash', 'sh', 'zsh'].includes(verb)) {
            return termDone(true, `Use the Terminal TUI bar to launch interactive ${targetTui}.`);
          }
        }
        if (harnessVerbs.includes(effectiveVerb)) {
          progress('Running coding harness in your .space...');
          const r = await fetch('/api/terminal/harness', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              command: effectiveCmd,
              scope: c.scope,
              owner_id: c.owner,
              peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || c.owner || 'aeonik'
            })
          });
          const d = await r.json();
          if (d && Array.isArray(d.synced_files) && d.synced_files.length) termSpaceChanged(c);
          return termDone(r.ok && d.status !== 'error', d.output || (Array.isArray(d.lines) ? d.lines.join('\n') : JSON.stringify(d)));
        }
        if (verb === 'agent' && !arg) return termDone(false, 'agent: usage: agent <task or prompt>');
        if (verb === 'ask' && !arg) return termDone(false, 'ask: usage: ask <question>');
        const isExplicitAsk = verb === 'ask' || /^tincan\s+(?:chat|ask)\b/i.test(cmd);
        const prompt = verb === 'agent'
          ? arg
          : cmd.replace(/^(ask|tincan\s+(?:chat|ask))\s+/i, '');
        const useSpaceAgent = (verb === 'agent') || !isExplicitAsk || termWantsAgentAction(prompt);
        const activeFile = (typeof window !== 'undefined' && window.currentSpaceFile) || null;
        const reqModel = termChatModelAlias(o.model);
        if (useSpaceAgent) {
          progress('Running TinCan Agent in .space (' + c.scope + ':' + c.owner + ')…');
          const r = await fetch('/api/space/agent', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              scope: c.scope,
              owner_id: c.owner,
              prompt: prompt,
              model: reqModel,
              author: termHandle(),
              active_file: activeFile,
              peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || c.owner || 'terminal'
            })
          });
          const d = await r.json();
          const mutated = Array.isArray(d && d.files_mutated) ? d.files_mutated : [];
          if (mutated.length > 0) termSpaceChanged(c);
          const html = termRenderArtifactsHtml(c, d);
          const text = (d && (d.reply || d.error)) ? String(d.reply || d.error) : termChatReply(d);
          const hasImgErr = Array.isArray(d && d.image_assets) && d.image_assets.some((a) => a && a.ok === false) && !mutated.length;
          return termDone(r.ok && !d.error && !hasImgErr, text, {
            html: html,
            files_mutated: mutated,
            image_assets: (d && d.image_assets) || [],
            rodin_assets: (d && d.rodin_assets) || []
          });
        }
        progress('Asking the AI gateway with .space VFS context…');
        const r = await fetch('/api/chat', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            model: reqModel,
            prompt: prompt,
            scope: c.scope,
            owner_id: c.owner,
            active_file: activeFile,
            use_space_context: true,
            peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || c.owner || 'terminal'
          })
        });
        const d = await r.json();
        const text = termChatReply(d);
        return termDone(r.ok && !d.error, text);
      } catch (e) {
        return termDone(false, verb + ': ' + (e && e.message ? e.message : e));
      }
    }

    const TC_SHELL_HINTS = {
      '/image': '<code>/image</code> — Generate a 2D image and save it straight to your Space.',
      '/video': '<code>/video</code> — Generate a short video clip via the omni-modal router.',
      '/3d': '<code>/3d</code> — Create a 3D .glb mesh with Hyper3D Rodin.',
      '/atlas': '<code>/atlas</code> — Build a World Labs Atlas v2 spatial world or splat.',
      '/audio': '<code>/audio</code> — Generate music or audio tracks into your Space.',
      '/rig': '<code>/rig</code> — Auto-rig and animate a 3D character mesh.',
      '/text': '<code>/text</code> — Generate or transform text and documents.',
      '/mux': '<code>/mux</code> — Combine or mux audio and video assets.',
      'ls': '<code>ls</code> — List all files and folders in your Space.',
      'tree': '<code>tree</code> — Show a visual folder tree of your Space.',
      'cat': '<code>cat</code> — Print the contents of a file in your Space.',
      'open': '<code>open</code> — Open a file in the Workstation editor.',
      'run': '<code>run</code> — Execute a Python or JS file in the safe sandbox.',
      'runs': '<code>runs</code> — List recent sandbox execution runs.',
      'py': '<code>py</code> — Run a quick line of Python in the sandbox.',
      'brew': '<code>brew</code> — Install CLI packages with TinCan Homebrew.',
      'status': '<code>status</code> — Check live mesh room &amp; peer connection.',
      'drive': '<code>drive</code> — Check local Drive Mirror sync status.',
      'harness': '<code>harness</code> — Inspect or run coding harnesses in your Space.',
      'tui': '<code>tui</code> — Launch a full interactive xterm.js TUI session.',
      'os': '<code>os</code> — Control TinCan windows &amp; buttons (<code>os windows</code>, <code>os open tv</code>, <code>os inspect tv</code>, <code>os click tv "Sync Party"</code>, <code>os popout nodes</code>).'
    };
    const TC_SHELL_DEFAULT_HINT = 'Tip: Just type normally (like <code>show my files</code>) or click <code>/ Tools</code> to browse commands.';
    const TC_PALETTE_GROUPS = [
      {
        label: 'Create',
        items: [
          { cmd: '/image ', label: '/image', desc: 'Generate a 2D image into your Space', auto: false },
          { cmd: '/video ', label: '/video', desc: 'Generate a short video clip', auto: false },
          { cmd: '/3d ', label: '/3d', desc: 'Generate a 3D Rodin .glb model', auto: false },
          { cmd: '/atlas ', label: '/atlas', desc: 'World Labs Atlas spatial scene or splat', auto: false },
          { cmd: '/audio ', label: '/audio', desc: 'Generate music or sound effects', auto: false },
          { cmd: '/rig ', label: '/rig', desc: 'Auto-rig & animate a 3D mesh', auto: false },
          { cmd: '/text ', label: '/text', desc: 'Generate or transform text', auto: false },
          { cmd: '/mux ', label: '/mux', desc: 'Mux audio and video assets', auto: false }
        ]
      },
      {
        label: 'Files & Code',
        items: [
          { cmd: 'ls', label: 'ls', desc: 'List files in your Space', auto: true },
          { cmd: 'tree', label: 'tree', desc: 'Show folder tree', auto: true },
          { cmd: 'cat ', label: 'cat', desc: 'Print a file in your Space', auto: false },
          { cmd: 'open ', label: 'open', desc: 'Open a file in Workstation', auto: false },
          { cmd: 'run ', label: 'run', desc: 'Run a script in the sandbox', auto: false },
          { cmd: 'py ', label: 'py', desc: 'Run Python in the sandbox', auto: false }
        ]
      },
      {
        label: 'Live Agents',
        items: [
          { cmd: 'tui claude', label: 'tui claude', desc: 'Interactive Claude Code TUI', auto: true },
          { cmd: 'tui opencode', label: 'tui opencode', desc: 'Interactive OpenCode TUI', auto: true },
          { cmd: 'tui codex', label: 'tui codex', desc: 'Interactive Codex TUI', auto: true },
          { cmd: 'tui goose', label: 'tui goose', desc: 'Interactive Goose TUI', auto: true },
          { cmd: 'tui dsx', label: 'tui dsx', desc: 'Interactive DSX TUI', auto: true },
          { cmd: 'tui bash', label: 'tui bash', desc: 'Direct Bash shell in your Space', auto: true }
        ]
      },
      {
        label: 'Windows & UI',
        items: [
          { cmd: 'os windows', label: 'os windows', desc: 'List all TinCan apps & window state', auto: true },
          { cmd: 'os open ', label: 'os open', desc: 'Open any TinCan window (tv, nodes, arena, …)', auto: false },
          { cmd: 'os inspect ', label: 'os inspect', desc: 'List buttons & inputs in a window', auto: false },
          { cmd: 'os click ', label: 'os click', desc: 'Click any button/tab in a window', auto: false },
          { cmd: 'os popout ', label: 'os popout', desc: 'Pop out a window into its own browser tab', auto: false }
        ]
      },
      {
        label: 'System',
        items: [
          { cmd: 'status', label: 'status', desc: 'Check mesh connection & room status', auto: true },
          { cmd: 'drive', label: 'drive', desc: 'Check local Drive Mirror status', auto: true },
          { cmd: 'brew ', label: 'brew', desc: 'Install CLI tools via TinCan Homebrew', auto: false },
          { cmd: 'harnesses', label: 'harnesses', desc: 'List installed coding harnesses', auto: true },
          { cmd: 'help', label: 'help', desc: 'Show full command reference', auto: true }
        ]
      }
    ];
    const TC_TUI_CARDS_HTML =
      '<button type="button" class="tcsh-agent-card" data-tui="claude" title="Launch interactive Claude Code TUI">' +
        '<div class="tcsh-agent-name">Claude Code</div>' +
        '<div class="tcsh-agent-sub">Full interactive Anthropic coding agent TUI</div>' +
        '<span class="tcsh-agent-badge">Recommended</span></button>' +
      '<button type="button" class="tcsh-agent-card" data-tui="opencode" title="Launch interactive OpenCode TUI">' +
        '<div class="tcsh-agent-name">OpenCode</div>' +
        '<div class="tcsh-agent-sub">Multi-provider open-source coding TUI</div>' +
        '<span class="tcsh-agent-badge">OpenRouter</span></button>' +
      '<button type="button" class="tcsh-agent-card" data-tui="codex" title="Launch interactive Codex TUI">' +
        '<div class="tcsh-agent-name">Codex</div>' +
        '<div class="tcsh-agent-sub">Interactive Codex CLI agent session</div>' +
        '<span class="tcsh-agent-badge">Agent TUI</span></button>' +
      '<button type="button" class="tcsh-agent-card" data-tui="goose" title="Launch interactive Goose TUI">' +
        '<div class="tcsh-agent-name">Goose</div>' +
        '<div class="tcsh-agent-sub">Autonomous task &amp; file-editing agent</div>' +
        '<span class="tcsh-agent-badge">Agent TUI</span></button>' +
      '<button type="button" class="tcsh-agent-card" data-tui="dsx" title="Launch interactive DSX TUI">' +
        '<div class="tcsh-agent-name">DSX</div>' +
        '<div class="tcsh-agent-sub">Lightweight fallback coding harness</div>' +
        '<span class="tcsh-agent-badge">Fallback</span></button>' +
      '<button type="button" class="tcsh-agent-card" data-tui="bash" title="Launch interactive bash shell in .space">' +
        '<div class="tcsh-agent-name">Bash Shell</div>' +
        '<div class="tcsh-agent-sub">Direct POSIX shell inside your Space</div>' +
        '<span class="tcsh-agent-badge">Direct CLI</span></button>';

    window.TinCanShell = (function () {
      const instances = [];

      async function run(line, opts) {
        try {
          const r = await termInterpret(line, opts);
          return {
            ok: !!r.ok,
            text: String(r.text == null ? '' : r.text),
            html: r.html || '',
            operation_id: r.operation_id || '',
            route: r.route || null,
            files_mutated: r.files_mutated || [],
            image_assets: r.image_assets || [],
            rodin_assets: r.rodin_assets || [],
          };
        } catch (e) {
          return { ok: false, text: String(e && e.message ? e.message : e) };
        }
      }

      function mount(el, opts) {
        if (typeof el === 'string') el = document.querySelector(el);
        if (!el) return null;
        if (el.__tcShell) return el.__tcShell;
        opts = opts || {};
        el.classList.add('tcsh');
        el.setAttribute('data-tc-shell', '1');
        const isCompact = Boolean(
          opts.compact ||
          el.getAttribute('data-shell-compact') === '1' ||
          el.id === 'ideTermMount' ||
          (el.closest && el.closest('#idePanel'))
        );
        if (isCompact) el.classList.add('tcsh--compact');
        const isSeamless = Boolean(
          opts.seamless ||
          el.getAttribute('data-shell-seamless') === '1'
        );
        if (isSeamless) el.classList.add('tcsh--seamless');

        const paletteHtml = TC_PALETTE_GROUPS.map((g) => (
          '<div class="tcsh-pal-group"><div class="tcsh-pal-label">' + termEsc(g.label) + '</div>' +
          g.items.map((it) => (
            '<button type="button" class="tcsh-pal-item" role="menuitem" data-cmd="' + termEsc(it.cmd) + '" data-autorun="' + (it.auto ? '1' : '0') + '">' +
            '<span class="tcsh-pal-cmd">' + termEsc(it.label) + '</span>' +
            '<span class="tcsh-pal-desc">' + termEsc(it.desc) + '</span></button>'
          )).join('') +
          '</div>'
        )).join('');

        const agentsHtml = TC_TUI_CARDS_HTML;

        el.innerHTML =
          '<div class="tcsh-bar">' +
            '<span class="tcsh-dots" aria-hidden="true"><i class="tcsh-dot tcsh-dot--r"></i><i class="tcsh-dot tcsh-dot--y"></i><i class="tcsh-dot tcsh-dot--g"></i></span>' +
            '<span class="tcsh-title">' + termEsc(opts.title || 'Shell') + '</span>' +
            '<div class="tcsh-tabs" role="tablist">' +
              '<button type="button" class="tcsh-tab is-active" data-tab="ask" role="tab" aria-selected="true">Ask &amp; Run</button>' +
              '<button type="button" class="tcsh-tab" data-tab="agents" role="tab" aria-selected="false">Live Agents</button>' +
            '</div>' +
            '<div class="tcsh-model-wrap" data-role="modelwrap">' +
              '<button type="button" class="tcsh-model-btn" data-role="modelbtn" aria-expanded="false" aria-haspopup="dialog" title="Active model">Model: Default ▾</button>' +
              '<div class="tcsh-model-popover" data-role="modelpopover" role="dialog" aria-label="Terminal Model Picker">' +
                '<div class="tcsh-model-popover-head">' +
                  '<span class="tcsh-model-popover-title">Models <span class="tcsh-model-count" data-role="modelcount">0</span></span>' +
                  '<button type="button" class="tcsh-model-reset" data-role="modelreset" title="Use saved default model preference">Default</button>' +
                '</div>' +
                '<div class="tcsh-model-provs">' +
                  '<button type="button" class="tcsh-model-prov is-active" data-role="tbmodelprov" data-mprov="all">All</button>' +
                  '<button type="button" class="tcsh-model-prov" data-role="tbmodelprov" data-mprov="nanogpt">NanoGPT</button>' +
                  '<button type="button" class="tcsh-model-prov" data-role="tbmodelprov" data-mprov="openrouter">OpenRouter</button>' +
                '</div>' +
                '<input type="text" class="tcsh-model-search" data-role="tbmodelsearch" placeholder="Search models…" aria-label="Search toolbar models" />' +
                '<select class="tcsh-model-select tcsh-model-listbox" data-role="tbmodelselect" size="8" aria-label="Select model">' +
                  '<option value="">Default (saved preference)</option>' +
                '</select>' +
              '</div>' +
            '</div>' +
            '<span class="tcsh-spacer"></span>' +
            '<button type="button" data-act="sync" style="display:none" title="Sync TUI file edits to .space">↻ Sync</button>' +
            '<button type="button" data-act="shell" style="display:none" title="Return to command shell">Command Shell</button>' +
            '<button type="button" data-act="stop" style="display:none" title="Close live TUI session">Stop TUI</button>' +
            '<button type="button" data-act="theme" data-tc-theme-toggle="1" onclick="if(window.TinCanTheme)window.TinCanTheme.toggle()" title="Toggle TinCan Dark / Light Mode">☾ Dark</button>' +
            '<button type="button" data-act="clear">Clear</button>' +
            '<span class="tcsh-pill" data-role="pill">Ready</span>' +
          '</div>' +
          '<div class="tcsh-scroll" data-role="scroll">' +
            '<div class="tcsh-welcome" data-role="welcome">' +
              '<div class="tcsh-welcome-head">' +
                '<h2>What would you like to do?</h2>' +
                '<p>Type in plain English, or pick a starter below. CLI &amp; slash commands work too.</p>' +
              '</div>' +
              '<div class="tcsh-starters">' +
                '<button type="button" class="tcsh-starter" data-starter="create">' +
                  '<div class="tcsh-starter-top"><span class="tcsh-starter-title">Create Media</span><span class="tcsh-starter-arrow">→</span></div>' +
                  '<div class="tcsh-starter-desc">Generate an image, video, audio clip, 3D model, or Atlas world.</div>' +
                  '<div class="tcsh-starter-tags"><span class="tcsh-tag">/image</span><span class="tcsh-tag">/video</span><span class="tcsh-tag">/3d</span><span class="tcsh-tag">/atlas</span></div>' +
                '</button>' +
                '<button type="button" class="tcsh-starter" data-starter="files">' +
                  '<div class="tcsh-starter-top"><span class="tcsh-starter-title">Work on Files</span><span class="tcsh-starter-arrow">→</span></div>' +
                  '<div class="tcsh-starter-desc">Browse your Space, read code, or run a script in the sandbox.</div>' +
                  '<div class="tcsh-starter-tags"><span class="tcsh-tag">ls</span><span class="tcsh-tag">tree</span><span class="tcsh-tag">run</span><span class="tcsh-tag">py</span></div>' +
                '</button>' +
                '<button type="button" class="tcsh-starter" data-starter="agents">' +
                  '<div class="tcsh-starter-top"><span class="tcsh-starter-title">Launch a Coding Agent</span><span class="tcsh-starter-arrow">→</span></div>' +
                  '<div class="tcsh-starter-desc">Open a full interactive AI terminal (Claude, OpenCode, Codex, Goose, DSX).</div>' +
                  '<div class="tcsh-starter-tags"><span class="tcsh-tag">Claude TUI</span><span class="tcsh-tag">OpenCode</span><span class="tcsh-tag">Bash</span></div>' +
                '</button>' +
                '<button type="button" class="tcsh-starter" data-starter="system">' +
                  '<div class="tcsh-starter-top"><span class="tcsh-starter-title">System &amp; Install</span><span class="tcsh-starter-arrow">→</span></div>' +
                  '<div class="tcsh-starter-desc">Check mesh status, Drive sync, TinCan Brew, or One-Click Install.</div>' +
                  '<div class="tcsh-starter-tags"><span class="tcsh-tag">status</span><span class="tcsh-tag">drive</span><span class="tcsh-tag">brew</span></div>' +
                '</button>' +
              '</div>' +
            '</div>' +
            '<div class="tcsh-agents" data-role="agents">' +
              '<div class="tcsh-agents-head">' +
                '<h2>Pick a Live Interactive Terminal</h2>' +
                '<p>Choose any model from NanoGPT or OpenRouter, then launch a real xterm.js session mounted to your Space.</p>' +
              '</div>' +
              '<div class="tcsh-model-bar" data-role="modelbar">' +
                '<span class="tcsh-model-bar-label">Model</span>' +
                '<button type="button" class="tcsh-model-prov is-active" data-mprov="all">All</button>' +
                '<button type="button" class="tcsh-model-prov" data-mprov="nanogpt">NanoGPT</button>' +
                '<button type="button" class="tcsh-model-prov" data-mprov="openrouter">OpenRouter</button>' +
                '<input type="text" class="tcsh-model-search" data-role="modelsearch" placeholder="Filter models…" aria-label="Filter harness models" />' +
                '<select class="tcsh-model-select" data-role="modelselect" aria-label="Select model for harness">' +
                  '<option value="">Default (saved preference)</option>' +
                '</select>' +
              '</div>' +
              '<div class="tcsh-agents-grid">' + agentsHtml + '</div>' +
            '</div>' +
            '<div class="tcsh-log" data-role="log" role="log" aria-live="polite"></div>' +
          '</div>' +
          '<div class="tcsh-tui" data-role="tui"><div class="tcsh-tui-tabs" data-role="tuitabs"></div><div class="tcsh-tui-host" data-role="tuihost"></div></div>' +
          '<div class="tcsh-composer" data-role="composer">' +
            '<div class="tcsh-palette" data-role="palette" role="menu" aria-label="Slash commands and tools">' + paletteHtml + '</div>' +
            '<div class="tcsh-hint" data-role="hintrow">' +
              '<span class="tcsh-hint-text" data-role="hint">' + TC_SHELL_DEFAULT_HINT + '</span>' +
              '<button type="button" class="tcsh-reset-link" data-role="resetlink" style="display:none">Back to starters</button>' +
            '</div>' +
            '<form class="tcsh-row" autocomplete="off">' +
              '<button type="button" class="tcsh-slash-btn" data-role="slashbtn" aria-expanded="false">/ Tools</button>' +
              '<span class="tcsh-ps" data-role="prompt"></span>' +
              '<input class="tcsh-input" data-role="input" type="text" spellcheck="false" autocapitalize="off" aria-label="Shell command" placeholder="' +
              termEsc(opts.placeholder || 'Ask anything in plain English, or type / for tools…') + '" />' +
              '<button type="submit" class="tcsh-run">Run ↵</button>' +
            '</form>' +
          '</div>';
        const $ = (r) => el.querySelector('[data-role="' + r + '"]');
        const log = $('log'), scroll = $('scroll'), input = $('input'), pill = $('pill'), ps = $('prompt'), tuiHost = $('tuihost'), tuiTabsEl = $('tuitabs');
        const welcomeEl = $('welcome'), agentsEl = $('agents'), composer = $('composer'), palette = $('palette');
        const slashBtn = $('slashbtn'), hintEl = $('hint'), resetLink = $('resetlink');
        const modelSearch = $('modelsearch'), modelSelect = $('modelselect');
        const modelWrap = $('modelwrap'), modelBtn = $('modelbtn'), modelPopover = $('modelpopover');
        const modelCount = $('modelcount'), modelReset = $('modelreset');
        const tbModelSearch = $('tbmodelsearch'), tbModelSelect = $('tbmodelselect');
        const modelProvBtns = agentsEl ? Array.from(agentsEl.querySelectorAll('[data-mprov]')) : [];
        const tbModelProvBtns = Array.from(el.querySelectorAll('[data-role="tbmodelprov"]'));
        const allModelProvBtns = modelProvBtns.concat(tbModelProvBtns);
        let allHarnessModels = [];
        let modelProvFilter = 'all';
        let modelSearchQuery = '';
        let modelsLoaded = false;
        let tbNavPending = false;
        let rawSavedModel = '';
        try {
          if (typeof localStorage !== 'undefined' && typeof localStorage.getItem === 'function') {
            rawSavedModel = String(localStorage.getItem('tincan_terminal_model') || '').trim();
          }
        } catch (e) {}
        let selectedModelId = (rawSavedModel && (rawSavedModel.includes('/') || rawSavedModel.includes(':'))) ? rawSavedModel : '';

        function formatModelBtnLabel(id) {
          if (!id) return 'Model: Default ▾';
          const parts = String(id).split('/');
          let shortId = parts[parts.length - 1] || id;
          if (shortId.length > 22) shortId = shortId.slice(0, 21) + '…';
          return 'Model: ' + shortId + ' ▾';
        }

        function updateModelButton() {
          if (!modelBtn) return;
          modelBtn.textContent = formatModelBtnLabel(selectedModelId);
          modelBtn.title = selectedModelId ? ('Active model: ' + selectedModelId) : 'Active model: Default (saved preference)';
        }

        function setSelectedModel(nextId) {
          selectedModelId = String(nextId || '').trim();
          try {
            if (typeof localStorage !== 'undefined' && typeof localStorage.setItem === 'function') {
              localStorage.setItem('tincan_terminal_model', selectedModelId);
            }
          } catch (e) {}
          if (modelSelect) modelSelect.value = selectedModelId;
          if (tbModelSelect) tbModelSelect.value = selectedModelId;
          updateModelButton();
        }

        function renderModelOptions() {
          if (!modelSelect && !tbModelSelect) return;
          const q = String(modelSearchQuery || '').trim().toLowerCase();
          const filtered = allHarnessModels.filter((m) => {
            if (!m || !m.id) return false;
            if (modelProvFilter !== 'all' && m.owned_by !== modelProvFilter) return false;
            if (q && !m.id.toLowerCase().includes(q) && !(m.name || '').toLowerCase().includes(q)) return false;
            return true;
          });
          if (modelCount) {
            const fmt = (n) => Number(n || 0).toLocaleString('en-US');
            modelCount.textContent = (q || modelProvFilter !== 'all')
              ? (fmt(filtered.length) + ' / ' + fmt(allHarnessModels.length))
              : fmt(allHarnessModels.length);
          }
          if (tbModelSearch) {
            tbModelSearch.placeholder = allHarnessModels.length
              ? ('Search ' + Number(allHarnessModels.length).toLocaleString('en-US') + ' models…')
              : 'Search models…';
          }
          const pinnedSelected = Boolean(selectedModelId && !filtered.some((m) => m.id === selectedModelId));
          const optsHtml = ['<option value="">Default (saved preference) · ' + allHarnessModels.length + ' models available</option>'];
          if (pinnedSelected) {
            const found = allHarnessModels.find((m) => m.id === selectedModelId);
            const pinLabel = found
              ? (found.id + (found.name && found.name !== found.id ? (' — ' + found.name) : ''))
              : selectedModelId;
            optsHtml.push('<option value="' + termEsc(selectedModelId) + '">' + termEsc(('★ ' + pinLabel).slice(0, 96)) + '</option>');
          }
          filtered.forEach((m) => {
            const label = m.id + (m.name && m.name !== m.id ? (' — ' + m.name) : '');
            optsHtml.push('<option value="' + termEsc(m.id) + '">' + termEsc(label.slice(0, 96)) + '</option>');
          });
          const htmlStr = optsHtml.join('');
          if (modelSelect) {
            modelSelect.innerHTML = htmlStr;
            modelSelect.value = selectedModelId || '';
          }
          if (tbModelSelect) {
            tbModelSelect.innerHTML = htmlStr;
            tbModelSelect.value = selectedModelId || '';
          }
          updateModelButton();
        }

        async function loadHarnessModels() {
          if (modelsLoaded || (!modelSelect && !tbModelSelect) || typeof fetch !== 'function') return;
          modelsLoaded = true;
          try {
            const r = await fetch('/api/harness/v1/models', { cache: 'no-store' });
            if (!r.ok) { modelsLoaded = false; return; }
            const d = await r.json();
            allHarnessModels = Array.isArray(d && d.data) ? d.data : [];
            if (!selectedModelId && rawSavedModel && allHarnessModels.some((m) => m.id === rawSavedModel)) {
              selectedModelId = rawSavedModel;
            }
            renderModelOptions();
          } catch (e) { modelsLoaded = false; }
        }

        function clampModelPopover() {
          if (!modelPopover) return;
          const vw = (typeof window !== 'undefined' && window.innerWidth) ? window.innerWidth : 1024;
          const vh = (typeof window !== 'undefined' && window.innerHeight) ? window.innerHeight : 768;
          const clipBox = isSeamless
            ? ((el.closest && el.closest('.tc-term-body, .mesh-window-body')) || el)
            : el;
          const btnRect = (modelBtn && typeof modelBtn.getBoundingClientRect === 'function') ? modelBtn.getBoundingClientRect() : null;
          const clipRect = (clipBox && typeof clipBox.getBoundingClientRect === 'function') ? clipBox.getBoundingClientRect() : null;
          const popRect = (typeof modelPopover.getBoundingClientRect === 'function') ? modelPopover.getBoundingClientRect() : null;
          let maxH = 340;
          if (btnRect && clipRect && clipRect.height > 60) {
            const popTop = (popRect && popRect.top > 0) ? popRect.top : (btnRect.bottom + 6);
            const bottomLimit = Math.min(vh - 4, clipRect.bottom - 2);
            const availH = Math.floor(bottomLimit - popTop);
            maxH = Math.max(72, Math.min(340, availH > 0 ? (availH - 2) : Math.floor(clipRect.height - 40)));
          } else if (el && el.clientHeight > 0) {
            maxH = Math.max(72, Math.min(340, el.clientHeight - 40));
          }
          const tight = maxH < 150;
          modelPopover.classList.toggle('is-tight', tight);
          modelPopover.style.maxHeight = maxH + 'px';
          if (tbModelSelect) {
            tbModelSelect.style.minHeight = '0px';
            let chromeH = tight ? 72 : 96;
            if (typeof modelPopover.getBoundingClientRect === 'function') {
              const headEl = modelPopover.querySelector('.tcsh-model-popover-head');
              const provEl = modelPopover.querySelector('.tcsh-model-provs');
              const h1 = (headEl && headEl.getBoundingClientRect) ? headEl.getBoundingClientRect().height : 0;
              const h2 = (provEl && provEl.getBoundingClientRect) ? provEl.getBoundingClientRect().height : 0;
              const h3 = (tbModelSearch && tbModelSearch.getBoundingClientRect) ? tbModelSearch.getBoundingClientRect().height : 0;
              const measured = h1 + h2 + h3;
              if (measured > 0) {
                chromeH = Math.ceil(measured + (tight ? 26 : 42));
              }
            }
            const lbMax = Math.max(24, Math.min(190, maxH - chromeH));
            tbModelSelect.style.maxHeight = lbMax + 'px';
            tbModelSelect.style.height = lbMax + 'px';
            tbModelSelect.setAttribute('size', String(Math.max(2, Math.min(8, Math.floor(lbMax / 18)))));
          }
          if (btnRect && clipRect && clipRect.width > 0) {
            const rightLimit = Math.min(vw - 8, clipRect.right - 8);
            const leftLimit = Math.max(8, clipRect.left + 8);
            const maxW = Math.max(200, Math.min(340, Math.floor(rightLimit - leftLimit)));
            modelPopover.style.maxWidth = maxW + 'px';
            if (btnRect.left + maxW > rightLimit && (btnRect.right - leftLimit) >= maxW) {
              modelPopover.style.left = 'auto';
              modelPopover.style.right = '0';
            } else {
              modelPopover.style.left = '0';
              modelPopover.style.right = 'auto';
            }
          } else {
            modelPopover.style.maxWidth = Math.max(200, Math.min(340, vw - 24)) + 'px';
          }
        }

        function restorePopoverFocus() {
          if (el.classList.contains('is-tui') && tuiState && tuiState.term && typeof tuiState.term.focus === 'function') {
            tuiState.term.focus();
          } else if (modelBtn && typeof modelBtn.focus === 'function') {
            modelBtn.focus();
          }
        }

        function toggleModelPopover(force) {
          if (!modelPopover || !modelBtn) return;
          const open = typeof force === 'boolean' ? force : !modelPopover.classList.contains('is-open');
          if (open) {
            togglePalette(false);
            loadHarnessModels();
          }
          modelPopover.classList.toggle('is-open', open);
          modelBtn.classList.toggle('is-open', open);
          modelBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
          if (open) {
            clampModelPopover();
            if (tbModelSearch && typeof tbModelSearch.focus === 'function') {
              tbModelSearch.focus();
            }
          }
        }
        const syncBtn = el.querySelector('[data-act="sync"]');
        const shellBtn = el.querySelector('[data-act="shell"]');
        const stopBtn = el.querySelector('[data-act="stop"]');
        const clearBtn = el.querySelector('[data-act="clear"]');
        const tabsWrap = el.querySelector('.tcsh-tabs');
        const tabBtns = Array.from(el.querySelectorAll('.tcsh-tab'));
        const history = [];
        let hIdx = 0;
        const tuiSessions = new Map();
        let tuiState = null;
        let tuiLaunchSeq = 0;
        let tuiPendingLaunch = null;
        let activeTab = 'ask';

        const refreshPrompt = () => { ps.textContent = termPrompt(); };
        const toBottom = () => { scroll.scrollTop = scroll.scrollHeight; };
        const setPill = (t) => { pill.textContent = t; };
        const idlePill = () => (tuiState && tuiState.app ? ('TUI bg: ' + tuiState.app) : 'Ready');

        function renderTuiTabs() {
          if (!tuiTabsEl) return;
          const items = Array.from(tuiSessions.values());
          if (!items.length) {
            tuiTabsEl.innerHTML = '';
            tuiTabsEl.style.display = 'none';
            return;
          }
          tuiTabsEl.style.display = 'flex';
          const pills = items.map((st) => {
            const active = tuiState && tuiState.key === st.key;
            return '<button type="button" class="tcsh-tui-tab' + (active ? ' is-active' : '') + '" data-tui-switch="' + termEsc(st.key) + '">' + (active ? '● ' : '○ ') + termEsc(st.app) + '</button>';
          });
          pills.push('<button type="button" class="tcsh-tui-tab" data-tui-picker="1">+ Agents</button>');
          tuiTabsEl.innerHTML = pills.join('');
          tuiTabsEl.querySelectorAll('[data-tui-switch]').forEach((btn) => btn.addEventListener('click', () => {
            const k = btn.getAttribute('data-tui-switch');
            const target = tuiSessions.get(k);
            if (target) activateTuiSession(target);
          }));
          const pickerBtn = tuiTabsEl.querySelector('[data-tui-picker]');
          if (pickerBtn) pickerBtn.addEventListener('click', () => {
            el.classList.remove('is-tui');
            activeTab = 'agents';
            setPill(idlePill());
            setTuiActiveButtons(tuiState ? tuiState.app : null);
            updateView();
            loadHarnessModels();
          });
        }

        function activateTuiSession(st) {
          if (!st) return;
          tuiState = st;
          tuiSessions.forEach((s) => {
            if (s.pane) s.pane.classList.toggle('is-active', s.key === st.key);
          });
          activeTab = 'agents';
          el.classList.add('is-tui');
          setPill('TUI: ' + st.app + (st.ctx ? (' · ' + st.ctx.scope + ':' + st.ctx.owner) : ''));
          setTuiActiveButtons(st.app);
          renderTuiTabs();
          updateView();
          if (st.fit) setTimeout(() => { try { st.fit.fit(); } catch (e) {} }, 30);
          if (st.term && typeof st.term.focus === 'function') st.term.focus();
        }

        function updateView() {
          const hasEntries = log.children.length > 0;
          tabBtns.forEach((b) => {
            const on = b.getAttribute('data-tab') === activeTab;
            b.classList.toggle('is-active', on);
            b.setAttribute('aria-selected', on ? 'true' : 'false');
          });
          if (welcomeEl) welcomeEl.style.display = (activeTab === 'ask' && !hasEntries) ? '' : 'none';
          if (agentsEl) {
            agentsEl.classList.toggle('is-visible', activeTab === 'agents');
            agentsEl.style.display = activeTab === 'agents' ? 'flex' : 'none';
          }
          log.style.display = (activeTab === 'ask' && hasEntries) ? 'flex' : 'none';
          if (resetLink) resetLink.style.display = hasEntries ? '' : 'none';
        }

        function switchTab(tab) {
          const next = tab === 'agents' ? 'agents' : 'ask';
          if (next === 'ask') {
            if (el.classList.contains('is-tui')) {
              el.classList.remove('is-tui');
              setPill(idlePill());
              setTuiActiveButtons(tuiState ? tuiState.app : null);
            }
            activeTab = 'ask';
            updateView();
            return;
          }
          // Switching to Live Agents: resume active live agent without resetting state!
          if (tuiState) {
            activateTuiSession(tuiState);
            return;
          }
          activeTab = 'agents';
          updateView();
          loadHarnessModels();
        }

        function updateHint(val, customText) {
          if (!hintEl) return;
          if (customText) {
            hintEl.textContent = customText;
            return;
          }
          const trimmed = String(val || '').trim().toLowerCase();
          if (!trimmed) {
            hintEl.innerHTML = TC_SHELL_DEFAULT_HINT;
            return;
          }
          const keys = Object.keys(TC_SHELL_HINTS);
          const match = keys.find((k) => (
            k.startsWith('/') || k === 'harness'
              ? trimmed.startsWith(k)
              : (trimmed === k || trimmed.startsWith(k + ' '))
          ));
          hintEl.innerHTML = match ? TC_SHELL_HINTS[match] : TC_SHELL_DEFAULT_HINT;
        }

        function togglePalette(force) {
          if (!palette || !slashBtn) return;
          const open = typeof force === 'boolean' ? force : !palette.classList.contains('is-open');
          if (open && scroll && scroll.clientHeight > 0) {
            palette.style.maxHeight = Math.max(110, Math.min(isCompact ? 150 : 320, scroll.clientHeight - 12)) + 'px';
          }
          palette.classList.toggle('is-open', open);
          slashBtn.classList.toggle('is-open', open);
          slashBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
        }

        function prefillInput(text, customHint) {
          input.value = text;
          input.focus();
          updateHint(text, customHint);
        }

        function setTuiActiveButtons(activeApp) {
          const normActive = activeApp ? normTuiApp(activeApp) : null;
          el.querySelectorAll('[data-tui]').forEach(b => b.classList.toggle('is-active', !!normActive && normTuiApp(b.getAttribute('data-tui')) === normActive));
          const hasTui = tuiSessions.size > 0 || !!tuiState;
          if (syncBtn) syncBtn.style.display = hasTui ? '' : 'none';
          if (shellBtn) shellBtn.style.display = el.classList.contains('is-tui') ? '' : 'none';
          if (stopBtn) stopBtn.style.display = hasTui ? '' : 'none';
        }
        async function syncTuiSpace(silent, targetSession) {
          const st = targetSession || tuiState;
          if (!st || !st.sid) return [];
          try {
            const r = await fetch('/api/terminal/pty/sync', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ session_id: st.sid })
            });
            const d = await r.json().catch(() => ({}));
            const files = (d && Array.isArray(d.synced_files)) ? d.synced_files : [];
            if (files.length) termSpaceChanged(st.ctx);
            if (!silent && files.length && st.term) {
              st.term.write('\r\n\x1b[32m[Synced to .space: ' + files.join(', ') + ']\x1b[0m\r\n');
            }
            return files;
          } catch (e) { return []; }
        }
        async function _stopTuiSession(st, shouldFocusInput) {
          if (!st) { el.classList.remove('is-tui'); setTuiActiveButtons(null); renderTuiTabs(); updateView(); return; }
          tuiSessions.delete(st.key);
          if (tuiState === st) tuiState = null;
          clearInterval(st.syncTimer);
          if (st.ro) st.ro.disconnect();
          if (st.ws) { try { st.ws.close(); } catch (e) {} }
          if (st.es) { try { st.es.close(); } catch (e) {} }
          try {
            const r = await fetch('/api/terminal/pty/stop', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ session_id: st.sid })
            });
            const d = await r.json().catch(() => ({}));
            if (d && Array.isArray(d.synced_files) && d.synced_files.length) termSpaceChanged(st.ctx);
          } catch (e) {}
          if (st.term && st.term.dispose) st.term.dispose();
          if (st.pane && st.pane.parentNode && typeof st.pane.parentNode.removeChild === 'function') st.pane.parentNode.removeChild(st.pane);
          const remaining = Array.from(tuiSessions.values());
          if (shouldFocusInput && remaining.length) {
            activateTuiSession(remaining[remaining.length - 1]);
            return;
          }
          if (!remaining.length) {
            tuiState = null;
            el.classList.remove('is-tui');
            setPill('Ready');
            setTuiActiveButtons(null);
            renderTuiTabs();
            updateView();
            if (shouldFocusInput) input.focus();
          } else {
            tuiState = remaining[remaining.length - 1];
            renderTuiTabs();
          }
        }
        async function stopTui() {
          tuiLaunchSeq++;
          tuiPendingLaunch = null;
          return _stopTuiSession(tuiState, true);
        }
        function showCommandShell() {
          el.classList.remove('is-tui');
          activeTab = 'ask';
          setPill(idlePill());
          setTuiActiveButtons(tuiState ? tuiState.app : null);
          updateView();
          input.focus();
        }
        async function openTui(appId, openOpts) {
          const normKey = normTuiApp(appId);
          const chosenModel = (selectedModelId || (modelSelect && modelSelect.value) || '').trim();
          const forceRestart = Boolean(openOpts && openOpts.forceRestart);
          const existing = tuiSessions.get(normKey);
          if (existing) {
            if (!forceRestart && (existing.model || '') === chosenModel) {
              activateTuiSession(existing);
              return existing;
            }
            await syncTuiSpace(true, existing);
            await _stopTuiSession(existing, false);
          }
          const mySeq = ++tuiLaunchSeq;
          tuiPendingLaunch = { app: appId, model: chosenModel, seq: mySeq };
          const c = termCtx(opts);
          el.classList.add('is-tui');
          activeTab = 'agents';
          tuiSessions.forEach((s) => { if (s.pane) s.pane.classList.remove('is-active'); });
          const pane = document.createElement('div');
          pane.className = 'tcsh-tui-pane is-active';
          tuiHost.appendChild(pane);
          setPill('Starting ' + appId + '…');
          setTuiActiveButtons(appId);
          let term = null, fit = null;
          if (typeof window.Terminal === 'function') {
            term = new window.Terminal({
              cursorBlink: true,
              convertEol: false,
              fontSize: 12,
              lineHeight: 1.25,
              fontFamily: '"JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace',
              theme: { background: '#000000', foreground: '#f5f5f5', cursor: '#ffffff', selectionBackground: 'rgba(255, 255, 255, 0.24)' }
            });
            if (window.FitAddon && typeof window.FitAddon.FitAddon === 'function') {
              fit = new window.FitAddon.FitAddon();
              term.loadAddon(fit);
            }
            term.open(pane);
            if (fit) { try { fit.fit(); } catch (e) {} }
            term.focus();
            term.writeln('\x1b[32m[*] Mounting ' + c.scope + ':' + c.owner + '.space and launching ' + appId + ' TUI…\x1b[0m');
          } else {
            pane.innerHTML = '<pre style="color:#f5f5f5;margin:0;padding:8px">Starting ' + termEsc(appId) + ' TUI…</pre>';
          }
          const cols = (term && term.cols) || 100;
          const rows = (term && term.rows) || 30;
          let d;
          try {
            const r = await fetch('/api/terminal/pty/start', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                harness: appId,
                scope: c.scope,
                owner_id: c.owner,
                peer_id: (typeof myPeerId !== 'undefined' && myPeerId) || c.owner || 'default',
                active_file: (typeof window !== 'undefined' && window.currentSpaceFile) || null,
                model: chosenModel || null,
                cols, rows
              })
            });
            d = await r.json();
            if (!r.ok || d.status === 'error') {
              throw new Error((d && d.error) || ('HTTP ' + r.status));
            }
          } catch (e) {
            if (tuiPendingLaunch && tuiPendingLaunch.seq === mySeq) tuiPendingLaunch = null;
            if (mySeq !== tuiLaunchSeq) {
              if (term && term.dispose) term.dispose();
              if (pane && pane.parentNode && typeof pane.parentNode.removeChild === 'function') pane.parentNode.removeChild(pane);
              return null;
            }
            const err = (e && e.message) ? e.message : String(e || 'TUI error');
            if (term) term.writeln('\x1b[31m[-] ' + err + '\x1b[0m');
            else pane.innerHTML = '<pre style="color:#f5f5f5;margin:0;padding:8px">[-] ' + termEsc(err) + '</pre>';
            setPill('TUI Error');
            setTuiActiveButtons(null);
            throw (e instanceof Error ? e : new Error(err));
          }
          if (tuiPendingLaunch && tuiPendingLaunch.seq === mySeq) tuiPendingLaunch = null;
          if (mySeq !== tuiLaunchSeq) {
            if (d && d.session_id && typeof fetch === 'function') {
              fetch('/api/terminal/pty/stop', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: d.session_id })
              }).catch(() => {});
            }
            if (term && term.dispose) term.dispose();
            if (pane && pane.parentNode && typeof pane.parentNode.removeChild === 'function') pane.parentNode.removeChild(pane);
            return null;
          }
          if ((selectedModelId || '') !== (chosenModel || '') && el.classList.contains('is-tui')) {
            if (d && d.session_id && typeof fetch === 'function') {
              await fetch('/api/terminal/pty/stop', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: d.session_id })
              }).catch(() => {});
            }
            if (term && term.dispose) term.dispose();
            if (pane && pane.parentNode && typeof pane.parentNode.removeChild === 'function') pane.parentNode.removeChild(pane);
            return openTui(appId, { forceRestart: true });
          }
          const sid = d.session_id;
          const st = { key: normKey, sid, app: d.app_id || appId, requestedApp: appId, model: chosenModel, ctx: c, term, fit, pane, ws: null, es: null, ro: null, syncTimer: null };
          tuiSessions.set(normKey, st);
          tuiState = st;
          setPill('TUI: ' + st.app + ' · ' + c.scope + ':' + c.owner);
          setTuiActiveButtons(appId);
          renderTuiTabs();

          const sendResize = (nc, nr) => {
            if (st.ws && st.ws.readyState === 1) {
              st.ws.send('\x01' + JSON.stringify({ type: 'resize', cols: nc, rows: nr }));
            } else {
              fetch('/api/terminal/pty/resize', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: sid, cols: nc, rows: nr })
              }).catch(() => {});
            }
          };
          const sendInput = (data) => {
            if (st.ws && st.ws.readyState === 1) { st.ws.send(data); return; }
            fetch('/api/terminal/pty/input', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ session_id: sid, data })
            }).catch(() => {});
          };
          if (term) {
            term.onData(sendInput);
            term.onResize((sz) => sendResize(sz.cols, sz.rows));
          }

          const startSseFallback = () => {
            if (st.es || !tuiSessions.has(st.key)) return;
            const es = new EventSource('/api/terminal/pty/stream?session_id=' + encodeURIComponent(sid));
            st.es = es;
            es.onmessage = (ev) => {
              try {
                const msg = JSON.parse(ev.data);
                if (msg.b64 && term) {
                  const bin = atob(msg.b64);
                  const arr = new Uint8Array(bin.length);
                  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
                  term.write(arr);
                }
              } catch (e) {}
            };
            es.addEventListener('close', () => { es.close(); syncTuiSpace(true, st); if (tuiState === st) setPill('TUI Exited'); });
          };

          if (typeof WebSocket === 'function') {
            const proto = location.protocol === 'https:' ? 'wss://' : 'ws://';
            const ws = new WebSocket(proto + location.host + '/api/terminal/pty/ws?session_id=' + encodeURIComponent(sid));
            ws.binaryType = 'arraybuffer';
            st.ws = ws;
            let opened = false;
            ws.onopen = () => { opened = true; if (fit) { try { fit.fit(); sendResize(term.cols, term.rows); } catch (e) {} } };
            ws.onmessage = (ev) => {
              if (!term) return;
              if (ev.data instanceof ArrayBuffer) term.write(new Uint8Array(ev.data));
              else term.write(String(ev.data));
            };
            ws.onerror = () => { if (!opened) { try { ws.close(); } catch (e) {} startSseFallback(); } };
            ws.onclose = () => { if (!opened) startSseFallback(); else syncTuiSpace(true); };
          } else {
            startSseFallback();
          }

          if (fit && typeof ResizeObserver === 'function') {
            st.ro = new ResizeObserver(() => {
              if (el.classList.contains('is-tui') && tuiState === st) {
                try { fit.fit(); } catch (e) {}
              }
            });
            st.ro.observe(tuiHost);
          }
          st.syncTimer = setInterval(() => syncTuiSpace(true, st), 4000);
          return st;
        }

        function clear() {
          log.innerHTML = '';
          togglePalette(false);
          updateHint('');
          activeTab = 'ask';
          updateView();
          if (!el.classList.contains('is-tui')) setPill(idlePill());
        }
        function note(html) {
          if (el.classList.contains('is-tui')) showCommandShell();
          activeTab = 'ask';
          const d = document.createElement('div');
          d.className = 'tcsh-note';
          d.innerHTML = html;
          log.appendChild(d);
          updateView();
          toBottom();
        }

        async function exec(line) {
          line = String(line == null ? '' : line).trim();
          if (!line) return { ok: true, text: '' };
          history.push(line);
          hIdx = history.length;
          refreshPrompt();
          if (line === 'clear') { clear(); return { ok: true, text: '' }; }
          const parts = line.split(/\s+/);
          const v = (parts[0] || '').toLowerCase();
          const hasArg = parts.length > 1;
          const isTuiLaunch = v === 'tui' || (['claude', 'claude-code', 'opencode', 'dsx', 'codex', 'goose', 'gemini', 'bash', 'sh', 'zsh'].includes(v) && !hasArg);
          if (el.classList.contains('is-tui') && !isTuiLaunch) showCommandShell();
          activeTab = 'ask';

          const entry = document.createElement('div');
          entry.className = 'tcsh-entry';
          const head = document.createElement('div');
          head.className = 'tcsh-entry-head';
          const cmdLine = document.createElement('div');
          cmdLine.className = 'tcsh-cmd';
          cmdLine.innerHTML = '<span class="tcsh-ps">' + termEsc(termPrompt()) + '</span> ' + termEsc(line);
          const acts = document.createElement('div');
          acts.className = 'tcsh-entry-acts';
          const copyBtn = document.createElement('button');
          copyBtn.type = 'button';
          copyBtn.className = 'tcsh-entry-btn';
          copyBtn.setAttribute('data-act', 'copy');
          copyBtn.textContent = 'Copy';
          const rerunBtn = document.createElement('button');
          rerunBtn.type = 'button';
          rerunBtn.className = 'tcsh-entry-btn';
          rerunBtn.setAttribute('data-act', 'rerun');
          rerunBtn.textContent = 'Re-run';
          acts.appendChild(copyBtn);
          acts.appendChild(rerunBtn);
          head.appendChild(cmdLine);
          head.appendChild(acts);
          const out = document.createElement('pre');
          out.className = 'tcsh-out';
          entry.appendChild(head);
          entry.appendChild(out);
          log.appendChild(entry);
          updateView();

          copyBtn.addEventListener('click', () => {
            const txt = out.textContent || '';
            if (typeof copyToClipboard === 'function') {
              copyToClipboard(txt, copyBtn);
            } else if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
              navigator.clipboard.writeText(txt).catch(() => {});
            }
            copyBtn.textContent = 'Copied';
            setTimeout(() => { copyBtn.textContent = 'Copy'; }, 1200);
          });
          rerunBtn.addEventListener('click', () => { exec(line); });

          setPill('Running');
          toBottom();
          const o = Object.assign({}, opts, {
            model: selectedModelId || (opts && opts.model) || '',
            progress: (t) => { out.textContent = t; toBottom(); },
            openTui: (appId) => openTui(appId),
          });
          const r = await termInterpret(line, o);
          if (r.clear) { clear(); return { ok: true, text: '' }; }
          out.textContent = r.text;
          out.classList.toggle('tcsh-err', !r.ok);
          if (r.html) {
            const n = document.createElement('div');
            n.className = 'tcsh-note';
            n.innerHTML = r.html;
            entry.appendChild(n);
          }
          if (!el.classList.contains('is-tui')) setPill(idlePill());
          toBottom();
          return { ok: !!r.ok, text: String(r.text), html: r.html || '', files_mutated: r.files_mutated || [] };
        }

        function submit() {
          const v = input.value;
          input.value = '';
          togglePalette(false);
          updateHint('');
          return exec(v);
        }

        el.querySelector('form').addEventListener('submit', (ev) => { ev.preventDefault(); submit(); });
        if (clearBtn) clearBtn.addEventListener('click', clear);
        if (resetLink) resetLink.addEventListener('click', clear);
        if (slashBtn) slashBtn.addEventListener('click', () => togglePalette());
        tabBtns.forEach((btn) => btn.addEventListener('click', () => {
          switchTab(btn.getAttribute('data-tab'));
        }));
        if (isSeamless && typeof document !== 'undefined' && typeof document.getElementById === 'function') {
          const tabsSlot = document.getElementById('termTopTabsSlot');
          const modelSlot = document.getElementById('termTopModelSlot');
          const tuiSlot = document.getElementById('termTopTuiSlot');
          const rightSlot = document.getElementById('termTopRightSlot');
          if (tabsSlot && tabsWrap) { tabsSlot.innerHTML = ''; tabsSlot.appendChild(tabsWrap); }
          if (modelSlot && modelWrap) { modelSlot.innerHTML = ''; modelSlot.appendChild(modelWrap); }
          if (tuiSlot) {
            tuiSlot.innerHTML = '';
            if (syncBtn) tuiSlot.appendChild(syncBtn);
            if (shellBtn) tuiSlot.appendChild(shellBtn);
            if (stopBtn) tuiSlot.appendChild(stopBtn);
          }
          if (rightSlot) {
            rightSlot.innerHTML = '';
            if (clearBtn) rightSlot.appendChild(clearBtn);
            if (pill) rightSlot.appendChild(pill);
          }
        }
        el.querySelectorAll('[data-starter]').forEach((card) => card.addEventListener('click', () => {
          const kind = card.getAttribute('data-starter');
          if (kind === 'create') prefillInput('/image ', 'Describe what you want to create — e.g. architectural concrete pavilion in morning mist');
          else if (kind === 'files') exec('tree');
          else if (kind === 'agents') switchTab('agents');
          else if (kind === 'system') exec('status');
        }));
        el.querySelectorAll('[data-cmd]').forEach((item) => item.addEventListener('click', () => {
          const cmd = item.getAttribute('data-cmd') || '';
          const autoRun = item.getAttribute('data-autorun') === '1';
          togglePalette(false);
          if (autoRun) exec(cmd);
          else prefillInput(cmd);
        }));
        el.querySelectorAll('[data-tui]').forEach(btn => btn.addEventListener('click', () => {
          openTui(btn.getAttribute('data-tui')).catch(() => {});
        }));
        function setModelProvFilter(prov) {
          modelProvFilter = prov || 'all';
          allModelProvBtns.forEach((b) => b.classList.toggle('is-active', (b.getAttribute('data-mprov') || 'all') === modelProvFilter));
          renderModelOptions();
        }
        function commitToolbarModelSelection(nextId) {
          setSelectedModel(nextId);
          toggleModelPopover(false);
          if (el.classList.contains('is-tui') && ((tuiState && tuiState.sid) || tuiPendingLaunch)) {
            const targetApp = (tuiState && (tuiState.requestedApp || tuiState.app)) || (tuiPendingLaunch && tuiPendingLaunch.app);
            if (targetApp) {
              if (tuiState && tuiState.sid) {
                syncTuiSpace(true).then(() => openTui(targetApp, { forceRestart: true })).catch(() => {});
              } else {
                openTui(targetApp, { forceRestart: true }).catch(() => {});
              }
            }
          }
        }
        allModelProvBtns.forEach((btn) => btn.addEventListener('click', () => {
          setModelProvFilter(btn.getAttribute('data-mprov') || 'all');
        }));
        if (modelSearch) {
          modelSearch.addEventListener('input', () => {
            modelSearchQuery = modelSearch.value;
            if (tbModelSearch && tbModelSearch.value !== modelSearchQuery) tbModelSearch.value = modelSearchQuery;
            renderModelOptions();
          });
          modelSearch.addEventListener('keydown', (ev) => { ev.stopPropagation(); });
        }
        if (modelSelect) {
          modelSelect.addEventListener('change', () => setSelectedModel(modelSelect.value));
          modelSelect.addEventListener('keydown', (ev) => { ev.stopPropagation(); });
        }
        if (modelBtn) {
          modelBtn.addEventListener('click', (ev) => {
            ev.stopPropagation();
            toggleModelPopover();
          });
        }
        if (modelReset) {
          modelReset.addEventListener('click', () => {
            commitToolbarModelSelection('');
            restorePopoverFocus();
          });
        }
        if (tbModelSearch) {
          tbModelSearch.addEventListener('input', () => {
            modelSearchQuery = tbModelSearch.value;
            if (modelSearch && modelSearch.value !== modelSearchQuery) modelSearch.value = modelSearchQuery;
            renderModelOptions();
          });
          tbModelSearch.addEventListener('keydown', (ev) => {
            if (ev.key === 'Escape') {
              ev.preventDefault();
              toggleModelPopover(false);
              restorePopoverFocus();
            } else if (ev.key === 'ArrowDown' && tbModelSelect && typeof tbModelSelect.focus === 'function') {
              ev.preventDefault();
              tbModelSelect.focus();
            }
            ev.stopPropagation();
          });
        }
        if (tbModelSelect) {
          const navKeys = new Set(['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End']);
          tbModelSelect.addEventListener('keydown', (ev) => {
            if (ev.key === 'Escape') {
              ev.preventDefault();
              tbNavPending = false;
              toggleModelPopover(false);
              restorePopoverFocus();
            } else if (ev.key === 'Enter') {
              ev.preventDefault();
              tbNavPending = false;
              commitToolbarModelSelection(tbModelSelect.value);
              restorePopoverFocus();
            } else if (navKeys.has(ev.key)) {
              tbNavPending = true;
            }
            ev.stopPropagation();
          });
          tbModelSelect.addEventListener('keyup', (ev) => {
            if (navKeys.has(ev.key)) tbNavPending = false;
          });
          tbModelSelect.addEventListener('mousedown', () => { tbNavPending = false; });
          tbModelSelect.addEventListener('blur', () => { tbNavPending = false; });
          tbModelSelect.addEventListener('change', () => {
            const wasKeyNav = tbNavPending;
            tbNavPending = false;
            if (wasKeyNav) {
              setSelectedModel(tbModelSelect.value);
              return;
            }
            commitToolbarModelSelection(tbModelSelect.value);
          });
          tbModelSelect.addEventListener('click', (ev) => {
            if (tbNavPending) return;
            if (!modelPopover || !modelPopover.classList.contains('is-open')) return;
            if (!ev || !ev.target || !ev.target.tagName || ev.target.tagName.toUpperCase() !== 'OPTION') return;
            commitToolbarModelSelection(tbModelSelect.value);
          });
        }
        if (syncBtn) syncBtn.addEventListener('click', () => syncTuiSpace(false));
        if (shellBtn) shellBtn.addEventListener('click', showCommandShell);
        if (stopBtn) stopBtn.addEventListener('click', () => stopTui());
        scroll.addEventListener('click', (ev) => {
          if (activeTab !== 'ask') return;
          if (ev.target && ev.target.closest && ev.target.closest('button, a, input, select, option, textarea, label, [data-role="modelbar"], [data-role="agents"]')) return;
          if (!window.getSelection || window.getSelection().isCollapsed) input.focus();
        });
        input.addEventListener('input', () => {
          const trimmed = input.value.trim().toLowerCase();
          if (trimmed === '/') togglePalette(true);
          else if (!trimmed.startsWith('/')) togglePalette(false);
          updateHint(input.value);
        });
        input.addEventListener('keydown', (ev) => {
          if (ev.key === 'Escape' && palette && palette.classList.contains('is-open')) {
            ev.preventDefault();
            togglePalette(false);
          }
          else if (ev.key === 'ArrowUp') { if (hIdx > 0) { hIdx--; input.value = history[hIdx]; } ev.preventDefault(); }
          else if (ev.key === 'ArrowDown') { if (hIdx < history.length - 1) { hIdx++; input.value = history[hIdx]; } else { hIdx = history.length; input.value = ''; } ev.preventDefault(); }
          else if (ev.key === 'l' && ev.ctrlKey) { ev.preventDefault(); clear(); }
          ev.stopPropagation();
        });
        const onDocClick = (ev) => {
          if (composer && typeof composer.contains === 'function' && !composer.contains(ev.target)) {
            togglePalette(false);
          }
          if (modelWrap && typeof modelWrap.contains === 'function' && !modelWrap.contains(ev.target)) {
            toggleModelPopover(false);
          }
        };
        const onEscapeKey = (ev) => {
          if (ev.key !== 'Escape') return;
          if (modelPopover && modelPopover.classList.contains('is-open')) {
            ev.preventDefault();
            ev.stopPropagation();
            toggleModelPopover(false);
            restorePopoverFocus();
            return;
          }
          if (palette && palette.classList.contains('is-open')) {
            ev.preventDefault();
            ev.stopPropagation();
            togglePalette(false);
            input.focus();
          }
        };
        if (typeof el.addEventListener === 'function') {
          el.addEventListener('keydown', onEscapeKey);
        }
        if (typeof document.addEventListener === 'function') {
          document.addEventListener('click', onDocClick);
          document.addEventListener('keydown', onEscapeKey);
        }

        refreshPrompt();
        updateView();
        updateModelButton();
        loadHarnessModels();
        const inst = {
          el,
          history,
          exec,
          submit,
          clear,
          note,
          switchTab,
          togglePalette,
          toggleModelPopover,
          getModel: () => selectedModelId,
          setModel: (id) => setSelectedModel(id),
          prefill: prefillInput,
          openTui,
          stopTui,
          syncTuiSpace,
          showCommandShell,
          focus: () => (el.classList.contains('is-tui') && tuiState && tuiState.term ? tuiState.term.focus() : input.focus()),
          refreshPrompt,
          destroy() {
            if (typeof el.removeEventListener === 'function') {
              el.removeEventListener('keydown', onEscapeKey);
            }
            if (typeof document.removeEventListener === 'function') {
              document.removeEventListener('click', onDocClick);
              document.removeEventListener('keydown', onEscapeKey);
            }
            if (isSeamless && modelWrap && modelWrap.parentNode && typeof modelWrap.parentNode.removeChild === 'function') {
              modelWrap.parentNode.removeChild(modelWrap);
            }
            tuiLaunchSeq++;
            tuiPendingLaunch = null;
            Array.from(tuiSessions.values()).forEach((s) => { _stopTuiSession(s, false); });
            const i = instances.indexOf(inst); if (i >= 0) instances.splice(i, 1);
            el.__tcShell = null; el.innerHTML = '';
          }
        };
        el.__tcShell = inst;
        instances.push(inst);
        return inst;
      }

      return { version: 1, run, mount, instances };
    })();

    // Legacy names: thin wrappers over the Terminal window's shell instance.
    function _tcTerminalShell() {
      const host = document.getElementById('termShellMount');
      return (host && host.__tcShell) || window.TinCanShell.instances[0] || null;
    }
    function execAeonikShellCommand(presetCmd) {
      const inst = _tcTerminalShell();
      if (!inst) return window.TinCanShell.run(presetCmd || '');
      return presetCmd ? inst.exec(presetCmd) : inst.submit();
    }
    function clearAeonikShell() { const inst = _tcTerminalShell(); if (inst) inst.clear(); }

    // Terminal window header + status bar (cwd, merkle, scope, drive). The files live in Space now.
    function termTickClock() {
      const el = document.getElementById('aeonikHeaderClock');
      if (el) el.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      window.TinCanShell.instances.forEach(i => i.refreshPrompt());
    }
    setInterval(termTickClock, 15000);

    async function refreshTerminalSpace() {
      termTickClock();
      const set = (id, v, title) => {
        const el = document.getElementById(id);
        if (!el) return;
        el.textContent = v;
        if (title !== undefined) el.title = title;
      };
      try {
        const s = await termFetchSummary();
        const owner = termOwner();
        const scope = termScope();
        set('aeonikHeaderCwd', '~/space · ' + owner);
        set('aeonikStatusCwd', (owner && owner !== 'default' && owner !== 'default_user') ? ('My Space · ' + owner) : 'My Space', '~/space · ' + owner);
        set('termStatusScope', scope === 'user' ? 'Personal' : (scope.charAt(0).toUpperCase() + scope.slice(1)), scope + ' scope');
        set('aeonikGitBranch', '✓ Synced', 'Merkle root: ' + String(s.merkle_root || '–').slice(0, 10));
      } catch (e) {
        const msg = e && e.message ? e.message : String(e || 'unavailable');
        set('aeonikStatusCwd', 'Space Offline', 'space unavailable: ' + msg);
        set('aeonikGitBranch', 'Sync Offline', msg);
      }
      await termFetchDrive();
      set(
        'termStatusDrive',
        termDrive.available ? ('Drive: Connected (' + (((termDrive.mirror && termDrive.mirror.places) || []).length) + ' places)') : 'Drive: Off',
        termDrive.available ? ('Mirroring ' + (termDrive.mirror ? termDrive.mirror.root : 'drive')) : 'Click Tools → Drive Mirror or run locally to connect folders'
      );
    }
    window.addEventListener('tincan:space-changed', () => {
      refreshTerminalSpace();
      if (typeof refreshAgentSpace === 'function') refreshAgentSpace('background');
    });

    // Auto-mount every container marked data-tc-shell-mount, then wire install cards to them.
    function tcInitShells() {
      document.querySelectorAll('[data-tc-shell-mount]').forEach(el => {
        window.TinCanShell.mount(el, { title: el.getAttribute('data-shell-title') || 'Shell' });
      });
      if (window.TinCanInstallCard) window.TinCanInstallCard.init();
    }
    tcInitShells();
    window.addEventListener('load', () => { setTimeout(refreshTerminalSpace, 2600); });
"""


def apply_shell_component(html: str) -> str:
    """Fill the shell script and CSS slots (idempotent)."""
    return html.replace(SHELL_JS_SLOT, SHELL_JS).replace(SHELL_CSS_SLOT, SHELL_CSS)
