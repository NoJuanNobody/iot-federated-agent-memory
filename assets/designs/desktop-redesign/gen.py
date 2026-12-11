import os, html
OUT = '/workspace/brand/tincan/desktop-redesign/html'
E = html.escape

CSS = r"""
*{box-sizing:border-box;margin:0;padding:0}
:root{--ease:cubic-bezier(.16,1,.3,1);
 --f-display:"Inter",system-ui,sans-serif;--f-ui:"Inter",system-ui,sans-serif;--f-mono:"JetBrains Mono",monospace;
 --r-key:5px;--r-sm:8px;--r-md:12px;--r-win:14px;--r-gate:16px}
.light{--ground:#ecf1e6;--surface:#ecf1e6;--raised:#f4f8f0;--paper:#ffffff;--ink:#111111;--muted:#4a4a4a;--faint:#5c5c5c;--accent:#111111;--on-accent:#ecf1e6;
 --hair:#111111;--hair-soft:rgba(17,17,17,.15);--title-unfocus:#e4eadd;--scrim:rgba(236,241,230,.72);
 --shadow:0 16px 40px rgba(0,0,0,.08);--shadow-focus:0 0 0 1px #111,0 0 0 4px rgba(17,17,17,.12),0 24px 56px rgba(0,0,0,.16);
 --sel:rgba(17,17,17,.07);--wash:none;--clip:linear-gradient(160deg,#9aa096,#4a4d48 50%,#1f211e)}
.dark{--ground:#080808;--surface:#0e0e0e;--raised:#151515;--paper:#1a1a1a;--ink:#f5f5f5;--muted:#a3a3a3;--faint:#737373;--accent:#f5f5f5;--on-accent:#080808;
 --hair:#2e2e2e;--hair-soft:rgba(255,255,255,.14);--title-unfocus:#0a0a0a;--scrim:rgba(8,8,8,.72);
 --shadow:0 24px 60px rgba(0,0,0,.65);--shadow-focus:0 0 0 1px #ffffff,0 0 0 4px rgba(255,255,255,.16),0 28px 68px rgba(0,0,0,.8);
 --sel:rgba(255,255,255,.08);--wash:none;--clip:linear-gradient(160deg,#5a5a5a,#262626 50%,#0c0c0c)}
body{width:1440px;height:900px;overflow:hidden;font-family:var(--f-ui);background:var(--ground);color:var(--ink);-webkit-font-smoothing:antialiased}
.desk{position:relative;width:1440px;height:900px;background:var(--ground);overflow:hidden}
.grain{display:none;position:absolute;inset:0;opacity:.06;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");pointer-events:none}
/* menu bar */
.menubar{position:absolute;top:0;left:0;right:0;height:34px;display:flex;align-items:center;gap:2px;padding:0 14px;border-bottom:1px solid var(--hair-soft);background:color-mix(in srgb,var(--ground) 88%,transparent);backdrop-filter:blur(10px);font-size:13px;z-index:50}
.mark{display:flex;align-items:center;gap:8px;font-family:var(--f-display);font-weight:600;font-size:15px;margin-right:14px;letter-spacing:.02em}
.ring{width:14px;height:14px;border:1.5px solid var(--ink);border-radius:50%;position:relative}
.ring:after{content:"";position:absolute;width:4px;height:4px;border-radius:50%;background:var(--accent);top:50%;left:50%;transform:translate(-50%,-50%)}
.mi{padding:5px 9px;border-radius:6px;color:var(--ink)}
.mi.open{background:var(--sel)}
.mr{margin-left:auto;display:flex;align-items:center;gap:14px;font-size:12px;color:var(--muted)}
.mr b{color:var(--ink);font-weight:500}
.dot{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--accent);margin-right:6px;vertical-align:1px}
.cmdk{display:flex;align-items:center;gap:8px;border:1px solid var(--hair);border-radius:999px;padding:3px 6px 3px 12px;color:var(--muted);min-width:190px}
.kbd{font-family:var(--f-ui);font-size:11px;border:1px solid var(--hair);border-radius:var(--r-key);padding:1px 6px;color:var(--faint);line-height:1.35;white-space:nowrap}
/* menus */
.menu{position:absolute;background:var(--raised);border:1px solid var(--hair);border-radius:10px;box-shadow:var(--shadow);padding:5px;font-size:13px;z-index:60;min-width:240px}
.menu .it{display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border-radius:6px;gap:24px;white-space:nowrap}
.menu .it.hl{background:var(--sel)}
.menu .sep{height:1px;background:var(--hair-soft);margin:4px 6px}
.menu .chk{width:14px;display:inline-block;color:var(--accent)}
.menu .sc{color:var(--faint);font-size:12px}
/* window */
.win{position:absolute;background:var(--surface);border:1px solid var(--hair);border-radius:var(--r-win);box-shadow:var(--shadow);overflow:hidden;display:flex;flex-direction:column}
.win.focus{box-shadow:var(--shadow-focus)}
.tb{height:36px;flex:0 0 36px;display:flex;align-items:center;gap:8px;padding:0 8px 0 14px;border-bottom:1px solid var(--hair);background:var(--surface)}
.win:not(.focus) .tb{background:var(--title-unfocus)}
.win:not(.focus) .tt{color:var(--faint)}
.tt{font-weight:600;font-size:13.5px;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tbadge{font-family:var(--f-mono);font-size:10px;border:1px solid var(--hair);border-radius:999px;padding:1px 7px;color:var(--muted);white-space:nowrap}
.tmeta{font-family:var(--f-mono);font-size:11px;color:var(--faint);white-space:nowrap}
.ctl{margin-left:auto;display:flex;gap:2px;flex-shrink:0}
.ctl span{width:26px;height:24px;display:grid;place-items:center;border-radius:999px;font-size:12px;color:var(--muted)}
.wb{flex:1;min-height:0;padding:14px;overflow:hidden;font-size:12.5px}
.h{font-family:var(--f-display);font-size:16px;font-weight:500;margin-bottom:6px}
.sub{color:var(--muted);font-size:12px}
.row{display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px solid var(--hair-soft)}
.row:last-child{border-bottom:0}
.mono{font-family:var(--f-mono);font-size:11.5px}
.chip{font-size:11px;border:1px solid var(--hair);border-radius:999px;padding:2px 9px;color:var(--muted);white-space:nowrap}
.chip.on{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.lab{font-size:10.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--faint)}
.spill{display:inline-flex;align-items:center;gap:6px;font-size:11px;border:1px solid var(--hair);border-radius:999px;padding:2px 9px;color:var(--muted);white-space:nowrap}
.spill:before{content:"";width:6px;height:6px;border-radius:50%;background:var(--ink)}
.card{background:var(--raised);border:1px solid var(--hair);border-radius:var(--r-md);padding:10px}
.btn{display:inline-block;font-size:12px;border:1px solid var(--hair);border-radius:999px;padding:4px 12px;color:var(--ink);white-space:nowrap}
.btn.pri{background:var(--ink);color:var(--ground);border-color:var(--ink)}
.term{white-space:pre;background:#000;color:#f5f5f5;font-family:var(--f-mono);font-size:11.5px;line-height:1.6;padding:12px 14px;height:100%;border:1.5px solid #fff;border-radius:12px}
.twrap{height:100%;padding:10px;background:var(--surface)}
.ttop{display:flex;align-items:center;gap:6px;margin:-4px 0 8px;padding-bottom:6px;border-bottom:1px solid #2e2e2e;color:#a3a3a3;font-size:10.5px}
.wb > div[style*="zoom"] .twrap,.wb > div[style*="zoom"] .term{height:auto}
.ttop i{width:9px;height:9px;border-radius:50%;background:#5a5a5a;display:inline-block}
.term .p{color:#ffffff;font-weight:700}
.term .d{color:rgba(245,245,245,.55)}
.bar{height:6px;border-radius:3px;background:var(--hair-soft);overflow:hidden}
.bar i{display:block;height:100%;background:var(--ink)}
.bar i.acc{background:var(--ink)}
.bar i:not(.acc){background:var(--muted)}
.av{width:26px;height:26px;border-radius:50%;border:1px solid var(--hair);display:grid;place-items:center;font-size:11px;color:var(--muted);flex-shrink:0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.ex{position:absolute;right:16px;bottom:10px;font-size:10.5px;color:var(--faint);letter-spacing:.03em;z-index:70}
/* dock */
.dock{position:absolute;left:50%;transform:translateX(-50%);bottom:22px;display:flex;align-items:center;gap:2px;padding:6px;border:1px solid var(--hair);border-radius:16px;background:color-mix(in srgb,var(--surface) 92%,transparent);backdrop-filter:blur(12px);box-shadow:var(--shadow);font-size:12px;z-index:40}
.dock span{padding:6px 10px;border-radius:10px;white-space:nowrap;color:var(--muted);position:relative}
.dock span.run{color:var(--ink)}
.dock span.run:after{content:"";position:absolute;left:50%;bottom:1px;width:4px;height:4px;margin-left:-2px;border-radius:50%;background:var(--accent)}
.dock .vr{width:1px;height:20px;background:var(--hair-soft);padding:0;margin:0 4px}
/* command bar */
.scrim{position:absolute;inset:34px 0 0 0;background:var(--scrim);backdrop-filter:blur(6px);z-index:55}
.cb{position:absolute;left:50%;top:108px;transform:translateX(-50%);width:720px;background:var(--raised);border:1px solid var(--hair);border-radius:var(--r-gate);box-shadow:var(--shadow-focus);z-index:56;overflow:hidden}
.cbin{display:flex;align-items:center;gap:12px;padding:16px 18px;border-bottom:1px solid var(--hair)}
.cbin .q{font-size:17px;flex:1;letter-spacing:.01em}
.caret{display:inline-block;width:2px;height:20px;background:var(--accent);vertical-align:-4px;margin-left:1px}
.grp{padding:6px 8px 2px}
.gl{font-size:10.5px;font-weight:600;text-transform:uppercase;color:var(--faint);padding:8px 10px 4px;letter-spacing:.08em}
.res{display:grid;grid-template-columns:22px 1fr auto;align-items:center;gap:10px;padding:7px 10px;border-radius:8px}
.res.sel{background:var(--sel)}
.res .nm{font-family:var(--f-display);font-size:15px;font-weight:500;white-space:nowrap}
.res .nm.ui{font-family:var(--f-ui);font-size:13px;font-weight:500}
.res .ds{color:var(--muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.res .act{font-size:11px;color:var(--faint);white-space:nowrap}
.res .ic{width:18px;height:18px;border:1px solid var(--hair);border-radius:5px;display:grid;place-items:center;font-size:10px;color:var(--muted)}
.res.sel .ic{border-color:var(--accent)}
.seldot{width:6px;height:6px;border-radius:50%;background:var(--accent);justify-self:center}
.cbf{display:flex;gap:16px;align-items:center;padding:10px 18px;border-top:1px solid var(--hair-soft);font-size:11.5px;color:var(--faint)}
/* clip */
.clip{position:absolute;width:300px;height:534px;left:50%;top:96px;transform:translateX(-50%);border-radius:14px;overflow:hidden;background:var(--clip);box-shadow:var(--shadow)}
.clip:before{content:"";position:absolute;inset:0;background:radial-gradient(70% 40% at 50% 35%,rgba(255,255,255,.22),transparent 70%)}
.cap{position:absolute;left:50%;transform:translateX(-50%);top:644px;width:420px;text-align:center}
.cap .t{font-family:var(--f-display);font-size:18px;font-weight:500}
.cap .m{font-size:12.5px;color:var(--muted);margin-top:4px;letter-spacing:.03em}
.prompt{position:absolute;left:50%;transform:translateX(-50%);top:712px;width:520px;display:flex;align-items:center;gap:10px;border-bottom:1px solid var(--hair);padding:8px 2px;color:var(--faint);font-size:14px}
.side{position:absolute;top:70px;width:250px;font-size:12px}
.side .tmeta{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block}
.side .lbl{text-transform:uppercase;font-weight:600;letter-spacing:.08em;font-size:10.5px!important;font-size:11px;color:var(--faint);letter-spacing:.03em;margin-bottom:8px}
"""

