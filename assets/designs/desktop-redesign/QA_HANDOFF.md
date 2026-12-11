# TinCan UI QA handoff (for a coding agent)

**Repo:** NoJuanNobody/iot-federated-agent-memory, main @ f5fb558. Target look: Light · Celadon / Dark · Monochrome B&W, both from `iot_federated_agent_memory/window_chrome.py`. Use the mockups in this folder (DR_*.png) and SPEC.md as reference. DESIGN.md (ink & paper / persimmon) is stale, so don't follow it.

**Sources:**
- Earlier Designbot QA of commit 5df5941.
- Tony's dark-mode screenshots, as described by the parent agent. This worker could not open those files (private), so items tagged **[screens]** need a confirmation pass against the screenshots.

**Global rules for every fix:**
- Use the `--tc-*` tokens only.
- No color accent: primary = ink pill (light) / white pill (dark).
- Every window goes through `render_titlebar` (`window_chrome.py:56`).
- Radii come from `RADIUS` / `--tc-r-*`.
- Terminal surfaces stay #000 with a 1.5px #fff border.
- Add or extend tests in `tests/` (the `celadonize`/legacy-palette checks) so regressions fail CI.

## HIGH

| # | Issue | Where | Fix direction |
|---|---|---|---|
| H1 | Space (Workstation) and Quests have console bodies that don't match their outer frame: dark bodies inside light/mint frames. | `mesh_os_ui.py:2522` (win-agentspace), `:1519` (win-quests); `workstation_ui.py` dark overrides ~1096 | Re-skin bodies on `--tc-bg/--tc-card/--tc-paper`. Only actual terminal panes (`.tcsh`, `tc-term-body`) stay #000. Remove hardcoded slate/neon classes so `celadonize_classes` and the dark block apply. |
| H2 | Off-system colors: Arena and Board use neon/gold/indigo/cyan, and Board's AI suggestions use green #107a47. The egui desktop app uses gold. | `arena_duel_ui.py`, `mesh_os_ui.py:2089–2200` (`#107a47`), dock buttons `mesh_os_ui.py:3077–3110` (indigo/emerald/cyan), `tincan-desktop/src/main.rs` | Replace these with ink/white + gray tokens. Run `legacy_palette_leftovers()` (window_chrome.py ~320) over the whole served HTML and fail the test on any hit. Remove `#107a47`. |
| H3 | Window header controls are inconsistent: some windows use `render_titlebar` (☾ Dark, + New, ↗ Pop Out, □, ✕), while Terminal's `tc-term-top` row, AI Hub and Node Studio have their own buttons. **[screens]** Context Palace / Board show different header styles. | `window_chrome.py:56–90`; `mesh_os_ui.py:1131–1135` (terminal top), `:3069` (AI Hub title), `node_studio_ui.py:9739`, `copilot_ui.py:3028` | One titlebar for every window: title + mono badge + meta, then the same control set in the same order. Move per-window extras (theme toggle, New) into a single overflow or the window's toolbar. |
| H4 | **[screens]** Top bars are inconsistent between windows: some have the route-pill row (tools ⌘K, /terminal, /ai, /copilot…) and others (Context Palace, Board) have their own header. | `#meshOsHud` (`mesh_os_ui.py` ~950–1075), single-window routes via `zen_shell.py:24`, `tc-single` CSS `window_chrome.py:474` | Make one shared top-bar component (ring logo, route pills, theme pill, VAULT pill, status) and render it identically on every route and popout, or hide it identically in `tc-embed`. |
| H5 | Aleploi voice overlay (the feed clip / "Tap for sound" frame) won't close. | `zen_shell.py:342` (`#zenFrame`), `:547–548` (fallback clip) | Add a visible close control and Esc handling. Make sure that opening any window or the launcher dismisses the overlay and returns focus. Add a test. |
| H6 | **[screens]** Arena vote modal overlaps content and other windows. It's fixed at bottom-right with z-index 220. | `arena_duel_ui.py:215–221` | Anchor it inside the Arena window (sticky footer or inline panel), not `position:fixed` on the page. Keep z-index below menus and the command bar, and add a close button styled like the shared controls. |

