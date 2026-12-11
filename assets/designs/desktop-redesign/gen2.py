import sys
sys.argv=['x']
exec(open('gen.py').read().split("files={}")[0])
D='/workspace/brand/tincan/desktop-redesign/'
def img(n,w,label):
    return f'<figure style="margin:0"><img src="file://{D}{n}.png" style="width:{w}px;display:block;border:1px solid var(--hair);border-radius:12px"><figcaption class="sub" style="margin-top:8px;font-size:12.5px">{label}</figcaption></figure>'
# DR_05
W=660
body=f'''<div class="desk" style="height:1060px;padding:40px 40px"><div style="font-family:var(--f-display);font-size:28px">One system, two appearances</div>
<div class="sub" style="margin:6px 0 24px;font-size:13px">Light · Celadon and Dark · Monochrome B&amp;W, both from window_chrome.py. Same layout and type, no color accent: ink is the accent in light, white in dark. Only the token pairs swap. Follows macOS appearance; View › Appearance or ⇧⌘L overrides and writes localStorage tincan_theme.</div>
<div style="display:grid;grid-template-columns:{W}px {W}px;gap:28px 40px">
{img("DR_01_home_light",W,"Home · Light · Celadon")}{img("DR_01_home_dark",W,"Home · Dark · Monochrome B&amp;W")}
{img("DR_02_command_bar_light",W,"⌘K command bar · Light")}{img("DR_02_command_bar_dark",W,"⌘K command bar · Dark · Monochrome")}</div></div>'''
open(OUT+'/DR_05_theme_compare.html','w').write(page('light',body).replace('body{width:1440px;height:900px','body{width:1440px;height:1060px'))
# overview
pairs=[('ground','#ecf1e6','#080808'),('window surface','#ecf1e6','#0e0e0e'),('card','#f4f8f0','#151515'),('paper / input','#ffffff','#1a1a1a'),('text','#111111','#f5f5f5'),('muted text','#4a4a4a','#a3a3a3'),('faint text','#5c5c5c','#737373'),('hairline','#111111','#2e2e2e'),('accent (= ink)','#111111','#f5f5f5'),('terminal','#000000','#000000')]
sw=''.join(f'<div style="display:flex;align-items:center;gap:8px;padding:5px 0;border-bottom:1px solid var(--hair-soft)"><span style="width:110px" class="sub">{n}</span><span style="width:22px;height:22px;border-radius:6px;border:1px solid rgba(17,17,17,.2);background:{l}"></span><span class="tmeta" style="width:70px">{l}</span><span style="width:22px;height:22px;border-radius:6px;border:1px solid rgba(17,17,17,.2);background:{d}"></span><span class="tmeta">{d}</span></div>' for n,l,d in pairs)
T=300
body=f'''<div class="desk" style="height:1040px;padding:40px"><div style="display:flex;align-items:baseline;gap:16px"><div style="display:flex;align-items:center;gap:10px;font-family:var(--f-display);font-size:34px;font-weight:600"><span class="ring" style="width:22px;height:22px"></span><span style="font-family:var(--f-ui);font-weight:700;letter-spacing:-.02em">TinCan Desktop</span></div><div class="sub" style="font-size:14px">Redesign · native shell, menu bar, ⌘K command bar, every launcher window in one frame · mockups of main f5fb558</div></div>
<div style="display:grid;grid-template-columns:repeat(4,{T}px);gap:22px 24px;margin-top:28px">
{img("DR_01_home_light",T,"01 Home · light")}{img("DR_01_home_dark",T,"01 Home · dark")}{img("DR_02_command_bar_light",T,"02 Command bar · light")}{img("DR_02_command_bar_dark",T,"02 Command bar · dark")}
{img("DR_03_windows_light",T,"03 Tiled windows · light")}{img("DR_03_windows_dark",T,"03 Tiled windows · dark")}
<div style="grid-column:span 2;grid-row:span 2">{img("DR_04_all_windows",T,"04 All 14 launcher windows · dark + light strip")}</div></div>
<div style="position:absolute;left:40px;top:640px;width:624px"><div style="font-family:var(--f-display);font-size:18px;margin-bottom:8px">Token pairs · light / dark</div>{sw}</div>
<div style="position:absolute;left:688px;top:740px;width:712px;display:flex;gap:32px">
<div><div class="lab">Display · Inter 700</div><div style="font-size:24px;font-weight:700;letter-spacing:-.02em;white-space:nowrap">Arena · Board · Quests</div></div>
<div><div class="lab">UI · Inter</div><div style="font-size:18px;font-weight:500;margin-top:4px;white-space:nowrap">Send to room · Ask AI</div></div>
<div><div class="lab">Data · JetBrains Mono</div><div class="mono" style="font-size:15px;margin-top:6px;white-space:nowrap">$ tincan status</div></div></div>
<div style="position:absolute;left:688px;top:830px;width:712px;font-size:13px;line-height:1.7"><div style="font-family:var(--f-display);font-size:18px;margin-bottom:6px">Shell rules</div><div class="sub" style="font-size:13px">Menu bar: TinCan ring logo · File · Edit · View · Window · Mesh · Go · Help, with live status (peers, sync, local node, credits, account) and the ⌘K field.<br>Route pills (tools ⌘K, /terminal, /ai …), theme pill, VAULT credits pill; footer status line.<br>One window frame: 36px titlebar, 14px radius, 1px hairline, ↗ □ ✕. Focused window gets the ring; others step back.<br>No color accent: selection, active tab and primary buttons are filled ink (light) or white (dark) pills.<br>Terminal stays #000 with a 1.5px white border and gray dots in both appearances.</div></div>
{ex()}</div>'''
open(OUT+'/DR_overview_sheet.html','w').write(page('light',body).replace('body{width:1440px;height:900px','body{width:1440px;height:1040px'))