def page(theme, body, title='x'):
    return f'<!doctype html><html><head><meta charset="utf-8"><title>{title}</title><style>{CSS}</style></head><body class="{theme}">{body}</body></html>'

MENUS = ['TinCan','File','Edit','View','Window','Mesh','Go','Help']
def menubar(theme, open_menu=None, peers=6):
    items = ''.join(f'<span class="mi{" open" if m==open_menu else ""}">{m}</span>' for m in MENUS)
    return f'''<div class="menubar"><div class="mark"><span class="ring"></span>TinCan</div>{items}
<div class="mr"><span><span class="dot"></span><b>{peers} peers</b> · mesh synced 4s ago</span><span>local node · :8787</span><span>1,240 credits</span><span>@example-user</span>
<span class="cmdk">Search, @message, &gt; run…<span style="margin-left:auto" class="kbd">⌘K</span></span></div></div>'''

def view_menu(theme):
    VX=196
    sysck = '<span class="chk">●</span>'
    return f'''<div class="menu" style="left:{VX}px;top:42px;width:260px">
<div class="it"><span>Command Bar</span><span class="sc">⌘K</span></div>
<div class="it"><span>Show Dock</span><span class="sc">⌥⌘D</span></div>
<div class="it"><span>Show Feed on Desktop</span><span class="sc"></span></div>
<div class="sep"></div>
<div class="it hl"><span>Appearance</span><span class="sc">›</span></div>
<div class="it"><span>Tile 2×2</span><span class="sc">⌃⌥1</span></div>
<div class="it"><span>Split Side by Side</span><span class="sc">⌃⌥2</span></div>
<div class="it"><span>Free Layout</span><span class="sc">⌃⌥0</span></div>
<div class="sep"></div>
<div class="it"><span>Enter Full Screen</span><span class="sc">⌃⌘F</span></div>
<div class="it"><span>Zoom In / Out</span><span class="sc">⌘+ / ⌘−</span></div></div>
<div class="menu" style="left:{VX+264}px;top:152px;width:220px">
<div class="it"><span>{sysck if theme=="system" else '<span class="chk"></span>'} System (follows macOS)</span></div>
<div class="it{" hl" if theme=="light" else ""}"><span>{sysck if theme=="light" else '<span class="chk"></span>'} Light · Celadon</span><span class="sc"></span></div>
<div class="it{" hl" if theme=="dark" else ""}"><span>{sysck if theme=="dark" else '<span class="chk"></span>'} Dark · Monochrome</span><span class="sc"></span></div>
<div class="sep"></div><div class="it"><span class="sc">Toggle Light / Dark</span><span class="sc">⇧⌘L</span></div><div class="it"><span class="sc">Terminal stays dark in both</span></div></div>'''

