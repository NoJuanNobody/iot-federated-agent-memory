"""TinCan Mesh OS — Zen startup shell.

Wraps MESH_OS_HTML_UI so the desktop opens calm: the relay's video collection plays as a
vertical feed behind everything, no windows are open, and every tool lives behind one mark
(or Cmd/Ctrl+K). Registration still gates every tool; it simply waits until a visitor
reaches for one instead of covering the first clip.

Injected as a post-process (`apply_zen_shell`) rather than edited into mesh_os_ui.py so
other agents can keep changing the classic UI without merge conflicts. Pop-out windows,
single-window routes (/tv, /call, /board, ...) and `?classic=1` keep the classic desktop.
"""

ZEN_HEAD = r"""
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@500;600&family=Zen+Kaku+Gothic+New:wght@400;500&display=swap" rel="stylesheet">
  <script>
    (function () {
      // /arena/ and /arena open the same window: drop the trailing slash before the shell reads the path.
      if (location.pathname.length > 1 && /\/$/.test(location.pathname)) {
        history.replaceState(null, '', location.pathname.replace(/\/+$/, '') + location.search + location.hash);
      }
      var q = new URLSearchParams(location.search);
      var singleRoutes = ['/tv', '/call', '/comms', '/chat', '/copilot', '/ai', '/home', '/arena', '/terminal', '/billing', '/tokens', '/board', '/cyberspace',
                          '/space', '/files', '/finder', '/agentspace', '/workstation', '/3dstudio', '/quests', '/rewards', '/network', '/browser', '/localhost', '/docs', '/perf', '/moderator',
                          '/artcraft', '/cadcraft', '/deckcraft', '/designcraft', '/effectcraft', '/figcraft', '/filmcraft', '/gridcraft', '/lightcraft', '/pdfcraft', '/photocraft', '/scriptcraft', '/soundcraft', '/vectorcraft', '/wordcraft'];
      if (q.get('classic') === '1' || q.get('window') || singleRoutes.indexOf(location.pathname) !== -1) return;
      document.documentElement.classList.add('zen-boot');
    })();
  </script>
  <style>
    :root {
      --zen-sumi: #ecf1e6;
      --zen-sumi-2: #e3eadb;
      --zen-washi: #111111;
      --zen-washi-2: rgba(17, 17, 17, 0.7);
      --zen-washi-3: rgba(17, 17, 17, 0.55);
      --zen-tick: rgba(17, 17, 17, 0.38);
      --zen-line: rgba(17, 17, 17, 0.22);
      --zen-kaki: #d0703f;
      --zen-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --zen-mincho: "Shippori Mincho", "Hiragino Mincho ProN", "Yu Mincho", serif;
      --zen-gothic: "Zen Kaku Gothic New", "Hiragino Sans", "Yu Gothic", system-ui, sans-serif;
    }

    html.zen-boot .mesh-window,
    html.zen-boot #meshOsHud,
    html.zen-boot #meshOsDock,
    html.zen-boot #accountSetupModal { visibility: hidden; }

    body.zen {
      background: var(--zen-sumi);
      color: var(--zen-washi);
      overflow: hidden;
      height: 100dvh;
    }
    body.zen ::selection { background: rgba(208, 112, 63, 0.45); color: var(--zen-washi); }
    body.zen #meshOsHud,
    body.zen #meshOsDock,
    body.zen #meshTopologyCanvas { display: none !important; }
    body.zen #desktopWorkspace { pointer-events: none; padding: 0; min-height: 0; }
    body.zen:not(.zen-working) #multiplayerCursorsLayer { display: none; }
    body.zen #desktopWorkspace .mesh-window { pointer-events: auto; }
    body.zen .hidden,
    body.zen .mesh-window.hidden,
    body.zen [data-zen-modal="true"].hidden { display: none !important; pointer-events: none !important; }

    /* ---------- stage: flat celadon paper with the clip framed on it ---------- */
    #zenStage { position: fixed; inset: 0; z-index: 1; overflow: hidden; background: var(--zen-sumi); }
    #zenFrame {
      position: absolute; left: 50%; top: 50%;
      --zen-ar: 0.5625;
      height: min(74dvh, calc((100vw - 2rem) / var(--zen-ar)));
      aspect-ratio: var(--zen-ar);
      transform: translate(-50%, -50%);
      border-radius: 16px;
      overflow: hidden;
      background: #111111;
      border: 1px solid var(--zen-line);
      box-shadow: 0 16px 40px rgba(0, 0, 0, 0.08);
      transition: opacity 420ms var(--zen-ease), transform 620ms var(--zen-ease), filter 900ms var(--zen-ease);
      cursor: pointer;
    }
    #zenFrame.zen-leave-up { opacity: 0; transform: translate(-50%, calc(-50% - 4%)); }
    #zenFrame.zen-leave-down { opacity: 0; transform: translate(-50%, calc(-50% + 4%)); }
    #zenFrame.zen-enter-up { opacity: 0; transform: translate(-50%, calc(-50% + 4%)); transition: none; }
    #zenFrame.zen-enter-down { opacity: 0; transform: translate(-50%, calc(-50% - 4%)); transition: none; }
    #zenVideo { width: 100%; height: 100%; object-fit: cover; display: block; }
    /* Clip tag: makes it obvious the framed video is a clip in the feed, not a dialog */
    #zenClipTag {
      position: absolute; left: 0.75rem; top: 0.75rem; z-index: 2; pointer-events: none;
      display: inline-flex; align-items: center; gap: 0.4rem; max-width: calc(100% - 1.5rem);
      padding: 0.2rem 0.65rem; border: 1px solid #111111; border-radius: 9999px; background: #ecf1e6; color: #111111;
      font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 11px; line-height: 1.4;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    /* ---------- feed chrome ---------- */
    .zen-chrome { position: fixed; z-index: 30; transition: opacity 600ms var(--zen-ease), transform 600ms var(--zen-ease); }
    body.zen-working .zen-chrome.zen-feed-only,
    body.zen-launcher .zen-chrome.zen-feed-only { opacity: 0; pointer-events: none; transform: translateY(6px); }
    body.zen-working #zenFrame { opacity: 0.32; filter: blur(6px) saturate(0.6); }
    body.zen-launcher #zenFrame { filter: blur(10px) saturate(0.6); opacity: 0.35; transform: translate(-50%, -50%) scale(0.97); }

    .zen-btn {
      appearance: none; background: none; border: 0; color: inherit; cursor: pointer;
      font: inherit; padding: 0; -webkit-tap-highlight-color: transparent;
    }
    .zen-btn:focus-visible, #zenLauncher button:focus-visible {
      outline: 1px solid var(--zen-washi); outline-offset: 4px; border-radius: 6px;
    }

    #zenMark {
      z-index: 70;
      top: max(1.25rem, env(safe-area-inset-top)); left: 1.5rem;
      display: flex; align-items: center; gap: 0.7rem;
      font-family: var(--zen-mincho); font-weight: 600; font-size: 1.05rem; letter-spacing: 0.02em;
      color: var(--zen-washi);
    }
    #zenMark svg { width: 30px; height: 30px; transition: transform 900ms var(--zen-ease); }
    #zenMark:hover svg { transform: rotate(-24deg); }
    #zenMark .zen-hint {
      display: none;
      font-family: var(--zen-gothic); font-weight: 400; font-size: 0.72rem; letter-spacing: 0.04em;
      color: #4a4a4a; margin-left: 0.15rem;
      opacity: 0; transform: translateX(-4px); transition: opacity 400ms var(--zen-ease), transform 400ms var(--zen-ease);
    }
    #zenMark:hover .zen-hint, #zenMark:focus-visible .zen-hint { opacity: 1; transform: none; }

    #zenCaption {
      left: 1.5rem; bottom: max(1.5rem, env(safe-area-inset-bottom));
      max-width: min(26ch, 26vw);
    }
    #zenCaption .zen-title { font-family: var(--zen-mincho); font-weight: 500; font-size: 1.12rem; line-height: 1.35; text-wrap: balance; }
    #zenCaption .zen-meta { margin-top: 0.4rem; font-family: var(--zen-gothic); font-size: 0.8rem; color: #4a4a4a; letter-spacing: 0.02em; }
    @media (max-width: 1180px) {
      body.zen-dock-open:not(.zen-working):not(.zen-launcher) #zenCaption {
        transform: translateY(-84px);
      }
    }

    /* ---------- top-right utility controls (balances #zenMark at top-left) ---------- */
    #zenTopControls {
      position: fixed;
      top: max(1.15rem, env(safe-area-inset-top));
      right: 1.5rem;
      z-index: 45;
      display: flex;
      align-items: center;
      gap: 0.6rem;
      font-family: "JetBrains Mono", ui-monospace, monospace;
      font-size: 0.78rem;
    }
    #zenSound,
    #zenThemeToggleBtn,
    #zenJoin {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      color: #111111;
      padding: 0.45rem 0.9rem;
      border: 1px solid #111111;
      border-radius: 9999px;
      background: #ecf1e6;
      font-family: "JetBrains Mono", ui-monospace, monospace;
      font-size: 0.78rem;
      font-weight: 500;
      line-height: 1.2;
      white-space: nowrap;
      transition: background 200ms var(--zen-ease), color 200ms var(--zen-ease), border-color 200ms var(--zen-ease);
    }
    #zenSound svg { width: 16px; height: 16px; flex-shrink: 0; }
    #zenJoin { max-width: 14rem; overflow: hidden; text-overflow: ellipsis; }
    #zenSound:hover, #zenSound:focus-visible,
    #zenThemeToggleBtn:hover, #zenThemeToggleBtn:focus-visible,
    #zenJoin:hover, #zenJoin:focus-visible {
      background: #111111;
      color: #ecf1e6;
      border-color: #111111;
    }

    /* ---------- bottom-center Aeonik Celadon & Ink Apple Dock ---------- */
    #zenBottomHotzone {
      position: fixed;
      left: 0;
      right: 0;
      bottom: 0;
      height: 28px;
      z-index: 9499;
      background: transparent;
      cursor: pointer;
      pointer-events: auto;
    }
    body.zen-dock-open #zenBottomHotzone,
    body.zen-launcher #zenBottomHotzone {
      pointer-events: none;
    }

    #zenActions {
      left: 50%;
      right: auto;
      bottom: max(0.75rem, env(safe-area-inset-bottom));
      transform: translateX(-50%);
      z-index: 9500;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.35rem;
      pointer-events: none;
      overflow: visible;
    }
    body.zen-launcher #zenActions {
      opacity: 0;
      pointer-events: none;
      transform: translate(-50%, 6px);
    }

    #zenDockShell {
      position: relative;
      z-index: 9501;
      overflow: visible;
      background: rgba(244, 248, 240, 0.90);
      backdrop-filter: blur(18px) saturate(1.15);
      -webkit-backdrop-filter: blur(18px) saturate(1.15);
      border: 1.5px solid #111111;
      border-radius: 22px;
      box-shadow: 0 14px 36px rgba(17, 17, 17, 0.14);
      padding: 0.45rem 0.65rem;
      transform-origin: 50% 100%;
      will-change: transform, opacity, clip-path;
      transition: transform 460ms cubic-bezier(0.22, 1, 0.36, 1), clip-path 460ms cubic-bezier(0.22, 1, 0.36, 1), opacity 280ms ease, filter 280ms ease;
    }
    body:not(.zen-dock-open) #zenDockShell {
      opacity: 0;
      pointer-events: none;
      transform: translateY(68px) scaleX(0.18) scaleY(0.06) perspective(480px) rotateX(48deg);
      clip-path: polygon(28% 0%, 72% 0%, 54% 100%, 46% 100%);
      filter: blur(2px);
    }
    body.zen-dock-open #zenDockShell {
      opacity: 1;
      pointer-events: auto;
      transform: translateY(0) scaleX(1) scaleY(1) perspective(500px) rotateX(0deg);
      clip-path: polygon(-25% -260%, 125% -260%, 125% 140%, -25% 140%);
      filter: blur(0);
    }

    #zenQuick {
      display: flex;
      align-items: flex-end;
      gap: 0.45rem;
    }
    #zenQuick .zd-sep {
      width: 1px;
      height: 28px;
      align-self: center;
      background: rgba(17, 17, 17, 0.22);
      margin: 0 0.12rem;
      flex-shrink: 0;
    }
    #zenQuick button {
      position: relative;
      width: 44px;
      height: 44px;
      padding: 0;
      border-radius: 12px;
      background: #ffffff;
      border: 1px solid rgba(17, 17, 17, 0.18);
      color: #111111;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      --zd-scale: 1;
      --zd-lift: 0px;
      transform: translateY(var(--zd-lift)) scale(var(--zd-scale));
      transform-origin: 50% 100%;
      transition: transform 140ms cubic-bezier(0.22, 1, 0.36, 1), background 180ms var(--zen-ease), color 180ms var(--zen-ease), border-color 180ms var(--zen-ease), box-shadow 180ms var(--zen-ease);
    }
    #zenQuick button svg {
      width: 20px;
      height: 20px;
      pointer-events: none;
    }
    #zenQuick button:hover,
    #zenQuick button:focus-visible {
      background: #111111;
      color: #ecf1e6;
      border-color: #111111;
      box-shadow: 0 8px 18px rgba(17, 17, 17, 0.18);
      z-index: 4;
    }
    #zenQuick .zd-tip {
      position: absolute;
      left: 50%;
      bottom: calc(100% + 10px);
      transform: translate(-50%, 4px);
      background: #111111;
      color: #ecf1e6;
      border: 1px solid rgba(236, 230, 218, 0.35);
      font-family: "JetBrains Mono", ui-monospace, monospace;
      font-size: 11px;
      font-weight: 500;
      line-height: 1;
      padding: 0.38rem 0.65rem;
      border-radius: 9999px;
      white-space: nowrap;
      pointer-events: none;
      opacity: 0;
      box-shadow: 0 6px 16px rgba(17, 17, 17, 0.2);
      transition: opacity 150ms ease, transform 180ms var(--zen-ease);
      z-index: 6;
    }
    #zenQuick button:hover .zd-tip,
    #zenQuick button:focus-visible .zd-tip {
      opacity: 1;
      transform: translate(-50%, 0);
    }
    #zenQuick kbd {
      font: inherit;
      opacity: 0.72;
      margin-left: 0.32rem;
    }
    #zenQuick .zd-badge-dot {
      position: absolute;
      top: 4px;
      right: 4px;
      width: 7px;
      height: 7px;
      border-radius: 9999px;
      background: #d0703f;
      border: 1.5px solid #ffffff;
      pointer-events: none;
    }
    #zenQuick button:hover .zd-badge-dot,
    #zenQuick button:focus-visible .zd-badge-dot {
      border-color: #111111;
    }
    #zenQuick button.zd-active::after {
      content: "";
      position: absolute;
      left: 50%;
      bottom: -6px;
      width: 5px;
      height: 5px;
      border-radius: 9999px;
      transform: translateX(-50%);
      background: #111111;
      pointer-events: none;
    }
    html[data-theme="dark"] #zenQuick button.zd-active::after,
    body.tc-dark #zenQuick button.zd-active::after {
      background: #d0703f;
    }

    #zenDockTrigger {
      min-width: 140px;
      height: 28px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      pointer-events: auto;
      cursor: pointer;
    }
    #zenDockTrigger .zd-grabber {
      width: 48px;
      height: 5px;
      border-radius: 9999px;
      background: rgba(17, 17, 17, 0.24);
      border: 1px solid rgba(17, 17, 17, 0.45);
      transition: width 200ms var(--zen-ease), background 200ms var(--zen-ease);
    }
    #zenDockTrigger:hover .zd-grabber,
    #zenDockTrigger:focus-visible .zd-grabber {
      width: 58px;
      background: rgba(17, 17, 17, 0.65);
    }

    #zenTicks {
      right: 1.5rem; top: 50%; transform: translateY(-50%);
      display: flex; flex-direction: column; gap: 0.55rem; list-style: none; margin: 0; padding: 0;
    }
    body.zen-working #zenTicks, body.zen-launcher #zenTicks { transform: translateY(-50%); }
    #zenTicks button { display: block; width: 2px; height: 18px; background: rgba(17, 17, 17, 0.35); border-radius: 1px; transition: background 400ms, height 400ms var(--zen-ease); }
    #zenTicks button::after { content: ""; position: absolute; inset: -6px -10px; }
    #zenTicks li { position: relative; }
    #zenTicks button[aria-current="true"] { background: var(--zen-kaki); height: 30px; }


    /* ---------- launcher (Apple-Style Cmd+K App Grid & Command Bar) ---------- */
    #zenLauncher {
      position: fixed; inset: 0; z-index: 60;
      display: flex; align-items: center; justify-content: center;
      padding: 5vh max(1.5rem, 6vw);
      background: rgba(236, 241, 230, 0.94);
      backdrop-filter: blur(18px) saturate(1.1);
      -webkit-backdrop-filter: blur(18px) saturate(1.1);
      opacity: 0; visibility: hidden;
      transition: opacity 420ms var(--zen-ease), visibility 0s linear 420ms;
    }
    body.zen-launcher #zenLauncher { opacity: 1; visibility: visible; transition: opacity 420ms var(--zen-ease), visibility 0s; }
    #zenLauncher .zl-inner { width: min(56rem, 100%); max-height: 100%; display: flex; flex-direction: column; }
    #zenLauncher label { display: flex; align-items: center; gap: 0.75rem; border-bottom: 1px solid var(--zen-line); padding-bottom: 0.8rem; margin-bottom: 0.9rem; }
    #zenSearch {
      flex: 1; background: transparent; border: 0; color: var(--zen-washi); caret-color: var(--zen-kaki);
      font-family: var(--zen-gothic); font-size: 1rem; letter-spacing: 0.02em;
    }
    #zenSearch::placeholder { color: #5c5c5c; }
    #zenSearch:focus { outline: none; }
    #zenLauncher label:focus-within { border-bottom-width: 2px; border-bottom-color: var(--zen-kaki); }
    #zenLauncher kbd { font-family: var(--zen-gothic); font-size: 0.72rem; color: #4a4a4a; border: 1px solid var(--zen-line); border-radius: 5px; padding: 0.1rem 0.4rem; }
    .zl-toolbar {
      display: flex; align-items: center; justify-content: space-between; gap: 0.75rem;
      margin-bottom: 1rem; flex-wrap: wrap;
    }
    #zenCategories.zl-cats {
      display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap;
    }
    #zenCategories.zl-cats button {
      appearance: none; cursor: pointer;
      font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.72rem; font-weight: 500;
      padding: 0.34rem 0.78rem; border-radius: 9999px;
      background: rgba(255, 255, 255, 0.72); color: #2b2b2b;
      border: 1px solid rgba(17, 17, 17, 0.18);
      transition: background 180ms var(--zen-ease), color 180ms var(--zen-ease), border-color 180ms var(--zen-ease), transform 180ms var(--zen-ease);
    }
    #zenCategories.zl-cats button:hover {
      background: #ffffff; border-color: #111111; color: #111111;
    }
    #zenCategories.zl-cats button[aria-pressed="true"] {
      background: #111111; color: #ecf1e6; border-color: #111111;
    }
    #zenViewToggle.zl-view-toggle {
      appearance: none; cursor: pointer;
      display: inline-flex; align-items: center; gap: 0.38rem;
      font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.72rem; font-weight: 500;
      padding: 0.34rem 0.72rem; border-radius: 9999px;
      background: rgba(255, 255, 255, 0.72); color: #111111;
      border: 1px solid rgba(17, 17, 17, 0.22);
      transition: background 180ms var(--zen-ease), color 180ms var(--zen-ease), border-color 180ms var(--zen-ease);
    }
    #zenViewToggle.zl-view-toggle:hover {
      background: #111111; color: #ecf1e6; border-color: #111111;
    }
    #zenTools { list-style: none; margin: 0; padding: 0.25rem; overflow-y: auto; flex: 1; min-height: 0; }
    #zenTools.zl-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
      gap: 0.75rem;
      align-content: start;
    }
    #zenTools.zl-grid li { min-width: 0; }
    #zenTools.zl-grid li.zl-cmd-row,
    #zenTools.zl-grid li.zl-empty { grid-column: 1 / -1; }
    #zenTools.zl-grid button.zl-tile {
      position: relative; width: 100%; height: 100%;
      display: flex; flex-direction: column; align-items: center; justify-content: flex-start; gap: 0.5rem;
      padding: 0.75rem 0.45rem 0.65rem;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.66);
      border: 1.5px solid rgba(17, 17, 17, 0.12);
      color: var(--zen-washi);
      text-align: center; cursor: pointer;
      transition: transform 180ms var(--zen-ease), background 180ms var(--zen-ease), border-color 180ms var(--zen-ease), box-shadow 180ms var(--zen-ease);
    }
    #zenTools.zl-grid button.zl-tile::before { display: none; }
    #zenTools.zl-grid button.zl-tile:hover {
      background: rgba(255, 255, 255, 0.96);
      border-color: rgba(17, 17, 17, 0.34);
      transform: translateY(-2px);
      box-shadow: 0 10px 22px rgba(17, 17, 17, 0.08);
    }
    #zenTools.zl-grid button.zl-tile[aria-selected="true"] {
      background: #ffffff;
      border-color: #d0703f;
      box-shadow: 0 0 0 2px #d0703f, 0 10px 24px rgba(208, 112, 63, 0.22);
      transform: translateY(-2px);
    }
    #zenTools.zl-grid .zl-icon {
      width: 56px; height: 56px; border-radius: 14px; object-fit: cover; flex-shrink: 0;
      box-shadow: 0 4px 12px rgba(17, 17, 17, 0.12);
      pointer-events: none;
    }
    #zenTools.zl-grid .zl-tile .zl-name {
      font-family: var(--zen-gothic); font-weight: 500; font-size: 0.78rem; line-height: 1.25;
      letter-spacing: 0.01em; color: var(--zen-washi);
      display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
      overflow: hidden; white-space: normal; width: 100%;
    }
    #zenTools.zl-grid .zl-tile .zl-desc,
    #zenTools.zl-grid .zl-tile .zl-act { display: none; }

    /* List mode & command rows */
    #zenTools.zl-list { display: flex; flex-direction: column; gap: 0.15rem; }
    #zenTools.zl-list button.zl-tile {
      position: relative; width: 100%; text-align: left;
      display: grid; grid-template-columns: 36px minmax(0, 14rem) minmax(0, 1fr) auto; align-items: center; gap: 0.9rem;
      padding: 0.5rem 0.75rem 0.5rem 1.35rem; border-radius: 12px;
      border: 1.5px solid transparent; background: transparent;
      color: var(--zen-washi-2); cursor: pointer;
      transition: color 200ms var(--zen-ease), background 200ms var(--zen-ease), border-color 200ms var(--zen-ease);
    }
    #zenTools.zl-list button.zl-tile:hover,
    #zenTools.zl-list button.zl-tile[aria-selected="true"] {
      background: rgba(255, 255, 255, 0.85);
      border-color: #d0703f;
      color: var(--zen-washi);
    }
    #zenTools.zl-list .zl-icon {
      width: 34px; height: 34px; border-radius: 9px; object-fit: cover; flex-shrink: 0;
      box-shadow: 0 2px 6px rgba(17, 17, 17, 0.12);
    }
    #zenTools button.zl-cmd {
      position: relative; width: 100%; text-align: left;
      display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: baseline; gap: 0.35rem 1rem;
      padding: 0.55rem 0.85rem 0.55rem 1.5rem; border-radius: 12px;
      border: 1.5px solid transparent; background: transparent;
      color: var(--zen-washi-2); cursor: pointer;
      transition: color 200ms var(--zen-ease), background 200ms var(--zen-ease), border-color 200ms var(--zen-ease);
    }
    #zenTools button.zl-cmd[aria-selected="true"],
    #zenTools button.zl-cmd:hover {
      background: rgba(255, 255, 255, 0.82);
      border-color: #d0703f;
      color: var(--zen-washi);
    }
    #zenTools .zl-act { font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.68rem; font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase; color: #4a4a4a; border: 1px solid var(--zen-line); border-radius: 999px; padding: 0.1rem 0.55rem; white-space: nowrap; justify-self: end; }
    #zenTools button[aria-selected="true"] .zl-act { background: #111111; color: #ecf1e6; border-color: #111111; }
    #zenTools .zl-cmd .zl-name { font-size: clamp(1.02rem, 1.5vw, 1.25rem); }
    #zenHint { margin: 0 0 0.75rem; font-family: var(--zen-gothic); font-size: 0.8rem; color: #4a4a4a; letter-spacing: 0.02em; }
    #zenHint:empty, #zenHint[hidden] { display: none; }
    #zenStatus { margin: 0.6rem 0 0; min-height: 1.1rem; font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.74rem; color: #4a4a4a; }
    #zenOut {
      margin: 0.9rem 0 0; padding: 0.7rem 0.9rem; max-height: 30vh; overflow: auto; white-space: pre-wrap; word-break: break-word;
      font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.78rem; line-height: 1.45; color: #f5f5f5;
      border: 1.5px solid #ffffff; border-radius: 8px; background: #000000;
    }
    #zenOut[hidden] { display: none; }
    #zenTools.zl-list button::before,
    #zenTools button.zl-cmd::before {
      content: ""; position: absolute; left: 0.45rem; top: 50%; width: 7px; height: 7px; margin-top: -3.5px;
      border-radius: 50%; background: var(--zen-kaki); opacity: 0; transform: scale(0.4);
      transition: opacity 220ms var(--zen-ease), transform 320ms var(--zen-ease);
    }
    #zenTools.zl-list button[aria-selected="true"]::before,
    #zenTools button.zl-cmd[aria-selected="true"]::before { opacity: 1; transform: none; }
    #zenTools .zl-name { font-family: var(--zen-mincho); font-weight: 500; font-size: clamp(1.1rem, 1.8vw, 1.35rem); line-height: 1.2; letter-spacing: -0.015em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
    #zenTools .zl-desc { font-family: var(--zen-gothic); font-size: 0.84rem; color: #4a4a4a; line-height: 1.35; transition: color 220ms; min-width: 0; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
    #zenTools button:hover, #zenTools button[aria-selected="true"] { color: var(--zen-washi); }
    #zenTools button:hover .zl-desc, #zenTools button[aria-selected="true"] .zl-desc { color: #111111; }
    #zenTools .zl-empty { font-family: var(--zen-gothic); font-size: 0.85rem; color: #4a4a4a; padding: 0.5rem 0; }
    #zenLauncher .zl-foot { margin-top: 1.1rem; font-family: var(--zen-gothic); font-size: 0.76rem; color: #4a4a4a; letter-spacing: 0.02em; }

    /* ---------- classic windows and the identity gate, re-dressed ---------- */
    body.zen .mesh-window {
      position: fixed;
      max-width: calc(100vw - 2rem);
      max-height: calc(100dvh - 6rem);
      background: rgba(23, 21, 15, 0.9);
      border: 1px solid var(--zen-line);
      border-radius: 14px;
      box-shadow: 0 30px 80px -24px rgba(0, 0, 0, 0.8);
      backdrop-filter: blur(22px) saturate(0.85);
      z-index: 40;
    }
    body.zen .mesh-window .window-header { background: transparent; border-bottom-color: rgba(236, 230, 218, 0.08); }
    body.zen .mesh-window .window-body { overflow: auto; }
    body.zen #accountSetupModal { background: rgba(14, 13, 11, 0.62); backdrop-filter: blur(18px) saturate(0.8); }
    body.zen #accountSetupModal > div {
      background: rgba(23, 21, 15, 0.96); border: 1px solid var(--zen-line); border-radius: 16px;
      box-shadow: 0 40px 100px -30px rgba(0, 0, 0, 0.85);
      max-height: calc(100dvh - 2rem); overflow-y: auto;
    }
    #zenGateBack {
      display: block; margin: 0.5rem auto 0; padding: 0.35rem 0.5rem; color: var(--zen-washi-2);
      font-family: var(--zen-gothic); font-size: 0.9rem; letter-spacing: 0.02em;
      text-decoration: underline; text-decoration-color: rgba(236, 230, 218, 0.3); text-underline-offset: 0.3em;
      transition: color 260ms var(--zen-ease), text-decoration-color 260ms var(--zen-ease);
    }
    #zenGateBack:hover { color: var(--zen-washi); text-decoration-color: var(--zen-washi); }

    /* ---------- phones: the clip is the screen ---------- */
    @media (max-aspect-ratio: 11/16), (max-width: 560px) {
      #zenFrame { height: 100dvh; width: 100vw; aspect-ratio: auto; border-radius: 0; box-shadow: none; }
      #zenFrame::before, #zenFrame::after { content: ""; position: absolute; left: 0; right: 0; z-index: 1; pointer-events: none; }
      #zenFrame::before { top: 0; height: 9rem; background: linear-gradient(rgba(14, 13, 11, 0.82), rgba(14, 13, 11, 0)); }
      #zenFrame::after { bottom: 0; height: 15rem; background: linear-gradient(rgba(14, 13, 11, 0), rgba(14, 13, 11, 0.88)); }
      #zenClipTag { top: 4.1rem; left: 0.9rem; }
      #zenMark { left: 0.9rem; gap: 0.45rem; font-size: 0.95rem; color: #ece6da; }
      #zenMark svg { width: 24px; height: 24px; }
      #zenMark .zen-hint { display: none !important; }
      #zenMark svg path { stroke: #ece6da; }
      #zenMark svg circle { fill: #d0703f; }
      #zenTopControls { right: 0.9rem; gap: 0.32rem; }
      #zenSound, #zenThemeToggleBtn, #zenJoin { padding: 0.34rem 0.56rem; font-size: 0.7rem; }
      #zenSoundLabel { display: none; }
      #zenCaption {
        left: 1.1rem;
        right: 3.5rem;
        max-width: none;
        color: #ece6da;
        bottom: calc(max(1rem, env(safe-area-inset-bottom)) + 3.2rem);
      }
      #zenCaption .zen-meta { color: rgba(236, 230, 218, 0.78); }
      body.zen-dock-open:not(.zen-working):not(.zen-launcher) #zenCaption {
        transform: translateY(-76px);
      }
      #zenActions {
        left: 50%;
        right: auto;
        bottom: max(0.6rem, env(safe-area-inset-bottom));
      }
      #zenDockShell { padding: 0.35rem 0.45rem; border-radius: 18px; }
      #zenQuick { gap: 0.28rem; }
      #zenQuick button { width: 34px; height: 34px; border-radius: 10px; }
      #zenQuick button svg { width: 17px; height: 17px; }
      #zenQuick .zd-sep { height: 22px; margin: 0 0.05rem; }
      #zenTicks { right: 0.9rem; }
      #zenTools.zl-grid { grid-template-columns: repeat(auto-fill, minmax(84px, 1fr)); gap: 0.55rem; }
      #zenTools.zl-grid .zl-icon { width: 46px; height: 46px; border-radius: 12px; }
      #zenTools.zl-list button.zl-tile { grid-template-columns: 32px 1fr; gap: 0.5rem; padding: 0.55rem 0.6rem 0.55rem 1.35rem; }
      #zenTools.zl-list button.zl-tile .zl-desc,
      #zenTools.zl-list button.zl-tile .zl-act { display: none; }
      body.zen .mesh-window { left: 0.75rem !important; right: 0.75rem !important; width: auto !important; max-width: none; top: 4rem !important; }
    }

    @media (hover: hover) and (pointer: fine) { #zenMark .zen-hint { display: inline; } }

    @media (prefers-reduced-motion: reduce) {
      #zenFrame { animation: none; }
      #zenFrame, #zenLauncher, .zen-chrome, #zenTools button, #zenDockShell, #zenQuick button, #zenCaption { transition-duration: 1ms !important; }
    }

    /* ---------- TinCan Dark Mode (DESIGN.md Ink & Paper: Sumi / Washi / Persimmon) ---------- */
    html[data-theme="dark"],
    body.tc-dark {
      --zen-sumi: #0e0d0b;
      --zen-sumi-2: #17150f;
      --zen-washi: #ece6da;
      --zen-washi-2: rgba(236, 230, 218, 0.66);
      --zen-washi-3: rgba(236, 230, 218, 0.60);
      --zen-tick: rgba(236, 230, 218, 0.38);
      --zen-line: rgba(236, 230, 218, 0.14);
      --zen-kaki: #d0703f;
    }
    html[data-theme="dark"] body.zen,
    body.zen.tc-dark {
      background: #0e0d0b !important;
      color: #ece6da !important;
    }
    html[data-theme="dark"] #zenStage,
    body.tc-dark #zenStage { background: #0e0d0b !important; }
    html[data-theme="dark"] #zenClipTag,
    body.tc-dark #zenClipTag { background: #17150f; color: #ece6da; border-color: rgba(236, 230, 218, 0.14); }
    html[data-theme="dark"] #zenMark,
    body.tc-dark #zenMark { color: #ece6da; }
    html[data-theme="dark"] #zenMark svg path,
    body.tc-dark #zenMark svg path { stroke: #ece6da; }
    html[data-theme="dark"] #zenMark svg circle,
    body.tc-dark #zenMark svg circle { fill: #d0703f; }
    html[data-theme="dark"] #zenMark .zen-hint,
    body.tc-dark #zenMark .zen-hint,
    html[data-theme="dark"] #zenCaption .zen-meta,
    body.tc-dark #zenCaption .zen-meta { color: rgba(236, 230, 218, 0.66); }
    html[data-theme="dark"] #zenSound,
    body.tc-dark #zenSound,
    html[data-theme="dark"] #zenThemeToggleBtn,
    body.tc-dark #zenThemeToggleBtn,
    html[data-theme="dark"] #zenJoin,
    body.tc-dark #zenJoin {
      background: #17150f;
      color: #ece6da;
      border-color: rgba(236, 230, 218, 0.28);
    }
    html[data-theme="dark"] #zenSound:hover,
    body.tc-dark #zenSound:hover,
    html[data-theme="dark"] #zenThemeToggleBtn:hover,
    body.tc-dark #zenThemeToggleBtn:hover,
    html[data-theme="dark"] #zenJoin:hover,
    body.tc-dark #zenJoin:hover {
      background: #ece6da;
      color: #0e0d0b;
      border-color: #ece6da;
    }
    html[data-theme="dark"] #zenDockShell,
    body.tc-dark #zenDockShell {
      background: rgba(23, 21, 15, 0.90);
      border-color: rgba(236, 230, 218, 0.24);
      box-shadow: 0 18px 44px rgba(0, 0, 0, 0.55);
    }
    html[data-theme="dark"] #zenQuick .zd-sep,
    body.tc-dark #zenQuick .zd-sep {
      background: rgba(236, 230, 218, 0.18);
    }
    html[data-theme="dark"] #zenQuick button,
    body.tc-dark #zenQuick button {
      background: #1a1812;
      border-color: rgba(236, 230, 218, 0.16);
      color: #ece6da;
    }
    html[data-theme="dark"] #zenQuick button:hover,
    body.tc-dark #zenQuick button:hover,
    html[data-theme="dark"] #zenQuick button:focus-visible,
    body.tc-dark #zenQuick button:focus-visible {
      background: #ece6da;
      color: #0e0d0b;
      border-color: #ece6da;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
    }
    html[data-theme="dark"] #zenQuick .zd-tip,
    body.tc-dark #zenQuick .zd-tip {
      background: #ece6da;
      color: #0e0d0b;
    }
    html[data-theme="dark"] #zenQuick .zd-badge-dot,
    body.tc-dark #zenQuick .zd-badge-dot {
      border-color: #1a1812;
    }
    html[data-theme="dark"] #zenQuick button:hover .zd-badge-dot,
    body.tc-dark #zenQuick button:hover .zd-badge-dot {
      border-color: #ece6da;
    }
    html[data-theme="dark"] #zenDockTrigger .zd-grabber,
    body.tc-dark #zenDockTrigger .zd-grabber {
      background: rgba(236, 230, 218, 0.28);
      border-color: rgba(236, 230, 218, 0.42);
    }
    html[data-theme="dark"] #zenDockTrigger:hover .zd-grabber,
    body.tc-dark #zenDockTrigger:hover .zd-grabber {
      background: rgba(236, 230, 218, 0.72);
    }
    html[data-theme="dark"] #zenLauncher,
    body.tc-dark #zenLauncher {
      background: rgba(14, 13, 11, 0.94);
    }
    html[data-theme="dark"] #zenSearch,
    body.tc-dark #zenSearch { color: #ece6da; caret-color: #d0703f; }
    html[data-theme="dark"] #zenCategories.zl-cats button,
    body.tc-dark #zenCategories.zl-cats button,
    html[data-theme="dark"] #zenViewToggle.zl-view-toggle,
    body.tc-dark #zenViewToggle.zl-view-toggle {
      background: rgba(23, 21, 15, 0.85);
      color: rgba(236, 230, 218, 0.85);
      border-color: rgba(236, 230, 218, 0.2);
    }
    html[data-theme="dark"] #zenCategories.zl-cats button:hover,
    body.tc-dark #zenCategories.zl-cats button:hover,
    html[data-theme="dark"] #zenViewToggle.zl-view-toggle:hover,
    body.tc-dark #zenViewToggle.zl-view-toggle:hover {
      background: #242118;
      color: #ece6da;
      border-color: rgba(236, 230, 218, 0.45);
    }
    html[data-theme="dark"] #zenCategories.zl-cats button[aria-pressed="true"],
    body.tc-dark #zenCategories.zl-cats button[aria-pressed="true"] {
      background: #ece6da;
      color: #0e0d0b;
      border-color: #ece6da;
    }
    html[data-theme="dark"] #zenTools.zl-grid button.zl-tile,
    body.tc-dark #zenTools.zl-grid button.zl-tile {
      background: rgba(26, 24, 18, 0.82);
      border-color: rgba(236, 230, 218, 0.14);
      color: #ece6da;
    }
    html[data-theme="dark"] #zenTools.zl-grid button.zl-tile:hover,
    body.tc-dark #zenTools.zl-grid button.zl-tile:hover {
      background: rgba(36, 33, 24, 0.96);
      border-color: rgba(236, 230, 218, 0.34);
      box-shadow: 0 10px 24px rgba(0, 0, 0, 0.45);
    }
    html[data-theme="dark"] #zenTools.zl-grid button.zl-tile[aria-selected="true"],
    body.tc-dark #zenTools.zl-grid button.zl-tile[aria-selected="true"] {
      background: #232018;
      border-color: #d0703f;
      box-shadow: 0 0 0 2px #d0703f, 0 12px 26px rgba(208, 112, 63, 0.28);
    }
    html[data-theme="dark"] #zenTools.zl-list button.zl-tile:hover,
    body.tc-dark #zenTools.zl-list button.zl-tile:hover,
    html[data-theme="dark"] #zenTools.zl-list button.zl-tile[aria-selected="true"],
    body.tc-dark #zenTools.zl-list button.zl-tile[aria-selected="true"],
    html[data-theme="dark"] #zenTools button.zl-cmd:hover,
    body.tc-dark #zenTools button.zl-cmd:hover,
    html[data-theme="dark"] #zenTools button.zl-cmd[aria-selected="true"],
    body.tc-dark #zenTools button.zl-cmd[aria-selected="true"] {
      background: rgba(36, 33, 24, 0.9);
      border-color: #d0703f;
      color: #ece6da;
    }
    html[data-theme="dark"] #zenTools .zl-desc,
    body.tc-dark #zenTools .zl-desc,
    html[data-theme="dark"] #zenHint,
    body.tc-dark #zenHint,
    html[data-theme="dark"] #zenStatus,
    body.tc-dark #zenStatus,
    html[data-theme="dark"] #zenLauncher .zl-foot,
    body.tc-dark #zenLauncher .zl-foot { color: rgba(236, 230, 218, 0.60); }
    html[data-theme="dark"] #zenTools button:hover .zl-desc,
    body.tc-dark #zenTools button:hover .zl-desc,
    html[data-theme="dark"] #zenTools button[aria-selected="true"] .zl-desc,
    body.tc-dark #zenTools button[aria-selected="true"] .zl-desc { color: #ece6da; }
    html[data-theme="dark"] #zenTools button[aria-selected="true"] .zl-act,
    body.tc-dark #zenTools button[aria-selected="true"] .zl-act { background: #ece6da; color: #0e0d0b; border-color: #ece6da; }
  </style>
"""

