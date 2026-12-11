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
.res .rt{font-family:var(--f-mono);font-size:10.5px;border:1px solid var(--hair);border-radius:999px;padding:1px 8px;color:var(--muted);white-space:nowrap}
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
    return '<div class="foot"><span class="wd"><b>mesh online</b></span><span>local node studio-mac · :8787</span><span>relay fallback hosted</span><span>synced 4s ago</span><span>1 action awaiting approval</span><span style="margin-left:auto">tincan f5fb558</span></div>'
def term_wrap(inner, label='tincan · local node · example session'):
    return f'<div class="twrap"><div class="term"><div class="ttop"><i></i><i></i><i></i><span style="margin-left:6px">{label}</span></div>{inner}</div></div>'
def b_terminal():
    return term_wrap('<div><span class="p">$</span> tincan status</div><div>node   studio-mac   relay  local:8787 (fallback: hosted)</div><div>peers  6 online · 2 pinned · mesh synced 4s ago</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen   wants to  run “sync memory graph”   <span class="d">[pending]</span></div><div><span class="p">$</span> tincan credits</div><div>gateway balance   1,240 credits</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div>')
def c_terminal():
    return term_wrap('<div><span class="p">$</span> tincan status</div><div>node   studio-mac</div><div>peers  6 online · 2 pinned</div><div><span class="p">$</span> tincan actions</div><div>1  pi-kitchen  sync graph</div><div class="d">   [pending approval]</div><div><span class="p">$</span> <span style="background:#f5f5f5;display:inline-block;width:7px;height:13px;vertical-align:-2px"></span></div>','example session')
COMPACT['Terminal']=c_terminal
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
{r("A","Arena","Run Arena, vote A/B &amp; Context Palace inventory","/arena","↵ open",True)}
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