DOCK = ['Watch party','Talk','Board','Workstation','AI Copilot','AI Hub','3D Studio','Node Studio','Terminal','Arena','Network','Quests','Tokens & Ads']
def dock(running=()):
    s = ''.join(f'<span class="{"run" if d in running else ""}">{E(d)}</span>' for d in DOCK)
    return f'<div class="dock">{s}<span class="vr"></span><span>All tools <span class="kbd">⌘K</span></span></div>'

def win(title, body, x, y, w, h, focus=False, badge='', meta='', pad=True):
    b = f'<span class="tbadge">{E(badge)}</span>' if badge else ''
    m = f'<span class="tmeta">{meta}</span>' if meta else ''
    return f'''<div class="win{" focus" if focus else ""}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">
<div class="tb"><span class="tt">{E(title)}</span>{b}{m}<div class="ctl"><span title="Pop out">↗</span><span>□</span><span>✕</span></div></div>
<div class="wb" style="{"" if pad else "padding:0"}">{body}</div></div>'''

# ---- window bodies (example data only) ----
def b_board():
    posts=[('#crdt-sync','Merging two offline memory graphs: LWW vs OR-Set for edges','@juno · 14 replies · 2h'),
           ('#graphrag','PageRank over board topics — multi-hop path search notes','@kai · 9 replies · 5h'),
           ('#edge-pi','Slim node on a Pi 4: what to drop from the install','@river · 6 replies · 1d'),
           ('#paper','Figure 3 draft: sync sequence between two peers','@mo · 3 replies · 1d')]
    rows=''.join(f'<div class="row"><span class="chip">{t}</span><div style="flex:1;min-width:0"><div style="font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{E(p)}</div><div class="sub">{m}</div></div></div>' for t,p,m in posts)
    return f'''<div class="card" style="display:flex;align-items:center;gap:8px;padding:8px 10px;margin-bottom:10px"><span class="sub">⌕</span><span class="chip on">#crdt-sync</span><span class="sub" style="flex:1">/search merge…</span><span class="kbd">sort: Hot</span></div>
<div style="display:flex;gap:6px;margin-bottom:6px"><span class="chip">#graphrag</span><span class="chip">@agent-scout</span><span class="chip">/search bm25</span><span class="chip">/thread + New</span></div>{rows}'''

def b_arena():
    return '''<div class="sub" style="margin-bottom:8px">Prompt · “Summarize the last 3 sync conflicts on this node”</div>
<div class="grid2"><div class="card"><div style="display:flex;flex-wrap:wrap;gap:4px 10px;justify-content:space-between;margin-bottom:6px"><b style="font-weight:600">Model A</b><span class="tmeta">llama-3.1-8b · 1.2s</span></div><div class="sub" style="line-height:1.5">Three conflicts, all on edge weights between #crdt-sync and #paper. Two resolved by timestamp, one held for review.</div></div>
<div class="card"><div style="display:flex;flex-wrap:wrap;gap:4px 10px;justify-content:space-between;margin-bottom:6px"><b style="font-weight:600">Model B</b><span class="tmeta">mistral-small · 0.9s</span></div><div class="sub" style="line-height:1.5">Conflicts: 3. Resolved automatically: 2 (last-writer-wins). Pending: 1 edge, awaiting a peer vote.</div></div></div>
<div style="display:flex;gap:8px;margin-top:10px;align-items:center"><span class="btn">A is better</span><span class="btn">Tie</span><span class="btn">B is better</span><span class="sub" style="margin-left:auto">duel cost · 4 credits</span></div>'''

def b_terminal():
    return '''<div class="term"><div class="d">tincan · local node · example session</div><div><span class="p">$</span> tincan status</div><div>node   studio-mac   relay  local:8787 (fallback: hosted)</div><div>peers  6 online · 2 pinned · mesh synced 4s ago</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen   wants to  run “sync memory graph”   <span class="d">[pending]</span></div><div><span class="p">$</span> tincan credits</div><div>gateway balance   1,240 credits</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div></div>'''

