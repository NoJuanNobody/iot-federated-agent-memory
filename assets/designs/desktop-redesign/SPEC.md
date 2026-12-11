# TinCan Desktop redesign: spec (mockups)

Source: `origin/main` @ **f5fb558** (read-only worktree at `./src`). Tony's local unpushed branches may hold a newer design; these mockups reflect main only. Every screen uses example data. None of the names shown are real users.

## Renders (2×, 1440 wide)
| File | What |
|---|---|
| DR_overview_sheet.png | All screens, token pairs, type, shell rules |
| DR_01_home_light.png / DR_01_home_dark.png | Desktop home: menu bar + route pills (View › Appearance open), feed clip, ⌘K prompt, node/approval/contacts rail, recent rail, dock, footer status |
| DR_02_command_bar_light.png / _dark.png | ⌘K open with "ar": grouped Windows / Commands (Appearance toggle) / People / Actions, slash-route pills, inline terminal |
| DR_03_windows_light.png / _dark.png | Board, Arena, Terminal, Network tiled 2×2 in the one shared frame |
| DR_04_all_windows.png | All 14 launcher windows in the shared frame (dark) + light strip + 5 Window-menu-only windows |
| DR_05_theme_compare.png | Light/dark pair: home + command bar |
Sources: `html/*.html`, generators `gen.py`, `gen2.py`, `render.sh` (headless Chrome). v1 (ink & paper) generator kept as `gen_v1_inkpaper.py` for reference only.

**Caveat:** the reference screenshots Tony shared could not be opened by this worker (private attachments). The v2 dark look follows the written description plus the `window_chrome.py` tokens, so check it against the screenshots.

## Windows (⌘K launcher, `zen_shell.py` TOOLS, lines 414–427)
| # | Launcher name | Window id | Markup | Slash |
|---|---|---|---|---|
| 1 | Watch party | win-tv | mesh_os_ui.py:1172 | — |
| 2 | Talk | chat (focusChatWindow) | mesh_os_ui.py:3898 | /talk |
| 3 | Board | win-board | mesh_os_ui.py:2089 | /board |
| 4 | Workstation | win-agentspace | mesh_os_ui.py:2522 | /workstation, /space |
| 5 | AI Copilot | win-copilot | copilot_ui.py:3028 | /copilot |
| 6 | AI Hub | win-ai-home | mesh_os_ui.py:3068 | /ai, /home |
| 7 | 3D Studio | win-workstation | workstation_ui.py:3694 | /3dstudio |
| 8 | Node Studio | win-nodes | node_studio_ui.py:9739 | /nodes, /gemini-node-studio |
| 9 | Terminal | win-terminal | mesh_os_ui.py:1128 | /terminal |
| 10 | Arena | win-arena | mesh_os_ui.py:1262 | /arena |
| 11 | Network | win-network | mesh_os_ui.py:2435 | — |
| 12 | Quests | win-quests | mesh_os_ui.py:1519 | /quests |
| 13 | Tokens & Ads | win-billing | token_vault_ui.py:838 | /tokens |
| 14 | Moderate (admin) | win-moderator | mesh_os_ui.py:1757 | — |

These windows are in the classic dock (`mesh_os_ui.py:3077`) but not in ⌘K: TinCan Browser `win-browser` (browser_ui.py:665), Localhost & .space Pages `win-localhost` (localhost_ui.py:469), Encrypted Chat `win-comms` (mesh_os_ui.py:1448), Video & Voice Call `win-call` (mesh_os_ui.py:1377), Admin Treasury `win-admin-treasury` (admin_treasury_ui.py:177). The proposal puts them in both ⌘K and the Window menu.
Single-window routes: `zen_shell.py:24` (/board, /arena, /terminal, /tokens, /quests, /network, /agentspace, /3dstudio, …), plus `?window=` / popout / embed.