ZEN_BODY = r"""
  <div id="zenStage" aria-hidden="false">
    <div id="zenFrame" role="button" tabindex="-1" aria-label="Tap for sound">
      <span id="zenClipTag" aria-hidden="true">&#9654;&#xFE0E; Clip</span>
      <video id="zenVideo" playsinline muted autoplay preload="auto"></video>
    </div>
  </div>

  <button id="zenMark" class="zen-btn zen-chrome" type="button" aria-label="Open tools" aria-haspopup="dialog" aria-controls="zenLauncher">
    <svg viewBox="0 0 32 32" aria-hidden="true" fill="none">
      <path d="M26.6 10.4A12 12 0 1 0 27.7 19" stroke="#111111" stroke-width="2.4" stroke-linecap="round"/>
      <circle cx="27.6" cy="14.6" r="1.6" fill="#111111"/>
    </svg>
    <span>TinCan</span>
    <span class="zen-hint">tools · ⌘K</span>
  </button>

  <div id="zenTopControls" class="zen-chrome zen-feed-only">
    <button id="zenSound" class="zen-btn" type="button" aria-pressed="false">
      <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <path d="M3.5 7.5h2.8L10.5 4v12l-4.2-3.5H3.5z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>
        <path class="zen-wave" d="M13.4 7.2a4 4 0 0 1 0 5.6M15.6 5.2a7 7 0 0 1 0 9.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" style="display:none"/>
        <path class="zen-x" d="M13.2 8l4 4M17.2 8l-4 4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
      </svg>
      <span id="zenSoundLabel">Sound off</span>
    </button>
    <button class="zen-btn" type="button" id="zenThemeToggleBtn" data-tc-theme-toggle="1" onclick="if(window.TinCanTheme)window.TinCanTheme.toggle()" title="Toggle TinCan Dark / Light Mode">&#x263E; Dark</button>
    <button id="zenJoin" class="zen-btn" type="button">Join the mesh</button>
  </div>

  <div id="zenCaption" class="zen-chrome zen-feed-only" aria-live="polite">
    <p class="zen-title" id="zenTitle"></p>
    <p class="zen-meta" id="zenMeta"></p>
  </div>

  <div id="zenBottomHotzone" aria-hidden="true"></div>

  <div id="zenActions" class="zen-chrome">
    <div id="zenDockShell">
      <nav id="zenQuick" aria-label="Quick launch">
        <button class="zen-btn" type="button" data-tool="win-terminal" aria-label="Terminal">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="4 6 8.5 10 4 14"/>
            <line x1="10.5" y1="14" x2="16" y2="14"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">Terminal</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" data-tool="win-copilot" aria-label="Copilot">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M10 2.5L12 8l5.5 2-5.5 2-2 5.5L8 12l-5.5-2L8 8z"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">Copilot</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" data-tool="win-agentspace" aria-label="Workstation">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="2.5" y="3.5" width="15" height="10" rx="1.8"/>
            <line x1="6.5" y1="16.5" x2="13.5" y2="16.5"/>
            <line x1="10" y1="13.5" x2="10" y2="16.5"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">Workstation</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" data-tool="win-arena" aria-label="Arena">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M4.5 15.5L15.5 4.5M15.5 15.5L4.5 4.5"/>
            <path d="M3.5 12.5l4 4M16.5 12.5l-4 4"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">Arena</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" data-tool="win-workstation" aria-label="3D Studio">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M10 2.5l6.5 3.75v7.5L10 17.5l-6.5-3.75v-7.5z"/>
            <path d="M10 10l6.5-3.75M10 10v7.5M10 10L3.5 6.25"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">3D Studio</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" data-tool="win-nodes" aria-label="Node Studio">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="10" cy="10" r="2.2"/>
            <circle cx="4.5" cy="5.5" r="1.6"/>
            <circle cx="15.5" cy="5.5" r="1.6"/>
            <circle cx="5" cy="15" r="1.6"/>
            <circle cx="15.5" cy="14.5" r="1.6"/>
            <path d="M8.3 8.6L5.8 6.6M11.7 8.6l2.5-2M8.4 11.6L6.1 13.8M11.8 11.3l2.4 2.1"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">Node Studio</span></span>
        </button>
        <button class="zen-btn zq-extra" type="button" id="zenWatchAdQuickBtn" data-action="watch-ad" aria-label="Watch Ad +CR" title="Watch Home Screen sponsor ads to earn tokens &amp; AI credits (zero subscriptions)">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polygon points="4 4.5 12.5 9.5 4 14.5 4 4.5"/>
            <ellipse cx="14" cy="12" rx="3" ry="1.3"/>
            <path d="M11 12v3c0 .7 1.3 1.3 3 1.3s3-.6 3-1.3v-3"/>
          </svg>
          <span class="zd-badge-dot" aria-hidden="true"></span>
          <span class="zd-tip"><span class="zd-label">Watch Ad +CR</span></span>
        </button>
        <span class="zd-sep" aria-hidden="true"></span>
        <button class="zen-btn" type="button" data-tool="all" aria-label="All tools" aria-haspopup="dialog" aria-controls="zenLauncher">
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="3.5" y="3.5" width="5.2" height="5.2" rx="1.2"/>
            <rect x="11.3" y="3.5" width="5.2" height="5.2" rx="1.2"/>
            <rect x="3.5" y="11.3" width="5.2" height="5.2" rx="1.2"/>
            <rect x="11.3" y="11.3" width="5.2" height="5.2" rx="1.2"/>
          </svg>
          <span class="zd-tip"><span class="zd-label">All tools</span><kbd>⌘K</kbd></span>
        </button>
      </nav>
    </div>
    <button id="zenDockTrigger" class="zen-btn" type="button" aria-expanded="true" aria-controls="zenDockShell" aria-label="Toggle app dock">
      <span class="zd-grabber" aria-hidden="true"></span>
    </button>
  </div>

  <ol id="zenTicks" class="zen-chrome zen-feed-only" aria-label="Clips"></ol>

  <div id="zenLauncher" role="dialog" aria-modal="true" aria-label="Command bar">
    <div class="zl-inner">
      <label for="zenSearch">
        <input id="zenSearch" type="text" placeholder="Search, @message, > run…" autocomplete="off" spellcheck="false" aria-controls="zenTools" aria-autocomplete="list">
        <kbd>esc</kbd>
      </label>
      <div class="zl-toolbar">
        <div id="zenCategories" class="zl-cats" role="group" aria-label="App categories">
          <button type="button" data-cat="All" aria-pressed="true">All</button>
          <button type="button" data-cat="Core OS" aria-pressed="false">Core OS</button>
          <button type="button" data-cat="ArtCraft Suite" aria-pressed="false">ArtCraft Suite</button>
          <button type="button" data-cat="Dev &amp; Perf" aria-pressed="false">Dev &amp; Perf</button>
          <button type="button" data-cat="Docs" aria-pressed="false">Docs</button>
        </div>
        <button id="zenViewToggle" class="zl-view-toggle" type="button" aria-label="Toggle grid or list view" title="Switch between Apple App Grid and List view">⊞ Grid</button>
      </div>
      <p id="zenHint">Search tools · @ message someone · > run a command · / commands</p>
      <ul id="zenTools" class="zl-grid" role="listbox" aria-label="Results"></ul>
      <pre id="zenOut" hidden tabindex="0" aria-label="Output"></pre>
      <p id="zenStatus" role="status" aria-live="polite"></p>
      <p class="zl-foot">← ↑ ↓ → to move · enter to run · esc to return to the feed</p>
    </div>
  </div>

  <script>
    (function () {
      if (!document.documentElement.classList.contains('zen-boot')) return;
      if (typeof singleWindowParam !== 'undefined' && singleWindowParam) {
        document.documentElement.classList.remove('zen-boot');
        return;
      }
      const $ = (id) => document.getElementById(id);
      const body = document.body;
      body.classList.add('zen');

      // ---- Tools ---------------------------------------------------------------
      const TOOLS = [
        { id: 'win-tv', name: 'Watch party', desc: 'The collection together, with reactions', gate: 'join a watch party', cat: 'Core OS', icon: '/assets/app-icons/tv.svg' },
        { id: 'chat', name: 'Talk', desc: 'Room chat, channels, people & encrypted comms', gate: 'talk in the room', cat: 'Core OS', icon: '/assets/app-icons/talk.svg' },
        { id: 'win-call', name: 'Call', desc: 'Sub-80ms WebRTC video, voice & 60fps desktop screenshare', gate: 'start a call', cat: 'Core OS', icon: '/assets/app-icons/call.svg' },
        { id: 'win-board', name: 'Board', desc: 'Omni-bar, AI suggestions, curated feed & activity threads', gate: 'open the board', cat: 'Core OS', icon: '/assets/app-icons/board.svg' },
        { id: 'win-agentspace', name: 'Workstation', desc: 'User, Topic & Sandbox VFS workspace, code runs & 3D Studio', gate: 'open your workstation', cat: 'Dev & Perf', icon: '/assets/app-icons/workstation.svg' },
        { id: 'win-copilot', name: 'AI Copilot', desc: 'Multi-gateway router, Context Palace & .space diffs', gate: 'use the AI copilot', cat: 'Core OS', icon: '/assets/app-icons/copilot.svg' },
        { id: 'win-ai-home', name: 'AI Hub', desc: 'Unified tincan ask command bar, ad credits & workflow overview', gate: 'open the AI hub', cat: 'Core OS', icon: '/assets/app-icons/ai-hub.svg' },
        { id: 'win-workstation', name: '3D Studio', desc: 'Hyper3D Rodin 3D meshes, TEE audits & Workstation bridge', gate: 'open 3D studio', cat: 'Core OS', icon: '/assets/app-icons/3dstudio.svg' },
        { id: 'win-nodes', name: 'Node Studio', desc: 'Nano Banana Gemini Node Studio · infinite canvas, Prompt Island & Lumina Library', gate: 'open Node Studio', cat: 'Core OS', icon: '/assets/app-icons/node-studio.svg' },
        { id: 'win-terminal', name: 'Terminal', desc: 'Quickstart and coding agent harnesses (agy, claude, opencode, dsx)', gate: 'open the terminal', cat: 'Dev & Perf', icon: '/assets/app-icons/terminal.svg' },
        { id: 'win-arena', name: 'Arena', desc: 'Run Arena, vote A/B & Context Palace universal inventory', gate: 'use the AI arena', cat: 'Core OS', icon: '/assets/app-icons/arena.svg' },
        { id: 'win-network', name: 'Network', desc: "Who's here, peers and the leaderboard", gate: 'see the network', cat: 'Core OS', icon: '/assets/app-icons/network.svg' },
        { id: 'win-quests', name: 'Quests', desc: 'Quests, XP and rankings', gate: 'start quests', cat: 'Core OS', icon: '/assets/app-icons/quests.svg' },
        { id: 'win-billing', name: 'Tokens & Ads', desc: 'Watch Home Screen ads to earn AI deliverable credits (no subscriptions)', gate: 'earn AI credits', cat: 'Core OS', icon: '/assets/app-icons/billing.svg' },
        { id: 'win-browser', name: 'Browser', desc: 'Built-in web browser pane inside Mesh OS', gate: 'open the browser', cat: 'Core OS', icon: '/assets/app-icons/browser.svg' },
        { id: 'win-localhost', name: 'Localhost', desc: 'Preview local dev servers inside Mesh OS', gate: 'open localhost preview', cat: 'Dev & Perf', icon: '/assets/app-icons/localhost.svg' },
        { id: 'win-docs', name: 'Docs & Tutorials', desc: 'Guides, keyboard shortcuts, architecture & tutorials', gate: 'open docs and tutorials', cat: 'Docs', icon: '/assets/app-icons/docs.svg' },
        { id: 'win-perf', name: 'Performance Graph', desc: 'Real-time FPS, latency, LangGraph & system telemetry', gate: 'open performance graph', cat: 'Dev & Perf', icon: '/assets/app-icons/perf.svg' },
        { id: 'win-artcraft', artcraftApp: 'artcraft', name: 'ArtCraft', desc: '2D/3D multi-layer studio & Gaussian splat staging (WASM)', gate: 'open ArtCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/artcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'cadcraft', name: 'CadCraft', desc: '3D CAD drafting, DXF/DWG & NURBS modeling (WASM)', gate: 'open CadCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/cadcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'deckcraft', name: 'DeckCraft', desc: 'Presentation & slide deck studio (WASM)', gate: 'open DeckCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/deckcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'designcraft', name: 'DesignCraft', desc: 'Page layout, print & editorial design (WASM)', gate: 'open DesignCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/designcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'effectcraft', name: 'EffectCraft', desc: 'Motion graphics, compositing & visual effects (WASM)', gate: 'open EffectCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/effectcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'figcraft', name: 'FigCraft', desc: 'UI/UX interface design & interactive prototyping (WASM)', gate: 'open FigCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/figcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'filmcraft', name: 'FilmCraft', desc: 'Nonlinear video editing & timeline studio (WASM)', gate: 'open FilmCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/filmcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'gridcraft', name: 'GridCraft', desc: 'Spreadsheets, formulas & data tables (WASM)', gate: 'open GridCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/gridcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'lightcraft', name: 'LightCraft', desc: 'RAW photo cataloging & color grading (WASM)', gate: 'open LightCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/lightcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'pdfcraft', name: 'PdfCraft', desc: 'PDF viewer, annotation, forms & redaction (WASM)', gate: 'open PdfCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/pdfcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'photocraft', name: 'PhotoCraft', desc: 'Raster photo editing, layers & retouching (WASM)', gate: 'open PhotoCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/photocraft.png' },
        { id: 'win-artcraft', artcraftApp: 'scriptcraft', name: 'ScriptCraft', desc: 'Screenplay & Fountain script editor (WASM)', gate: 'open ScriptCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/scriptcraft.svg' },
        { id: 'win-artcraft', artcraftApp: 'soundcraft', name: 'SoundCraft', desc: 'Digital audio workstation, stems & mixing (WASM)', gate: 'open SoundCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/soundcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'vectorcraft', name: 'VectorCraft', desc: 'Vector illustration, paths & SVG design (WASM)', gate: 'open VectorCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/vectorcraft.png' },
        { id: 'win-artcraft', artcraftApp: 'wordcraft', name: 'WordCraft', desc: 'Rich document & word processor (WASM)', gate: 'open WordCraft', cat: 'ArtCraft Suite', icon: '/assets/app-icons/wordcraft.png' },
        { id: 'win-moderator', name: 'Moderate & Treasury', desc: 'Admin controls & treasury governance', gate: 'moderate', admin: true, cat: 'Core OS', icon: '/assets/app-icons/moderator.svg' },
      ];
      const isAdmin = () => {
        const b = $('dockModBtn');
        return !!b && !b.classList.contains('hidden') && b.style.display !== 'none';
      };

      // ---- Calm start: close every window the classic desktop opened ------------
      function closeAllWindows() {
        document.querySelectorAll('.mesh-window').forEach((w) => {
          if (typeof minimizeWindow === 'function') minimizeWindow(w.id);
          else { w.classList.add('hidden'); w.style.display = 'none'; }
        });
        const tv = $('relayNativeVideo');
        if (tv) { try { tv.pause(); } catch (e) {} }
      }
      closeAllWindows();

      // ---- Identity gate waits until a visitor reaches for a tool --------------
      let gateArmed = false;
      const classicOpenAccount = window.openAccountModal;
      if (typeof classicOpenAccount === 'function') {
        window.openAccountModal = function () {
          if (!gateArmed) return;
          return classicOpenAccount.apply(this, arguments);
        };
      }
      const verified = () => (typeof isIdentityVerified === 'function' ? isIdentityVerified() : true);
      function requireIdentity(what) {
        gateArmed = true;
        if (typeof requireVerifiedIdentity === 'function') return requireVerifiedIdentity(what);
        return true;
      }
      const gateCard = document.querySelector('#accountSetupModal > div');
      if (gateCard && !$('zenGateBack')) {
        const back = document.createElement('button');
        back.id = 'zenGateBack';
        back.type = 'button';
        back.className = 'zen-btn';
        back.textContent = 'Not now — back to the feed';
        back.addEventListener('click', dismissGate);
        gateCard.appendChild(back);
        $('accountSetupModal').addEventListener('click', (e) => { if (e.target === $('accountSetupModal')) dismissGate(); });
      }
      function dismissGate() {
        if (verified()) return;
        $('accountSetupModal').classList.add('hidden');
        gateArmed = false;
      }

      // ---- Working state follows the classic window manager ---------------------
      const anyWindowOpen = () => Array.from(document.querySelectorAll('.mesh-window')).some(
        (w) => w.style.display !== 'none' && !w.classList.contains('hidden') && !w.classList.contains('minimized')
      );
      function syncWorking() {
        const working = anyWindowOpen();
        body.classList.toggle('zen-working', working);
        document.querySelectorAll('#zenQuick button[data-tool]').forEach((btn) => {
          const tid = btn.dataset.tool;
          if (!tid || tid === 'all') return;
          const w = $(tid);
          const isOpen = !!w && w.style.display !== 'none' && !w.classList.contains('hidden') && !w.classList.contains('minimized');
          btn.classList.toggle('zd-active', isOpen);
        });
        if (working) {
          video.pause();
        } else if (!body.classList.contains('zen-launcher')) {
          playQuietly();
          if (clips[index] && !zenAdCreditedForClip && !zenActiveAdToken) {
            startHomeSponsoredAd(clips[index]);
          }
        }
      }
      const classicSync = window.syncDockIndicators;
      if (typeof classicSync === 'function') {
        window.syncDockIndicators = function () {
          try { classicSync.apply(this, arguments); } catch (e) {}
          syncWorking();
        };
      }

      function place(winId) {
        const w = $(winId);
        if (!w) return;
        w.style.right = 'auto';
        const r = w.getBoundingClientRect();
        const width = Math.min(r.width, window.innerWidth - 32);
        const height = Math.min(r.height, window.innerHeight - 96);
        w.style.left = Math.max(16, Math.round((window.innerWidth - width) / 2)) + 'px';
        w.style.top = Math.max(56, Math.round((window.innerHeight - height) / 2)) + 'px';
      }

      function openTool(tool) {
        closeLauncher(false);
        if (tool.url) {
          window.location.href = tool.url;
          return;
        }
        if (!requireIdentity(tool.gate)) return;
        if (tool.artcraftApp && typeof window.launchArtCraftWasmApp === 'function') {
          window.launchArtCraftWasmApp(tool.artcraftApp);
          place('win-artcraft');
          syncWorking();
          return;
        }
        if (tool.id === 'chat') {
          if (typeof focusChatWindow === 'function') focusChatWindow();
          place('win-comms');
        } else {
          const w = $(tool.id);
          if (!w) return;
          const hidden = w.style.display === 'none' || w.classList.contains('hidden') || w.classList.contains('minimized');
          if (hidden && typeof toggleWindow === 'function') toggleWindow(tool.id);
          else if (typeof bringToFront === 'function') bringToFront(w);
          place(tool.id);
        }
        syncWorking();
        if (typeof setDockOpen === 'function') {
          edgeRevealCooldownUntil = Date.now() + 500;
          setDockOpen(false, { pinned: false });
        }
      }

      // ---- Feed -----------------------------------------------------------------
      const video = $('zenVideo');
      const frame = $('zenFrame');
      let clips = [];
      let index = 0;
      let soundOn = false;
      let switching = false;
      let zenAdWatchCompleted = false;
      let zenAdMaxWatched = 0;
      let zenActiveAdToken = null;
      let zenAdMinSeconds = 10;
      let zenAdCreditedForClip = false;
      let zenAdTimer = null;

      // This clip is a screen recording of the Aleploi voice app, so label it as that.
      const FALLBACK = [{ embed_url: '/videos/7705677376465767711.mp4', title: 'Aleploi Voice demo (screen recording)', creator: '@nojuannobody' }];

      function currentZenPeerId() {
        return (typeof myPeerId !== 'undefined' && myPeerId) || localStorage.getItem('tincan_peer_id') || '';
      }

      async function completeHomeSponsoredAd(clip) {
        if (!zenActiveAdToken || zenAdCreditedForClip || body.classList.contains('zen-working')) return;
        const pid = currentZenPeerId();
        if (!pid) return;
        const tok = zenActiveAdToken;
        try {
          const resp = await fetch('/api/ads/view/complete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ peer_id: pid, view_token: tok })
          });
          const data = await resp.json().catch(() => ({}));
          if (resp.ok) {
            zenAdCreditedForClip = true;
            zenActiveAdToken = null;
            const reward = Number(data.reward_tokens || 0);
            const meta = $('zenMeta');
            if (meta && clip) {
              meta.textContent = [clip.creator, `+${reward.toLocaleString()} CR credited to Credit Pool`].filter(Boolean).join(' · ');
            }
            if (typeof refreshBillingWindow === 'function') refreshBillingWindow();
            if (window.TinCanTokenVault && typeof window.TinCanTokenVault.refresh === 'function') {
              window.TinCanTokenVault.refresh();
            }
            if (typeof showQuickNotification === 'function') {
              showQuickNotification(`🪙 Sponsored clip watched · +${reward.toLocaleString()} CR added to your Credit Pool`);
            }
          } else if (resp.status === 400 && data && data.error === 'View not complete yet') {
            zenAdTimer = setTimeout(() => completeHomeSponsoredAd(clip), 1000);
          } else {
            zenActiveAdToken = null;
          }
        } catch (e) {}
      }

      function startHomeSponsoredAd(clip) {
        if (zenAdTimer) { clearTimeout(zenAdTimer); zenAdTimer = null; }
        zenActiveAdToken = null;
        zenAdCreditedForClip = false;
        const isAd = clip && (clip.category === 'ad' || clip.category === 'community_video');
        if (!isAd) return;
        const pid = currentZenPeerId();
        if (!pid) return;
        const sponsorId = clip.sponsor_id || (clip.video_id ? `video-${clip.video_id}` : (clip.id || ''));
        if (!sponsorId) return;
        fetch('/api/ads/view/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ peer_id: pid, sponsor_id: sponsorId })
        })
          .then((r) => r.json().then((d) => ({ ok: r.ok, data: d })).catch(() => ({ ok: false, data: {} })))
          .then(({ ok, data }) => {
            if (!ok || !data || !data.view_token) return;
            if (clips[index] !== clip) return;
            zenActiveAdToken = data.view_token;
            zenAdMinSeconds = Math.max(1, Number(data.min_seconds || clip.duration_seconds || 10));
            const waitMs = Math.ceil(zenAdMinSeconds * 0.92 * 1000) + 150;
            zenAdTimer = setTimeout(() => completeHomeSponsoredAd(clip), waitMs);
          })
          .catch(() => {});
      }

      function playQuietly() {
        if (!video.src || body.classList.contains('zen-working')) return;
        const p = video.play();
        if (p && p.catch) p.catch(() => {});
      }

      function renderTicks() {
        const ol = $('zenTicks');
        ol.innerHTML = '';
        if (clips.length < 2) return;
        clips.forEach((c, i) => {
          const li = document.createElement('li');
          const b = document.createElement('button');
          b.type = 'button';
          b.className = 'zen-btn';
          b.setAttribute('aria-label', `Clip ${i + 1}: ${c.title || 'untitled'}`);
          b.addEventListener('click', () => go(i));
          li.appendChild(b);
          ol.appendChild(li);
        });
      }

      function show(i) {
        const c = clips[i];
        const isAd = c && (c.category === 'ad' || c.category === 'community_video');
        zenAdWatchCompleted = !isAd;
        zenAdMaxWatched = 0;
        video.src = c.embed_url || c.cite_url;
        video.muted = !soundOn;
        $('zenTitle').textContent = c.title || '';
        $('zenClipTag').textContent = '\u25B6\uFE0E Clip ' + (i + 1) + '/' + clips.length + (c.creator ? ' · ' + c.creator : '');
        const meta = [
          c.creator,
          isAd ? (isAdmin() ? '🛡️ Intelligence Gathering · Ad View Required' : 'Sponsored · Auto-earning credits') : ''
        ].filter(Boolean).join(' · ');
        $('zenMeta').textContent = meta;
        document.querySelectorAll('#zenTicks button').forEach((b, j) => {
          b.setAttribute('aria-current', j === i ? 'true' : 'false');
          if (isAdmin() && isAd && !zenAdWatchCompleted && j !== i) {
            b.style.opacity = '0.3';
            b.style.pointerEvents = 'none';
          } else {
            b.style.opacity = '';
            b.style.pointerEvents = '';
          }
        });
        playQuietly();
        startHomeSponsoredAd(c);
      }

      function canSkipZenClip() {
        const c = clips[index];
        const isAd = c && (c.category === 'ad' || c.category === 'community_video');
        if (isAdmin() && isAd && !zenAdWatchCompleted) {
          flashZenIntelNotice();
          return false;
        }
        return true;
      }

      function flashZenIntelNotice() {
        const meta = $('zenMeta');
        if (meta) {
          const orig = meta.textContent;
          meta.textContent = '🔒 Intelligence Gathering Active · Admins must watch ads in full!';
          meta.style.color = '#fbbf24';
          setTimeout(() => {
            meta.textContent = orig;
            meta.style.color = '';
          }, 1800);
        }
      }

      function go(target) {
        if (switching || !clips.length) return;
        if (!canSkipZenClip()) return;
        const next = (target + clips.length) % clips.length;
        if (next === index && video.src) return;
        const down = target > index || (index === clips.length - 1 && next === 0);
        switching = true;
        frame.classList.add(down ? 'zen-leave-up' : 'zen-leave-down');
        setTimeout(() => {
          index = next;
          frame.classList.remove('zen-leave-up', 'zen-leave-down');
          frame.classList.add(down ? 'zen-enter-up' : 'zen-enter-down');
          show(index);
          void frame.offsetWidth;
          frame.classList.remove('zen-enter-up', 'zen-enter-down');
          setTimeout(() => { switching = false; }, 380);
        }, 300);
      }
      const nextClip = () => go(index + 1);
      const prevClip = () => go(index - 1);

      video.addEventListener('loadedmetadata', () => {
        if (video.videoWidth && video.videoHeight) frame.style.setProperty('--zen-ar', (video.videoWidth / video.videoHeight).toFixed(4));
      });
      video.addEventListener('timeupdate', () => {
        const c = clips[index];
        const isAd = c && (c.category === 'ad' || c.category === 'community_video');
        if (isAdmin() && isAd) {
          zenAdMaxWatched = Math.max(zenAdMaxWatched, video.currentTime);
        }
      });
      video.addEventListener('seeking', () => {
        const c = clips[index];
        const isAd = c && (c.category === 'ad' || c.category === 'community_video');
        if (isAdmin() && isAd && !zenAdWatchCompleted) {
          if (video.currentTime > zenAdMaxWatched + 1.0) {
            video.currentTime = zenAdMaxWatched;
          }
        }
      });
      video.addEventListener('ended', async () => {
        const c = clips[index];
        const isAd = c && (c.category === 'ad' || c.category === 'community_video');
        if (isAd && zenActiveAdToken && !zenAdCreditedForClip) {
          await completeHomeSponsoredAd(c);
        }
        if (isAdmin() && isAd) {
          zenAdWatchCompleted = true;
          document.querySelectorAll('#zenTicks button').forEach((b) => {
            b.style.opacity = '';
            b.style.pointerEvents = '';
          });
          fetch('/api/ads/intel', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              peer_id: localStorage.getItem('tincan_peer_id') || 'admin-zen',
              video_id: c.video_id || c.id || 'zen-ad',
              title: c.title || 'Sponsored Ad',
              category: 'ad',
              metadata: { source: 'zen_feed', watched_duration: zenAdMaxWatched }
            })
          }).catch(() => {});
        }
        nextClip();
      });
      video.addEventListener('error', () => { if (clips.length > 1) setTimeout(nextClip, 600); });

      function setSound(on) {
        soundOn = on;
        video.muted = !on;
        if (on) playQuietly();
        $('zenSound').setAttribute('aria-pressed', on ? 'true' : 'false');
        $('zenSoundLabel').textContent = on ? 'Sound on' : 'Sound off';
        $('zenSound').querySelector('.zen-wave').style.display = on ? '' : 'none';
        $('zenSound').querySelector('.zen-x').style.display = on ? 'none' : '';
        frame.setAttribute('aria-label', on ? 'Tap to mute' : 'Tap for sound');
      }
      $('zenSound').addEventListener('click', () => setSound(!soundOn));
      frame.addEventListener('click', () => { if (feedHasFocus()) setSound(!soundOn); });

      fetch('/api/playlist').then((r) => r.json()).then((d) => {
        const vids = (d && d.videos) || [];
        clips = vids.filter((v) => v.embed_url || v.cite_url);
        if (!clips.length) clips = FALLBACK;
      }).catch(() => { clips = FALLBACK; }).then(() => {
        renderTicks();
        show(0);
      });

      // ---- Launcher ---------------------------------------------------------------
      let filtered = [];
      let sel = 0;
      let busy = false;
      let activeCat = 'All';
      let viewMode = 'grid';
      const SLASH = [
        { cmd: '/terminal', tool: 'win-terminal', desc: 'Quickstart and commands' },
        { cmd: '/copilot', tool: 'win-copilot', desc: 'Multi-gateway router, .space diffs and cost preview' },
        { cmd: '/ai', tool: 'win-ai-home', desc: 'Unified tincan ask command bar and workflow overview' },
        { cmd: '/home', tool: 'win-ai-home', desc: 'Unified tincan ask command bar and workflow overview' },
        { cmd: '/workstation', tool: 'win-agentspace', desc: 'Workstation files, code runs, topic & sandbox facets' },
        { cmd: '/3dstudio', tool: 'win-workstation', desc: '3D Studio: Hyper3D Rodin 3D meshes, TEE audits & Foundry' },
        { cmd: '/nodes', tool: 'win-nodes', desc: 'Nano Banana Gemini Node Studio · infinite canvas, Prompt Island & Lumina Library' },
        { cmd: '/gemini-node-studio', tool: 'win-nodes', desc: 'Alias for Nano Banana Gemini Node Studio' },
        { cmd: '/space', tool: 'win-agentspace', desc: 'Alias for Workstation (.space VFS & Sandbox)' },
        { cmd: '/arena', tool: 'win-arena', desc: 'AI models, routing and duels' },
        { cmd: '/board', tool: 'win-board', desc: 'Topics, threads and the knowledge graph' },
        { cmd: '/talk', tool: 'chat', desc: 'Room chat, voice and video calls' },
        { cmd: '/call', tool: 'win-call', desc: 'Live WebRTC video, voice & screenshare' },
        { cmd: '/browser', tool: 'win-browser', desc: 'Built-in web browser pane' },
        { cmd: '/localhost', tool: 'win-localhost', desc: 'Preview local dev servers' },
        { cmd: '/docs', tool: 'win-docs', desc: 'Docs & Tutorials: guides, shortcuts & architecture' },
        { cmd: '/perf', tool: 'win-perf', desc: 'Performance Graph: FPS, latency & LangGraph telemetry' },
        { cmd: '/artcraft', artcraftApp: 'artcraft', tool: 'win-artcraft', desc: 'ArtCraft 2D/3D studio (WASM)' },
        { cmd: '/cadcraft', artcraftApp: 'cadcraft', tool: 'win-artcraft', desc: 'CadCraft 3D CAD & drafting (WASM)' },
        { cmd: '/deckcraft', artcraftApp: 'deckcraft', tool: 'win-artcraft', desc: 'DeckCraft slides & presentations (WASM)' },
        { cmd: '/designcraft', artcraftApp: 'designcraft', tool: 'win-artcraft', desc: 'DesignCraft page layout (WASM)' },
        { cmd: '/effectcraft', artcraftApp: 'effectcraft', tool: 'win-artcraft', desc: 'EffectCraft motion graphics & VFX (WASM)' },
        { cmd: '/figcraft', artcraftApp: 'figcraft', tool: 'win-artcraft', desc: 'FigCraft UI/UX design (WASM)' },
        { cmd: '/filmcraft', artcraftApp: 'filmcraft', tool: 'win-artcraft', desc: 'FilmCraft video editor (WASM)' },
        { cmd: '/gridcraft', artcraftApp: 'gridcraft', tool: 'win-artcraft', desc: 'GridCraft spreadsheets (WASM)' },
        { cmd: '/lightcraft', artcraftApp: 'lightcraft', tool: 'win-artcraft', desc: 'LightCraft RAW photo grading (WASM)' },
        { cmd: '/pdfcraft', artcraftApp: 'pdfcraft', tool: 'win-artcraft', desc: 'PdfCraft PDF editor (WASM)' },
        { cmd: '/photocraft', artcraftApp: 'photocraft', tool: 'win-artcraft', desc: 'PhotoCraft raster photo editor (WASM)' },
        { cmd: '/scriptcraft', artcraftApp: 'scriptcraft', tool: 'win-artcraft', desc: 'ScriptCraft screenplay editor (WASM)' },
        { cmd: '/soundcraft', artcraftApp: 'soundcraft', tool: 'win-artcraft', desc: 'SoundCraft DAW & audio mixing (WASM)' },
        { cmd: '/vectorcraft', artcraftApp: 'vectorcraft', tool: 'win-artcraft', desc: 'VectorCraft SVG & vector art (WASM)' },
        { cmd: '/wordcraft', artcraftApp: 'wordcraft', tool: 'win-artcraft', desc: 'WordCraft document editor (WASM)' },
        { cmd: '/tokens', tool: 'win-billing', desc: 'Balance, store and sponsors' },
        { cmd: '/quests', tool: 'win-quests', desc: 'Quests, XP and rankings' },
        { cmd: '/theme', theme: true, desc: 'Toggle light (Celadon) / dark (Ink & Paper) or /theme system' },
        { cmd: '/help', help: true, desc: 'Show what the prefixes do' },
      ];
      const HELP_TEXT = 'Search tools      type a name, enter opens it\n' +
        '@name message     tag someone in the room chat\n' +
        '> command         run a command in your space ($ works too)\n' +
        '/command          /terminal /copilot /ai /workstation /3dstudio /nodes /arena /board /talk /tokens /quests /help\n' +
        'Tab completes an @name, esc returns to the feed';

      // ---- Command bar adapters (one small seam per outside system) ----------------
      const peerId = () => (typeof myPeerId !== 'undefined' && myPeerId) || 'zen';
      const roomName = () => ((($('roomInput') || {}).value || '').trim() || 'main');
      const spaceScope = () => (typeof termScope === 'function' ? termScope() : 'user');
      const spaceOwner = () => (typeof termOwner === 'function' ? termOwner() : peerId());
      async function postJson(url, payload) {
        const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
        const d = await r.json().catch(() => ({}));
        if (!r.ok || d.error) throw new Error(d.error || ('HTTP ' + r.status));
        return d;
      }
      async function spaceExec(body) {
        return postJson('/api/space/exec', Object.assign({ scope: spaceScope(), owner_id: spaceOwner() }, body));
      }
      // Shell adapter: the shared TinCanShell interpreter when the page has it, else a small
      // headless interpreter over the same /api/space/* endpoints the Terminal uses.
      async function runShell(line) {
        if (window.TinCanShell && typeof window.TinCanShell.run === 'function') return window.TinCanShell.run(line);
        return legacyShell(line);
      }
      async function legacyShell(line) {
        const [verb, ...rest] = line.split(/\s+/);
        const arg = rest.join(' ');
        const fmt = (d) => ((d.stdout || '') + (d.stderr ? '\n' + d.stderr : '')) || ('exit ' + d.exit_code);
        try {
          if (verb === 'help') return { ok: true, text: 'ls [dir]    list files in your space\nrun [file]  run a file in the sandbox (default /src/main.py)\npy <code>   run Python in the sandbox\nruns        list recent runs\nstatus      mesh room status\nask <q>     ask the AI gateway\nclear       clear this output' };
          if (verb === 'ls') {
            const r = await fetch('/api/space/ls?scope=' + encodeURIComponent(spaceScope()) + '&owner_id=' + encodeURIComponent(spaceOwner()), { cache: 'no-store' });
            const s = await r.json();
            if (!r.ok || s.error) throw new Error(s.error || ('HTTP ' + r.status));
            const dir = arg ? ('/' + arg.replace(/^\/+|\/+$/g, '') + '/') : '/';
            const names = new Set();
            (s.files || []).forEach((f) => {
              if (!String(f.path).startsWith(dir)) return;
              const tail = String(f.path).slice(dir.length);
              names.add(tail.includes('/') ? tail.split('/')[0] + '/' : tail);
            });
            return { ok: true, text: names.size ? Array.from(names).sort().join('  ') : 'ls: ' + dir + ': no files' };
          }
          if (verb === 'run') return { ok: true, text: fmt(await spaceExec({ entrypoint: arg ? (arg.startsWith('/') ? arg : '/' + arg) : '/src/main.py', runtime: 'auto' })) };
          if (verb === 'py' || verb === 'exec') return { ok: true, text: fmt(await spaceExec({ runtime: 'python', code_override: arg })) };
          if (verb === 'runs') {
            const r = await fetch('/api/space/ls?scope=' + encodeURIComponent(spaceScope()) + '&owner_id=' + encodeURIComponent(spaceOwner()), { cache: 'no-store' });
            const s = await r.json();
            return { ok: true, text: (s.recent_runs || []).map((x) => (x.runtime + '  exit ' + x.exit_code + '  ' + x.duration_ms + 'ms  ' + (x.entrypoint || '(inline)'))).join('\n') || 'No runs yet.' };
          }
          if (verb === 'status') {
            const d = await (await fetch('/api/mesh/state')).json();
            return { ok: true, text: 'room ' + (d.room || 'main') + ' · ' + Object.keys(d.peers || {}).length + ' peers · relay online' };
          }
          if (verb === 'ask' && arg) return { ok: true, text: await askAI(arg) };
          return { ok: false, text: verb + ': command not found. Type help.' };
        } catch (e) {
          return { ok: false, text: verb + ': ' + e.message };
        }
      }
      async function askAI(prompt) {
        const d = await postJson('/api/chat', { model: 'gemini-brain', prompt: prompt, peer_id: peerId() });
        if (d && d.error) return typeof d.error === 'string' ? d.error : (d.error.message || JSON.stringify(d.error));
        return (d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content) ||
          d.content || d.reply || d.response || d.text || JSON.stringify(d);
      }
      // Room chat: reuse the Talk window's send path so the message also lands in this user's own log.
      async function sendRoom(text) {
        const input = $('chatInput');
        if (input && typeof sendChatMessage === 'function') {
          input.value = text;
          await sendChatMessage();
          return;
        }
        const name = (typeof getVerifiedDisplayName === 'function' ? getVerifiedDisplayName() : peerId());
        await postJson('/api/webrtc/signal', { from: peerId(), to: '*', type: 'chat', room: roomName(), payload: { text: text, sender: name, timestamp: Date.now() } });
      }

      // ---- People (@): the board roster, loaded when the bar opens ------------------
      let people = [];
      let peopleAt = 0;
      async function loadPeople() {
        if (Date.now() - peopleAt < 30000) return;
        peopleAt = Date.now();
        try {
          const r = await fetch('/api/board/roster');
          if (!r.ok) return;
          const d = await r.json();
          people = (d.users || []).map((u) => ({
            handle: String(u.username || '').replace(/^@+/, ''),
            name: u.full_name || '',
            role: u.role || 'Peer',
            verified: !!u.verified,
          })).filter((u) => u.handle);
          if (body.classList.contains('zen-launcher') && $('zenSearch').value.trim().startsWith('@')) renderTools();
        } catch (e) { peopleAt = 0; }
      }

      // ---- Output pane + status ------------------------------------------------------
      let outLines = [];
      function showOut(lines) {
        const pre = $('zenOut');
        if (lines === null) { outLines = []; pre.hidden = true; pre.textContent = ''; return; }
        outLines = lines.slice(-200);
        pre.textContent = outLines.join('\n');
        pre.hidden = !outLines.length;
        pre.scrollTop = pre.scrollHeight;
      }
      const appendOut = (text) => showOut(outLines.concat(String(text).split('\n')));
      function setStatus(msg) { $('zenStatus').textContent = msg || ''; }

      // ---- Result building -----------------------------------------------------------
      const subseq = (text, q) => { let i = 0; for (const c of text) { if (c === q[i]) i++; if (i === q.length) return true; } return !q.length; };
      function toolItem(t) {
        return { act: 'Open', name: t.name, desc: t.desc, icon: t.icon || '', cat: t.cat || 'Core OS', run: () => openTool(t) };
      }
      function cmdItem(act, name, desc, run, extra) {
        return Object.assign({ act: act, name: name, desc: desc, cmd: true, run: run }, extra || {});
      }
      function gated(what, fn) {
        return async () => {
          if (!requireIdentity(what)) return;
          if (busy) return;
          busy = true;
          try { await fn(); } catch (e) { setStatus('Failed: ' + e.message); } finally { busy = false; }
        };
      }
      async function doSend(text, label) {
        setStatus('Sending…');
        await sendRoom(text);
        $('zenSearch').value = '';
        sel = 0;
        setStatus('');
        showOut(null);
        loadPeople();
        renderTools();
        setStatus('Sent' + (label ? ' to ' + label : '') + ' · #' + roomName());
      }
      async function doAsk(prompt) {
        showOut(['> ask ' + prompt, 'Asking the AI gateway…']);
        try {
          const text = await askAI(prompt);
          showOut(['> ask ' + prompt].concat(text.split('\n')));
        } catch (e) {
          showOut(['> ask ' + prompt, 'Error: ' + e.message]);
        }
      }
      function doBoard(q) {
        const tool = TOOLS.find((t) => t.id === 'win-board');
        openTool(tool);
        setTimeout(() => {
          const inp = $('boardSearchInput');
          if (!inp) return;
          inp.value = q;
          if (typeof searchCyberspaceBoard === 'function') searchCyberspaceBoard();
        }, 120);
      }
      async function doShell(line) {
        const pre = $('zenOut');
        if (line === 'clear') { showOut(null); $('zenSearch').value = ''; renderTools(); return; }
        appendOut('$ ' + line);
        setStatus('Running…');
        const res = await runShell(line);
        const text = String((res && res.text) != null ? res.text : '').replace(/\s+$/, '');
        appendOut(text || '(no output)');
        setStatus(res && res.ok ? 'Done' : 'Exited with an error');
        $('zenSearch').value = '';
        sel = 0;
        renderTools();
        pre.scrollTop = pre.scrollHeight;
        $('zenSearch').focus();
      }

      function buildItems(raw) {
        const q = raw.trim();
        const ql = q.toLowerCase();
        const first = q.charAt(0);
        if (first === '>' || first === '$') {
          const line = q.slice(1).trim();
          if (!line) return [cmdItem('Run', 'Type a command', 'ls · run · py print(1) · help', () => {}, { idle: true })];
          return [cmdItem('Run', line, 'Run in your space', gated('run commands', () => doShell(line)))];
        }
        if (first === '/') {
          const parts = ql.split(/\s+/);
          const word = parts[0];
          const arg = parts[1] || '';
          return SLASH.filter((c) => c.cmd.startsWith(word)).map((c) => cmdItem(c.help ? 'Help' : (c.theme ? 'Theme' : 'Open'), c.cmd, c.desc, () => {
            if (c.help) { showOut(HELP_TEXT.split('\n')); $('zenSearch').value = ''; sel = 0; renderTools(); return; }
            if (c.theme) {
              if (window.TinCanTheme) {
                if (arg === 'light' || arg === 'dark' || arg === 'system') window.TinCanTheme.set(arg);
                else window.TinCanTheme.toggle();
              }
              closeLauncher();
              return;
            }
            openTool(c.artcraftApp ? TOOLS.find((t) => t.artcraftApp === c.artcraftApp) : TOOLS.find((t) => t.id === c.tool));
          }, { complete: c.cmd }));
        }
        if (first === '@') {
          const m = q.match(/^@(\S*)(?:\s+([\s\S]*))?$/);
          const typed = (m ? m[1] : '').toLowerCase();
          const msg = m && m[2] ? m[2].trim() : '';
          const matches = people.filter((u) => u.handle.toLowerCase().startsWith(typed) || u.name.toLowerCase().includes(typed) && typed.length > 1);
          const exact = people.find((u) => u.handle.toLowerCase() === typed);
          if (!msg) {
            const list = matches.slice(0, 8).map((u) => cmdItem('Tag', '@' + u.handle, (u.verified ? 'verified · ' : '') + (u.name ? u.name + ' · ' : '') + u.role,
              () => { $('zenSearch').value = '@' + u.handle + ' '; sel = 0; renderTools(); $('zenSearch').focus(); }, { complete: '@' + u.handle + ' ' }));
            if (!list.length) list.push(cmdItem('Tag', '@' + typed, typed ? 'Not on the roster yet. Keep typing a message to tag them anyway.' : 'Nobody on the roster yet.', () => {}, { idle: true }));
            return list;
          }
          const target = exact || (matches.length === 1 ? matches[0] : null);
          const handle = target ? target.handle : (m ? m[1] : '');
          const text = '@' + handle + ' ' + msg;
          return [cmdItem('Send', 'Tag @' + handle + ' in the room', msg, gated('send messages in the room chat', () => doSend(text, '@' + handle)))];
        }
        const items = TOOLS.filter((t) => (!t.admin || isAdmin()) &&
          (activeCat === 'All' || t.cat === activeCat) &&
          (!ql || t.name.toLowerCase().includes(ql) || t.desc.toLowerCase().includes(ql) || (ql.length >= 4 && subseq(t.name.toLowerCase(), ql)))).map(toolItem);
        if (q) {
          items.push(cmdItem('Send', 'Send to room', q, gated('send messages in the room chat', () => doSend(q, ''))));
          items.push(cmdItem('Ask AI', 'Ask AI', q, gated('use the AI gateway', () => doAsk(q))));
          items.push(cmdItem('Board', 'Search the board', q, () => { if (requireIdentity('open the board')) doBoard(q); }));
        }
        return items;
      }
      function runSelected() {
        const it = filtered[sel];
        if (!it || it.idle) return;
        it.run();
      }
      function getGridColumns() {
        const ul = $('zenTools');
        if (!ul || !ul.classList.contains('zl-grid')) return 1;
        const tiles = Array.from(ul.querySelectorAll('li:not(.zl-cmd-row):not(.zl-empty)'));
        if (tiles.length < 2) return 1;
        const firstTop = Math.round(tiles[0].getBoundingClientRect().top);
        let cols = 0;
        for (let i = 0; i < tiles.length; i++) {
          if (Math.round(tiles[i].getBoundingClientRect().top) !== firstTop) break;
          cols++;
        }
        if (cols > 0) return cols;
        const tpl = window.getComputedStyle ? window.getComputedStyle(ul).gridTemplateColumns : '';
        const parsed = tpl ? tpl.trim().split(/\s+/).filter(Boolean).length : 1;
        return Math.max(1, parsed);
      }
      function syncViewModeUI() {
        const ul = $('zenTools');
        const toggle = $('zenViewToggle');
        const isGrid = viewMode === 'grid';
        if (ul) {
          ul.classList.toggle('zl-grid', isGrid);
          ul.classList.toggle('zl-list', !isGrid);
        }
        if (toggle) {
          toggle.textContent = isGrid ? '⊞ Grid' : '☰ List';
          toggle.setAttribute('aria-pressed', isGrid ? 'true' : 'false');
        }
      }
      function renderTools() {
        const raw = $('zenSearch').value;
        $('zenHint').hidden = !!raw.trim();
        filtered = buildItems(raw);
        sel = Math.min(sel, Math.max(0, filtered.length - 1));
        const ul = $('zenTools');
        syncViewModeUI();
        ul.innerHTML = '';
        if (!filtered.length) {
          const li = document.createElement('li');
          li.className = 'zl-empty';
          li.textContent = raw.trim().charAt(0) === '/' ? 'No such command. Try /help.' : 'Nothing by that name.';
          ul.appendChild(li);
          return;
        }
        filtered.forEach((t, i) => {
          const li = document.createElement('li');
          if (t.cmd) li.className = 'zl-cmd-row';
          const b = document.createElement('button');
          b.type = 'button';
          b.className = t.cmd ? 'zl-cmd' : 'zl-tile';
          b.setAttribute('role', 'option');
          b.setAttribute('aria-selected', i === sel ? 'true' : 'false');
          if (!t.cmd) {
            b.title = t.desc || t.name;
            const img = document.createElement('img');
            img.className = 'zl-icon';
            img.src = t.icon || '/assets/app-icons/workstation.svg';
            img.alt = '';
            img.loading = 'lazy';
            const nameEl = document.createElement('span');
            nameEl.className = 'zl-name';
            nameEl.textContent = t.name;
            const descEl = document.createElement('span');
            descEl.className = 'zl-desc';
            descEl.textContent = t.desc;
            const actEl = document.createElement('span');
            actEl.className = 'zl-act';
            actEl.textContent = t.act;
            b.appendChild(img);
            b.appendChild(nameEl);
            b.appendChild(descEl);
            b.appendChild(actEl);
          } else {
            b.innerHTML = '<span class="zl-name"></span><span class="zl-desc"></span><span class="zl-act"></span>';
            b.children[0].textContent = t.name;
            b.children[1].textContent = t.desc;
            b.children[2].textContent = t.act;
            b.children[1].style.gridColumn = '1';
            b.children[2].style.gridRow = '1 / span 2';
            b.children[2].style.gridColumn = '2';
          }
          b.addEventListener('click', () => { sel = i; runSelected(); });
          b.addEventListener('mousemove', () => { if (sel !== i) { sel = i; mark(); } });
          li.appendChild(b);
          ul.appendChild(li);
        });
      }
      function mark() {
        const btns = document.querySelectorAll('#zenTools button');
        btns.forEach((b, i) => {
          const active = i === sel;
          b.setAttribute('aria-selected', active ? 'true' : 'false');
          if (active && typeof b.scrollIntoView === 'function') {
            b.scrollIntoView({ block: 'nearest' });
          }
        });
      }
      let lastFocus = null;
      function openLauncher() {
        if (body.classList.contains('zen-launcher')) return;
        lastFocus = document.activeElement;
        $('zenSearch').value = '';
        sel = 0;
        renderTools();
        body.classList.add('zen-launcher');
        setTimeout(() => $('zenSearch').focus(), 60);
      }
      function closeLauncher(restoreFocus = true) {
        if (!body.classList.contains('zen-launcher')) return;
        body.classList.remove('zen-launcher');
        if (restoreFocus && lastFocus && lastFocus.focus) lastFocus.focus();
        if (!anyWindowOpen()) playQuietly();
      }
      // ---- Aeonik Apple Dock: Genie Hide/Show & Parabolic Magnification --------
      const dockActions = $('zenActions');
      const dockQuick = $('zenQuick');
      const dockTrigger = $('zenDockTrigger');
      const bottomHotzone = $('zenBottomHotzone');
      const dockButtons = dockQuick ? Array.from(dockQuick.querySelectorAll('button')) : [];
      const finePointerQuery = window.matchMedia ? window.matchMedia('(hover: hover) and (pointer: fine)') : { matches: false };
      const reducedMotionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
      let dockOpen = true;
      let dockPinned = true;
      let dockAutoHideTimer = null;
      let lastEdgeRevealAt = 0;
      let edgeRevealCooldownUntil = 0;

      function cancelDockAutoHide() {
        if (dockAutoHideTimer) {
          clearTimeout(dockAutoHideTimer);
          dockAutoHideTimer = null;
        }
      }
      function resetDockMagnification() {
        dockButtons.forEach((btn) => {
          btn.style.setProperty('--zd-scale', '1');
          btn.style.setProperty('--zd-lift', '0px');
        });
      }
      function setDockOpen(open, opts) {
        const next = !!open;
        dockOpen = next;
        if (opts && typeof opts.pinned === 'boolean') {
          dockPinned = opts.pinned;
        } else {
          dockPinned = next;
        }
        body.classList.toggle('zen-dock-open', dockOpen);
        if (dockTrigger) dockTrigger.setAttribute('aria-expanded', dockOpen ? 'true' : 'false');
        if (!dockOpen || dockPinned) cancelDockAutoHide();
        if (!dockOpen) resetDockMagnification();
      }
      function toggleDock() {
        if (dockOpen && !dockPinned && Date.now() - lastEdgeRevealAt < 400) {
          setDockOpen(true, { pinned: true });
          return;
        }
        const next = !dockOpen;
        if (!next) edgeRevealCooldownUntil = Date.now() + 450;
        setDockOpen(next, { pinned: next });
      }
      function isDockOpen() {
        return dockOpen;
      }
      function scheduleDockAutoHide(delayMs) {
        cancelDockAutoHide();
        if (dockPinned || !dockOpen) return;
        dockAutoHideTimer = setTimeout(() => {
          dockAutoHideTimer = null;
          if (dockPinned || !dockOpen) return;
          if (dockActions && (dockActions.matches(':hover') || dockActions.contains(document.activeElement))) return;
          setDockOpen(false, { pinned: false });
        }, typeof delayMs === 'number' ? delayMs : 650);
      }

      // Start shown briefly on initial load, then auto-hide with Genie effect
      setDockOpen(true, { pinned: false });
      scheduleDockAutoHide(2600);

      if (dockTrigger) {
        dockTrigger.addEventListener('click', (e) => {
          e.stopPropagation();
          toggleDock();
        });
      }
      if (bottomHotzone) {
        bottomHotzone.addEventListener('click', (e) => {
          e.stopPropagation();
          setDockOpen(true, { pinned: false });
          scheduleDockAutoHide(2400);
        });
      }
      if (dockActions) {
        dockActions.addEventListener('mouseenter', cancelDockAutoHide);
        dockActions.addEventListener('focusin', cancelDockAutoHide);
        dockActions.addEventListener('mouseleave', () => {
          dockPinned = false;
          scheduleDockAutoHide(650);
        });
        dockActions.addEventListener('focusout', (e) => {
          if (!dockActions.contains(e.relatedTarget)) {
            dockPinned = false;
            scheduleDockAutoHide(650);
          }
        });
      }
      document.addEventListener('pointerdown', (e) => {
        if (!dockOpen) return;
        if (dockActions && dockActions.contains(e.target)) return;
        if (bottomHotzone && bottomHotzone.contains(e.target)) return;
        if (e.target && e.target.closest && e.target.closest('.mesh-window')) {
          setDockOpen(false, { pinned: false });
        }
      }, { passive: true });
      if (dockQuick) {
        dockQuick.addEventListener('mousemove', (e) => {
          if (!finePointerQuery.matches || reducedMotionQuery.matches || !dockOpen) return;
          const radius = 110;
          dockButtons.forEach((btn) => {
            const rect = btn.getBoundingClientRect();
            const centerX = (rect.left + rect.right) / 2;
            const dist = Math.abs(e.clientX - centerX);
            if (dist < radius) {
              const t = 0.5 * (1 + Math.cos((Math.PI * dist) / radius));
              const scale = 1 + 0.36 * t;
              const lift = -10 * t;
              btn.style.setProperty('--zd-scale', scale.toFixed(3));
              btn.style.setProperty('--zd-lift', lift.toFixed(2) + 'px');
            } else {
              btn.style.setProperty('--zd-scale', '1');
              btn.style.setProperty('--zd-lift', '0px');
            }
          });
        });
        dockQuick.addEventListener('mouseleave', resetDockMagnification);
      }
      window.addEventListener('mousemove', (e) => {
        if (!finePointerQuery.matches || body.classList.contains('zen-launcher') || gateOpen()) return;
        const distFromBottom = window.innerHeight - e.clientY;
        if (distFromBottom <= 36) {
          if (Date.now() < edgeRevealCooldownUntil) return;
          cancelDockAutoHide();
          if (!dockOpen) {
            lastEdgeRevealAt = Date.now();
            setDockOpen(true, { pinned: false });
          }
        } else if (distFromBottom > 120 && dockOpen && !dockPinned && !dockAutoHideTimer) {
          scheduleDockAutoHide(650);
        }
      }, { passive: true });

      window.TinCanZen = {
        openLauncher,
        closeLauncher,
        toggleLauncher() {
          if (body.classList.contains('zen-launcher')) closeLauncher();
          else openLauncher();
        },
        openToolById(id) {
          const t = TOOLS.find((x) => x.id === id);
          if (t) openTool(t);
        },
        setDockOpen,
        toggleDock,
        isDockOpen,
      };
      $('zenMark').addEventListener('click', () => (body.classList.contains('zen-launcher') ? closeLauncher() : openLauncher()));
      $('zenLauncher').addEventListener('click', (e) => { if (e.target === $('zenLauncher')) closeLauncher(); });
      window.zenWatchHomeAd = function () {
        const billingTool = TOOLS.find((t) => t.id === 'win-billing');
        if (billingTool) openTool(billingTool);
        setTimeout(() => {
          if (typeof window.watchSponsoredAd === 'function') window.watchSponsoredAd();
        }, 120);
      };
      document.querySelectorAll('#zenQuick button').forEach((b) => b.addEventListener('click', () => {
        if (b.dataset.action === 'watch-ad') { window.zenWatchHomeAd(); return; }
        const id = b.dataset.tool;
        if (id === 'all') { openLauncher(); return; }
        const tool = TOOLS.find((t) => t.id === id);
        if (tool) openTool(tool);
      }));
      $('zenSearch').addEventListener('input', () => { sel = 0; setStatus(''); renderTools(); });
      if ($('zenCategories')) {
        $('zenCategories').querySelectorAll('button[data-cat]').forEach((btn) => {
          btn.addEventListener('click', () => {
            activeCat = btn.dataset.cat || 'All';
            $('zenCategories').querySelectorAll('button[data-cat]').forEach((b) => {
              b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
            });
            sel = 0;
            renderTools();
            $('zenSearch').focus();
          });
        });
      }
      if ($('zenViewToggle')) {
        $('zenViewToggle').addEventListener('click', () => {
          viewMode = viewMode === 'grid' ? 'list' : 'grid';
          renderTools();
          $('zenSearch').focus();
        });
      }

      function refreshJoin() {
        const u = (localStorage.getItem('tincan_username') || '').trim().replace(/^@+/, '');
        $('zenJoin').textContent = verified() && u ? '@' + u : 'Join the mesh';
        $('zenJoin').title = verified() && u ? 'Signed in as @' + u + ' · open tools' : 'Create your TinCan identity';
      }
      $('zenJoin').addEventListener('click', () => {
        if (verified()) openLauncher();
        else { gateArmed = true; classicOpenAccount && classicOpenAccount(true); }
      });
      refreshJoin();
      window.addEventListener('storage', refreshJoin);
      setInterval(refreshJoin, 4000);

      // ---- Keys, wheel, touch -------------------------------------------------------
      const typing = (el) => el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable);
      const gateOpen = () => { const m = $('accountSetupModal'); return m && !m.classList.contains('hidden'); };
      const feedHasFocus = () => !body.classList.contains('zen-launcher') && !anyWindowOpen() && !gateOpen();

      // The classic UI swallows Escape in the capture phase while unverified; listen on the same phase.
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && gateOpen() && !verified()) { e.preventDefault(); dismissGate(); }
      }, true);

      window.addEventListener('keydown', (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
          if (gateOpen()) return;
          e.preventDefault();
          body.classList.contains('zen-launcher') ? closeLauncher() : openLauncher();
          return;
        }
        if (body.classList.contains('zen-launcher')) {
          const inp = $('zenSearch');
          const inGrid = viewMode === 'grid' && filtered.length > 0 && !filtered[sel]?.cmd;
          const cols = inGrid ? getGridColumns() : 1;
          if (e.key === 'Escape') { e.preventDefault(); closeLauncher(); }
          else if (e.key === 'ArrowRight') {
            if (!filtered.length) return;
            if (inp && document.activeElement === inp && inp.value.length > 0 && inp.selectionStart < inp.value.length) return;
            e.preventDefault();
            sel = (sel + 1) % filtered.length;
            mark();
          }
          else if (e.key === 'ArrowLeft') {
            if (!filtered.length) return;
            if (inp && document.activeElement === inp && inp.value.length > 0 && inp.selectionStart > 0) return;
            e.preventDefault();
            sel = (sel - 1 + filtered.length) % filtered.length;
            mark();
          }
          else if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (filtered.length) {
              if (cols > 1) {
                const next = sel + cols;
                sel = next < filtered.length ? next : (sel % cols);
                if (sel >= filtered.length) sel = filtered.length - 1;
              } else {
                sel = (sel + 1) % filtered.length;
              }
              mark();
            }
          }
          else if (e.key === 'ArrowUp') {
            e.preventDefault();
            if (filtered.length) {
              if (cols > 1) {
                const prev = sel - cols;
                if (prev >= 0) {
                  sel = prev;
                } else {
                  const col = sel % cols;
                  const lastRowStart = Math.floor((filtered.length - 1) / cols) * cols;
                  sel = Math.min(filtered.length - 1, lastRowStart + col);
                }
              } else {
                sel = (sel - 1 + filtered.length) % filtered.length;
              }
              mark();
            }
          }
          else if (e.key === 'Enter') { e.preventDefault(); runSelected(); }
          else if (e.key === 'Tab' && filtered[sel] && filtered[sel].complete) { e.preventDefault(); $('zenSearch').value = filtered[sel].complete; sel = 0; renderTools(); }
          return;
        }
        if (typing(document.activeElement)) return;
        if (e.key === 'Escape' && anyWindowOpen() && !gateOpen()) {
          const focused = document.querySelector('.mesh-window.window-focused');
          if (focused && typeof minimizeWindow === 'function') { minimizeWindow(focused.id); e.preventDefault(); }
          return;
        }
        if (!feedHasFocus()) return;
        if (e.key === '/') { e.preventDefault(); openLauncher(); }
        else if (e.key === 'ArrowDown' || e.key === 'PageDown' || e.key === 'j') { e.preventDefault(); nextClip(); }
        else if (e.key === 'ArrowUp' || e.key === 'PageUp' || e.key === 'k') { e.preventDefault(); prevClip(); }
        else if (e.key === 'm') setSound(!soundOn);
        else if (e.key === ' ') { e.preventDefault(); video.paused ? playQuietly() : video.pause(); }
      });

      let wheelAcc = 0;
      let wheelLock = 0;
      window.addEventListener('wheel', (e) => {
        if (!feedHasFocus() || (e.target && e.target.closest && e.target.closest('.mesh-window'))) return;
        if (e.deltaY > 12) {
          setDockOpen(false, { pinned: false });
        } else if (e.deltaY < -12 && window.innerHeight - e.clientY <= 160) {
          setDockOpen(true, { pinned: false });
        }
        const now = Date.now();
        if (now < wheelLock) return;
        wheelAcc += e.deltaY;
        if (Math.abs(wheelAcc) > 70) {
          const goingDown = wheelAcc > 0;
          if (goingDown) {
            setDockOpen(false, { pinned: false });
            nextClip();
          } else {
            if (window.innerHeight - e.clientY <= 160) {
              setDockOpen(true, { pinned: false });
            }
            prevClip();
          }
          wheelAcc = 0;
          wheelLock = now + 900;
        }
      }, { passive: true });

      let touchY = null;
      $('zenStage').addEventListener('touchstart', (e) => { touchY = e.touches[0].clientY; }, { passive: true });
      $('zenStage').addEventListener('touchend', (e) => {
        if (touchY === null || !feedHasFocus()) return;
        const startY = touchY;
        const dy = e.changedTouches[0].clientY - startY;
        touchY = null;
        if (Math.abs(dy) > 50) {
          if (dy < 0) {
            setDockOpen(false, { pinned: false });
            nextClip();
          } else {
            if (window.innerHeight - startY <= 160) {
              setDockOpen(true, { pinned: true });
            }
            prevClip();
          }
        }
      }, { passive: true });

      document.addEventListener('visibilitychange', () => { if (document.hidden) video.pause(); else if (feedHasFocus()) playQuietly(); });

      document.documentElement.classList.remove('zen-boot');
    })();
  </script>
"""


def apply_zen_shell(html: str) -> str:
    """Inject the zen startup shell into the classic Mesh OS HTML (idempotent)."""
    if 'id="zenStage"' in html:
        return html
    head_end = html.find("</head>")
    body_end = html.rfind("</body>")
    if head_end == -1 or body_end == -1:
        return html
    html = html[:head_end] + ZEN_HEAD + html[head_end:]
    body_end = html.rfind("</body>")
    return html[:body_end] + ZEN_BODY + html[body_end:]