def b_network():
    peers=[('SM','studio-mac','this device','pinned'),('PK','pi-kitchen','Pi 4 · slim','pinned'),('NB','node-b','laptop','tofu'),('N7','node-07','phone','tofu'),('LB','lab-box','desktop','—')]
    rows=''.join(f'<div class="row"><span class="av">{a}</span><div style="flex:1"><div style="font-weight:500">{n}</div><div class="sub">{d}</div></div><span class="chip{" on" if k=="pinned" else ""}">{k}</span><span class="tmeta">{"● online" if i<4 else "○ 2h"}</span></div>' for i,(a,n,d,k) in enumerate(peers))
    return f'<div style="display:flex;justify-content:space-between;margin-bottom:4px"><span class="sub">Peers on the mesh</span><span class="sub">CRDT keys 1,482 · edges 3,907</span></div>{rows}'

def b_quests():
    qs=[('Spot the fake redelivery text','Ch. 1 · 120 XP',80),('Pin a contact key','Ch. 2 · 60 XP',100),('Run your own node','Ch. 3 · 200 XP',35)]
    rows=''.join(f'<div class="row"><div style="flex:1"><div style="font-weight:500">{E(t)}</div><div class="sub">{m}</div></div><div class="bar" style="width:120px"><i class="{"acc" if p<100 else ""}" style="width:{p}%"></i></div></div>' for t,m,p in qs)
    return f'<div style="display:flex;align-items:baseline;gap:10px;margin-bottom:6px"><span class="h" style="margin:0">Lights On · Season 1</span><span class="sub">1,450 / 2,000 XP</span></div>{rows}'

def b_talk():
    msgs=[('@juno','pushed the slim-node notes to #edge-pi'),('@kai','arena duel results look stable now'),('@example-user','@juno thanks, testing on the Pi tonight')]
    rows=''.join(f'<div class="row" style="align-items:flex-start"><span class="av">{u[1].upper()}</span><div><b style="font-weight:600">{u}</b> <span class="sub">#main</span><div>{E(m)}</div></div></div>' for u,m in msgs)
    return rows+'<div class="card" style="margin-top:8px;color:var(--faint)">Message #main · @ to tag · 📞 call</div>'.replace('📞 call','Start call')

def b_tv():
    return '<div style="display:flex;gap:12px;height:100%"><div style="width:120px;height:100%;border-radius:10px;background:var(--clip)"></div><div style="flex:1"><div class="h">Watch party</div><div class="sub" style="margin-bottom:8px">4 watching · example clip</div><div style="display:flex;gap:6px"><span class="chip">◎ 12</span><span class="chip">↺ 3</span><span class="chip on">Now playing</span></div></div></div>'

def b_workstation():
    files=['~/.space/','  notes/','    sync-conflicts.md','  sandbox/','    run.py','  topic/crdt-sync/']
    tree=''.join(f'<div class="mono" style="padding:2px 0;{"color:var(--ink);font-weight:600" if "conflicts" in f else "color:var(--muted)"}">{E(f)}</div>' for f in files)
    return f'<div style="display:flex;gap:12px;height:100%"><div style="width:42%;border-right:1px solid var(--hair-soft)">{tree}</div><div style="flex:1"><div class="mono" style="color:var(--faint);margin-bottom:6px">sync-conflicts.md · j/k move · h/l fold</div><div class="mono" style="line-height:1.6"># Conflicts (example)<br>- edge #crdt-sync→#paper<br>&nbsp;&nbsp;held for peer vote</div></div></div>'

def b_copilot():
    return '<div class="card" style="margin-bottom:8px"><b style="font-weight:600">You</b><div class="sub">Draft a diff that adds a sync badge to Board posts.</div></div><div class="card"><b style="font-weight:600">Copilot</b> <span class="tmeta">router → model A · est. 3 credits</span><div class="mono" style="margin-top:6px;color:var(--muted)">+ &lt;span class="sync-badge"&gt;synced&lt;/span&gt;<br>~ board.space · 1 file changed</div></div>'

def b_aihub():
    return '<div class="term" style="height:auto;border-radius:10px;margin-bottom:10px"><span class="p">tincan ask</span> what changed on the mesh today?</div><div class="grid2"><div class="card"><div class="sub">Ad credits</div><div class="h" style="margin:2px 0 0">1,240</div></div><div class="card"><div class="sub">Workflows</div><div class="h" style="margin:2px 0 0">3 running</div></div></div>'

def b_3d():
    return '<div style="display:flex;gap:12px;height:100%"><div style="flex:1;border:1px solid var(--hair-soft);border-radius:10px;display:grid;place-items:center;background:repeating-linear-gradient(0deg,transparent 0 23px,var(--hair-soft) 23px 24px),repeating-linear-gradient(90deg,transparent 0 23px,var(--hair-soft) 23px 24px)"><div style="width:70px;height:70px;border:1.5px solid var(--ink);transform:rotate(45deg) skew(-8deg,-8deg)"></div></div><div style="width:38%"><div class="sub">Model</div><div style="font-weight:500;margin-bottom:6px">tin-can.glb</div><div class="sub">Rodin job · done</div><div class="sub">Audit · passed</div></div></div>'

def b_nodes():
    return '<div style="position:relative;height:100%;background:radial-gradient(var(--hair-soft) 1px,transparent 1px) 0 0/16px 16px;border-radius:10px"><div class="card" style="position:absolute;left:10px;top:12px;width:120px"><div class="sub">Prompt</div>tin can on a desk</div><div class="card" style="position:absolute;left:170px;top:44px;width:110px"><div class="sub">Image ×4</div><div style="height:30px;border-radius:6px;background:linear-gradient(90deg,#8a8a8a,#3a3a3a)"></div></div><svg style="position:absolute;left:0;top:0;width:100%;height:100%" ><path d="M132 40 C150 40,150 70,170 70" stroke="var(--accent)" fill="none" stroke-width="1.5"/></svg></div>'

def b_tokens():
    return '<div class="grid2" style="margin-bottom:10px"><div class="card"><div class="sub">Balance</div><div class="h" style="margin:2px 0 0">1,240 credits</div></div><div class="card"><div class="sub">Earned today</div><div class="h" style="margin:2px 0 0">+60</div></div></div><div style="display:flex;gap:8px"><span class="btn pri">Watch an ad · +20</span><span class="btn">History</span></div><div class="sub" style="margin-top:8px">No subscriptions. Credits pay for AI runs.</div>'