## Menu bar (new, native)
Today the web app has no menu bar. The HUD (`#meshOsHud`, mesh_os_ui.py ~950–1075) carries: version, admin badge, tier + XP bar, account button and token pill, Admin Mode and Mod Panel, Chat (Live), peer count, layout buttons (Tile 2×2, Split 2-column, Free drag) and One-Click Install. The proposal maps them to menus:
- **TinCan (ring logo = app menu)**: About, Check for Updates (`tincan upgrade`), Install CLI & Agent Skills, Settings, Quit
- **File**: New Window of… (⌘N, maps to `openWindowInstance`), Pop Out Window (`openPopoutWindow`), Close Window (⌘W)
- **Edit**: standard
- **View**: Command Bar ⌘K, Show Dock, Show Feed on Desktop, **Appearance › System / Light · Celadon / Dark · Monochrome B&W** (⇧⌘L toggles), Tile 2×2 / Split / Free Layout (from the HUD layout buttons), Full Screen, Zoom
- **Window**: all 14 launcher windows plus the 5 above (⌘1–⌘9 for the first nine), Minimize, Bring All to Front
- **Mesh**: Peers & Leaderboard, Pinned Contacts / Pin a Key, Approval Gate (n pending), Local Node ↔ Hosted Relay, Account & Credits, Admin Mode / Mod Panel (admin only)
- **Go**: Home feed, Recent windows, Board topics
- **Help**: ⌘K help (/help text), Docs, Report a Problem
- **Right side status**: route pills (tools ⌘K, /terminal, /ai, /copilot, /board, /arena), theme pill, VAULT credits pill, peers status pill (ink/white dot), account; footer status line (mesh, local node, relay, sync age, approvals)