## MEDIUM

| # | Issue | Where | Fix direction |
|---|---|---|---|
| M1 | The Ranger splitter selects text while you drag it. | `mesh_os_ui.py:2552, 2704, 11045` (`#rangerSplitter`) | Add `user-select:none` on the handle, and add `body.dragging{user-select:none;cursor:col-resize}` during drag. Use pointer capture. |
| M2 | The model picker lists duplicate entries. | Arena model selects (`arena_duel_ui.py`), `model_prefs.py:70` normalize | De-dupe by model id when building the options, group by provider, and add a test that the option ids are unique. |
| M3 | The Model B field is clipped. | Arena Brain B column (`arena_duel_ui.py`, brain-b at :31) | Use `min-width:0` on grid children and full-width selects with ellipsis, and wrap long ids. Check at 560px window width. |
| M4 | There's no single radius scale: cards, inputs and windows mix values. | `window_chrome.py:39, 342, 366–370` | Adopt xs4/sm8/md12/lg16/pill and pick the window radius (14 or 16). Remove arbitrary `rounded-[..]` classes. |
| M5 | **[screens]** Text truncates and overflows in titlebars, badges and pills. Long titles like "Node Studio · Prompt Island, Timeline & Filter Graph" and "TinCan AI · Terminal Home & AI Command Hub" push the controls. | `mesh_os_ui.py:3069, 11448`; `.tc-titlebar__title` | Use short titles (put the detail in the badge or meta), `text-overflow:ellipsis` with `min-width:0`, and never let controls wrap. |
| M6 | **[screens]** Node Studio nodes overlap and connector lines cross over node bodies. | `node_studio_ui.py` (layout / auto-placement), `node_studio_engine.py` | Run collision avoidance on placement, route edges behind nodes (z-order), and add a snap grid. Re-check the "parent-anchored placement" from 46d3e88. |
| M7 | **[screens]** Brain A/B terminals show large empty black space. | `arena_duel_ui.py` brain panes | Size the panes to their content with a sensible min-height, show an empty state ("Run Arena to see output"), and avoid fixed tall black boxes. |
| M8 | Terminal styling is inconsistent: some terminal surfaces lack the 1.5px white border or the gray dots, or use the light celadon body (`bg-[#ecf1e6]` on `tc-term-body`). | `mesh_os_ui.py:1131`, `window_chrome.py:487–515` | Build one terminal component (#000 body, 1.5px #fff border, 12px radius, gray dots row) and use it for Terminal, AI Hub, `#zenOut` and the Arena brains. |
| M9 | The notification / broadcast pill is untested, because no admin broadcast was active during the earlier QA. | Moderate (`mesh_os_ui.py:1757`) | Add a fixture broadcast and a visual test in both themes. |
| M10 | Theme default doesn't match the brief: with no saved value, the code returns 'dark' and never reads `prefers-color-scheme`. | `window_chrome.py:652–661` | Add a "system" option that follows `matchMedia('(prefers-color-scheme: dark)')`. The desktop shell sets `tincan_theme`. |
| M11 | The ⌘K launcher's 14 windows don't match the dock: Browser, Localhost, Comms, Call and Admin Treasury aren't in ⌘K. | `zen_shell.py:414–427` vs `mesh_os_ui.py:3077–3130` | Use one window registry for the launcher, dock, Window menu and slash commands. |
| M12 | The egui desktop app has hardcoded paths and only knows the Railway relay. | `tincan-desktop/src/main.rs:9, 10, 422, 428, 757` | Resolve `tincan` from PATH, use the local node first with Railway as fallback (AI-246/247), and replace the gold look with Monochrome. |

## Acceptance
- With both `?theme=light` and `?theme=dark`, every window in SPEC.md's list renders with the same titlebar, the same controls, token-only colors and no legacy palette hits.
- Screenshots at 1440×900 and 900px width show no clipped text or controls.
- Splitter drags don't select text, and the vote modal stays inside Arena.
- The Aleploi overlay closes with Esc and with its close button.