def b_mod():
    return '<div class="row"><div style="flex:1"><div style="font-weight:500">Report · spam link in #main</div><div class="sub">hxxps://parcel-fee-hold[.]example · from +1 (213) 555-0147</div></div><span class="btn">Hide</span></div><div class="row"><div style="flex:1"><div style="font-weight:500">Broadcast</div><div class="sub">none active</div></div><span class="btn">New</span></div>'

WINDOWS = [
 ('Watch party','win-tv','mesh_os_ui.py:1172',b_tv,''),
 ('Talk','chat','mesh_os_ui.py:3898 focusChatWindow',b_talk,'#main'),
 ('Board','win-board','mesh_os_ui.py:2089',b_board,'GraphRAG'),
 ('Workstation','win-agentspace','mesh_os_ui.py:2522',b_workstation,'.space'),
 ('AI Copilot','win-copilot','copilot_ui.py:3028',b_copilot,''),
 ('AI Hub','win-ai-home','mesh_os_ui.py:3068',b_aihub,''),
 ('3D Studio','win-workstation','workstation_ui.py:3694',b_3d,''),
 ('Node Studio','win-nodes','node_studio_ui.py:9739',b_nodes,''),
 ('Terminal','win-terminal','mesh_os_ui.py:1128',b_terminal,'always dark'),
 ('Arena','win-arena','mesh_os_ui.py:1262',b_arena,'A/B'),
 ('Network','win-network','mesh_os_ui.py:2435',b_network,'6 peers'),
 ('Quests','win-quests','mesh_os_ui.py:1519',b_quests,'XP'),
 ('Tokens & Ads','win-billing','token_vault_ui.py:838',b_tokens,''),
 ('Moderate','win-moderator','mesh_os_ui.py:1757',b_mod,'admin'),
]

def ex(): return '<div class="ex">Example data · mockup of main f5fb558 · not real users</div>'

def home(theme):
    body = f'''<div class="desk"><div class="grain"></div>{menubar(theme,"View")}
<div class="side" style="left:40px"><div class="lbl">On the mesh</div>{b_network().split("</div>",1)[1] if False else ""}
<div class="card" style="padding:10px 12px;margin-bottom:8px"><div class="sub">This node</div><div style="font-weight:500">studio-mac · local</div><div class="tmeta">relay local:8787</div></div>
<div class="card" style="padding:10px 12px;margin-bottom:8px"><div class="sub">Approval gate</div><div style="font-weight:500">1 action waiting</div><div class="tmeta">pi-kitchen · sync graph</div><div style="margin-top:8px;display:flex;gap:6px"><span class="btn pri">Approve</span><span class="btn">Dismiss</span></div></div>
<div class="card" style="padding:10px 12px"><div class="sub">Pinned contacts</div><div class="row"><span class="av">PK</span>pi-kitchen<span class="tmeta" style="margin-left:auto">● online</span></div><div class="row"><span class="av">NB</span>node-b<span class="tmeta" style="margin-left:auto">● online</span></div></div></div>
<div class="side" style="right:40px"><div class="lbl">Recent</div>
<div class="card" style="padding:10px 12px;margin-bottom:8px"><div style="font-weight:500">Board · #crdt-sync</div><div class="sub">3 new replies</div></div>
<div class="card" style="padding:10px 12px;margin-bottom:8px"><div style="font-weight:500">Arena · duel #42</div><div class="sub">waiting on your vote</div></div>
<div class="card" style="padding:10px 12px"><div class="sub">Gateway</div><div style="font-weight:500">1,240 credits</div><div class="bar" style="margin-top:6px"><i class="acc" style="width:62%"></i></div></div></div>
<div class="clip"></div><div class="cap"><div class="t">Example clip · a tin can on a windowsill</div><div class="m">@example-creator · 2 of 9</div></div>
<div class="prompt"><span>⌕</span><span style="flex:1">Search, @message, &gt; run…</span><span class="kbd">⌘K</span></div>
{dock(("Board","Terminal"))}{footer()}{view_menu(theme)}{ex()}</div>'''
    return page(theme, body)

def cmdbar(theme):
    def r(ic,nm,ds,act,sel=False,ui=False):
        return f'<div class="res{" sel" if sel else ""}"><span class="ic">{ic}</span><div style="min-width:0;display:flex;align-items:baseline;gap:10px"><span class="nm{" ui" if ui else ""}">{nm}</span><span class="ds">{E(ds)}</span></div><span class="act">{act}</span></div>'
    groups = f'''
<div class="grp"><div class="gl">Windows</div>
{r("A","Arena","Run Arena, vote A/B & Context Palace inventory","Open ↵",True)}
{r("Q","Quests","Quests, XP and rankings","Open")}
{r("B","Board","Omni-bar, AI suggestions, curated feed & threads","Open")}</div>
<div class="grp"><div class="gl">Commands</div>
{r("/","/arena","AI models, routing and duels","⇥ complete",ui=True)}
{r("◐","Appearance: Dark · Monochrome",("Currently Light" if theme=="light" else "Currently Dark")+" · View › Appearance","⇧⌘L",ui=True)}</div>
<div class="grp"><div class="gl">People</div>
{r("@","@arin-example","verified · example peer · agent","⇥ tag",ui=True)}</div>
<div class="grp" style="padding-bottom:8px"><div class="gl">Actions</div>
{r("↗","Send to room","“ar” → #main","Send",ui=True)}
{r("✦","Ask AI","“ar” via the AI gateway","Ask",ui=True)}
{r("⌕","Search the board","“ar” in topics, posts and the graph","Board",ui=True)}</div>'''
    if theme=='dark':
        groups = groups.replace('Appearance: Dark · Monochrome','Appearance: Light · Celadon')
    body = f'''<div class="desk"><div class="grain"></div>{menubar(theme)}<div class="clip"></div><div class="cap"><div class="t">Example clip · a tin can on a windowsill</div><div class="m">@example-creator · 2 of 9</div></div>{dock(("Board","Terminal"))}
<div class="scrim"></div><div class="cb"><div class="cbin"><span style="color:var(--faint)">⌕</span><span class="q">ar<span class="caret"></span></span><span class="chip">All</span><span class="kbd">esc</span></div>
{groups}
<div class="cbf"><span><span class="kbd">↑</span> <span class="kbd">↓</span> move</span><span><span class="kbd">↵</span> open</span><span><span class="kbd">⇥</span> complete</span><span><span class="kbd">@</span> message</span><span><span class="kbd">&gt;</span> run</span><span><span class="kbd">/</span> commands</span><span style="margin-left:auto"><span class="kbd">esc</span> close</span></div></div>{ex()}</div>'''
    return page(theme, body)

