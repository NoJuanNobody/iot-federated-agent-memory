# Getting Started with Zen Shell & ⌘K App Grid

> Target Window: `win-ai-home`

Welcome to **TinCan Mesh OS** — a local-first, zero-account, multiplayer operating environment built on the **Aeonik Celadon & Ink** design language (`#ecf1e6` celadon paper, `#111111` ink hairlines, Inter & JetBrains Mono typography, plus a full monochrome Dark Mode).

## 1. Zen Startup Shell

When you open TinCan Mesh OS at `/`, the desktop boots in **Zen Shell** mode:

- The background plays the relay's ambient Relay TV clip feed without cluttering the screen with open windows.
- Every application, creative studio, and diagnostic panel stays tucked behind a single launcher mark or the global **`⌘K` / `Ctrl+K`** shortcut.
- Direct single-window routes (such as `/ai`, `/workstation`, `/browser`, `/localhost`, `/docs`, `/artcraft`) bypass Zen boot and open their target window immediately.
- Append `?classic=1` to the URL if you prefer the classic multi-window HUD and dock on startup.

## 2. Apple-Style `⌘K` App Grid

Press **`⌘K`** (macOS) or **`Ctrl+K`** (Windows/Linux) from anywhere in TinCan Mesh OS to open the **App Grid & Command Palette**:

1. **Instant App Grid:** Browse first-class TinCan OS windows (AI Hub, Node Studio, Workstation, Localhost, Browser, Docs & Tutorials, Performance Graph, Token Vault, Relay TV, Talk) alongside all **15 ArtCraft WASM creative apps**, each rendered with crisp ArtCraft logos.
2. **Fuzzy Search & Direct Launch:** Start typing an app name (e.g. `node`, `figcraft`, `perf`, `docs`) and press `Enter` to focus or open that window.
3. **Slash Commands & Actions:** Run quick workspace commands, toggle theme, or jump straight to a `.space` file or live tutorial track.

## 3. Dark & Light Mode Toggle

Every TinCan window titlebar includes a **`☾ Dark` / `☀ Light`** toggle (`window.TinCanTheme.toggle()`):

- **Light Mode (Aeonik Celadon & Ink):** `#ecf1e6` celadon paper, `#f4f8f0` cards, `#111111` ink borders and typography.
- **Dark Mode (Monochrome Ink):** `#0e0e0e` canvas, `#141414` panels, `#f5f5f5` high-contrast foreground text.
- Your preference persists automatically in `localStorage` across sessions and pop-out windows.

## 4. Joining the Peer Mesh

TinCan uses **zero-account Ed25519 / X25519 cryptographic identities** (plus optional WebAuthn Passkeys):

```bash
# Inspect your local tc: identity
tincan whoami

# Connect to a peer or relay mesh
tincan add-contact <name> <tc:address>
tincan status

# Launch the local Mesh OS desktop & blind relay
tincan start
```

Once connected, live peer presence, multiplayer cursors, shared `.space` vaults, and WebRTC calls activate automatically with end-to-end encryption.