## Command bar (⌘K, `zen_shell.py` 779–1100)
- One input. Placeholder: "Search, @message, > run…". Esc closes. ↑/↓ moves, Enter runs, Tab completes.
- **No prefix**: filters TOOLS by name or description, with subsequence matching at 4+ characters. Once text is typed, it adds three actions: **Send to room**, **Ask AI** (AI gateway) and **Search the board** (opens Board and runs `searchCyberspaceBoard`). Room send and AI are gated by identity.
- **/**: slash commands (`SLASH`, line 783), one per tool plus /help.
- **@**: the people roster. Tab-completes a handle; "@name msg" sends a tag to the room.
- **> or $**: runs a shell command in your space (`/api/space/exec` or `TinCanShell`). Output prints inline in `#zenOut`, which is always dark.
- Admin-only tools are hidden unless `isAdmin()`.
- **Redesign changes**: results are grouped under labels (Windows, Commands, People, Actions). The bar gains a **theme command** ("Appearance: Light/Dark", ⇧⌘L). In the desktop shell, ⌘K becomes global and also works over any focused window. Board keeps its own ⌘K when focused (current `mesh_os_ui.py:7403` behaviour) — see open questions.
- The Board unified search bar (`mesh_os_ui.py:2160`, `#topic @peer /search /thread is:verified`, sort) stays inside the Board window.

## Tokens: one system, two appearances (v2, monochrome)
Both appearances come from code: **Light · Celadon** is `window_chrome.py:30–42, 337–344` and **Dark · Monochrome B&W** is `window_chrome.py:524–600` (`html[data-theme="dark"]` / `body.tc-dark`). DESIGN.md's ink & paper with persimmon is **stale** and no longer used. Its front-matter describes a dark sumi/washi shell with Shippori Mincho and a persimmon accent, but main has already overridden that (`zen_shell.py:31–42`) and nothing in code uses it. DESIGN.md should be rewritten to describe Celadon + Monochrome.

| Role | Light · Celadon | Dark · Monochrome B&W |
|---|---|---|
| page ground | #ecf1e6 | #080808 (body) |
| window surface (`--tc-bg`) | #ecf1e6 | #0e0e0e |
| card (`--tc-card`) | #f4f8f0 | #151515 (brief says ~#141414) |
| paper / input (`--tc-paper`) | #ffffff | #1a1a1a |
| text (`--tc-ink`) | #111111 | #f5f5f5 |
| muted | #4a4a4a | #a3a3a3 |
| faint | #5c5c5c | #737373 |
| hairline (`--tc-hair`) | 1px #111111 | 1px #2e2e2e |
| soft line (`--tc-line`) | rgba(17,17,17,.22) | rgba(255,255,255,.18) |
| unfocused titlebar | #e4eadd | #0a0a0a |
| focus ring | 1px #111 + 4px 12% | 1px #fff + 4px 16% |
| accent | **none, ink #111111** | **none, white #f5f5f5** |
| primary button / active tab / selected route pill | ink pill, celadon text | white pill, black text |
| secondary button | outlined pill | outlined dark pill |
| status pill | outlined, ink dot | outlined, white dot |
| danger | #8a1c1c | #d4d4d4 (code; monochrome) |
| terminal (both) | #000 body, #f5f5f5 text, **1.5px #fff border**, gray dots, 12px radius | same |

**Decisions:**
- **Persimmon is dropped in both modes.** Light mode uses ink as its only "accent" and dark mode uses white, which matches the code.
- **No background washes or grain.** The demo clip is shown in grayscale.
- **Type:** Inter for everything, including display text at 700 with −0.02em tracking. JetBrains Mono for route pills, badges, data, the terminal and the footer status line. Section labels are small uppercase gray (10.5px, 600, 0.08em). Shippori Mincho and Zen Kaku are dropped.
- **Radius:** xs 4, sm 8, md 12 (cards, terminal), window 14, command bar 16, pill 9999. Celadon's lg is 16px, so the window radius should be settled on one of 14 or 16.
- **Top bar,** matching the web app: ring logo, native menus, route pills (`tools ⌘K`, `/terminal`, `/ai`, `/copilot`, `/board`, `/arena`, with the active one filled), a theme pill (`LIGHT · CELADON` / `DARK · MONOCHROME B&W`), a `VAULT · credits` pill, a peers status pill and the account. A footer status line below shows mesh, local node, relay, sync age and pending approvals.
- **Command bar,** styled like the web launcher: a rounded search field; rows with name, description, a slash-route pill and an action; the selected row's pill is filled. An inline black terminal block shows `>` output (`#zenOut`). The Appearance toggle is one of the rows.

**Theme mechanics** (unchanged): `TinCanTheme` (`window_chrome.py:649–725`) reads `?theme=` first, then localStorage `tincan_theme`, and with neither it currently falls back to **'dark'**. The desktop shell should follow the macOS appearance, write `tincan_theme`, and offer View › Appearance (System / Light / Dark) plus ⇧⌘L.

## Mapping to tincan-desktop (egui, `tincan-desktop/src/main.rs`, 1,756 lines)
| Native feature today | Where it lives in the redesign |
|---|---|
| Live mesh snapshot, readiness tier, peer telemetry (`refresh_mesh_data` :255, pane :905) | Menu-bar status + Network window + Mesh menu |
| Pinned TOFU contacts, add-contact, ping (:1276–1340) | Home left rail "Pinned contacts", Network window pinned/tofu chips, Mesh › Pin a Key |
| whoami / identity / Ed25519 pubkey (:1350–1440) | TinCan › Account; Network row "this device" |
| Sealed E2EE inbox/outbox + Kokoro TTS (:1474–1520) | Talk / Encrypted Chat window |
| WebRTC call (:1545) | Call window |
| Accessibility/approval gate: actions, trigger, dismiss (:1570) | Home rail "Approval gate" card (Approve/Dismiss), Mesh › Approval Gate, Terminal `tincan actions` |
| Agent REPL via OpenRouter, credits (:1604–1640, :354) | ⌘K "Ask AI", AI Hub, credits in the menu bar |
| zsh pane / subcommand runner (:1093, :530) | Terminal window (always dark) and ⌘K `>` |
Bugs to carry into tickets: hardcoded `CLI_PATH` and `-C /Users/alejandrolondono/dev/...` (:10, :422, :428, :757), and a Railway-only `RELAY_URL` (:9). The current egui look (gold/green on black, pixel "THE AI MESSIAH" title) is off-system: it uses gold, and the redesign replaces it.

## Open questions for Tony
1. **Shell tech:** should this be a Tauri (or similar) shell wrapping the Mesh OS from the local node (AI-246), with native menus and a global ⌘K? Or should we keep extending native egui? These mocks assume the Tauri wrap.
2. **Default appearance:** the code defaults to dark and the brief says light. Should we follow System by default?
3. **Window radius:** 14 or 16px (Celadon's `--tc-r-lg` is 16)?
4. **Route pills + native menus:** should both stay in the top bar, as mocked, or should the route pills move into the Window menu only?
5. **Home:** should the desktop keep the clip feed in the centre with a dock you can hide, or open to an empty desktop or the last session?
6. **⌘K inside Board:** should global ⌘K always win, with ⌘F for Board search? Today Board takes over ⌘K when it's focused (`mesh_os_ui.py:7403`).
7. Should the 5 dock-only windows (Browser, Localhost, Comms, Call, Admin Treasury) join the ⌘K list?
8. Should DESIGN.md be rewritten to describe Celadon + Monochrome? Today it documents the stale ink & paper look.