def tiled(theme):
    g=14; top=40+g; W=(1440-3*g)//2; H=(812-top-g)//2
    body = f'''<div class="desk"><div class="grain"></div>{menubar(theme,None)}
{win("Board",b_board(),g,top,W,H,True,"GraphRAG","#crdt-sync")}
{win("Arena",b_arena(),2*g+W,top,W,H,False,"A/B","duel #42")}
{win("Terminal",b_terminal(),g,top+H+g,W,H,False,"always dark","studio-mac",pad=False)}
{win("Network",b_network(),2*g+W,top+H+g,W,H,False,"6 peers","mesh synced 4s ago")}
{dock(("Board","Arena","Terminal","Network"))}{footer()}{ex()}</div>'''
    return page(theme, body)

def allwin(theme, strip_theme):
    cols=4; g=16; x0=40; y0=120; w=(1440-2*x0-(cols-1)*g)//cols; h=250
    cells=''
    for i,(n,wid,src,fn,badge) in enumerate(WINDOWS):
        c=i%cols; r=i//cols
        x=x0+c*(w+g); y=y0+r*(h+38)
        cells+=win(n,f'<div style="zoom:.7;height:100%">{fn()}</div>',x,y,w,h,i==0,badge,pad=(n!="Terminal"))
        cells+=f'<div class="tmeta" style="position:absolute;left:{x+2}px;top:{y+h+5}px">{wid} · {src}</div>'
    # strip in other mode, rendered as iframe-less: separate block with class
    strip=''.join(win(n,f'<div style="zoom:.6;height:100%">{fn()}</div>',40+i*(272+12),0,272,170,i==0,b,pad=(n!="Terminal")) for i,(n,wid,src,fn,b) in enumerate([WINDOWS[2],WINDOWS[9],WINDOWS[8],WINDOWS[10],WINDOWS[11]]))
    body=f'''<div class="desk" style="height:1560px"><div class="grain"></div>
<div style="position:absolute;left:40px;top:36px"><div style="font-family:var(--f-display);font-size:28px;font-weight:500">Every launcher window, one frame</div><div class="sub" style="margin-top:6px;font-size:13px">14 windows from the ⌘K launcher (zen_shell.py TOOLS). Same 36px titlebar, 14px radius, 1px hairline, ↗ □ ✕ controls. Bodies use the shell tokens; Terminal stays black in both modes.</div></div>
{cells}
<div style="position:absolute;left:{x0+2*(w+g)}px;top:{y0+3*(h+38)}px;width:{2*w+g}px;height:{h}px;border:1px dashed var(--hair);border-radius:var(--r-win);padding:18px 20px">
<div style="font-family:var(--f-display);font-size:17px;margin-bottom:8px">Also in the Window menu (not in the ⌘K list today)</div>
<div class="sub" style="line-height:1.7;font-size:12.5px">TinCan Browser · win-browser (browser_ui.py:665)<br>Localhost &amp; .space Pages · win-localhost (localhost_ui.py:469)<br>Encrypted Chat · win-comms (mesh_os_ui.py:1448)<br>Video &amp; Voice Call · win-call (mesh_os_ui.py:1377)<br>Admin Treasury · win-admin-treasury (admin_treasury_ui.py:177, admin)</div>
<div class="sub" style="margin-top:8px">Proposal: add these five to the launcher so ⌘K and the Window menu list the same set.</div></div>
<div class="{strip_theme}" style="position:absolute;left:0;right:0;top:1290px;height:270px;background:var(--wash),var(--ground);color:var(--ink);border-top:1px solid var(--hair)">
<div style="position:absolute;left:40px;top:22px;font-family:var(--f-display);font-size:18px">Same frame in {"light · Celadon" if strip_theme=="light" else "dark · Ink & Paper"}</div>
<div style="position:absolute;left:0;right:0;top:62px;height:180px">{strip}</div>{ex()}</div></div>'''
    return page(theme, body).replace('body{width:1440px;height:900px','body{width:1440px;height:1560px')

# ===== v2 monochrome overrides =====
CSS += r"""
.menubar{height:40px;gap:4px;background:var(--ground);border-bottom:1px solid var(--hair)}
.mi{padding:5px 8px}
.rp{font-family:var(--f-mono);font-size:11px;border:1px solid var(--hair);border-radius:999px;padding:3px 9px;color:var(--muted);white-space:nowrap}
.rp.on{background:var(--accent);color:var(--on-accent);border-color:var(--accent)}
.tp{font-family:var(--f-mono);font-size:10.5px;letter-spacing:.06em;border:1px solid var(--ink);border-radius:999px;padding:3px 10px;color:var(--ink);white-space:nowrap;font-weight:600}
.foot{position:absolute;left:0;right:0;bottom:0;height:24px;border-top:1px solid var(--hair);display:flex;align-items:center;gap:18px;padding:0 14px;font-family:var(--f-mono);font-size:10.5px;color:var(--faint);background:var(--ground);z-index:45}
.foot b{color:var(--ink);font-weight:500}
.foot .wd:before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--ink);margin-right:6px;vertical-align:1px}
.dock{bottom:36px}
.ex{bottom:5px;z-index:80}
.scrim{inset:40px 0 24px 0}
.cb{width:760px;top:96px;background:var(--surface)}
.cbin{padding:14px}
.field{flex:1;display:flex;align-items:center;gap:10px;background:var(--paper);border:1px solid var(--hair);border-radius:12px;padding:10px 12px;font-size:15px}
.res{grid-template-columns:22px 1fr auto auto}
.res .nm{font-family:var(--f-ui);font-size:13.5px;font-weight:600}
.res.sel{background:var(--paper);outline:1px solid var(--hair)}
.res .rt{font-family:var(--f-ui);font-size:10.5px;border:1px solid var(--hair);border-radius:999px;padding:1px 8px;color:var(--muted);white-space:nowrap}
.res.sel .rt{background:var(--accent);color:var(--on-accent);border-color:var(--accent)}
.res.sel .ic{border-color:var(--ink);color:var(--ink)}
"""
MENUS = ['File','Edit','View','Window','Mesh','Go','Help']
def menubar(theme, open_menu=None, peers=6, route=None):
    items=''.join(f'<span class="mi{" open" if m==open_menu else ""}">{m}</span>' for m in MENUS)
    routes=['tools ⌘K','/terminal','/ai','/copilot','/board','/arena']
    rp=''.join(f'<span class="rp{" on" if r==route else ""}">{r}</span>' for r in routes)
    tp='DARK · MONOCHROME B&amp;W' if theme=='dark' else 'LIGHT · CELADON'
    return f'''<div class="menubar"><div class="mark"><span class="ring"></span><span style="font-family:var(--f-ui);font-weight:700;font-size:14px;letter-spacing:-.01em">TinCan</span></div>{items}
<div style="display:flex;gap:5px;margin-left:16px">{rp}</div>
<div class="mr"><span class="tp">{tp}</span><span class="rp" style="color:var(--ink)">VAULT · 1,240 cr</span><span class="spill">{peers} peers</span><span>@example-user</span></div></div>'''
def footer():
    return '<div class="foot"><span class="wd"><b>mesh online</b></span><span>local node studio-mac · :8787</span><span>relay fallback hosted</span><span>synced 4s ago</span><span>1 action awaiting approval</span></div>'
def term_wrap(inner, label='tincan · local node · example session'):
    return f'<div class="twrap"><div class="term"><div class="ttop"><i></i><i></i><i></i><span style="margin-left:6px">{label}</span></div>{inner}</div></div>'
def b_terminal():
    return term_wrap('<div><span class="p">$</span> tincan status</div><div>node   studio-mac   relay  local:8787 (fallback: hosted)</div><div>peers  6 online · 2 pinned · mesh synced 4s ago</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen   wants to  run “sync memory graph”   <span class="d">[pending]</span></div><div><span class="p">$</span> tincan credits</div><div>gateway balance   1,240 credits</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div>')
def c_terminal_v2():
    return term_wrap('<div><span class="p">$</span> tincan status</div><div>node   studio-mac</div><div>peers  6 online · 2 pinned</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen  sync graph</div><div class="d">   [pending approval]</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div>','example session')
def b_aihub():
    return '<div class="term" style="height:auto;margin-bottom:10px"><span class="p">tincan ask</span> what changed on the mesh today?</div><div class="grid2"><div class="card"><div class="lab">Ad credits</div><div class="h" style="margin:2px 0 0">1,240</div></div><div class="card"><div class="lab">Workflows</div><div class="h" style="margin:2px 0 0">3 running</div></div></div>'
for i,w in enumerate(WINDOWS):
    if w[0]=='Terminal': WINDOWS[i]=(w[0],w[1],w[2],b_terminal,w[4])
    if w[0]=='AI Hub': WINDOWS[i]=(w[0],w[1],w[2],b_aihub,w[4])

def cmdbar(theme):
    def r(ic,nm,ds,rt,act,sel=False):
        return f'<div class="res{" sel" if sel else ""}"><span class="ic">{ic}</span><div style="min-width:0;display:flex;align-items:baseline;gap:10px"><span class="nm">{nm}</span><span class="ds">{E(ds)}</span></div><span class="rt">{rt}</span><span class="act">{act}</span></div>'
    other = 'Light · Celadon' if theme=='dark' else 'Dark · Monochrome'
    cur = 'Dark' if theme=='dark' else 'Light'
    groups=f'''
<div class="grp"><div class="gl">Windows</div>
{r("A","Arena","Run Arena, vote A/B & Context Palace inventory","/arena","↵ open",True)}
{r("Q","Quests","Quests, XP and rankings","/quests","open")}
{r("B","Board","Topics, threads and the knowledge graph","/board","open")}</div>
<div class="grp"><div class="gl">Commands</div>
{r("◐","Appearance: "+other,"Currently "+cur+" · View › Appearance","⇧⌘L","toggle")}</div>
<div class="grp"><div class="gl">People</div>
{r("@","@arin-example","verified · example peer · agent","@","⇥ tag")}</div>
<div class="grp"><div class="gl">Actions</div>
{r("↗","Send to room","“ar” → #main","#main","send")}
{r("✦","Ask AI","“ar” via the AI gateway","ask","ask")}
{r("⌕","Search the board","“ar” in topics, posts and the graph","/search","board")}</div>
<div class="grp" style="padding:4px 14px 12px"><div class="gl" style="padding-left:0">Inline terminal · &gt; run</div>
<div class="term" style="height:auto;padding:8px 12px"><div><span class="p">&gt;</span> ls ~/.space/notes</div><div class="d">sync-conflicts.md   paper-figures.md   edge-pi.md</div></div></div>'''
    body=f'''<div class="desk">{menubar(theme,route="tools ⌘K")}<div class="clip"></div><div class="cap"><div class="t">Example clip · a tin can on a windowsill</div><div class="m">@example-creator · 2 of 9</div></div>{dock(("Board","Terminal"))}{footer()}
<div class="scrim"></div><div class="cb"><div class="cbin"><div class="field"><span style="color:var(--faint)">⌕</span><span>ar<span class="caret"></span></span><span style="margin-left:auto;color:var(--faint);font-size:12px">Search, @message, &gt; run, / commands</span></div><span class="kbd">esc</span></div>
{groups}
<div class="cbf"><span><span class="kbd">↑</span> <span class="kbd">↓</span> move</span><span><span class="kbd">↵</span> open</span><span><span class="kbd">⇥</span> complete</span><span><span class="kbd">@</span> message</span><span><span class="kbd">&gt;</span> run</span><span><span class="kbd">/</span> commands</span><span style="margin-left:auto"><span class="kbd">esc</span> close</span></div></div>{ex()}</div>'''
    return page(theme, body)

files={}
for t in ('light','dark'):
    files[f'DR_01_home_{t}']=home(t)
    files[f'DR_02_command_bar_{t}']=cmdbar(t)
    files[f'DR_03_windows_{t}']=tiled(t)
files['DR_04_all_windows']=allwin('dark','light')
for k,v in files.items():
    open(f'{OUT}/{k}.html','w').write(v)
print(list(files))

# ---- compact bodies for the inventory sheet ----
def c_board():
    return '''<div class="card" style="display:flex;align-items:center;gap:8px;padding:7px 10px;margin-bottom:8px"><span class="sub">⌕</span><span class="chip on">#crdt-sync</span><span class="sub" style="flex:1">/search…</span><span class="kbd">⌘K</span></div>
<div class="row"><span class="chip">#crdt-sync</span><div style="min-width:0"><div style="font-weight:500">Merging offline graphs</div><div class="sub">@juno · 14 replies</div></div></div>
<div class="row"><span class="chip">#graphrag</span><div style="min-width:0"><div style="font-weight:500">PageRank over topics</div><div class="sub">@kai · 9 replies</div></div></div>'''
def c_arena():
    return '''<div class="sub" style="margin-bottom:8px">“Summarize the last 3 sync conflicts”</div>
<div class="card" style="margin-bottom:6px;padding:8px 10px"><b style="font-weight:600">Model A</b> <span class="tmeta">· 1.2s</span><div class="sub">Three conflicts; two resolved by timestamp.</div></div>
<div class="card" style="margin-bottom:8px;padding:8px 10px"><b style="font-weight:600">Model B</b> <span class="tmeta">· 0.9s</span><div class="sub">3 conflicts, 1 edge awaiting a peer vote.</div></div>
<div style="display:flex;gap:6px"><span class="btn">A</span><span class="btn">Tie</span><span class="btn">B</span></div>'''
def c_terminal():
    return '<div class="term"><div class="d">tincan · example session</div><div><span class="p">$</span> tincan status</div><div>node   studio-mac</div><div>peers  6 online · 2 pinned</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen  sync graph</div><div class="d">   [pending approval]</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div></div>'
def c_network():
    peers=[('SM','studio-mac','pinned'),('PK','pi-kitchen','pinned'),('NB','node-b','tofu'),('N7','node-07','tofu')]
    return '<div class="sub" style="margin-bottom:2px">6 peers · CRDT keys 1,482</div>'+''.join(f'<div class="row"><span class="av">{a}</span><div style="flex:1;font-weight:500">{n}</div><span class="chip{" on" if k=="pinned" else ""}">{k}</span></div>' for a,n,k in peers)
def c_workstation():
    files=['~/.space/','  notes/','    sync-conflicts.md','  sandbox/','    run.py']
    tree=''.join(f'<div class="mono" style="padding:2px 0;white-space:pre;{"color:var(--ink);font-weight:600" if "conflicts" in f else "color:var(--muted)"}">{E(f)}</div>' for f in files)
    return f'<div style="display:flex;gap:12px;height:100%"><div style="width:52%;border-right:1px solid var(--hair-soft)">{tree}</div><div style="flex:1" class="mono"><div style="color:var(--faint);margin-bottom:6px">j/k · h/l</div># Conflicts<br>held for vote</div></div>'
def c_quests():
    qs=[('Spot the fake text','120 XP',80),('Pin a contact key','60 XP',100),('Run your own node','200 XP',35)]
    return '<div class="h">Lights On · S1</div><div class="sub" style="margin-bottom:4px">1,450 / 2,000 XP</div>'+''.join(f'<div class="row"><div style="flex:1"><div style="font-weight:500">{t}</div><div class="sub">{m}</div></div><div class="bar" style="width:90px"><i class="{"acc" if p<100 else ""}" style="width:{p}%"></i></div></div>' for t,m,p in qs)
COMPACT={'Board':c_board,'Arena':c_arena,'Terminal':c_terminal_v2,'Network':c_network,'Workstation':c_workstation,'Quests':c_quests}

def allwin2(theme, strip_theme):
    cols=4; g=16; x0=40; y0=120; w=(1440-2*x0-(cols-1)*g)//cols; h=250
    cells=''
    for i,(n,wid,src,fn,badge) in enumerate(WINDOWS):
        c=i%cols; r=i//cols; x=x0+c*(w+g); y=y0+r*(h+38)
        f=COMPACT.get(n,fn)
        cells+=win(n,f'<div style="zoom:.8;height:125%">{f()}</div>',x,y,w,h,i==0,badge,pad=(n!="Terminal"))
        cells+=f'<div class="tmeta" style="position:absolute;left:{x+2}px;top:{y+h+6}px">{wid} · {src}</div>'
    sw=(1440-80-3*16)//4
    picks=[WINDOWS[2],WINDOWS[9],WINDOWS[8],WINDOWS[10]]
    strip=''.join(win(n,f'<div style="zoom:.8;height:125%">{COMPACT[n]()}</div>',40+i*(sw+16),0,sw,200,i==0,b,pad=(n!="Terminal")) for i,(n,wid,src,fn,b) in enumerate(picks))
    body=f'''<div class="desk" style="height:1600px"><div class="grain"></div>
<div style="position:absolute;left:40px;top:36px"><div style="font-family:var(--f-display);font-size:28px;font-weight:500">Every launcher window, one frame</div><div class="sub" style="margin-top:6px;font-size:13px">14 windows from the ⌘K launcher (zen_shell.py TOOLS). Same 36px titlebar, 14px radius, 1px hairline, ↗ □ ✕ controls. Bodies use the shell tokens; Terminal stays black in both modes.</div></div>
{cells}
<div style="position:absolute;left:{x0+2*(w+g)}px;top:{y0+3*(h+38)}px;width:{2*w+g}px;height:{h}px;border:1px dashed var(--hair);border-radius:var(--r-win);padding:18px 20px">
<div style="font-family:var(--f-display);font-size:17px;margin-bottom:8px">Also in the Window menu (not in the ⌘K list today)</div>
<div class="sub" style="line-height:1.7;font-size:12.5px">TinCan Browser · win-browser (browser_ui.py:665)<br>Localhost &amp; .space Pages · win-localhost (localhost_ui.py:469)<br>Encrypted Chat · win-comms (mesh_os_ui.py:1448)<br>Video &amp; Voice Call · win-call (mesh_os_ui.py:1377)<br>Admin Treasury · win-admin-treasury (admin_treasury_ui.py:177, admin)</div>
<div class="sub" style="margin-top:8px">Proposal: add these five to the launcher so ⌘K and the Window menu list the same set.</div></div>
<div class="{strip_theme}" style="position:absolute;left:0;right:0;top:1290px;height:310px;background:var(--wash),var(--ground);color:var(--ink);border-top:1px solid var(--hair)">
<div style="position:absolute;left:40px;top:24px;font-family:var(--f-display);font-size:18px">Same frame in {"light · Celadon" if strip_theme=="light" else "dark · Ink &amp; Paper"}</div>
<div style="position:absolute;left:0;right:0;top:66px;height:200px">{strip}</div>{ex()}</div></div>'''
    return page(theme, body).replace('body{width:1440px;height:900px','body{width:1440px;height:1600px')
open(f'{OUT}/DR_04_all_windows.html','w').write(allwin2('dark','light'))
