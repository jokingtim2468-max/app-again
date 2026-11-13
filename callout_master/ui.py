"""The app page. One self-contained document; all data is rendered with textContent
(token names and tweets are untrusted text) and only https links are made clickable."""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/png" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAE10lEQVR4nLWXW4jVVRTGf2v/r8e5WHNpmkoLTR21h8yI0G5gvviUqeBTUARlUUkQGRQVQkiEXYgmgughIkMiulCRUFRagtWoac443fAyOo53a+b8L3uvHv5ndKK52Rk/2C+Hw/6+/a1v/VlLOAcDuOlz504JNF7u1C50Tpsrv1cDZ4z0GeNvzhh4/7fdu/cPcgHIkONmts17NHf5mmRgoDlNE5yzVXIXMMYjjCKiuNTnG3/d3s6O9RURKqxY4bFxo53Rdm17lqX3Hz96hCxNLIIUuiYCCooGYeQ1NLUQBMHr3Z3bV7FihScAM2Zf+3CWpi8fOXwgBQIRT0AniHwQgqpVILuk5YowiMJHuvdsf0Xa2ua3pnmyp6/vUJ3Nc0Sk2pqPClV1nu/T3Nx6OvSjOcYZViZJeXKepXqhyQFExORZqklSvsgZVhpn7U1pUtaJq/e4ZJCmZVVnF/qKNjnnBjuh2ntBpDgAquCGzZI468SpNvkTEvVBwtxCZtHcAQ6Mh0wKR9Nr/AkhTzJQRRpqkZZ6zJWNmFmX4nb3kH+5B0K/cGMYVCdABNIc09ZK+OAizNQGpKEGiUOIPPT439hdB9C+MxAML6K61BtBkxR/8VzC5dcjTXVgHXpmAD3Zj57oh9RWSnQhHHCKxCHZhx0ggrdgOmZKAyQ5EofYnoPo8b8hDkYsQXUOqEIc4H49TP7JdkxjLeSuSL4nuD+PolkOZuScn58DptJiTgtykeK1l0wmXr8SqS+hWcXy0Ef3HRv7ynERV3pbz5TRU/1F6j0DAprmxI8vwVx+MapK2v4Vdsd+9OAJ8q2/I6E/0rcAGI8DRopglTPCe27GzGghffNbXHcvYAnvvhX/9jkokH++i/Str5GPtyO+KUIYjVz/sQV4pnitCPEzdxAsvQ6c4i+4muSlTbhDJwnvuw11ivvtCMnznyI1JShnqHWj9v8YAgTxfPRMGWksET23DP/GaWh/CkaQySWiJ5ZAOSscKmckaz8q/l8bg3Xge2OSw3AZEMFpSnK6Dze3lviNu/CvvwoAu7mb8mMbsF2HkVIIoY/URCQvb8Lu2IfUVchhXOT/dUAMzpYp1U1l2g0PYZdOo+eqnagR8ve2kbzwGZpk2J/2E957C8Gd80nf+Z5s4zakflLRgueJfwkQQJ3lmpte5fK2RehO0It8fv1+Ldr+A9SGSBxAmpO8+AXZu1vR4/3Fp3eUpI/fAUDEEMSNuBxMM/D2zySbviGqb0LVFq/0PKTWK1IeVKr4Pye4/whQHL9sXs3sBWsZ+KuXP7atJ6itL8gH66paEI4zaKMK0Mp8Xtzr8PxJnOjdyncfLEbV4vkxYkbo5SrJFZwvyDHjGWXQRFX8oGYIh1ZNNBy38YwakaPGeN6WMIz/NYarurNn4sdzACUMYxHjbTFi3YYoik8FQSRaMF5QqKoLgkiiOD5lHBtMV1dHj+cFTzU0tRhUc1W9QBOyoKqKqm1oajGeFzzZ2fnjoSGr2bzXsjRZdexYL1maWikGzQnbzVSVIAy9xsYWgjBq7+7seGBwNRN4WuBZN7PtutXWZmvK5YGWJCmjzlUvQcEYQxjFRHGp1/eCdXs7f3qJs8vpORjAzZo17zICs8zlulDVtjIB67mId8j4soXMvd/V1dHDkPX8H+dMUIpu6YtvAAAAAElFTkSuQmCC">
<title>Callout Master</title>
<style>
:root{
  color-scheme:dark;
  /* surfaces, layered from the window background up */
  --bg:#0b0f14;--surface:#121821;--surface2:#18202b;--raised:#1e2733;
  --border:#232d3a;--border-strong:#2e3b4d;
  /* text */
  --text:#e6edf3;--muted:#8b98a8;--dim:#5b6577;
  /* accents: buy/profit, sell/loss, trim/warning, info/brand */
  --buy:#10b981;--sell:#f43f5e;--trim:#f59e0b;--info:#22d3ee;--violet:#a78bfa;
  --buy-bg:rgba(16,185,129,.12);--sell-bg:rgba(244,63,94,.12);--trim-bg:rgba(245,158,11,.12);--info-bg:rgba(34,211,238,.10);
  --focus:0 0 0 3px rgba(34,211,238,.28);
  /* type: system stacks only, no network fonts */
  --display:"Inter Tight",Inter,"Segoe UI Variable Display","Segoe UI",system-ui,sans-serif;
  --sans:Inter,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;
  --mono:ui-monospace,"JetBrains Mono","Cascadia Mono",Consolas,monospace;
  /* shape, spacing, depth, motion */
  --r:10px;--r-sm:6px;
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;
  --shadow:0 1px 2px rgba(0,0,0,.35),0 8px 24px rgba(0,0,0,.28);
  --hl:inset 0 1px 0 rgba(255,255,255,.045);
  --ease:150ms cubic-bezier(.2,.7,.2,1);
  /* older names, kept so every existing rule and inline use still resolves */
  --panel:var(--surface);--hover:var(--surface2);--line:var(--border);--mute:var(--muted);
  --green:var(--buy);--red:var(--sell);--amber:var(--trim);--blue:var(--info);--purple:var(--violet);
}
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{background:var(--bg);color:var(--text);font:13px/1.45 var(--sans);display:flex;flex-direction:column;-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums;overflow-x:hidden}
::selection{background:rgba(34,211,238,.25)}
::-webkit-scrollbar{width:8px;height:8px}
::-webkit-scrollbar-thumb{background:#243044;border-radius:6px;border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:#2f3d55;background-clip:padding-box;border:2px solid transparent}
::-webkit-scrollbar-track{background:transparent}
h2{margin:0}
/* Inside the app window: no Windows title bar, the header is the title bar */
body.shell header{padding-right:150px;user-select:none}
.winbtns{display:none;position:absolute;top:0;right:0;height:32px}
body.shell .winbtns{display:flex}
.winbtns button{width:46px;height:32px;border:0;border-radius:0;background:none;color:var(--dim);font-size:13px;padding:0;cursor:default;box-shadow:none;transform:none}
.winbtns button:hover{background:var(--raised);color:var(--text);transform:none;box-shadow:none}
.winbtns button.x:hover{background:#c42b1c;color:#fff}
.edge{position:fixed;z-index:50}
.edge.n,.edge.s{left:6px;right:6px;height:5px;cursor:ns-resize}.edge.n{top:0}.edge.s{bottom:0}
.edge.e,.edge.w{top:6px;bottom:6px;width:5px;cursor:ew-resize}.edge.e{right:0}.edge.w{left:0}
.edge.nw,.edge.ne,.edge.sw,.edge.se{width:8px;height:8px}
.edge.nw{top:0;left:0;cursor:nwse-resize}.edge.se{bottom:0;right:0;cursor:nwse-resize}
.edge.ne{top:0;right:0;cursor:nesw-resize}.edge.sw{bottom:0;left:0;cursor:nesw-resize}

/* ---------- buttons: default, hover, active, disabled ---------- */
button{font:inherit;font-size:12px;font-weight:500;color:var(--text);background:var(--surface2);border:1px solid var(--border-strong);border-radius:var(--r-sm);padding:6px 12px;cursor:pointer;outline:none;
  transition:background var(--ease),border-color var(--ease),color var(--ease),transform var(--ease),box-shadow var(--ease),opacity var(--ease)}
button:hover{background:var(--raised);border-color:#3a4860;color:#fff;transform:translateY(-1px);box-shadow:0 2px 8px rgba(0,0,0,.3)}
button:active{background:var(--surface);transform:translateY(0) scale(.97);box-shadow:none}
button:focus-visible{box-shadow:var(--focus);border-color:var(--info)}
button:disabled,button[disabled]{opacity:.4;cursor:not-allowed;pointer-events:none;transform:none;box-shadow:none}
button.primary{background:var(--info);border-color:var(--info);color:#04161c;font-weight:600}
button.primary:hover{background:#67e3f5;border-color:#67e3f5;color:#04161c;box-shadow:0 4px 14px rgba(34,211,238,.25)}
button.primary:active{background:#1bb7cc;border-color:#1bb7cc;color:#04161c}
button.danger:hover{background:var(--sell-bg);border-color:var(--sell);color:var(--sell)}
.danger{color:var(--sell)!important}
.pill{display:inline-flex;align-items:center;gap:6px;border:1px solid transparent;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:600;background:var(--buy);color:#03150e;text-decoration:none;white-space:nowrap;
  transition:background var(--ease),transform var(--ease),box-shadow var(--ease),color var(--ease)}
.pill:hover{background:#34d399;color:#03150e;transform:translateY(-1px);box-shadow:0 4px 12px rgba(16,185,129,.28)}
.pill:active{background:#0ea371;transform:scale(.96);box-shadow:none}
.pill:focus-visible{box-shadow:var(--focus)}
.pill.ghost{background:var(--raised);color:var(--text);border-color:var(--border-strong)}
.pill.ghost:hover{background:#26303f;color:#fff;box-shadow:none}
.upd{background:var(--buy);color:#03150e;border-color:var(--buy);font-weight:600}
.upd:hover{background:#34d399;color:#03150e}
.back{display:none}.back.on{display:inline-block}
.more{border-bottom:1px solid var(--border);padding-bottom:12px;margin-bottom:12px}
.morelbl{color:var(--muted);font-size:11px;margin:8px 0 4px}
.moretools{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.moretools #add{flex:1;min-width:240px}
.viewtabs{flex-wrap:wrap}
.moretools label{display:flex;flex-direction:row;gap:6px;align-items:center;margin:0}
.viewtabs,.morelbl.views,#backBtn{display:none!important}

/* ---------- inputs: focus ring in cyan ---------- */
input,select,textarea{font:inherit;font-size:12px;color:var(--text);background:var(--bg);border:1px solid var(--border-strong);border-radius:var(--r-sm);padding:6px 10px;outline:none;
  transition:border-color var(--ease),box-shadow var(--ease)}
input::placeholder,textarea::placeholder{color:var(--dim)}
input:hover,select:hover,textarea:hover{border-color:#3a4860}
input:focus,select:focus,textarea:focus{border-color:var(--info);box-shadow:var(--focus)}
input:disabled,select:disabled,textarea:disabled{opacity:.45;cursor:not-allowed}
input[type=checkbox],input[type=radio]{appearance:auto;width:15px;height:15px;padding:0;margin:0;accent-color:var(--info);cursor:pointer;box-shadow:none}
input[type=checkbox]:focus-visible,input[type=radio]:focus-visible{outline:2px solid var(--info);outline-offset:2px;box-shadow:none}
input[type=range]{accent-color:var(--info);padding:0;border:0;background:none;cursor:pointer}
input[type=range]:focus-visible{outline:none;box-shadow:none}
textarea{width:100%;min-height:70px;margin-top:4px;resize:vertical;padding:8px 10px}
#add{width:300px;font-family:var(--mono);font-size:11px}
.colq{width:180px;height:28px;border-radius:999px;padding:0 12px;font-size:12px;background:var(--bg)}

/* ---------- app frame: header, banner, stats ---------- */
header{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;min-height:52px;padding:8px 16px;position:relative;z-index:2;background:linear-gradient(180deg,var(--surface),var(--bg));border-bottom:1px solid var(--border)}
h1{font:600 15px/1 var(--display);margin:0;letter-spacing:-.01em;display:flex;align-items:center}
h1 .mark{margin-right:8px;flex:none}
h1 small{color:var(--dim);font:400 11px var(--mono);margin-left:6px}
#status{color:var(--muted);font-size:12px}
#status::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--buy);margin-right:7px;vertical-align:1px;box-shadow:0 0 8px rgba(16,185,129,.6)}
#status.stale{color:var(--sell)}#status.stale::before{background:var(--sell);box-shadow:0 0 8px rgba(244,63,94,.6)}
.spacer{flex:1}
header label{color:var(--muted);display:flex;align-items:center;gap:6px}
#msg{color:var(--trim);font-size:12px}
#banner{display:none;padding:10px 16px;border-bottom:1px solid var(--border);font-size:12px}
#banner.on{display:block}#banner.guard{background:var(--sell-bg);color:var(--sell)}#banner.warn{background:var(--trim-bg);color:var(--trim)}
#stats{display:flex;flex-wrap:wrap;gap:8px 28px;padding:10px 16px;border-bottom:1px solid var(--border);background:var(--surface)}
.stat{color:var(--text);font:600 13px var(--mono)}
.stat b{display:block;font:500 10px/1.4 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.m{color:var(--muted)}
.tabs{display:flex;gap:2px;margin-left:10px}
.tabs button{border:0;background:none;color:var(--muted);padding:6px 10px;box-shadow:none;transform:none}
.tabs button:hover{background:var(--surface2);color:var(--text);transform:none;box-shadow:none}
.tabs button:active{transform:none;background:var(--raised)}
.tabs button.on{color:var(--text);background:var(--raised);box-shadow:inset 0 -2px 0 var(--info)}
#modeSwitch{margin-left:4px;border:1px solid var(--border);border-radius:8px;padding:2px;background:var(--bg)}
#modeSwitch button.on{color:var(--info);background:var(--info-bg)}
#modeSwitch button.on.real{color:var(--buy);background:var(--buy-bg)}

/* ---------- sidebar: clear active bar, hover state ---------- */
#shell{flex:1;min-height:0;display:flex}
#content{flex:1;min-width:0;min-height:0;display:flex;flex-direction:column}
#side{width:56px;flex:none;display:flex;flex-direction:column;gap:3px;padding:10px 6px;background:var(--surface);border-right:1px solid var(--border);
  transition:width .24s cubic-bezier(.2,.8,.2,1);overflow:hidden}
#side.open{width:204px}
#side button{display:flex;align-items:center;gap:12px;width:100%;height:38px;padding:0 10px;border:1px solid transparent;border-radius:8px;background:none;
  color:var(--muted);font-size:13px;font-weight:500;text-align:left;white-space:nowrap;position:relative;box-shadow:none;transform:none}
#side button svg{width:18px;height:18px;flex:none}
#side button span{opacity:0;transform:translateX(-6px);transition:opacity .18s,transform .18s}
#side.open button span{opacity:1;transform:none;transition-delay:.06s}
#side button:hover{background:var(--surface2);color:var(--text);border-color:transparent;transform:none;box-shadow:none}
#side button:active{background:var(--raised);transform:none}
#side .nav.on{background:linear-gradient(90deg,rgba(34,211,238,.12),rgba(34,211,238,.02));color:var(--text)}
#side .nav.on svg{color:var(--info)}
#side .nav.on::before{content:"";position:absolute;left:-6px;top:9px;bottom:9px;width:3px;border-radius:0 3px 3px 0;background:var(--info);box-shadow:0 0 10px rgba(34,211,238,.55)}
#side .sgrow{flex:1}
#side .chev{margin-left:auto;opacity:.7;transition:transform .18s}
#side:not(.open) .chev{display:none}
.burger{position:relative;width:18px;height:14px;flex:none;opacity:1!important;transform:none!important}
.burger i{position:absolute;left:0;width:18px;height:2px;border-radius:1px;background:currentColor;transition:transform .24s cubic-bezier(.2,.8,.2,1),opacity .18s,top .24s}
.burger i:nth-child(1){top:0}.burger i:nth-child(2){top:6px}.burger i:nth-child(3){top:12px}
#side.open .burger i:nth-child(1){top:6px;transform:rotate(45deg)}
#side.open .burger i:nth-child(2){opacity:0;transform:scaleX(.2)}
#side.open .burger i:nth-child(3){top:6px;transform:rotate(-45deg)}

/* ---------- page containers ---------- */
main{flex:1;min-height:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-template-rows:minmax(0,1fr);gap:12px;padding:12px;background:var(--bg);overflow:hidden}
section{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);box-shadow:var(--shadow),var(--hl);display:flex;flex-direction:column;min-height:0;min-width:0;overflow:hidden}
section h2{font:600 13px/1.2 var(--display);letter-spacing:-.005em;margin:0;padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:8px;border-bottom:1px solid var(--border);background:linear-gradient(180deg,rgba(255,255,255,.025),transparent)}
section h2 span{color:var(--dim);font:500 12px var(--mono)}
section h2 span:not(.ct):not(:empty){color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:999px;padding:1px 8px}
.list{overflow:auto;flex:1;min-height:0;padding:10px}
h3{font:600 11px/1.3 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0;padding:12px 14px 6px}
#pulse{grid-template-columns:minmax(0,1fr);grid-template-rows:auto;align-content:start;padding:12px}
#pulse:not(.off){display:flex;flex-direction:column;gap:12px;overflow-y:auto}
#pulse section{flex:none}
#pulse .list{overflow:visible;flex:none}
#pulse section h2{padding:10px 12px 10px 16px}
#pulse section h2 .ct{font:600 14px var(--display);color:var(--text);letter-spacing:-.01em}
#pulse section h2 span:not(.ct){margin-right:auto}
#pulse section h2 span:not(.ct):not(:empty)+input.colq{margin-left:0}
main.off{display:none}
.pview{flex:1;min-height:0;overflow:auto;padding:16px;display:none}.pview.on{display:block}
#journal{flex:1;min-height:0;overflow:auto;padding:16px;display:none}
#journal.on{display:block}
#journal .pnl{margin-bottom:24px}
.jbar{display:flex;gap:10px;align-items:center;margin-bottom:16px;flex-wrap:wrap}
.jbar h2{font:600 18px/1.2 var(--display);letter-spacing:-.015em;margin:0 auto 0 0}
.jbar .m{font-size:12px}
.empty{color:var(--dim);padding:24px 14px;text-align:center;font-size:12px}
.cgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.board{display:flex;justify-content:space-between;padding:6px 12px;font:11px var(--mono);color:var(--muted);border-bottom:1px solid var(--border)}

/* ---------- Bot Calls: coin cards ---------- */
#pulse #callouts{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(380px,100%),1fr));align-content:start;gap:10px;padding:12px;background:transparent}
#pulse #callouts .coin{margin:0;border:1px solid var(--border);border-radius:var(--r);background:var(--surface);box-shadow:var(--shadow),var(--hl);padding:14px 14px 12px 12px}
#pulse #callouts .coin:hover{background:var(--surface2);border-color:var(--border-strong);transform:translateY(-1px);box-shadow:0 10px 28px rgba(0,0,0,.36),var(--hl)}
#pulse #callouts .empty{grid-column:1 / -1;border:1px dashed var(--border-strong);border-radius:var(--r);background:none;padding:28px}
.coin{display:grid;grid-template-columns:76px minmax(0,1fr) auto;grid-template-rows:auto auto auto;column-gap:14px;row-gap:6px;
  padding:12px;border-bottom:1px solid var(--border);cursor:pointer;position:relative;transition:background var(--ease),border-color var(--ease),transform var(--ease),box-shadow var(--ease)}
.coin:hover{background:var(--surface2)}
.coin.fresh{animation:fresh 2.4s ease-out}
@keyframes fresh{0%{background:rgba(34,211,238,.14);box-shadow:inset 3px 0 0 var(--info)}100%{background:transparent;box-shadow:inset 3px 0 0 transparent}}
.av{grid-row:1 / span 3;display:flex;flex-direction:column;align-items:center;gap:6px}
.av .pic{position:relative;width:72px;height:72px;border-radius:10px;border:1.5px solid var(--border-strong);background:var(--bg) center/cover no-repeat;
  display:flex;align-items:center;justify-content:center;font:600 28px var(--display);color:var(--muted)}
.av .pic.call{border-color:var(--buy);box-shadow:0 0 0 3px var(--buy-bg)}
.av .pic.risk{border-color:var(--sell);box-shadow:0 0 0 3px var(--sell-bg)}
.av .pic.hold{border-color:var(--info);box-shadow:0 0 0 3px var(--info-bg)}
.av .dex{position:absolute;right:-6px;bottom:-6px;width:19px;height:19px;border-radius:50%;background:var(--surface);border:1.5px solid var(--buy);
  font:700 9px/16px var(--mono);color:var(--buy);text-align:center}
.av .ca{font:10px var(--mono);color:var(--dim);cursor:copy;white-space:nowrap;transition:color var(--ease)}
.av .ca:hover{color:var(--info)}
.l1{grid-column:2;display:flex;align-items:baseline;gap:8px;min-width:0}
.l1 .tk{font:600 15px var(--display);color:var(--text);white-space:nowrap;letter-spacing:-.01em}
.l1 .nm{color:var(--muted);font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.l1 .cp{width:13px;height:13px;color:var(--dim);flex:none;align-self:center;cursor:copy;transition:color var(--ease)}.l1 .cp:hover{color:var(--info)}
.l2{grid-column:2;display:flex;align-items:center;gap:10px;font-size:12px;color:var(--muted);min-width:0;flex-wrap:wrap}
.l2 .age{color:var(--buy);font:600 13px var(--mono)}.l2 .age.old{color:#2dd4bf}
.ico{display:inline-flex;width:15px;height:15px;color:var(--muted);transition:color var(--ease)}.ico:hover{color:var(--info)}
.ico svg{width:15px;height:15px}
.l3{grid-column:2 / span 2;display:flex;gap:6px;font-size:12px;flex-wrap:wrap;align-items:center}
.ck{display:inline-flex;gap:4px;align-items:center;color:var(--muted);font:500 11px var(--mono);white-space:nowrap;background:var(--surface2);border:1px solid var(--border);border-radius:6px;padding:2px 7px}
.ck svg{width:12px;height:12px}
.ck.g{color:var(--buy);background:var(--buy-bg);border-color:rgba(16,185,129,.25)}
.ck.r{color:var(--sell);background:var(--sell-bg);border-color:rgba(244,63,94,.25)}
.ck.a{color:var(--trim);background:var(--trim-bg);border-color:rgba(245,158,11,.25)}
.ck.b{color:var(--info);background:var(--info-bg);border-color:rgba(34,211,238,.25)}
.rt{grid-column:3;grid-row:1 / span 2;text-align:right;font-size:12px;color:var(--muted);white-space:nowrap;display:flex;flex-direction:column;gap:6px;align-items:flex-end}
.rt .mv{display:flex;gap:10px;align-items:baseline}
.rt .mv b{font:600 14px var(--mono);color:var(--text)}
.rt .mv b.m1{color:#67d8f2}.rt .mv b.m2{color:var(--trim)}.rt .mv b.m3{color:var(--buy)}
.rt .tx{display:flex;gap:6px;align-items:center;font:11px var(--mono)}
.rt .tx .v{color:var(--text)}
.ratio{display:inline-flex;width:36px;height:4px;border-radius:2px;overflow:hidden;background:var(--sell)}.ratio i{background:var(--buy)}
.rt .pnl{font:700 16px var(--mono);letter-spacing:-.01em}
.act{margin-left:auto;display:flex;justify-content:flex-end;align-items:center;gap:6px}
.planline{grid-column:2 / span 2;font:11px var(--mono);color:var(--trim);padding-top:2px}
.coin.quietcall{opacity:.6}.coin.quietcall:hover{opacity:1}
/* "Your coin now": the one card that matters, so it gets the strongest surface */
#pulse #callouts .focuswrap{grid-column:1 / -1;border:1px solid rgba(34,211,238,.35);border-radius:12px;padding:0 0 6px;
  background:linear-gradient(180deg,rgba(34,211,238,.11),rgba(34,211,238,.02) 65%),var(--surface);
  box-shadow:0 0 0 1px rgba(34,211,238,.06),0 14px 36px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.07)}
.focushead{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;padding:14px 18px 0;font-size:12px;color:var(--muted)}
.focushead b{font:700 11px var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--info)}
.focushead b::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--info);box-shadow:0 0 8px var(--info);margin-right:8px;vertical-align:1px}
#pulse #callouts .coin.focuscard{border:0;border-radius:0;background:transparent;box-shadow:none;padding:12px 18px 10px;grid-template-columns:92px minmax(0,1fr) auto;max-width:none;transform:none}
#pulse #callouts .coin.focuscard:hover{background:transparent;transform:none}
.focuscard .av .pic{width:92px;height:92px;font-size:34px}
.focuscard .tk{font-size:21px}
.focuscard .rt .pnl{font-size:26px}
.focuscard .rt .mv b{font-size:15px}
.focuscard .l1 .nm{font-size:14px}

/* ---------- badges & tags: tinted accent backgrounds ---------- */
.badge{display:inline-flex;align-items:center;font:600 10px/1 var(--sans);letter-spacing:.04em;border-radius:5px;padding:4px 6px;color:var(--muted);background:var(--surface2);border:1px solid var(--border);white-space:nowrap}
.b-call,.b-tp,.b-trail{color:var(--buy);background:var(--buy-bg);border-color:rgba(16,185,129,.3)}
.b-risk,.b-sl,.b-dev{color:var(--sell);background:var(--sell-bg);border-color:rgba(244,63,94,.3)}
.b-open,.b-NEW,.b-chain{color:var(--info);background:var(--info-bg);border-color:rgba(34,211,238,.28)}
.b-MIGRATED,.b-MIGRATION{color:var(--violet);background:rgba(167,139,250,.12);border-color:rgba(167,139,250,.3)}
.b-BONDING,.b-PRE-MIGRATION,.b-NEWS{color:var(--trim);background:var(--trim-bg);border-color:rgba(245,158,11,.3)}
.b-MY{color:var(--text);background:var(--raised)}
.b-LAUNCH{color:var(--muted);background:transparent;border-color:var(--border-strong)}
.score{margin-left:auto;font:600 13px var(--mono)}
.bar{height:3px;background:var(--surface2);border-radius:2px;margin-top:8px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--dim)}
.bar i.hot{background:var(--buy)}.bar i.amber{background:var(--trim)}
.up{color:var(--buy);white-space:nowrap}.down{color:var(--sell);white-space:nowrap}
.take{color:var(--info)!important}
.links{display:flex;gap:14px;margin-top:6px}
/* trade menu: one ghost button per call; the menu lists the trade links and the stake hint */
.tmenu{position:relative;display:inline-flex}
.tmenu-list{position:absolute;right:0;bottom:calc(100% + 6px);z-index:30;min-width:220px;display:grid;gap:2px;padding:6px;background:var(--raised);border:1px solid var(--border-strong);border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.45)}
.tmenu-list[hidden]{display:none}
.tmenu-list .thint{font:500 11px var(--mono);color:var(--muted);padding:4px 9px 7px;margin-bottom:3px;border-bottom:1px solid var(--border)}
.tmenu-list a,.tmenu-list button{display:block;width:100%;text-align:left;color:var(--text);font:500 12px var(--sans);padding:7px 9px;border:0;border-radius:6px;background:none;text-decoration:none;box-shadow:none;transform:none;cursor:pointer}
.tmenu-list a:hover,.tmenu-list button:hover{background:var(--surface2);color:#fff;box-shadow:none;transform:none}
/* morning summary: one dismissable card at the top of Bot Calls */
.morning{margin:12px 14px 0;display:grid;gap:9px;padding:14px 16px;border:1px solid var(--border-strong);border-radius:var(--r);background:var(--surface);box-shadow:var(--shadow),var(--hl)}
.morning[hidden]{display:none}
.morning .mh{display:flex;align-items:center;gap:10px;font:600 13px var(--display);color:var(--text)}
.morning .mh button{margin-left:auto;background:none;border:1px solid var(--border);border-radius:6px;color:var(--muted);font:500 11px var(--sans);padding:3px 9px;box-shadow:none;transform:none}
.morning .mh button:hover{color:var(--text);background:var(--surface2);box-shadow:none;transform:none}
.morning .mhead{font-size:15px;color:var(--text);line-height:1.45}
.morning .mhead b{font-weight:700}
.morning .mrow{display:flex;flex-wrap:wrap;gap:6px}
.morning .mline{font-size:12px;color:var(--muted);line-height:1.55}
.morning .mline b{color:var(--text);font-weight:600}
.morning ul{margin:0;padding-left:18px;font-size:12px;color:var(--muted);line-height:1.6}
.links a,.links button{color:var(--muted);font:500 11px var(--sans);text-decoration:none;background:none;border:0;padding:2px 0;box-shadow:none;transform:none}
.links a:hover,.links button:hover{color:var(--info);background:none;border:0;transform:none;box-shadow:none}
.links button:active{transform:none}
td a{color:var(--text);text-decoration:none;border-bottom:1px solid var(--border)}
td a:hover{border-bottom-color:var(--info);color:var(--info)}
.why{margin:6px 0 0;padding:0;list-style:none;color:var(--muted);display:none;font-size:12px}
.row{padding:10px 14px;border-bottom:1px solid var(--border);cursor:default;transition:background var(--ease)}
.row:hover{background:var(--surface2)}
.row.openrow .why{display:block}
.why li.good::before{content:"+ ";color:var(--buy)}
.why li.warn::before{content:"! ";color:var(--trim)}
.top{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.sym{font:600 14px var(--display)}
.sub{color:var(--muted);margin-top:4px;font:11px var(--mono);overflow-wrap:anywhere}
.log{white-space:pre-wrap;overflow-wrap:anywhere;color:var(--text);font:11px/1.5 var(--mono)}
#hdot{color:var(--buy)}#hdot.warn{color:var(--trim)}#hdot.bad{color:var(--sell)}
.plan{color:var(--trim)}
.chip{font:500 11px var(--sans);border:1px solid var(--border-strong);border-radius:999px;padding:3px 10px;cursor:pointer;color:var(--muted);background:var(--bg);transition:color var(--ease),border-color var(--ease),background var(--ease);user-select:none}
.chip:hover{color:var(--text);border-color:#3a4860}
.chip.on{color:var(--info);border-color:rgba(34,211,238,.5);background:var(--info-bg)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.cv-votes{margin-top:12px;color:var(--muted);font-size:12px;line-height:1.5}
.cv-votes b{color:var(--text);font-weight:600}
.hint{border:1px solid rgba(245,158,11,.35);background:var(--trim-bg);color:var(--trim);border-radius:var(--r-sm);padding:10px 12px;margin-bottom:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.hint span{flex:1;min-width:200px}
.sep{border:0;border-top:1px solid var(--border);margin:18px 0 14px}

/* ---------- coin overview + replay ---------- */
#coinDlg{width:min(1080px,96vw);max-height:92vh;overflow:auto;padding:0}
.cv-head{display:flex;gap:12px;align-items:center;padding:14px 18px;border-bottom:1px solid var(--border);position:sticky;top:0;background:var(--surface);z-index:1}
.cv-head .pic{width:44px;height:44px;border-radius:8px;background:var(--surface2) center/cover;border:1px solid var(--border-strong)}
.cv-head .tk{font:600 17px var(--display)}.cv-head .nm{color:var(--muted);margin-left:6px}
.cv-head .grow{flex:1}
.cv-stats{display:grid;grid-template-columns:repeat(6,1fr);gap:1px;background:var(--border);border-bottom:1px solid var(--border)}
.cv-stats div{background:var(--surface);padding:10px 14px}.cv-stats span{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.06em}
.cv-stats b{font:600 14px var(--mono)}
.cv-chart{position:relative;padding:12px 18px 4px}
.cv-chart canvas{width:100%;height:340px;display:block;background:var(--bg);border:1px solid var(--border);border-radius:var(--r)}
.cv-replay{display:flex;gap:10px;align-items:center;padding:6px 18px 12px;font:11px var(--mono);color:var(--muted)}
.cv-replay input[type=range]{flex:1}
.cv-replay .pos{min-width:210px;text-align:right;color:var(--text)}
.cv-cols{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--border);border-top:1px solid var(--border)}
.cv-cols>div{background:var(--surface);padding:12px 18px;max-height:260px;overflow:auto}
.cv-cols h3{margin:0 0 6px;padding:0 0 6px;font-size:11px;color:var(--muted)}
#coinDlg select,#coinDlg input{width:auto;margin:0;background:var(--bg)}
#coinDlg .cv-replay input[type=range]{flex:1;padding:0;border:0;background:none;accent-color:var(--info)}
.ev{display:grid;grid-template-columns:118px 1fr;gap:8px;padding:4px 6px;font-size:12px;border-bottom:1px solid var(--border);border-radius:4px}
.ev time{font:11px var(--mono);color:var(--dim)}.ev.lit{background:var(--info-bg)}
.ev .buy{color:var(--buy)}.ev .sell{color:var(--sell)}.ev .rd{color:var(--muted)}

/* ---------- Journal + P&L ---------- */
.periods{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px;margin:0 0 16px}
.period{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:14px 16px;box-shadow:var(--shadow),var(--hl);min-width:0}
.period b{display:block;font:600 11px/1.4 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.period .big{font:600 24px/1.25 var(--mono);display:block;margin:6px 0 4px;letter-spacing:-.02em}
.period small{color:var(--dim);font:11px/1.4 var(--mono);display:block}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin:0 0 16px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:12px 14px;box-shadow:var(--shadow),var(--hl);min-width:0;transition:border-color var(--ease)}
.card:hover{border-color:var(--border-strong)}
.card b{display:block;font:600 11px/1.4 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-bottom:6px}
.card span{display:block;font:600 20px/1.2 var(--mono);color:var(--text);letter-spacing:-.02em}
.card span.up{color:var(--buy)}.card span.down{color:var(--sell)}
.card small{display:block;color:var(--dim);font-size:11px;margin-top:6px;line-height:1.4}
.charts{display:grid;grid-template-columns:2fr 1fr;gap:12px;margin-bottom:12px}
@media(max-width:1000px){.charts{grid-template-columns:1fr}}
.charts>div{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:0 14px 12px;box-shadow:var(--shadow),var(--hl);min-width:0}
.charts h3{padding:12px 0 6px}
.charts svg{width:100%;height:170px;display:block}
#curve{width:100%;height:160px;display:block;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);margin-bottom:16px;box-shadow:var(--shadow)}
.breaks{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin-bottom:18px}
.break{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:0 0 6px;box-shadow:var(--shadow),var(--hl)}
.break h3{padding:12px 14px 6px;color:var(--text);font:600 13px var(--display);text-transform:none;letter-spacing:-.005em}
.brow{display:flex;justify-content:space-between;gap:10px;padding:5px 14px;font:11px var(--mono);color:var(--muted)}
.brow:hover{background:var(--surface2)}
.flowbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12px;color:var(--muted)}
.flowbar input{width:120px}.flowbar input.note{width:180px}
.flows{margin-top:10px;font:11px var(--mono);color:var(--muted)}
.flows div{display:flex;gap:12px;padding:6px 8px;align-items:center;border-radius:6px;transition:background var(--ease)}
.flows div:hover{background:var(--surface2)}
.flows button{padding:2px 8px;font-size:10px}
.flows .check{color:var(--trim)}
.flows .switch{font:500 11px var(--sans);padding:3px 10px;border-radius:999px;color:var(--muted)}
.flows .switch.on{color:var(--buy);border-color:rgba(16,185,129,.5);background:var(--buy-bg)}
table.trades{width:100%;border-collapse:separate;border-spacing:0;font-size:12px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);overflow:hidden;box-shadow:var(--shadow);margin-bottom:16px}
.trades th{text-align:left;color:var(--dim);font:600 10px var(--sans);letter-spacing:.06em;text-transform:uppercase;padding:10px 12px;border-bottom:1px solid var(--border);position:sticky;top:0;background:var(--surface2);z-index:1}
.trades td{padding:10px 12px;border-bottom:1px solid var(--border);font-family:var(--mono);vertical-align:middle;color:var(--text)}
.trades tr:last-child td{border-bottom:0}
.trades tr.best td{box-shadow:inset 0 1px #fff,inset 0 -1px #fff}
.trades tr.best td:first-child{box-shadow:inset 1px 0 #fff,inset 0 1px #fff,inset 0 -1px #fff}
.trades tr.best td:last-child{box-shadow:inset -1px 0 #fff,inset 0 1px #fff,inset 0 -1px #fff}
.vipcard{background:var(--surface);border:2px solid var(--sell);border-radius:var(--r);padding:12px 14px;margin:0 0 12px;box-shadow:var(--shadow)}
.viphead{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-weight:600}
.vipbody{margin:6px 0;white-space:pre-wrap;overflow-wrap:anywhere}
.vipcoins{font:12px/1.5 var(--mono);color:var(--muted)}
.vipfoot{display:flex;gap:10px;align-items:center;margin-top:8px;flex-wrap:wrap}
.trades tr:hover td{background:var(--surface2);cursor:pointer}
.trades td.note{font-family:var(--sans);color:var(--muted);max-width:260px;overflow-wrap:anywhere}
#journal .pnl{margin-bottom:24px}

/* ---------- backtests ---------- */
.btrun{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:14px 16px;margin-bottom:12px;box-shadow:var(--shadow),var(--hl)}
.btrun b{font:600 13px var(--display)}
.btrun pre{white-space:pre-wrap;margin:8px 0 0;font:11px/1.6 var(--mono);color:var(--muted)}
.btrun .adopted{color:var(--buy)}.btrun .kept{color:var(--muted)}
.scorecard{background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:12px 16px 14px;margin-bottom:16px;box-shadow:var(--shadow),var(--hl)}
.scorecard h3{padding:0 0 6px;color:var(--text);font:600 14px var(--display);text-transform:none;letter-spacing:-.005em}
.scorecard svg{display:block;width:100%;height:auto;aspect-ratio:900 / 240}
.scorecard .m{font-size:11px;margin-top:6px;line-height:1.5}

/* ---------- dialogs ---------- */
dialog{background:var(--surface);color:var(--text);border:1px solid var(--border-strong);border-radius:12px;width:560px;max-width:92vw;padding:20px;box-shadow:0 24px 60px rgba(0,0,0,.55)}
dialog::backdrop{background:rgba(5,8,12,.66);backdrop-filter:blur(6px)}
dialog h2{margin:0 0 8px;font:600 16px var(--display);letter-spacing:-.01em}
dialog label{display:block;color:var(--muted);margin-top:12px;font-size:12px}
dialog input,dialog select{width:100%;margin-top:4px;background:var(--bg)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}
.actions{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}
.tip{border:1px solid var(--border);background:var(--surface2);border-radius:var(--r-sm);padding:10px 12px;margin-bottom:8px}
.tip b{display:block;margin-bottom:3px}.tip .m{font-size:12px}
.tip .actions{margin-top:8px;justify-content:flex-start}
.prob{font:11px/1.5 var(--mono);padding:6px 0;border-bottom:1px solid var(--border);color:var(--muted);overflow-wrap:anywhere}
.prob .ERROR,.prob .CRITICAL{color:var(--sell)}.prob .WARNING{color:var(--trim)}
.prob pre{white-space:pre-wrap;color:var(--dim);margin:4px 0 0;max-height:120px;overflow:auto}
textarea.log{font:11px/1.5 var(--mono)}
.moretools #add{width:auto}

/* ---------- motion: respect reduced-motion preference ---------- */
@media (prefers-reduced-motion: reduce){
  *,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}
  button:hover,.coin:hover,.card:hover,#pulse #callouts .coin:hover{transform:none!important}
}

/* ---------- narrow windows: down to ~900px ---------- */
@media(max-width:1100px){
  main{grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:auto;overflow:auto}
  section{min-height:420px}
  #pulse{grid-template-rows:auto}
  #pulse section{min-height:0}
  #pulse .list{overflow:visible}
}
@media(max-width:900px){
  .cgrid{grid-template-columns:minmax(0,1fr)}
  .cv-stats{grid-template-columns:repeat(3,1fr)}
  .cv-cols{grid-template-columns:minmax(0,1fr)}
  #pulse #callouts{grid-template-columns:minmax(0,1fr)}
  #pulse #callouts .coin.focuscard{grid-template-columns:76px minmax(0,1fr) auto}
  .focuscard .av .pic{width:76px;height:76px}
  #add{width:100%}
}

/* ================= design layer v2 (hand-tuned) =================
   Type: Bahnschrift (Windows' DIN face, built in) for headings and figures read at a glance,
   Cascadia Mono for prices; no network fonts. Depth: 4 elevation tiers, glass only on chrome
   that floats (header, sidebar, dialogs); every text surface stays solid. */
:root{
  --display:Bahnschrift,"DIN Alternate","Segoe UI Variable Display","Segoe UI",system-ui,sans-serif;
  --sans:"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif;
  --mono:"Cascadia Mono","Cascadia Code",ui-monospace,Consolas,monospace;
  --bg:#090c10;--surface:#10151c;--surface2:#151c25;--raised:#1b2430;
  --border:#1f2833;--border-strong:#2a3644;
  --violet:#7fa6c9;                                   /* migration = steel blue, not purple */
  --e0:none;
  --e1:0 1px 0 rgba(255,255,255,.03) inset;
  --e2:0 1px 0 rgba(255,255,255,.05) inset,0 10px 30px -12px rgba(0,0,0,.7);
  --e3:0 1px 0 rgba(255,255,255,.08) inset,0 24px 60px -10px rgba(0,0,0,.75);
  --spring:260ms cubic-bezier(.34,1.56,.64,1);
  --glass:rgba(16,21,28,.72);--glass-edge:rgba(255,255,255,.07);
}
body{background:
  radial-gradient(900px 500px at 85% -10%,rgba(34,211,238,.07),transparent 60%),
  radial-gradient(700px 500px at -10% 110%,rgba(16,185,129,.05),transparent 60%),var(--bg);font-size:13px}
body::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:100;opacity:.035;mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
h1,h2,h3,section h2,.jbar h2,.focushead b,.tk,.l1 .tk{font-family:var(--display);letter-spacing:0}
h1{font-size:16px;font-weight:600}
/* floating chrome: glass, with a solid fallback */
header,#side,dialog{background:var(--surface)}
@supports ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){
  header,#side{background:var(--glass);-webkit-backdrop-filter:blur(18px) saturate(140%);backdrop-filter:blur(18px) saturate(140%)}
  dialog{background:rgba(16,21,28,.9);-webkit-backdrop-filter:blur(24px) saturate(150%);backdrop-filter:blur(24px) saturate(150%)}
}
header{border-bottom:1px solid var(--glass-edge);box-shadow:var(--e1)}
#side{border-right:1px solid var(--glass-edge)}
dialog{border:1px solid var(--glass-edge)!important;border-radius:16px!important;box-shadow:var(--e3)!important}
dialog::backdrop{background:rgba(4,6,9,.6);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
/* elevation by hierarchy, not one shadow for everything */
section,.card,.period,.break,.btrun,.scorecard,.charts>div{box-shadow:var(--e1)!important;border-radius:12px}
.coin,#pulse #callouts .coin{box-shadow:var(--e1)!important;border-radius:8px}
.coin:hover,#pulse #callouts .coin:hover{border-color:var(--border-strong);transform:none;box-shadow:var(--e1)!important;background:var(--surface2)}
#pulse #callouts .focuswrap{border-radius:16px;box-shadow:var(--e2)!important;
  background:linear-gradient(180deg,rgba(34,211,238,.06),rgba(34,211,238,0) 40%),var(--surface)}
#pulse #callouts .coin.focuscard,#pulse #callouts .coin.focuscard:hover{border-radius:12px;box-shadow:none!important}
/* labels: sentence case, no tracked-out caps */
.focushead b{text-transform:none;letter-spacing:0;font-size:14px;font-weight:600}
.stat b,.card b,.period b,.cv-stats b,.trades th{text-transform:none!important;letter-spacing:0!important;font-size:11px}
/* figures in the display face; metadata chips in the reading face */
.stat,.rt .pnl,.period .big,.card span,.focuscard .rt .pnl{font-family:var(--display)!important;font-weight:600;font-variant-numeric:tabular-nums}
.focuscard .rt .pnl{font-size:30px!important}
.ck{font-family:var(--sans)!important;font-size:11px;border-radius:5px}
.planline,.cv-stats div,.trades td{font-variant-numeric:tabular-nums}
/* physical press: spring back, slight scale */
button,.pill{transition:background var(--ease),border-color var(--ease),color var(--ease),box-shadow var(--ease),transform var(--spring)}
button:hover,.pill:hover{transform:translateY(-1px)}
button:active,.pill:active{transform:scale(.95);transition-duration:60ms}
.charts h3,.break h3,.cv-cols h3,.scorecard h3,.btrun b{text-transform:none!important;letter-spacing:0!important;font-family:var(--display);font-size:13px}
.cards{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
/* the one motion moment: your coin arrives */
@keyframes arrive{from{opacity:0;transform:translateY(6px) scale(.985)}to{opacity:1;transform:none}}
#pulse #callouts .focuswrap{animation:arrive 420ms cubic-bezier(.2,.8,.2,1) both}
@media (prefers-reduced-motion: reduce){#pulse #callouts .focuswrap{animation:none}button,.pill{transition:none}}

/* ================= monochrome theme =================
   Black and white everywhere. The only colour left is profit (green) and loss (red) on numbers,
   because a trader must read up/down at a glance; both are desaturated to sit in the greyscale. */
:root{
  --bg:#000;--surface:#0b0b0b;--surface2:#121212;--raised:#1a1a1a;
  --border:#222;--border-strong:#333;
  --text:#f2f2f2;--muted:#8f8f8f;--dim:#5c5c5c;
  --info:#fff;--trim:#cfcfcf;--violet:#bdbdbd;
  --buy:#5fd39a;--sell:#ef6b7b;
  --buy-bg:rgba(255,255,255,.07);--sell-bg:rgba(239,107,123,.10);--trim-bg:rgba(255,255,255,.06);--info-bg:rgba(255,255,255,.06);
  --focus:0 0 0 3px rgba(255,255,255,.22);
  --glass:rgba(10,10,10,.72);--glass-edge:rgba(255,255,255,.08);
}
body{background:radial-gradient(900px 500px at 85% -10%,rgba(255,255,255,.045),transparent 60%),#000}
::selection{background:rgba(255,255,255,.2)}
/* actions: white on black, inverted on hover */
button.primary,.pill,.upd{background:#f2f2f2!important;border-color:#f2f2f2!important;color:#000!important}
button.primary:hover,.pill:hover,.upd:hover{background:#fff!important;box-shadow:0 4px 16px rgba(255,255,255,.12)!important}
.pill.ghost{background:transparent!important;color:var(--text)!important;border-color:var(--border-strong)!important}
.pill.ghost:hover{background:var(--raised)!important}
/* badges and chips: outlined greyscale; only loss/risk keep a red edge */
.badge,.ck{background:transparent!important;border:1px solid var(--border-strong)!important;color:var(--muted)!important}
.b-risk,.b-sl,.b-dev{border-color:rgba(239,107,123,.5)!important;color:var(--sell)!important}
.b-call,.b-tp,.b-trail{border-color:rgba(255,255,255,.35)!important;color:var(--text)!important}
.ck.g{color:var(--buy)!important}.ck.r{color:var(--sell)!important}
/* chrome accents */
#side .nav.on::before{background:#fff!important}
#side .nav.on,#side .nav.on svg{color:#fff!important}
#status::before{background:#fff;box-shadow:0 0 8px rgba(255,255,255,.5)}
#status.stale::before{background:var(--sell);box-shadow:none}
#pulse #callouts .focuswrap{border-color:rgba(255,255,255,.22)!important;background:linear-gradient(180deg,rgba(255,255,255,.05),transparent 40%),var(--surface)}
.focushead b::before{background:#fff!important;box-shadow:0 0 8px rgba(255,255,255,.5)!important}
.av .pic,.av .pic.call,.av .pic.hold{border-color:var(--border-strong)!important;color:var(--text)!important}
.av .pic.risk{border-color:rgba(239,107,123,.6)!important}
.av .dex{background:#fff!important;color:#000!important}
.l2 .age,.planline,#msg{color:var(--muted)!important}
.coin>.vrow{grid-column:1/-1;display:flex!important;flex-direction:row!important;flex-wrap:wrap;gap:6px;margin-top:4px}

/* ---------- "?" help: icon, tooltip (hover/focus) and popover (click) ---------- */
.hq{display:inline-grid;place-items:center;width:17px;height:17px;min-width:17px;margin:0 0 0 6px;padding:0;vertical-align:middle;border-radius:50%;border:1px solid var(--border-strong);background:var(--surface2);color:var(--muted);font:600 11px/1 var(--sans);box-shadow:none;transform:none;cursor:pointer}
.hq:hover{color:var(--text);border-color:#3a4860;background:var(--raised);transform:none;box-shadow:none}
.hq:focus-visible{box-shadow:var(--focus);border-color:var(--info);color:var(--text)}
.hq[aria-expanded="true"]{color:var(--info);border-color:var(--info)}
.bh{display:inline-flex;align-items:center}
.bh .hq{margin-left:2px}
.hpop{position:fixed;z-index:400;width:max-content;max-width:340px;background:var(--raised);color:var(--text);border:1px solid var(--border-strong);border-radius:var(--r);box-shadow:var(--shadow);padding:12px 14px 12px;font-size:12px;line-height:1.5;text-align:left;font-weight:400;text-transform:none;letter-spacing:0}
.hpop[hidden]{display:none}
.hpop.tip{max-width:260px;padding:7px 10px;pointer-events:none;background:#0f141b;color:var(--text);box-shadow:var(--shadow)}
.hpop h4{margin:0 22px 6px 0;font:600 13px/1.3 var(--display)}
.hpop .hs{color:var(--muted)}
.hpop ol{margin:8px 0 0;padding-left:18px;color:var(--text)}
.hpop li{margin:4px 0}
.hpop .hx{position:absolute;top:6px;right:6px;width:22px;height:22px;padding:0;line-height:20px;text-align:center;font-size:14px;box-shadow:none;transform:none}
/* ---------- overnight mode bar ---------- */
.nightbox{display:flex;flex-wrap:wrap;gap:12px 18px;align-items:center;margin:0 0 14px;padding:14px 16px;border:1px solid var(--border-strong);border-radius:var(--r);background:var(--surface);box-shadow:var(--hl)}
.nightbox.on{border-color:var(--info);background:var(--info-bg)}
.nightbox .nb-main{flex:1 1 300px;min-width:0}
.nightbox .nb-state{font:700 15px/1.3 var(--display);margin:2px 0 2px}
.nightbox .nb-tag{display:inline-block;margin:0 0 4px;padding:2px 9px;border-radius:999px;border:1px solid rgba(34,211,238,.35);color:var(--info);font-size:11px;font-weight:600}
.nightbox .nb-tag[hidden]{display:none}
.nightbox .nb-sleep{display:inline-block;margin-top:4px;color:var(--muted);font-size:11px;text-decoration:underline dotted;text-underline-offset:3px}
.nightbox .nb-ctl{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center}
.nightbox button.nb-big{font-size:15px;padding:12px 22px;border-radius:var(--r)}
.nightbox .nb-small{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted)}
.nightbox .nb-small input{width:auto}
.nightbox .nb-log{flex-basis:100%;font-size:11px;color:var(--muted);margin-top:0}
.nightbox .nb-log div{padding:1px 0}
.nightwrap{padding:12px 12px 0}
#vipBox:empty{display:none}
.nightwrap[hidden]{display:none}
.mnight{border-left:2px solid var(--info);padding:2px 0 2px 10px;margin:6px 0 10px}
.navicon span{display:none}
.navicon{justify-content:center}
.extico{position:relative;display:inline-block;width:18px;height:18px;flex:none}
.srow{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.srow > div:first-child{flex-basis:100%}
.extico svg{width:18px;height:18px;display:block}
.extico svg:not(.detect){position:absolute;right:-5px;bottom:-4px;width:10px!important;height:10px!important;background:var(--bg);border-radius:2px}
.extico .detect{stroke:#bdbdbd}
.weekstrip{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 14px 0}
.weekstrip:empty{display:none}
.weekstrip .wk{border:1px solid var(--border);border-radius:var(--r);background:var(--surface);padding:10px 14px;box-shadow:var(--shadow)}
.weekstrip .wk b{display:block;font:500 12px var(--sans);color:var(--muted)}
.weekstrip .wk span{display:block;font:600 20px var(--display);color:var(--text)}
.weekstrip .wk small{font-size:11px}
.setup{margin:12px 14px 0;border:1px solid var(--border-strong);border-radius:var(--r);background:var(--surface);padding:12px 14px;box-shadow:var(--shadow)}
.setup:empty{display:none}
.setuphead{display:flex;align-items:center;gap:10px;font:600 13px var(--display);color:var(--text)}
.setuphead button{margin-left:auto}
.setup ul{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:7px}
.setup li{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:13px;color:var(--text)}
.setup li .tick{width:16px;text-align:center;color:var(--muted)}
.setup li.done{color:var(--muted)} .setup li.done .tick{color:var(--ok, var(--text))}
.setup li small{color:var(--muted);font-size:11px}
.setup li button{margin-left:auto}
.feedfilter{display:inline-flex;gap:4px;margin-left:auto}
.feedfilter button{font:500 11px var(--sans);padding:4px 9px;border-radius:6px;border:1px solid var(--border);background:none;color:var(--muted);box-shadow:none}
.feedfilter button.on{color:var(--text);border-color:var(--border-strong);background:var(--surface2)}
.advanced{margin:12px 0;border:1px solid var(--border);border-radius:var(--r);padding:8px 12px}
.advanced summary{cursor:pointer;font:600 13px var(--display);color:var(--text);padding:4px 0}
.walletbox,.watchbox{margin:6px 0 12px}
.walletbtns{margin:6px 0}
.walletlist .wrow{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;font:12px var(--mono);color:var(--muted)}
.pwrow{display:flex;gap:6px}.pwrow input{flex:1}
.extgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;padding:12px 0}
.extcard{border:1px solid var(--border);border-radius:var(--r);background:var(--surface);padding:12px 14px;box-shadow:var(--shadow)}
.extcard h3{margin:0 0 6px;font:600 14px var(--display);color:var(--text)}
.extbtns{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.btnlike{display:inline-block;padding:7px 12px;border:1px solid var(--border-strong);border-radius:8px;color:var(--text);text-decoration:none;font:500 13px var(--sans)}
.codebox code{display:block;padding:8px 10px;border:1px solid var(--border);border-radius:6px;font:14px var(--mono);color:var(--text);letter-spacing:.05em}
.srow{padding:8px 0;border-top:1px solid var(--border);font-size:12px;color:var(--muted)}
.steps{margin:6px 0 0;padding-left:20px;font-size:13px;line-height:1.7;color:var(--muted)}
dialog{position:fixed}
.dlgx{position:absolute;top:10px;right:10px;width:30px;height:30px;padding:0;border-radius:8px;background:transparent;border:1px solid var(--border);color:var(--muted);font:400 20px/1 var(--sans);display:grid;place-items:center;z-index:2}
.dlgx:hover{color:var(--text);background:var(--surface2);border-color:var(--border-strong)}
.advreset{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:10px 0 12px}
.chg{display:inline-block;margin-right:6px;padding:0 6px;border:1px solid var(--border-strong);border-radius:4px;font:500 10px/16px var(--sans);color:var(--text);vertical-align:1px}
</style></head><body>
<header>
  <h1><svg class="mark" width="22" height="22" viewBox="0 0 128 128" aria-hidden="true" fill="none" stroke="#bdbdbd" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 38 C34 47 94 47 116 38"/>
  <path d="M31 40 C31 30 32 20 37 15 C45 9 55 10 64 14 C73 10 83 9 91 15 C96 20 97 30 97 40"/>
  <path d="M33 30 C50 36 78 36 95 30"/>
  
  <path d="M33 50 C40 48.5 52 48.5 58.5 50.5 C58.5 57 55.5 63.5 47.5 63.5 C39.5 63.5 34.5 58 33 50 Z" fill="#bdbdbd"/>
  <path d="M95 50 C88 48.5 76 48.5 69.5 50.5 C69.5 57 72.5 63.5 80.5 63.5 C88.5 63.5 93.5 58 95 50 Z" fill="#bdbdbd"/>
  <path d="M58.5 50.5 C61.5 48.6 66.5 48.6 69.5 50.5"/>
  <path d="M33 50 C31 49.4 29 49.2 27 49.4"/><path d="M95 50 C97 49.4 99 49.2 101 49.4"/>
  
  <path d="M8 128 C9 110 20 100 36 97.5 C41 96.7 45 95.8 48 95"/>
  <path d="M120 128 C119 110 108 100 92 97.5 C87 96.7 83 95.8 80 95"/>
  
  <path d="M60.5 96 C62.5 95 65.5 95 67.5 96 C67 98.5 66.5 100.5 65.8 102 L62.2 102 C61.5 100.5 61 98.5 60.5 96 Z"/>
  <path d="M62.2 102 C61.4 106 60.6 110 59.7 114"/>
  <path d="M65.8 102 C66.6 106 67.4 110 68.3 114"/>
  
  <path d="M48 95 C53 104 58.5 113 64 122 C69.5 113 75 104 80 95"/></svg>Callout Master<small id="ver"></small></h1>
  <button id="backBtn" class="back">&larr; Callouts</button>
  <div class="tabs" id="modeSwitch" data-help="topic.mode_switch" title="Paper: the app trades every signal on paper, nothing goes to your phone. Real: signals come to you to trade; paper pauses.">
    <button data-mode="paper">Paper</button><button data-mode="real">Real</button></div>
  <span id="status">starting…</span>
  <span class="chip" id="moodChip" style="display:none" title="Market mood: how friendly the market is to new coins right now (rug rate and runs in the last hour). Calls need a higher score in a risk-off market once the bot has learned that."></span>
  <button id="updBtn" class="pill upd" type="button" style="display:none"></button>
  <span class="spacer"></span>
  <span id="msg"></span>
  <button id="settingsBtn">Settings</button>
  <div class="winbtns"><button data-win="minimize" title="Minimise">&#x2014;</button><button data-win="maximize" title="Maximise">&#x25A2;</button><button data-win="close" class="x" title="Close">&#x2715;</button></div>
</header>
<div id="banner"></div>
<div id="stats" style="display:none"></div>
<div id="shell">
<nav id="side">
  <button id="sideToggle" class="stog" title="Show / hide the menu"><span class="burger"><i></i><i></i><i></i></span><span class="slbl">Menu</span></button>
  <button class="nav on" data-view="dash" title="Bot calls, whales and tweets"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l3-8 4 16 3-8h4"/></svg><span>Bot calls</span></button><button class="nav" data-view="swing" title="Swing"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l6-6 4 4 8-8M15 7h6v6"/></svg><span>Swing</span></button><button class="nav" data-view="paper" title="Paper trading and backtests"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/></svg><span id="tabPaper">Paper &amp; Backtests</span></button><button class="nav" data-view="journal" title="P&amp;L / Journal"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19V5M4 19h16M8 15l4-4 3 3 5-6"/></svg><span id="tabJournal">P&amp;L / Journal</span></button><div class="sgrow"></div>
<button class="nav" data-view="ext" title="Extension: download, pairing code, alert sounds, install steps"><i class="extico"><svg class="detect" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" fill="none" stroke="#bdbdbd" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round">
  <!-- Callout Master: detective outline - hat, glasses, suit and tie. No face, no body. -->
  <!-- fedora: soft brim, rounded crown with a pinched top, curved band -->
  <path d="M12 38 C34 47 94 47 116 38"/>
  <path d="M31 40 C31 30 32 20 37 15 C45 9 55 10 64 14 C73 10 83 9 91 15 C96 20 97 30 97 40"/>
  <path d="M33 30 C50 36 78 36 95 30"/>
  <!-- sunglasses: two smooth, slightly tapered lenses (filled), bridge and arms -->
  <path d="M33 50 C40 48.5 52 48.5 58.5 50.5 C58.5 57 55.5 63.5 47.5 63.5 C39.5 63.5 34.5 58 33 50 Z" fill="#bdbdbd"/>
  <path d="M95 50 C88 48.5 76 48.5 69.5 50.5 C69.5 57 72.5 63.5 80.5 63.5 C88.5 63.5 93.5 58 95 50 Z" fill="#bdbdbd"/>
  <path d="M58.5 50.5 C61.5 48.6 66.5 48.6 69.5 50.5"/>
  <path d="M33 50 C31 49.4 29 49.2 27 49.4"/><path d="M95 50 C97 49.4 99 49.2 101 49.4"/>
  <!-- shoulders -->
  <path d="M8 128 C9 110 20 100 36 97.5 C41 96.7 45 95.8 48 95"/>
  <path d="M120 128 C119 110 108 100 92 97.5 C87 96.7 83 95.8 80 95"/>
  <!-- tie: rounded knot, slightly flared blade tucked under the blazer -->
  <path d="M60.5 96 C62.5 95 65.5 95 67.5 96 C67 98.5 66.5 100.5 65.8 102 L62.2 102 C61.5 100.5 61 98.5 60.5 96 Z"/>
  <path d="M62.2 102 C61.4 106 60.6 110 59.7 114"/>
  <path d="M65.8 102 C66.6 106 67.4 110 68.3 114"/>
  <!-- lapels: gently curved V closing over the tie -->
  <path d="M48 95 C53 104 58.5 113 64 122 C69.5 113 75 104 80 95"/>
</svg><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h4.5a2.2 2.2 0 1 1 4.6 0H17v4.4a2.2 2.2 0 1 1 0 4.6V21H4z"/></svg></i><span>Extension</span></button>
  <button class="nav navicon" id="navHealth" title="Health: errors, warnings and suggestions"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2-5 4 10 2-5h6"/></svg><span>Health</span></button>
  <button class="nav" id="navSettings" title="Settings"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg><span>Settings</span></button>
</nav>
<div id="content">
<div id="nightWrap" class="nightwrap">
  <div class="nightbox" id="nightBox">
    <div class="nb-main">
      <b data-help="sec.overnight">Overnight mode</b>
      <div class="nb-state" id="nightState">Off</div>
      <span class="nb-tag" id="nightTag" hidden>Paper only: no real money</span>
      <div class="m" id="nightDetail">Runs the bot on paper for the night, with learners every 2 hours, and stops at the wake time. Paper only, no real money.</div>
      <span class="nb-sleep" data-help="topic.sleep">Keep Windows awake: set sleep to Never</span>
    </div>
    <div class="nb-ctl">
      <span data-help="btn.overnight"><button id="runNight" class="primary nb-big" type="button">Run overnight</button></span>
      <label class="nb-small">Wake at <input id="nightWake" type="time" value="07:00"></label>
      <label class="nb-small"><input type="checkbox" id="nightMute" style="width:auto" checked> Mute sounds (VIP siren still sounds)</label>
    </div>
    <div class="nb-log" id="nightLog"></div>
  </div>
</div>
<main id="pulse">
  <div id="vipBox"></div>
  <div class="weekstrip" id="weekStrip" data-help="sec.week"></div>
  <div id="setupBox"></div>
  <section><h2 data-help="sec.calls"><span class="ct">Bot calls</span><span id="calloutN"></span><input class="colq" data-col="calls" placeholder="Search by ticker or name"></h2><div class="morning" id="morning" hidden></div><div class="list" id="callouts"></div></section>
  <section id="feedSec"><h2 data-help="sec.feed"><span class="ct">Whales &amp; tweets</span><span id="feedN"></span><span class="feedfilter" id="feedFilter"><button type="button" data-kind="all" class="on">All</button><button type="button" data-kind="whales">Whales</button><button type="button" data-kind="vip">VIP tweets</button><button type="button" data-kind="callers">Callers</button></span></h2><div class="list" id="feedList"></div></section>
</main>
<div id="extView" class="pview">
  <div class="jbar"><h2 data-help="sec.extension">Browser extension</h2><span class="m" id="extNote"></span></div>
  <div class="extgrid">
    <section class="extcard"><h3 data-help="ext.download">1. Download</h3>
      <div class="m">The extension shows the bot's calls next to the charts and lets you mark a call dismissed or sold.</div>
      <div class="extbtns"><a id="extZip" class="btnlike" download="callout-master-extension.zip" href="#">Download extension (.zip)</a></div>
      <div class="m">Or load it unpacked from: <code id="extPath">…</code></div>
    </section>
    <section class="extcard"><h3 data-help="ext.pairing">2. Pairing code</h3>
      <div class="m">Paste this code into the extension's options once. Reset it if it leaked: the old code stops working.</div>
      <div class="codebox"><code id="extCode">••••••••••••</code></div>
      <div class="extbtns"><button id="extShow" type="button">Show</button><button id="extReset" type="button">Reset code</button></div>
      <div class="m" id="extPaired"></div>
    </section>
    <section class="extcard"><h3 data-help="ext.sounds">3. Alert sounds (optional)</h3>
      <div class="m">Your own sound for each slot: mp3, wav or ogg, up to 1 MB. Without one, the built-in sound plays.</div>
      <div id="soundRows"></div>
    </section>
    <section class="extcard"><h3 data-help="ext.install">4. Install step by step</h3>
      <ol class="steps">
        <li>Download the zip above and unzip it into a folder you keep (or use the folder path shown).</li>
        <li>In Chrome or Edge, open the extensions page and switch on Developer mode.</li>
        <li>Press "Load unpacked" and choose that folder.</li>
        <li>Open the extension's options and paste the pairing code from step 2.</li>
      </ol>
    </section>
    <section class="extcard"><h3 data-help="ext.hud">5. The panel on Axiom</h3>
      <div class="m">On Axiom the extension shows the calls that need a click in a sidebar on the right. The X collapses it into a logo next to Axiom's search bar; the logo shows how many coins need a click.</div>
    </section>
  </div>
</div>
<div id="swingView" class="pview">
  <div class="jbar"><h2 data-help="sec.swing">Swing trades: coins to hold for hours to days</h2></div>
  <div class="m" style="font-size:12px;line-height:1.6;margin-bottom:12px">Every 10 minutes the app reads the 15-minute charts of trending and on-radar coins and buys (on paper, and as a 📈 SWING BUY alert) when all of these hold: 6h+ of history, market cap $250k–$50M, price above its rising 8-hour average, within 10% of its 24h high, volume in the last 4h at least 1.5x the 4h before, not up more than 150% in 4h, not more than 50% below its high. It then sells 50% at 2x and 25% at 4x, moves the stop to break-even, and lets the rest ride a 30% trailing stop for up to 7 days (stop −30%). These are exactly the rules the backtest ran.</div>
  <table class="trades"><thead><tr><th>Checked</th><th>Coin</th><th>Market cap</th><th>24h</th><th>Decision</th></tr></thead><tbody id="swingRows"></tbody></table>
  <div class="jbar" style="margin-top:14px"><h2 data-help="sec.traction">Multi-day traction: coins that spike at the same hours most days</h2></div>
  <table class="trades"><thead><tr><th>Coin</th><th>Pattern (UTC)</th><th>Days</th><th>Score</th><th>Next window</th></tr></thead><tbody id="tractionRows"></tbody></table>
</div>
<div id="paperView" class="pview">
  <div class="jbar"><h2 data-help="sec.paper">Paper trading</h2><span class="m" id="paperNote"></span><button id="paperReset">Reset…</button></div>
  <div id="unlBox" style="display:none">
    <h3 style="padding:0 0 6px" data-help="topic.unlimited">Unlimited balance</h3>
    <div class="m" id="unlNote" style="font-size:11px;margin-bottom:8px"></div>
    <div class="cards" id="unlCards"></div>
    <table class="trades"><thead><tr><th>Category</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Staked</th><th>Profit</th></tr></thead><tbody id="unlCats"></tbody></table>
  </div>
  <div id="simBox" style="display:none">
    <h3 style="padding:0 0 6px" data-help="topic.sims">Sims</h3>
    <div class="m" id="simNote" style="font-size:11px;margin-bottom:8px"></div>
    <table class="trades"><thead><tr><th>#</th><th>Sim</th><th>Trades</th><th>Profit</th><th>Profit % of staked</th><th>Win rate</th><th>Avg / trade</th><th>Peak money</th><th>Max drawdown</th></tr></thead><tbody id="simRows"></tbody></table>
  </div>
  <div id="soloBox" style="display:none">
    <h3 style="padding:8px 0 6px" data-help="topic.specialists">Each specialist alone</h3>
    <div class="m" id="soloNote" style="font-size:11px;margin-bottom:8px"></div>
    <table class="trades"><thead><tr><th>Specialist</th><th>Trades</th><th>Profit</th><th>Win rate</th><th>Avg / trade</th><th>Max drawdown</th></tr></thead><tbody id="soloRows"></tbody></table>
  </div>
  <div class="periods" id="paperCards"></div>
  <div class="charts"><div><h3 data-help="sec.paperchart">Paper balance</h3><svg id="paperChart" viewBox="0 0 1000 170" preserveAspectRatio="none"></svg></div>
    <div><h3 data-help="sec.rules">How it trades</h3><div class="m" id="paperRules" style="font-size:11px;line-height:1.7"></div></div></div>
  <h3 style="padding:8px 0 4px" data-help="sec.positions">Open positions</h3>
  <table class="trades"><thead><tr><th>Coin</th><th>Bought</th><th>Cost</th><th>Held</th><th>Value now</th><th>P&amp;L</th></tr></thead><tbody id="paperOpen"></tbody></table>
  <h3 style="padding:14px 0 4px" data-help="sec.fills">Every fill</h3>
  <table class="trades"><thead><tr><th>Time</th><th>Coin</th><th>Side</th><th>Why</th><th>Market price</th><th>Moved while reacting</th><th>USD</th><th>Fees</th><th>Impact</th></tr></thead><tbody id="paperFills"></tbody></table>
<div id="backtestView" class="btsec" style="margin-top:22px">
  <div class="jbar"><h2 data-help="topic.backtests">Backtests &amp; auto-improve</h2><span class="m" id="btNote"></span>
    <button id="btRun" type="button">Run a backtest now</button><button id="btUndo" type="button">Undo the last change</button></div>
  <div class="m" style="font-size:12px;line-height:1.6;margin-bottom:12px">Every day the app downloads fresh 15-minute charts and tests the swing rules against variations in a $100 account at $25 a trade, fees included. Variations are chosen on the older part of the charts; one is only adopted if it then beats the current rules on the newer part it never saw. Every 6 hours the bot also trains on its own closed calls (which calls to skip, when to sell, missed coins) and then backtests the whole bot - old settings vs new together, on the newest calls. If the new settings do worse together they are rolled back automatically. Each change is announced and can be undone here.</div>
  <div class="scorecard" id="scoreBox"><h3 data-help="sec.scorecard">Is the bot getting better?</h3><svg id="scoreChart" style="display:none" viewBox="0 0 900 240" role="img" aria-label="Average result of the bot calls after each training run"></svg><div class="m" id="scoreNote"></div></div>
  <div id="btRuns"></div>
</div>
</div>
<div id="journal">
  <div class="pnl">
    <div class="jbar"><h2 data-help="sec.pnl">Wallet profit &amp; loss</h2><span class="m" id="pnlNow"></span></div>
    <div id="pnlHints"></div>
    <div class="periods" id="periods"></div>
    <div class="charts">
      <div><h3 data-help="sec.walletvalue">Wallet value</h3><svg id="valueChart" viewBox="0 0 1000 170" preserveAspectRatio="none"></svg></div>
      <div><h3 data-help="sec.profitday">Profit by day (last 30)</h3><svg id="dayChart" viewBox="0 0 300 170" preserveAspectRatio="none"></svg></div>
    </div>
    <div class="flowbar">Moved money in or out? Record it so it isn't counted as profit:
      <input id="flowAmt" type="number" step="any" placeholder="USD"><input id="flowNote" class="note" placeholder="note (optional)">
      <button id="addDeposit">Deposit</button><button id="addWithdraw">Withdrawal</button></div>
    <div class="flows" id="flows"></div>
  </div>
  <hr class="sep">
  <div class="jbar"><h2 data-help="sec.journal">Trading journal</h2><button id="addTrade">Add trade</button><a id="csv" download="trading-journal.csv"><button>Export CSV</button></a></div>
  <div class="cards" id="cards"></div>
  <svg id="curve" viewBox="0 0 1000 160" preserveAspectRatio="none"></svg>
  <div class="breaks" id="breaks"></div>
  <table class="trades"><thead><tr><th>Opened</th><th>Coin</th><th>Setup</th><th>Size</th><th>Entry → exit</th><th>P&amp;L</th><th>Plan</th><th>Mistakes</th><th>Feeling</th><th>Notes</th></tr></thead><tbody id="tradeRows"></tbody></table>
</div>
</div></div>
<dialog id="tdlg"><button type="button" class="dlgx" aria-label="Close" title="Close" onclick="this.closest('dialog').close()">&times;</button><h2 id="tTitle">Trade</h2>
  <form id="tform" method="dialog">
    <input type="hidden" name="id">
    <div class="grid2">
      <label>Coin<input name="symbol" placeholder="$SYMBOL"></label>
      <label>Setup<input name="setup" placeholder="MIGRATED, NEW PAIR, own pick…"></label>
      <label>Entry price (USD)<input name="entry_price" type="number" step="any"></label>
      <label>Exit price (USD, empty = still holding)<input name="exit_price" type="number" step="any"></label>
      <label>Size (USD)<input name="size_usd" type="number" step="any"></label>
      <label>Fees + slippage (USD)<input name="fees_usd" type="number" step="any"></label>
      <label>Did you follow your plan?<select name="followed_plan"><option value="">not rated</option><option value="1">Yes</option><option value="0">No</option></select></label>
      <label>How well did you trade it? (1–5, not how it paid)<select name="rating"><option value="">not rated</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>
    </div>
    <label>Mistakes</label><div class="chips" id="mistakeChips"></div>
    <label>How you felt</label><div class="chips" id="emotionChips"></div>
    <label>Notes — why you entered, what you saw, what you'd do differently<textarea name="notes"></textarea></label>
    <label>Contract address<input name="address"></label>
    <div class="actions"><button type="button" id="tDelete" class="danger" style="margin-right:auto">Delete</button><button type="button" id="tCancel">Cancel</button><button class="primary" id="tSave" type="button">Save</button></div>
  </form>
</dialog>
<dialog id="hdlg" style="width:760px"><button type="button" class="dlgx" aria-label="Close" title="Close" onclick="this.closest('dialog').close()">&times;</button><h2 data-help="sec.health">Health &amp; improvements</h2>
  <div class="m" id="hsum" style="font-size:12px;margin-bottom:10px"></div>
  <h3 style="padding:6px 0" data-help="topic.learners">Auto-improve <span class="m">(daily backtest of the swing rules; a change is kept only if it wins on charts it was not chosen on)</span></h3>
  <pre id="hauto" class="m" style="white-space:pre-wrap;font-size:11px;max-height:220px;overflow:auto;margin:0"></pre>
  <div class="actions" style="justify-content:flex-start;margin-top:6px"><button id="hautoRun" type="button">Run a backtest now</button><button id="hautoUndo" type="button">Undo the last change</button></div>
  <h3 style="padding:12px 0 6px" data-help="sec.suggestions">Suggested changes <span class="m">(from the app's own results — nothing changes until you press Apply)</span></h3>
  <div id="htips"></div>
  <h3 style="padding:12px 0 6px" data-help="sec.problems">Problems</h3>
  <div id="hprobs" style="max-height:220px;overflow:auto"></div>
  <h3 style="padding:12px 0 6px" data-help="sec.fixclaude">Fix it with Claude</h3>
  <div class="m" style="font-size:12px;line-height:1.6">Copies a ready-made prompt: problems, results, paper account, suggestions and settings (secrets blanked out). Paste it into Claude Code with this app's repository open. A copy is also saved every day.</div>
  <div class="actions" style="justify-content:flex-start;flex-wrap:wrap">
    <button class="primary" id="hcopy" type="button">Copy report for Claude</button><button id="hsave" type="button">Save report to file</button>
    <span class="m" id="hpath" style="font-size:11px;align-self:center"></span>
    <button id="hclose" type="button" style="margin-left:auto">Close</button></div>
</dialog>
<dialog id="coinDlg" onclose="stopReplay()"><div id="cvBody"></div></dialog>
<dialog id="dlg"><h2>Settings</h2><button type="button" class="dlgx" aria-label="Close" title="Close" onclick="this.closest('dialog').close()">&times;</button>
  <div class="more">
    <div class="morelbl" data-help="sec.updates">Updates</div>
    <div class="moretools"><span class="m" id="updState" style="flex:1"></span><button id="updCheck" type="button">Check for updates now</button></div>
    <div class="morelbl" data-help="sec.tools">Tools</div>
    <div class="moretools">
      <input id="add" data-help="tool.watch" placeholder="Paste a contract address to watch">
      <button id="addBtn">Watch</button>
      <label data-help="tool.sound"><input type="checkbox" id="sound" checked> Sound</label>
      <button id="showChecklist" type="button" data-help="btn.checklist_show">Setup checklist</button>
      <button id="healthBtn" title="Health, suggestions and the report for Claude"><span id="hdot">●</span> Health</button>
    </div>
  </div>
  <form id="form" method="dialog">
    <h2 data-help="sec.wallet">Wallet</h2>
    <div class="walletbox">
<label data-help="set.wallets">Your Solana wallet addresses — read-only, public address only, NEVER a private key or seed phrase (comma separated)<input name="wallets"></label>
      <div class="walletbtns"><button type="button" id="connectWallet" data-help="btn.connect">Connect a wallet</button></div>
      <div class="walletlist" id="walletList"></div>
    </div>
    <h2 data-help="sec.stake">Stake</h2>
<div class="grid2">
<label data-help="set.trade_usd">Size per trade in USD — paper buys and the SIZE on alerts (0 = size by bankroll and risk below)<input name="trade_usd" type="number" min="0" step="1"></label>
<label data-help="set.bankroll_usd">Bankroll in USD (only used when size per trade is 0)<input name="bankroll_usd" type="number" min="0"></label>
<label data-help="set.risk_per_trade_pct">Risk per trade (% of bankroll lost at the stop)<input name="risk_per_trade_pct" type="number" min="0.1" step="0.5"></label>
<label data-help="set.one_coin_at_a_time"><input type="checkbox" name="one_coin_at_a_time" style="width:auto"> One coin at a time: while you are in a trade, other calls are tracked quietly (no alerts, no sound)</label>
</div>
    <h2 data-help="sec.alerts_s">Alerts</h2>
<label data-help="set.discord_webhook_url">Discord webhook URL<input name="discord_webhook_url"></label>
<div class="grid2">
<label data-help="set.telegram_chat_id">Telegram chat ID<input name="telegram_chat_id"></label>
<label data-help="set.speak_alerts"><input type="checkbox" name="speak_alerts" style="width:auto"> Say "Buy &lt;coin&gt;" / "Sell &lt;coin&gt;" out loud</label>
<label data-help="set.celeb_alerts_always"><input type="checkbox" name="celeb_alerts_always" style="width:auto"> Send Whale alerts to my phone even in Paper mode</label>
<label data-help="set.vip_alarm"><input type="checkbox" name="vip_alarm" style="width:auto"> VIP tweet alarm: siren, spoken line and a red banner for any new post from the VIP accounts (to your phone too in Real mode)</label>
<label data-help="set.summary_hour">Daily summary at hour (0–23, -1 = off)<input name="summary_hour" type="number" min="-1" max="23"></label>
<label data-help="set.terminal_url">Trade link for Solana coins ({pair} or {address})<input name="terminal_url"></label>
</div>
    <h2 data-help="sec.keys">Keys</h2>
<div class="grid2">
<label data-help="set.telegram_bot_token">Telegram bot token<input name="telegram_bot_token"></label>
<label data-help="set.x_bearer_token">X API bearer token (optional)<input name="x_bearer_token"></label>
<label data-help="set.solana_rpc">Solana RPC URL (a free Helius URL is faster than the public one)<input name="solana_rpc"></label>
</div>
    <h2 data-help="sec.overnight_s">Overnight</h2>
    <div class="grid2">
<label data-help="topic.overnight"><input type="checkbox" id="nightToggle" style="width:auto"> Overnight mode now: paper only, stops at the wake time</label>
<label data-help="set.overnight_wake">Overnight wake time (stops by itself)<input name="overnight_wake" type="time"></label>
<label data-help="set.overnight_mute"><input type="checkbox" name="overnight_mute" style="width:auto"> Mute sounds during overnight mode (the VIP siren still sounds)</label>
    </div>
    <h2 data-help="sec.watcher">Watcher</h2>
    <div class="watchbox">
<label data-help="set.watcher_rpc_ws">Chain watcher websocket (a Helius URL with your key; kept on this computer only)<span class="pwrow"><input name="watcher_rpc_ws" type="password" autocomplete="off"><button type="button" id="watchShow">Show</button></span></label>
      <div class="m" id="watchStatus"></div>
    </div>
    <h2 data-help="sec.callers_s">Callers &amp; alerts <span class="m" id="xN"></span></h2>
<div class="grid2">
<label data-help="set.tg_channels">Telegram caller channels to follow — free (comma separated, public channels, no @)<input name="tg_channels"></label>
<label data-help="set.celeb_channels">Celebrity channels for Whale watch (public Telegram mirrors, comma separated)<input name="celeb_channels"></label>
<label data-help="set.vip_accounts">VIP accounts (comma separated, no @; any new post from them alarms; needs the X token below)<input name="vip_accounts"></label>
<label data-help="set.x_accounts">X accounts to follow (optional, needs a paid X API token)<input name="x_accounts"></label>
<label data-help="set.traders">Traders to follow (e.g. FOMO traders) — Name:WalletAddress, comma separated. Public address only. Their buys alert you once they are proven winners<input name="traders"></label>
</div>
    <div class="cgrid"><div><h3 data-help="sec.leaders">Leaderboards</h3><div id="board"></div></div>
    <div><h3 data-help="sec.alerts_log">Every alert the bot sent</h3><div class="list" id="log"></div></div></div>
    <details class="advanced" id="advanced">
      <summary data-help="sec.advanced">Advanced: the settings the learners tune, the paper rules and the sell rules</summary>
      <div class="advreset"><button type="button" id="botReset">Reset bot settings to defaults</button><button type="button" id="botResetUndo" hidden>Undo reset</button><span class="m" id="botResetMsg">Fields marked <b>changed</b> differ from the default.</span></div>
<div class="grid2">
<label data-help="set.callout_score">Callout score (0–100)<input name="callout_score" type="number" min="0" max="100"></label>
<label data-help="set.migration_min_score">Fresh-migration callout score<input name="migration_min_score" type="number" min="0" max="100"></label>
<label data-help="set.near_migration_pct">About-to-migrate alert at (% of curve)<input name="near_migration_pct" type="number" min="50" max="100"></label>
<label data-help="set.min_liquidity_usd">Minimum liquidity (USD)<input name="min_liquidity_usd" type="number" min="0"></label>
<label data-help="set.rug_mode">Coins RugCheck marks dangerous<select name="rug_mode"><option value="flag">Call out as HIGH RISK</option><option value="reject">Never call out</option></select></label>
<label data-help="set.take_profit_pct">Sell target (%)<input name="take_profit_pct" type="number" min="1"></label>
<label data-help="set.stop_loss_pct">Stop loss (%)<input name="stop_loss_pct" type="number" max="-1"></label>
<label data-help="set.trail_arm_pct">Trailing stop arms at (%)<input name="trail_arm_pct" type="number" min="1"></label>
<label data-help="set.trail_drop_pct">Trailing stop drop from high (%)<input name="trail_drop_pct" type="number" min="1"></label>
<label data-help="set.trims">Trims (gain%:sell% of position, comma separated; empty = sell all at target)<input name="trims"></label>
<label data-help="set.track_hours">Max hold (hours)<input name="track_hours" type="number" min="0.1" step="0.25"></label>
<label data-help="set.x_min_mentions">Callers needed before a coin is watched<input name="x_min_mentions" type="number" min="1"></label>
<label data-help="set.max_top10_pct">Flag HIGH RISK when top 10 wallets hold (%)<input name="max_top10_pct" type="number" min="10" max="100"></label>
<label data-help="set.trader_min_trades">Trader needs this many closed trades before alerting<input name="trader_min_trades" type="number" min="1"></label>
<label data-help="set.trader_min_win_rate">…and at least this win rate (%)<input name="trader_min_win_rate" type="number" min="0" max="100"></label>
<label data-help="set.autotune_on"><input type="checkbox" name="autotune_on" style="width:auto"> Auto-improve: backtest the swing rules every day and keep a better set when it proves itself</label>
</div>
      <h3 data-help="sec.guards">Loss guard</h3>
<div class="grid2">
<label data-help="set.guard_losses_in_row">Loss guard: pause after this many losses in a row (0 = off)<input name="guard_losses_in_row" type="number" min="0"></label>
<label data-help="set.guard_day_loss_pct">Loss guard: pause if signals lose this % in 24h (0 = off)<input name="guard_day_loss_pct" type="number" min="0"></label>
<label data-help="set.guard_on"><input type="checkbox" name="guard_on" style="width:auto"> Loss guard in Real mode (pauses BUY alerts after a losing streak)</label>
<label data-help="set.guard_in_paper"><input type="checkbox" name="guard_in_paper" style="width:auto"> Loss guard in Paper mode too (off = paper tests every signal)</label>
</div>
      <h3 data-help="sec.paper_account">Paper account</h3>
<div class="grid2">
<label data-help="set.paper_unlimited"><input type="checkbox" name="paper_unlimited" style="width:auto"> Unlimited paper balance (take every call, see total profit)</label>
<label data-help="set.paper_start_usd">Paper: starting balance (USD, used on reset)<input name="paper_start_usd" type="number" min="1"></label>
<label data-help="set.paper_buy_delay_s">Paper: your reaction time to buy (seconds)<input name="paper_buy_delay_s" type="number" min="0"></label>
<label data-help="set.paper_sell_delay_s">Paper: your reaction time to sell (seconds)<input name="paper_sell_delay_s" type="number" min="0"></label>
<label data-help="set.paper_fee_pct">Paper: platform fee per side (%)<input name="paper_fee_pct" type="number" min="0" step="0.1"></label>
<label data-help="set.paper_tx_fee_usd">Paper: network fee per transaction (USD)<input name="paper_tx_fee_usd" type="number" min="0" step="0.01"></label>
</div>
    </details>
    <div class="actions"><button type="button" id="cancel">Cancel</button><button class="primary" id="save" type="button">Save</button></div>
  </form>
</dialog>
<script>
const TOKEN = "__TOKEN__";
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const money = n => n >= 1e9 ? "$" + (n/1e9).toFixed(2) + "B" : n >= 1e6 ? "$" + (n/1e6).toFixed(2) + "M" : n >= 1e3 ? "$" + (n/1e3).toFixed(1) + "K" : "$" + Math.round(n || 0);
const price = n => "$" + Number(n).toPrecision(4);
const pct = n => (n >= 0 ? "+" : "") + Number(n).toFixed(1) + "%";
const ago = t => { const s = Date.now()/1000 - t; return s < 90 ? Math.round(s) + "s ago" : s < 5400 ? Math.round(s/60) + "m ago" : (s/3600).toFixed(1) + "h ago"; };
const openRows = new Set(); let seenAlerts = null, taken = new Set(), termUrl = "", plan = {take_profit_pct: 20, stop_loss_pct: -20, track_hours: 1}, plans = {};

// ---------------- "?" help: an icon by each topic; tooltip on hover or focus, popover on click ----------------
let HELP = {}, helpOwner = null;
const helpPop = el("div", "hpop"), helpTip = el("div", "hpop tip");
helpPop.hidden = helpTip.hidden = true; helpPop.setAttribute("role", "dialog"); helpTip.setAttribute("role", "tooltip");
document.body.append(helpPop, helpTip);
const fineHover = window.matchMedia && matchMedia("(hover: hover)").matches;
function helpBtn(key) {
  const b = el("button", "hq", "?");
  b.type = "button"; b.dataset.hk = key; b.setAttribute("aria-label", "Help: " + ((HELP[key] || {}).title || key));
  b.setAttribute("aria-expanded", "false");
  return b;
}
function attachHelp(root) {
  for (const host of root.querySelectorAll("[data-help]")) {
    const key = host.dataset.help;
    if (!HELP[key] || host.querySelector(":scope > .hq")) continue;
    const b = helpBtn(key), ct = host.querySelector(":scope > .ct");
    if (host.tagName === "INPUT" || host.tagName === "SELECT") host.after(b);
    else if (ct) ct.after(b);
    else if (host.tagName === "LABEL" && host.firstChild && host.firstChild.nodeType === 3 && !host.querySelector('input[type="checkbox"]')) host.firstChild.after(b);
    else host.append(b);
  }
}
function helpPlace(box, b) {
  const r = b.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
  let y = r.bottom + 8;
  if (y + h > innerHeight - 8) y = Math.max(8, r.top - h - 8);
  let x = Math.min(Math.max(8, r.left - 8), innerWidth - w - 8);
  const host = box.parentNode;
  if (host && host !== document.body) {   // a blurred dialog is the containing block for fixed children: place relative to it
    const hr = host.getBoundingClientRect();
    x = x - hr.left + host.scrollLeft; y = y - hr.top + host.scrollTop;
  }
  box.style.left = x + "px";
  box.style.top = y + "px";
}
function helpHost(b) {   // a dialog is in the top layer: its popover must live inside it to be seen
  const host = b.closest("dialog") || document.body;
  if (helpPop.parentNode !== host) host.append(helpPop, helpTip);
}
function helpClose() {
  helpPop.hidden = helpTip.hidden = true;
  if (helpOwner) helpOwner.setAttribute("aria-expanded", "false");
  helpOwner = null;
}
function helpOpen(b) {
  const h = HELP[b.dataset.hk]; if (!h) return;
  helpClose(); helpHost(b);
  helpOwner = b; b.setAttribute("aria-expanded", "true");
  helpPop.replaceChildren();
  const x = el("button", "hx", "×"); x.type = "button"; x.setAttribute("aria-label", "Close help"); x.onclick = () => { const o = helpOwner; helpClose(); if (o) o.focus(); };
  helpPop.append(x, el("h4", "", h.title), el("div", "hs", h.short));
  if (h.steps && h.steps.length) { const ol = el("ol"); for (const t of h.steps) ol.append(el("li", "", t)); helpPop.append(ol); }
  helpPop.hidden = false; helpPlace(helpPop, b); x.focus();
}
function helpTipShow(b) {
  const h = HELP[b.dataset.hk];
  if (!h || (helpOwner === b && !helpPop.hidden)) return;
  helpHost(b); helpTip.textContent = h.short; helpTip.hidden = false; helpPlace(helpTip, b);
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest(".hq");
  if (b) { e.preventDefault(); e.stopPropagation(); if (helpOwner === b && !helpPop.hidden) helpClose(); else helpOpen(b); return; }
  if (!helpPop.hidden && !helpPop.contains(e.target)) helpClose();
}, true);   // capture: a "?" inside a card must not also open the card
document.addEventListener("keydown", e => { if (e.key === "Escape" && !helpPop.hidden) { const o = helpOwner; helpClose(); if (o) o.focus(); } });
document.addEventListener("mouseover", e => { const b = e.target.closest && e.target.closest(".hq"); if (b && fineHover) helpTipShow(b); });
document.addEventListener("mouseout", e => { const b = e.target.closest && e.target.closest(".hq"); if (b && (!e.relatedTarget || !b.contains(e.relatedTarget))) helpTip.hidden = true; });
document.addEventListener("focusin", e => { const b = e.target.closest && e.target.closest(".hq"); if (b) helpTipShow(b); });
document.addEventListener("focusout", e => { if (e.target.closest && e.target.closest(".hq")) helpTip.hidden = true; });
window.addEventListener("resize", helpClose);
document.addEventListener("scroll", () => { if (!helpPop.hidden) helpClose(); }, true);
fetch("/api/help").then(r => r.json()).then(h => { HELP = h; attachHelp(document); }).catch(() => {});

// ---------------- overnight mode: the Bot Calls bar and the Settings toggle ----------------
let night = null, nightAsked = null;
const clock = t => new Date(t * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
function renderNight(n) {
  night = n;
  const box = $("nightBox"); if (!box || !n) return;
  box.classList.toggle("on", !!n.on);
  $("nightState").textContent = n.on ? "On: paper only, no real money" : "Off";
  $("nightDetail").textContent = n.on
    ? "Stops itself at " + clock(n.wake_at) + ". Learners every " + n.learn_hours + " h; swing rules and the coin model tuned at start and every " + n.swing_hours + " h; sounds " + (n.mute ? "muted except the VIP siren" : "on") + "."
    : "Runs the bot on paper for the night, with learners every 2 hours, and stops at the wake time. Paper only, no real money.";
  $("nightTag").hidden = !n.on;
  $("runNight").textContent = n.on ? "Stop overnight" : "Run overnight";
  $("runNight").className = n.on ? "nb-big" : "primary nb-big";
  $("nightMute").checked = !!n.mute;
  if (document.activeElement !== $("nightWake")) $("nightWake").value = n.wake;
  $("nightToggle").checked = !!n.on;
  for (const b of document.querySelectorAll('#modeSwitch button[data-mode="real"]')) b.disabled = !!n.on;
  const log = $("nightLog"); log.replaceChildren();
  if (n.on) for (const ev of (n.events || []).slice(-4)) log.append(el("div", "", clock(ev.t) + "  " + ev.text));
  if (n.report_ready) maybeNight(n);
}
async function nightSet(on) {
  try {
    const renewed = await post("/api/overnight", on ? {on: true, wake: $("nightWake").value || "07:00", mute: $("nightMute").checked} : {on: false});
    renderNight(renewed);
    say(on ? "Overnight mode on: paper only, no real money." : "Overnight mode off. The morning summary has the night.");
  } catch (e) { say(e.message); $("nightToggle").checked = !!(night && night.on); }
}
$("runNight").onclick = () => nightSet(!(night && night.on));
$("nightToggle").onchange = e => nightSet(e.target.checked);
$("nightWake").onchange = async () => {
  try {
    await post("/api/config", {overnight_wake: $("nightWake").value});
    if (night && night.on) renderNight(await post("/api/overnight", {on: true, wake: $("nightWake").value, mute: $("nightMute").checked}));
    say("Wake time saved.");
  } catch (e) { say(e.message); }
};
$("nightMute").onchange = async () => { try { await post("/api/config", {overnight_mute: $("nightMute").checked}); say($("nightMute").checked ? "Sounds muted except the VIP siren." : "Sounds on."); } catch (e) { say(e.message); } };
function nightBlock(n) {
  const p = n.paper || {}, wrap = el("div", "mnight");
  wrap.append(el("div", "mline", "The night, " + clock(n.started_at) + " to " + clock(n.ended_at) + ": paper only, no real money."));
  const head = el("div", "mhead");
  if (p.trades) head.append("Paper trades closed: " + p.trades + " (" + p.wins + " won), profit ", el("b", p.profit_usd >= 0 ? "up" : "down", signed(p.profit_usd)), ".");
  else head.append("No paper trade closed during the night.");
  wrap.append(head);
  if (p.trades) {
    const row = el("div", "mrow");
    for (const [name, g] of Object.entries(p.by_type || {})) row.append(chip(name + " · " + g.trades + " · " + signed(g.profit_usd), g.profit_usd > 0 ? "g" : g.profit_usd < 0 ? "r" : ""));
    wrap.append(row);
  }
  if (n.best_sim) wrap.append(el("div", "mline", "Best sim: " + n.best_sim.name + " " + signed(n.best_sim.profit_usd) + " over " + n.best_sim.trades + " trades (all time)."));
  wrap.append(el("div", "mline", n.rollbacks ? n.rollbacks + " change(s) rolled back by the backtest after training." : "No change was rolled back."));
  if (n.learners && n.learners.length) {
    wrap.append(el("div", "mline", "Learner changes during the night:"));
    const ul = el("ul"); for (const t of n.learners.slice(0, 12)) ul.append(el("li", "", t)); wrap.append(ul);
  } else wrap.append(el("div", "mline", "The learners changed nothing during the night."));
  return wrap;
}
async function maybeNight(n) {
  if (nightAsked === n.report_id) return;
  let seen = null; try { seen = localStorage.getItem("cm.nightSeen"); } catch (e) {}
  if (seen === String(n.report_id)) return;
  nightAsked = n.report_id;
  try { renderMorning(await (await fetch("/api/summary", {headers: {"X-Token": TOKEN}})).json(), dayKey(new Date())); }
  catch (e) { nightAsked = null; }
}

function pctSpan(n, label) { const s = el("span", n >= 0 ? "up" : "down", pct(n)); if (label) s.textContent = label + " " + s.textContent; return s; }
function badge(text, kind) { return el("span", "badge b-" + kind, text); }
function catBadge(c) {
  const b = badge(c, c === "NEW PAIR" ? "NEW" : c === "MY BAG" ? "MY" : c);
  if (!HELP["card." + c]) return b;
  const w = el("span", "bh"); w.append(b, helpBtn("card." + c)); return w;
}
function links(row, o) {
  const box = el("div", "links");
  const add = (label, url) => { if (typeof url === "string" && url.startsWith("https://")) { const a = el("a", "", label); a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.append(a); } };
  add("DexScreener", o.url);
  if (o.chain === "solana" && termUrl && (o.pair || o.address)) add("Trade", termUrl.replace("{pair}", o.pair || o.address).replace("{address}", o.address));
  const copy = el("button", "", "Copy CA"); copy.onclick = ev => { ev.stopPropagation(); navigator.clipboard.writeText(o.address); copy.textContent = "Copied"; setTimeout(() => copy.textContent = "Copy CA", 1200); };
  box.append(copy); row.append(box);
}
// Each list is redrawn only when what it shows changed (the page asks for the state every 3 seconds).
// The signature holds the rows plus the globals the rows are drawn from.
const drawn = {};
function viewSig() { return JSON.stringify([[...taken], plan, termUrl, lastFocus, seenCoins ? seenCoins.size : 0]); }
function fill(id, items, make, emptyText) {
  const sig = JSON.stringify([items, emptyText]) + "|" + viewSig();
  if (drawn[id] === sig) return;
  drawn[id] = sig;
  const box = $(id), top = box.scrollTop; box.replaceChildren();
  if (!items.length) box.append(el("div", "empty", emptyText));
  for (const it of items) box.append(make(it));
  box.scrollTop = top;
}
function expandable(row, key) { if (openRows.has(key)) row.classList.add("openrow"); row.onclick = () => { openRows.has(key) ? openRows.delete(key) : openRows.add(key); row.classList.toggle("openrow"); }; }

// ---------------- coin cards (Pulse-style columns) ----------------
const ICONS = {
  twitter: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.8 3h3.2l-7 8 8.2 10h-6.4l-5-6.3L5 21H1.8l7.5-8.6L1.5 3h6.6l4.5 5.8zM16.7 19.2h1.8L7.4 4.7H5.5z"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.8 3h3.2l-7 8 8.2 10h-6.4l-5-6.3L5 21H1.8l7.5-8.6L1.5 3h6.6l4.5 5.8zM16.7 19.2h1.8L7.4 4.7H5.5z"/></svg>',
  telegram: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M21.5 3.6 2.9 10.8c-1.3.5-1.3 1.2-.2 1.5l4.8 1.5 1.8 5.6c.2.6.4.8.9.8.4 0 .6-.2.9-.4l2.3-2.2 4.7 3.5c.9.5 1.5.2 1.7-.8l3.1-14.6c.3-1.3-.5-1.9-1.4-1.6zM8.6 13.4l9.6-6c.5-.3.9-.1.5.2l-8 7.3-.3 3.3z"/></svg>',
  web: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>',
  link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/></svg>'};
function ageText(h) { if (h == null) return ""; if (h < 1/60) return Math.max(0, Math.round(h * 3600)) + "s"; if (h < 1) return Math.round(h * 60) + "m"; if (h < 48) return Math.round(h) + "h"; return Math.round(h / 24) + "d"; }
function shortCA(a) { return a.length > 10 ? a.slice(0, 4) + "…" + a.slice(-4) : a; }
function chip(text, cls, title) { const c = el("span", "ck " + (cls || ""), text); if (title) c.title = title; return c; }
function tradeUrl(o) { return o.chain === "solana" && termUrl && (o.pair || o.address) ? termUrl.replace("{pair}", o.pair || o.address).replace("{address}", o.address) : (o.url || ""); }
let seenCoins = null, nextSeen = new Set(), lastState = null;
const SVG = {
  copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></svg>',
  bolt: '<svg viewBox="0 0 24 24" fill="currentColor" width="12" height="12"><path d="M13 2 4 14h7l-1 8 9-12h-7z"/></svg>',
  people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  drop: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"/></svg>',
  target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/></svg>',
  crown: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 8l4 4 5-7 5 7 4-4-2 11H5z"/></svg>',
  swap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 4v14l-3-3M17 20V6l3 3"/></svg>'};
function chip(text, cls, title, icon) { const c = el("span", "ck " + (cls || "")); if (icon) c.insertAdjacentHTML("beforeend", SVG[icon]); c.append(text); if (title) c.title = title; return c; }
function dexLetter(o) { const d = (o.dex || o.category || "").toLowerCase(); return d.includes("pump") || d.includes("bond") ? "P" : d.includes("raydium") ? "R" : d.includes("meteora") ? "M" : d.includes("orca") ? "O" : d ? d[0].toUpperCase() : ""; }
function coinCard(o, extra) {
  const card = el("div", "coin");
  const av = el("div", "av"), pic = el("div", "pic " + (extra.ring || ""));
  pic.textContent = (o.symbol || "?").slice(0, 1).toUpperCase();
  if (o.image && o.image.startsWith("https://")) { const im = new Image(); im.onload = () => { pic.firstChild && pic.firstChild.nodeType === 3 && pic.firstChild.remove(); pic.style.backgroundImage = "url('" + o.image.replace(/'/g, "%27") + "')"; }; im.src = o.image; }
  const dl = dexLetter(o); if (dl) pic.append(el("span", "dex", dl));
  const ca = el("span", "ca", shortCA(o.address)); ca.title = "Copy contract address";
  const copyCA = ev => { ev.stopPropagation(); navigator.clipboard.writeText(o.address); ca.textContent = "copied"; setTimeout(() => ca.textContent = shortCA(o.address), 1000); };
  ca.onclick = copyCA;
  av.append(pic, ca);
  const l1 = el("div", "l1"); l1.append(el("span", "tk", o.symbol || "?"), el("span", "nm", o.name || ""));
  const cp = el("span", "cp"); cp.innerHTML = SVG.copy; cp.title = "Copy contract address"; cp.onclick = copyCA; l1.append(cp);
  const l2 = el("div", "l2");
  const age = o.age_h != null ? o.age_h : (o.called_at ? (Date.now() / 1000 - o.called_at) / 3600 : null);
  if (age != null) l2.append(el("span", "age" + (age >= 24 ? " old" : ""), ageText(age)));
  for (const sc of o.socials || []) { const a = el("a", "ico"); a.href = sc.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.title = sc.type; a.innerHTML = ICONS[sc.type] || ICONS.link; a.onclick = ev => ev.stopPropagation(); l2.append(a); }
  if (o.b24h != null && (o.b24h || o.s24h)) l2.append(chip(String(o.b24h + o.s24h), "", "trades in 24h", "people"));
  for (const b of extra.badges || []) l2.append(b);
  const l3 = el("div", "l3");
  for (const c of extra.chips || []) l3.append(c);
  if (o.dex_paid) l3.append(chip("Paid", "g", "DexScreener profile paid by the team", "check"));
  const rt = el("div", "rt");
  for (const line of extra.right || []) rt.append(line);
  const act = el("div", "act");
  const url = tradeUrl(o);
  if (extra.trade && o.chain === "solana" && o.address) act.append(tradeMenu(o, extra.trade));
  else if (url) { const t = el("a", "pill"); t.insertAdjacentHTML("beforeend", SVG.bolt); t.append(termUrl ? "Buy" : "Chart"); t.href = url; t.target = "_blank"; t.rel = "noopener noreferrer"; t.title = termUrl ? "Open in your trading terminal" : "Open the chart"; t.onclick = ev => ev.stopPropagation(); act.append(t); }
  l3.append(act);
  card.append(av, l1, rt, l2, l3);
  if (extra.votes) card.append(extra.votes);
  if (extra.plan) card.append(el("div", "planline", extra.plan));
  card.onclick = () => openCoin(o.address);
  if (seenCoins !== null && !seenCoins.has(o.address)) card.classList.add("fresh");   // just appeared
  nextSeen.add(o.address);
  return card;
}
// ---------------- trade links: nothing is bought here; the user presses Buy / approve in the terminal or wallet ----------------
const AXIOM_TEMPLATE = "https://axiom.trade/meme/{pair}";
// Buy: Jupiter's SOL -> coin swap page. Sell: the reverse pair (coin -> SOL). Phantom's documented browse link
// (phantom.com/ul/browse/<url>?ref=<ref>, both URL-encoded) opens that page in Phantom for the user to approve.
function tradeLinks(mint, pair, side, axiomTemplate) {
  const axiom = (axiomTemplate || AXIOM_TEMPLATE).replace("{pair}", pair || mint).replace("{address}", mint);
  const swap = side === "sell" ? "https://jup.ag/swap/" + mint + "-SOL" : "https://jup.ag/swap/SOL-" + mint;
  const phantom = "https://phantom.com/ul/browse/" + encodeURIComponent(swap) + "?ref=" + encodeURIComponent("https://jup.ag");
  return {axiom, swap, phantom};
}
// Opens a link in the default browser the same way the Chart buttons do (a target=_blank anchor).
function openExternal(url) {   // ask the engine to open it in the default browser; the app window can block window.open
  fetch("/api/open", {method: "POST", headers: {"Content-Type": "application/json", "X-Token": TOKEN}, body: JSON.stringify({url})})
    .then(r => { if (!r.ok) throw 0; }).catch(() => openAnchor(url));
}
function openAnchor(url) { const a = el("a"); a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; document.body.append(a); a.click(); a.remove(); }
function tradeMenu(o, side) {
  const wrap = el("div", "tmenu");
  const btn = el("button", "pill ghost", side === "sell" ? "Sell" : "Trade");
  btn.type = "button"; btn.title = side === "sell" ? "The sell alert for this coin: links to sell it" : "Links to buy this coin";
  const list = el("div", "tmenu-list"); list.hidden = true;
  const L = tradeLinks(o.address, o.pair, side, termUrl);
  list.append(el("div", "thint", o.size_usd ? "Stake " + money(o.size_usd) + " (from the call)" : "Stake: set in Settings"));
  const link = (label, href) => { const a = el("a", "", label); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; a.onclick = () => { list.hidden = true; }; return a; };
  list.append(link("Open on Axiom", L.axiom));
  list.append(link(side === "sell" ? "Sell in Phantom" : "Swap in Phantom", L.phantom));
  const copy = el("button", "", "Copy address"); copy.type = "button";
  copy.onclick = () => { navigator.clipboard.writeText(o.address); copy.textContent = "Copied"; setTimeout(() => { copy.textContent = "Copy address"; list.hidden = true; }, 700); };
  list.append(copy);
  btn.onclick = ev => { ev.stopPropagation(); document.querySelectorAll(".tmenu-list").forEach(m => { if (m !== list) m.hidden = true; }); list.hidden = !list.hidden; };
  list.onclick = ev => ev.stopPropagation();
  wrap.append(btn, list, helpBtn("topic.trade_menu"));
  return wrap;
}
document.addEventListener("click", () => document.querySelectorAll(".tmenu-list").forEach(m => { m.hidden = true; }));
// Ctrl+Shift+B: the focus coin's buy screen (Axiom). Ctrl+Shift+S: its sell screen (the reverse pair). In-app keys only.
let lastFocus = null;
document.addEventListener("keydown", e => {
  if (!e.ctrlKey || !e.shiftKey || e.altKey || e.metaKey) return;
  const k = (e.key || "").toLowerCase();
  if (k !== "b" && k !== "s") return;
  if (e.target && e.target.closest && e.target.closest("input,textarea,select,[contenteditable]")) return;
  e.preventDefault();
  const f = lastFocus;
  if (!f || !f.address || f.chain !== "solana") { say("No Solana coin in focus to trade."); return; }
  const L = tradeLinks(f.address, f.pair, k === "s" ? "sell" : "buy", termUrl);
  openExternal(k === "s" ? L.swap : L.axiom);
});
// The specialists' votes on a coin, as a compact row: Flow 78 · Chart 64 · Crowd 71 · Safety ok (chips
// stay outlined; only a safety risk takes the red edge).
function votesLine(v) {
  if (!v || !v.votes) return null;
  const row = el("div", "chips vrow"); row.title = "Specialist votes (0-100) on this coin";
  for (const [k, label] of [["order_flow", "Flow"], ["chart", "Chart"], ["crowd", "Crowd"], ["smart", "Smart"]]) {
    if (v.votes[k] != null) row.append(chip(label + " " + Math.round(v.votes[k]), "", v.why && v.why[k]));
  }
  const risk = v.safety === "risk" || v.safety === "veto";
  row.append(chip(risk ? "Safety risk" : "Safety ok", risk ? "r" : "", v.why && v.why.safety));
  return row;
}
function pctChip(v, label) { return chip((label ? label + " " : "") + (v >= 0 ? "+" : "") + v.toFixed(0) + "%", v > 0 ? "g" : v < 0 ? "r" : ""); }
function mvLines(o) {
  const mv = el("div", "mv"), mc = o.mcap || 0;
  const v = el("span"); v.append("V ", el("b", "", money(o.v24h || o.v1h || 0)));
  const m = el("span"); m.append("MC ", el("b", mc >= 1e6 ? "m3" : mc >= 3e4 ? "m2" : "m1", money(mc)));
  mv.append(v, m);
  const out = [mv];
  const buys = o.b24h != null ? o.b24h : o.buys1h, sells = o.s24h != null ? o.s24h : o.sells1h;
  if (buys != null && buys + sells > 0) {
    const tx = el("div", "tx"); tx.append("TX ", el("span", "v", String(buys + sells)));
    const bar = el("span", "ratio"), g = el("i"); g.style.width = Math.round(100 * buys / (buys + sells)) + "%"; bar.append(g); tx.append(bar);
    tx.title = buys + " buys / " + sells + " sells"; out.push(tx);
  }
  return out;
}
function calloutRow(c) {
  const now = c.status === "open" ? (c.last_price / c.entry_price - 1) * 100 : c.result_pct;
  const status = {open: "HOLDING", tp: "SOLD · TARGET", trail: "SOLD · TRAILING", sl: "SOLD · STOP", dev: "SOLD · DEV SOLD", expired: "SOLD · TIME UP", you: "YOU SOLD"}[c.status] || c.status;
  const badges = [catBadge(c.category || "?"), badge(status, c.status)];
  if (c.risky) badges.push(badge("HIGH RISK", "risk"));
  const chips = [chip("bought " + ago(c.called_at) + " at " + price(c.entry_price)), chip("high " + pct((c.peak_price / c.entry_price - 1) * 100), "g")];
  if (c.size_usd) chips.push(chip("size " + money(c.size_usd)));
  if (c.trims) chips.push(chip("✂ " + Math.round((1 - c.remaining) * 100) + "% sold, banked " + pct(c.realized_pct), "a"));
  if (c.callers) chips.push(chip("via " + c.callers.split(",").join(", "), "a"));
  const pnl = el("div", "pnl " + (now >= 0 ? "up" : "down"), pct(now));
  let plan = "";
  if (c.status === "open") {
    const pl = plans[c.category] || plan_default();
    const mins = Math.max(0, Math.round((c.called_at + pl.track_hours * 3600 - Date.now()/1000) / 60));
    const left = mins >= 2880 ? Math.round(mins / 1440) + "d" : mins >= 120 ? Math.round(mins / 60) + "h" : mins + "m";
    plan = (c.trims ? "Trimmed · stop now at break-even " + price(c.entry_price) : "First sell at " + price(c.entry_price * (1 + pl.take_profit_pct/100)) + " · stop " + price(c.entry_price * (1 + pl.stop_loss_pct/100))) + " · " + left + " left";
  }
  if (c.status === "open" && c.focus === 0) badges.push(badge("TRACKED QUIETLY", "chain"));
  const card = coinCard({...c, mcap: c.mcap}, {ring: c.status === "open" ? "hold" : now >= 0 ? "call" : "risk", badges, chips, right: [pnl], plan, votes: votesLine(c.votes), trade: c.status === "open" ? "buy" : "sell"});
  if (c.chain === "solana" && c.address) {
    const ob = el("button", "pill ghost", "Open"); ob.type = "button";
    ob.title = "Open this coin on Axiom (in Chrome when the extension is running)";
    ob.onclick = ev => { ev.stopPropagation(); openOnAxiom(c.address); };
    card.querySelector(".act").prepend(ob);
  }
  if (c.status === "open" && c.focus === 0) card.classList.add("quietcall");
  if (c.category !== "MY BAG" && !taken.has(c.id)) {
    const b = el("button", "pill", "I took this"); b.classList.add("ghost");
    b.onclick = async ev => { ev.stopPropagation(); try { await post("/api/journal/take", {signal_id: c.id}); taken.add(c.id); say("Logged in your journal - add your notes there."); b.remove(); } catch (e) { say(e.message); } };
    card.querySelector(".act").prepend(b); card.querySelector(".act").style.gap = "6px";
  }
  return card;
}
function plan_default() { return plan; }
// "Open" on a call: the coin on Axiom in your Chrome tab (the extension opens or reuses it). When the extension
// is not running, the app opens the same link in your browser instead.
async function openOnAxiom(mint) {
  try {
    const r = await post("/api/ext/open", {mint});
    if (r.queued) say("Opening it on Axiom in Chrome.");
    else { openExternal(r.url); say("The extension is not running, so the Axiom link opened in your browser."); }
  } catch (e) { say(e.message); }
}

// ---------------- coin overview + replay ----------------
let cv = null, cvTimer = null;
async function openCoin(addr) {
  const dlg = $("coinDlg"); $("cvBody").replaceChildren(el("div", "empty", "Loading…")); dlg.showModal();
  try { cv = await (await fetch("/api/coin?a=" + encodeURIComponent(addr), {headers: {"X-Token": TOKEN}})).json(); }
  catch (e) { $("cvBody").replaceChildren(el("div", "empty", "Could not load this coin.")); return; }
  renderCoin();
}
function stopReplay() { if (cvTimer) { clearInterval(cvTimer); cvTimer = null; } const b = $("cvPlay"); if (b) b.textContent = "▶ Replay"; }
function renderCoin() {
  stopReplay();
  const o = cv, body = $("cvBody"); body.replaceChildren();
  const head = el("div", "cv-head"), pic = el("div", "pic");
  if (o.image && o.image.startsWith("https://")) pic.style.backgroundImage = "url('" + o.image.replace(/'/g, "%27") + "')";
  const title = el("div", "grow"); const t1 = el("div"); t1.append(el("span", "tk", o.symbol || shortCA(o.address)), el("span", "nm", o.name || ""));
  const t2 = el("div", "l2"); t2.append(el("span", "", o.address));
  const cp = el("button", "", "Copy CA"); cp.onclick = () => { navigator.clipboard.writeText(o.address); cp.textContent = "Copied"; setTimeout(() => cp.textContent = "Copy CA", 1000); }; t2.append(cp);
  title.append(t1, t2);
  head.append(pic, title);
  if (o.url) { const a = el("a", "pill", "DexScreener"); a.href = o.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.style.background = "#1e2733"; head.append(a); }
  const tu = tradeUrl(o); if (tu && termUrl) { const a = el("a", "pill", "Trade"); a.href = tu; a.target = "_blank"; a.rel = "noopener noreferrer"; head.append(a); }
  const x = el("button", "", "✕"); x.onclick = () => { stopReplay(); $("coinDlg").close(); }; head.append(x);
  body.append(head);
  if (!o.found) { body.append(el("div", "empty", "No live market data for this coin any more (pool closed or delisted).")); }
  else {
    const st = el("div", "cv-stats");
    const stat = (k, v, cls) => { const d = el("div"); d.append(el("span", "", k), el("b", cls || "", v)); st.append(d); };
    stat("Price", price(o.price)); stat("Market cap", money(o.mcap)); stat("Liquidity", money(o.liq));
    stat("Volume 1h / 24h", money(o.v1h) + " / " + money(o.v24h)); stat("Age", ageText(o.age_h)); stat("Buys / sells 24h", o.b24h + " / " + o.s24h);
    stat("5m", pct(o.c5), o.c5 >= 0 ? "up" : "down"); stat("1h", pct(o.c1h), o.c1h >= 0 ? "up" : "down");
    stat("6h", pct(o.c6h), o.c6h >= 0 ? "up" : "down"); stat("24h", pct(o.c24h), o.c24h >= 0 ? "up" : "down");
    stat("Dex paid", o.dex_paid ? "yes" : "no"); stat("Pool", o.dex || "—");
    body.append(st);
    if (o.votes && o.votes.why) {   // what each specialist saw, in plain words
      const sv = el("div", "cv-votes"), names = [["order_flow", "Order flow"], ["chart", "Chart"], ["crowd", "Crowd"], ["safety", "Safety"]];
      for (const [k, label] of names) {
        if (o.votes.why[k] == null) continue;
        const score = o.votes.votes && o.votes.votes[k];
        const line = el("div"); line.append(el("b", "", label + (score != null ? " " + Math.round(score) : "")), " - " + o.votes.why[k]);
        sv.append(line);
      }
      body.append(sv);
    }
  }
  const chart = el("div", "cv-chart"), cvs = el("canvas"); cvs.id = "cvCanvas"; chart.append(cvs); body.append(chart);
  const rp = el("div", "cv-replay");
  const play = el("button", "", "▶ Replay"); play.id = "cvPlay";
  const speed = el("select"); for (const [v, l] of [[1, "1x"], [4, "4x"], [16, "16x"]]) { const op = el("option", "", l); op.value = v; speed.append(op); } speed.value = 4;
  const scrub = el("input"); scrub.type = "range"; scrub.min = 0; scrub.max = Math.max(0, (o.candles || []).length - 1); scrub.value = scrub.max;
  const pos = el("span", "pos");
  rp.append(play, speed, scrub, pos); body.append(rp);
  const cols = el("div", "cv-cols"), left = el("div"), right = el("div");
  left.append(el("h3", "", "What the bot did with this coin"));
  right.append(el("h3", "", "Why — the bot's reads over time"));
  const trades = tradeEvents(o);
  if (!trades.length) left.append(el("div", "rd", "The bot never bought this coin." + (o.signals.length ? "" : " It only watched it.")));
  for (const e of trades) { const r = el("div", "ev"); r.dataset.t = e.t; r.append(el("time", "", new Date(e.t * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"})), el("span", e.side, e.text)); left.append(r); }
  const reads = (o.decisions || []).filter(d => d.kind === "eval" || d.kind === "swing").slice(-60).reverse();
  if (!reads.length) right.append(el("div", "rd", "No reads logged yet (the decision log started with version 0.18)."));
  for (const d of reads) {
    const r = el("div", "ev"); r.dataset.t = d.t;
    const text = d.kind === "swing" ? (d.ok ? "📈 swing BUY: " : "swing skip: ") + d.why : (d.level ? "CALLED " + d.level + " · score " + d.score : d.rejected ? "skipped: " + d.rejected : "score " + d.score + (d.reasons && d.reasons.length ? " · " + d.reasons[0] : ""));
    r.append(el("time", "", new Date(d.t * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"})), el("span", d.level || (d.kind === "swing" && d.ok) ? "buy" : "rd", text)); right.append(r);
  }
  cols.append(left, right); body.append(cols);
  const draw = k => { drawCoinChart(cvs, o, trades, k); pos.textContent = positionAt(o, trades, k); };
  requestAnimationFrame(() => draw(+scrub.value));
  scrub.oninput = () => { stopReplay(); draw(+scrub.value); };
  play.onclick = () => {
    if (cvTimer) { stopReplay(); return; }
    const cs = o.candles || []; if (!cs.length) return;
    const first = trades.length ? trades[0].t : cs[0][0];
    let k = Math.max(0, cs.findIndex(c => c[0] >= first) - 24); if (k < 0) k = 0;
    play.textContent = "❚❚ Pause";
    cvTimer = setInterval(() => { k += +speed.value; if (k >= cs.length - 1) { k = cs.length - 1; stopReplay(); } scrub.value = k; draw(k); }, 120);
  };
}
function tradeEvents(o) {
  const out = [];
  if (o.fills && o.fills.length) for (const f of o.fills) out.push({t: f.t, side: f.side, price: f.price, usd: f.usd,
      text: (f.side === "buy" ? "Paper BUY " + money(f.usd) : "Paper SELL " + money(f.usd)) + " at " + price(f.price) + " — " + f.reason});
  else for (const s of o.signals) {
    out.push({t: s.called_at, side: "buy", price: s.entry_price, text: "Signal " + (s.category || "") + " at " + price(s.entry_price) + (s.score ? " · score " + Math.round(s.score) : "")});
    if (s.status !== "open" && s.closed_at) out.push({t: s.closed_at, side: "sell", price: s.entry_price * (1 + (s.result_pct || 0) / 100), text: "Closed " + pct(s.result_pct) + " — " + s.status});
  }
  return out.sort((a, b) => a.t - b.t);
}
function positionAt(o, trades, k) {
  const cs = o.candles || []; if (!cs.length) return trades.length ? "" : "no chart for this pool";
  const now = cs[Math.min(k, cs.length - 1)], t = now[0] + (cs.length > 1 ? cs[1][0] - cs[0][0] : 900);
  let qty = 0, cost = 0, got = 0;
  for (const e of trades) if (e.t <= t && e.price) { if (e.side === "buy") { const u = e.usd || 100; qty += u / e.price; cost += u; } else if (qty > 0) { const u = e.usd || qty * e.price; got += u; qty -= Math.min(qty, u / e.price); } }
  const when = new Date(now[0] * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"});
  if (!cost) return when + " · bot not in yet";
  const value = got + qty * now[4], p = (value / cost - 1) * 100;
  return when + " · bot " + (qty > 1e-12 ? "holding" : "out") + " · " + (p >= 0 ? "+" : "") + p.toFixed(1) + "% (" + money(value - cost) + ")";
}
function drawCoinChart(cvs, o, trades, k) {
  const dpr = window.devicePixelRatio || 1, W = cvs.clientWidth, H = cvs.clientHeight;
  cvs.width = W * dpr; cvs.height = H * dpr; const g = cvs.getContext("2d"); g.scale(dpr, dpr); g.clearRect(0, 0, W, H);
  const all = o.candles || [];
  if (!all.length) { g.fillStyle = "#8b98a8"; g.font = "12px sans-serif"; g.fillText("No chart right now: GeckoTerminal is busy or has no chart for this pool. Close and reopen to try again.", 16, 24); return; }
  const cs = all.slice(0, k + 1), view = all;      // keep the axis fixed while replaying
  const n = Math.min(view.length, 220), start = Math.max(0, view.length - n), win = view.slice(start);
  let lo = Math.min(...win.map(c => c[3])), hi = Math.max(...win.map(c => c[2]));
  for (const e of trades) if (e.price && e.t >= win[0][0]) { lo = Math.min(lo, e.price); hi = Math.max(hi, e.price); }
  const padL = 8, padR = 74, padT = 12, padB = 22, cw = Math.min(10, (W - padL - padR) / win.length);
  const x0 = W - padR - cw * win.length;                       // few candles: draw them at the right
  const logy = hi / lo > 8, f = v => logy ? Math.log(v) : v, y = v => padT + (f(hi) - f(v)) / (f(hi) - f(lo) || 1) * (H - padT - padB);
  g.strokeStyle = "#18202b"; g.fillStyle = "#5b6577"; g.font = "10px " + getComputedStyle(document.body).getPropertyValue("--mono");
  for (let i = 0; i <= 4; i++) { const v = logy ? Math.exp(f(lo) + (f(hi) - f(lo)) * i / 4) : lo + (hi - lo) * i / 4, yy = y(v);
    g.beginPath(); g.moveTo(padL, yy); g.lineTo(W - padR, yy); g.stroke(); g.fillText(o.supply ? money(v * o.supply) : price(v), W - padR + 6, yy + 3); }
  for (let i = 0; i < win.length; i++) {
    const c = win[i], idx = start + i; if (idx > k) break;
    const x = x0 + i * cw + cw / 2, up = c[4] >= c[1];
    g.strokeStyle = g.fillStyle = up ? "#10b981" : "#f43f5e";
    g.beginPath(); g.moveTo(x, y(c[2])); g.lineTo(x, y(c[3])); g.stroke();
    const bh = Math.max(1, Math.abs(y(c[1]) - y(c[4]))); g.fillRect(x - Math.max(1, cw * 0.35), Math.min(y(c[1]), y(c[4])), Math.max(2, cw * 0.7), bh);
  }
  const dur = all.length > 1 ? all[1][0] - all[0][0] : 900, tNow = all[Math.min(k, all.length - 1)][0] + dur;
  for (const e of trades) {
    if (!e.price || e.t > tNow || e.t < win[0][0]) continue;
    const i = Math.min(win.length - 1, Math.max(0, win.findIndex(c => c[0] + dur > e.t)));
    const x = x0 + i * cw + cw / 2, yy = y(e.price), buy = e.side === "buy";
    g.fillStyle = buy ? "#10b981" : "#f43f5e"; g.beginPath();
    if (buy) { g.moveTo(x, yy + 4); g.lineTo(x - 6, yy + 14); g.lineTo(x + 6, yy + 14); } else { g.moveTo(x, yy - 4); g.lineTo(x - 6, yy - 14); g.lineTo(x + 6, yy - 14); }
    g.fill(); g.font = "bold 10px sans-serif"; g.fillText(buy ? "B" : "S", x - 3, buy ? yy + 26 : yy - 18);
  }
  g.fillStyle = "#5b6577"; g.font = "10px sans-serif";
  g.fillText(new Date(win[0][0] * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"}), x0, H - 6);
  for (const r of document.querySelectorAll(".cv-cols .ev")) r.classList.toggle("lit", +r.dataset.t <= tNow && +r.dataset.t > tNow - 3600);
}
function tweetRow(t) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", (t.source === "telegram" ? "" : "@") + t.user), badge(t.source === "telegram" ? "Telegram" : "X", "chain"), el("span", "score", t.time ? new Date(t.time).toLocaleTimeString() : ""));
  row.append(top, el("div", "sub", t.text));
  const box = el("div", "links");
  if (t.url.startsWith("https://x.com/") || t.url.startsWith("https://t.me/")) { const a = el("a", "", "Open post"); a.href = t.url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.append(a); }
  for (const addr of t.addresses) { const b = el("button", "", "Watch " + addr.slice(0, 6) + "…"); b.onclick = () => watch(addr); box.append(b); }
  row.append(box); return row;
}
function statChip(name, s) {
  const d = el("div", "stat"); d.append(el("b", "", name));
  d.append(s.closed ? s.closed + " closed · " + s.win_rate_pct + "% win · avg " : s.total + " called · " + s.open + " open");
  if (s.closed) d.append(pctSpan(s.avg_result_pct));
  return d;
}
// Spoken alerts: Windows' own voice says "Buy ROCKSTAR" / "Sell ROCKSTAR" (falls back to a beep).
function say_out(sp) {
  if (sp.side === "vip") {   // "VIP tweet from <name>": the siren already sounded
    try {
      if (!window.speechSynthesis) return;
      const u = new SpeechSynthesisUtterance("VIP tweet from " + (sp.symbol || "").replace(/[^A-Za-z0-9_ ]/g, " ").trim());
      u.rate = 1.0; u.pitch = 1.0; u.volume = 1;
      const v = speechSynthesis.getVoices().find(v => /en(-|_)/i.test(v.lang)); if (v) u.voice = v;
      speechSynthesis.speak(u);
    } catch (e) {}
    return;
  }
  const words = {buy: "Buy", sell: "Sell", trim: "Sell part of"}[sp.side] || sp.side;
  const name = (sp.symbol || "").replace(/[^A-Za-z0-9 ]/g, " ").trim() || "the coin";
  try {
    if (!window.speechSynthesis) throw 0;
    const u = new SpeechSynthesisUtterance(words + " " + name);
    u.rate = 1.0; u.pitch = sp.side === "buy" ? 1.15 : 0.9; u.volume = 1;
    const v = speechSynthesis.getVoices().find(v => /en(-|_)/i.test(v.lang)); if (v) u.voice = v;
    speechSynthesis.speak(u);
  } catch (e) { beep(); }
}
// VIP alarm: a rising-and-falling siren, three sweeps (the buy beep is a single short tone).
function siren() {
  try {
    const a = new AudioContext(), o = a.createOscillator(), g = a.createGain(), t = a.currentTime;
    o.type = "sawtooth"; o.connect(g); g.connect(a.destination);
    for (let i = 0; i < 3; i++) {
      o.frequency.setValueAtTime(620, t + i * .5);
      o.frequency.linearRampToValueAtTime(1240, t + i * .5 + .25);
      o.frequency.linearRampToValueAtTime(620, t + i * .5 + .5);
    }
    g.gain.setValueAtTime(.07, t); g.gain.setValueAtTime(0, t + 1.5);
    o.start(t); o.stop(t + 1.5);
  } catch (e) {}
}
function beep() { try { const a = new AudioContext(), o = a.createOscillator(), g = a.createGain(); o.connect(g); g.connect(a.destination); o.frequency.value = 880; g.gain.value = .08; o.start(); o.stop(a.currentTime + .18); } catch (e) {} }

function render(s) {
  nextSeen = new Set();
  termUrl = s.terminal_url || ""; if (s.plan) plan = s.plan; plans = s.plans || {}; taken = new Set(s.taken || []);
  lastFocus = s.focus || null; maybeMorning();
  if (s.mode) showMode(s.mode);
  if (s.overnight) renderNight(s.overnight);
  if (s.swing) { swingRows = s.swing; if (view === "swing") renderSwing(); }
  if (s.traction) { tractionRows = s.traction; if (view === "swing") renderTraction(); }
  if (s.vip) renderVip(s.vip);
  if (s.whale) {
    whale = s.whale;
    const found = whale.reduce((n, p) => n + p.matches.length, 0);
    if (whaleSeen !== null && found > whaleSeen && $("sound").checked && !(night && night.on && night.mute)) beep();
    whaleSeen = found;
  }
  if (s.health) {
    const hd = $("hdot"); hd.className = s.health.errors_1h ? "bad" : s.health.problems_1h > 20 ? "warn" : "";
    $("healthBtn").title = s.health.errors_1h + " errors and " + s.health.problems_1h + " warnings in the last hour" + (s.health.suggestions ? " · " + s.health.suggestions + " suggestion(s)" : "");
    $("healthBtn").lastChild.textContent = " Health" + (s.health.suggestions ? " (" + s.health.suggestions + ")" : "");
  }
  $("tabJournal").textContent = "P&L / Journal" + (s.pnl_to_check ? " (" + s.pnl_to_check + " to check)" : "");
  $("ver").textContent = "v" + s.version;
  const stale = s.updated && Date.now()/1000 - s.updated > 120;
  $("status").className = stale ? "stale" : "";
  $("status").textContent = !s.updated ? "First scan running…" : (stale ? "No update for " + ago(s.updated).replace(" ago", "") + " — check your connection · " : "Updated " + ago(s.updated) + " · ") + "watching " + s.watching + " coins";
  if (s.mood && s.mood.label) { const mc = $("moodChip"); mc.style.display = ""; mc.textContent = "Market: " + s.mood.label; mc.className = "chip" + (s.mood.label === "risk-off" ? " on" : ""); }
  if (JSON.stringify(s.stats) !== drawn.stats) {
    drawn.stats = JSON.stringify(s.stats);
    const stats = $("stats"); stats.replaceChildren(statChip("ALL SIGNALS", s.stats.all));
    for (const [k, v] of Object.entries(s.stats.by_type)) stats.append(statChip(k, v));
    if (s.stats.by_risk.high_risk) stats.append(statChip("HIGH RISK", s.stats.by_risk.high_risk));
  }
  const ban = $("banner"), g = s.guard || {}, w = s.wallets || {};
  if (g.paused_until) { ban.className = "on guard"; ban.textContent = "⛔ Loss guard: " + g.reason + ". BUY alerts paused until " + new Date(g.paused_until * 1000).toLocaleTimeString() + ". Sell alerts keep running."; }
  else if (w.error) { ban.className = "on warn"; ban.textContent = "Wallet watch: " + w.error; }
  else { ban.className = ""; ban.textContent = ""; }
  const boardSig = JSON.stringify([s.stats.by_caller, s.traders]);
  const redrawBoard = boardSig !== drawn.board;
  drawn.board = boardSig;
  const board = $("board"); if (redrawBoard) board.replaceChildren();
  const callers = redrawBoard ? Object.entries(s.stats.by_caller || {}).filter(([, v]) => v.closed).sort((a, b) => b[1].avg_result_pct - a[1].avg_result_pct) : [];
  if (callers.length) {
    board.append(el("h3", "", "Caller leaderboard"));
    for (const [name, v] of callers.slice(0, 8)) { const r = el("div", "board"); r.append(el("span", "", name.replace("tg:", "") + " · " + v.closed + " closed · " + v.win_rate_pct + "% win"), pctSpan(v.avg_result_pct)); board.append(r); }
  }
  if (redrawBoard && (s.traders || []).length) {
    board.append(el("h3", "", "Traders you follow"));
    for (const t of s.traders) {
      const r = el("div", "board");
      const rec = t.closed ? t.closed + " closed, " + t.win_rate_pct + "% won" : "no closed trades yet";
      r.append(el("span", "", (t.proven ? "✅ " : "⏳ ") + t.name + " — " + rec + (t.open ? ", " + t.open + " open" : "")));
      if (t.closed) r.append(pctSpan(t.avg_result_pct));
      board.append(r);
    }
  }
  lastState = s;
  const u = s.update || {}, ub = $("updBtn");
  if (u.ready && u.installable) { ub.style.display = ""; ub.textContent = "⬆ Update to " + u.latest + " — restart"; ub.title = "Downloaded and checked. Click to install; the app reopens by itself."; }
  else ub.style.display = "none";
  const us = $("updState");
  if (us) us.textContent = "You have v" + (u.current || "?") + ". " + (u.ready ? "Update " + u.latest + " is downloaded and ready." : u.latest && u.latest.replace(/^v/, "") !== u.current ? "Newest release: " + u.latest + (u.installable ? " (downloading…)" : "") : u.checked_at ? "Up to date (checked " + ago(u.checked_at) + ")." : "Checking soon…") + (u.error ? " " + u.error : "");
  $("calloutN").textContent = s.callouts.length;
  fill("callouts", s.callouts.filter(o => matches("calls", o) && !(s.focus && o.id === s.focus.id)), calloutRow, "No calls yet. Each one shows its sell plan, and you get a SELL alert when it is time to get out.");
  const box = $("callouts");
  box.querySelectorAll(":scope > .focuswrap").forEach(w => w.remove());   // fill() may skip an unchanged list, so clear the old panel first
  if (s.focus) {
    const head = el("div", "focushead");
    head.append(el("b", "", "Your coin now"), el("span", "m", " — every BUY / SELL alert and sound is about this coin. Other calls are tracked quietly until it is sold."));
    const card = calloutRow({...s.focus, ...(s.callouts.find(c => c.id === s.focus.id) || {})}); card.classList.add("focuscard");
    const wrap = el("div", "focuswrap"); wrap.append(head, card); box.prepend(wrap);
  }
  seenCoins = seenCoins === null ? nextSeen : new Set([...seenCoins, ...nextSeen]);
  const x = s.twitter; $("xN").textContent = x.enabled ? x.accounts + " followed" : "";
  lastTweets = s.tweets || [];
  renderFeed();
  fill("log", s.log, l => { const r = el("div", "row"); r.append(el("div", "sub", ago(l.time)), el("div", "log", l.text)); return r; }, "Alerts will be listed here.");
  const newest = s.log.length ? s.log[0].time : 0;
  if (seenAlerts !== null && newest > seenAlerts) {
    const fresh = s.log.filter(l => l.time > seenAlerts && !l.quiet).reverse();
    if (fresh.length) {
      document.title = "● New alert — Callout Master";
      if ($("sound").checked) {
        const vip = fresh.some(l => l.vip); if (vip) siren();   // the VIP siren sounds even when overnight mode mutes the rest
        const quiet = !!(night && night.on && night.mute);
        const spoken = fresh.filter(l => l.speak);
        if (quiet) { /* overnight mute: no speech, no beep */ } else if (spoken.length) spoken.forEach(l => say_out(l.speak)); else if (!vip) beep();
      }
    }
  }
  seenAlerts = newest;
}
window.onfocus = () => document.title = "Callout Master";
async function refresh() { try { render(await (await fetch("/api/state")).json()); } catch (e) { $("status").className = "stale"; $("status").textContent = "Engine not responding"; } }
async function post(path, body) {
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json", "X-Token": TOKEN}, body: JSON.stringify(body)});
  const j = await r.json(); if (!r.ok) throw new Error(j.error || "failed"); return j;
}
function say(text) { $("msg").textContent = text; setTimeout(() => $("msg").textContent = "", 4000); }
async function watch(addr) { try { await post("/api/watch", {address: addr}); say("Watching — it shows on the radar once it passes the safety filters."); } catch (e) { say(e.message); } }
$("addBtn").onclick = () => { const v = $("add").value.trim(); if (v) { watch(v); $("add").value = ""; } };
$("add").onkeydown = e => { if (e.key === "Enter") $("addBtn").click(); };
$("settingsBtn").onclick = async () => {
  const cfg = await (await fetch("/api/config", {headers: {"X-Token": TOKEN}})).json();
  for (const f of $("form").elements) if (f.name) { if (f.type === "checkbox") f.checked = !!cfg[f.name]; else f.value = Array.isArray(cfg[f.name]) ? cfg[f.name].join(", ") : cfg[f.name]; }
  appCfg = cfg; renderWallets(cfg.wallets || [], cfg.wallet_kind); renderWatch(); renderChecklist();
  markChanged(cfg);
  $("dlg").showModal();
};
$("cancel").onclick = () => $("dlg").close();
$("save").onclick = async () => {
  const body = {}; for (const f of $("form").elements) if (f.name) body[f.name] = f.type === "checkbox" ? f.checked : f.value;
  try { await post("/api/config", body); $("dlg").close(); say("Settings saved."); } catch (e) { say(e.message); }
};

// ---------------- journal ----------------
let jdata = null, view = "dash";
const usd = n => n == null ? "—" : (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
const cls = n => n == null ? "" : n > 0 ? "up" : n < 0 ? "down" : "";
function card(label, value, c, note) { const d = el("div", "card"); d.append(el("b", "", label), el("span", c || "", value)); if (note) d.append(el("small", "", note)); return d; }
function showView(v) {
  $("backBtn").className = "back" + (v === "dash" ? "" : " on");
  if ($("dlg").open && v !== view) $("dlg").close();
  view = v;
  $("paperView").className = "pview" + (v === "paper" ? " on" : "");
  $("swingView").className = "pview" + (v === "swing" ? " on" : "");
  $("extView").className = "pview" + (v === "ext" ? " on" : "");
  if (v === "swing") { renderSwing(); renderTraction(); }
  if (v === "paper") { loadPaper(); loadBacktests(); }
  if (v === "ext") loadExt();
  $("nightWrap").hidden = v !== "dash";
  $("pulse").className = v === "dash" ? "" : "off";
  $("journal").className = v === "journal" ? "on" : "";
  for (const b of document.querySelectorAll("#side .nav[data-view]")) b.classList.toggle("on", b.dataset.view === v);
  $("stats").style.display = "none";   // main screen = Paper/Real + callouts; results live in Paper and P&L
  if (v === "journal") loadJournal();
  if (v === "journal") loadPnl();
}
$("tabJournal").textContent = "P&L / Journal";
$("backBtn").onclick = () => showView("dash");
let mode = "paper";
function showMode(m) { mode = m; document.querySelectorAll("#modeSwitch button").forEach(b => b.className = b.dataset.mode === m ? (m === "real" ? "on real" : "on") : ""); }
document.querySelectorAll("#modeSwitch button").forEach(b => b.onclick = async () => {
  if (b.dataset.mode === mode) return;
  if (b.dataset.mode === "real" && !confirm("Switch to Real? BUY / TRIM / SELL signals will go to your phone and desktop for you to trade. The paper account pauses.")) return;
  try { await post("/api/config", {mode: b.dataset.mode}); showMode(b.dataset.mode); say(b.dataset.mode === "real" ? "Real mode: signals come to you." : "Paper mode: the app trades on paper."); } catch (e) { say(e.message); }
});
async function loadJournal() {
  try { jdata = await (await fetch("/api/journal", {headers: {"X-Token": TOKEN}})).json(); renderJournal(); } catch (e) { say("Could not load the journal"); }
}
function renderJournal() {
  const st = jdata.stats, cards = $("cards"); cards.replaceChildren();
  $("csv").href = "/api/journal.csv?t=" + TOKEN;
  if (!st.closed) {
    cards.append(card("Trades", String(jdata.trades.length), "", st.open + " open"));
    cards.append(card("Getting started", "Log trades", "", "Coins bought in a watched wallet log themselves. Press \"I took this\" on a signal, or Add trade."));
  } else {
    cards.append(card("Net P&L", usd(st.total_pnl_usd), cls(st.total_pnl_usd), st.closed + " closed · " + st.open + " open"),
      card("Win rate", st.win_rate_pct + "%", "", "avg win " + usd(st.avg_win_usd) + " · avg loss " + usd(st.avg_loss_usd)),
      card("Profit factor", st.profit_factor == null ? "∞" : String(st.profit_factor), st.profit_factor == null || st.profit_factor >= 1 ? "up" : "down", "gross wins ÷ gross losses; above 1 makes money"),
      card("Expectancy", usd(st.expectancy_usd), cls(st.expectancy_usd), "average result per trade"),
      card("Max drawdown", usd(-st.max_drawdown_usd), st.max_drawdown_usd ? "down" : "", "worst fall from a high"),
      card("Biggest win / loss", usd(st.largest_win_usd), "up", "loss " + usd(st.largest_loss_usd)),
      card("Streaks", st.best_streak + "W / " + st.worst_streak + "L", "", "longest winning / losing run"),
      card("Avg hold", st.avg_hold_min < 120 ? st.avg_hold_min + "m" : (st.avg_hold_min / 60).toFixed(1) + "h", "", ""));
  }
  drawCurve(st.curve || []);
  const breaks = $("breaks"); breaks.replaceChildren();
  const sections = [["By setup", st.by_setup], ["Plan discipline", st.by_plan], ["Mistakes (cost)", st.by_mistake], ["By feeling", st.by_emotion],
                    ["By caller", st.by_caller], ["Hour you entered", st.by_hour], ["Day of week", st.by_weekday], ["How it was logged", st.by_source]];
  for (const [title, data] of sections) {
    if (!data || !Object.keys(data).length) continue;
    const b = el("div", "break"); b.append(el("h3", "", title));
    for (const [k, v] of Object.entries(data).sort((a, b) => b[1].pnl_usd - a[1].pnl_usd)) {
      const r = el("div", "brow"); r.append(el("span", "", k.replace("tg:", "") + " · " + v.trades + " · " + v.win_rate_pct + "% win"), el("span", cls(v.pnl_usd), usd(v.pnl_usd))); b.append(r);
    }
    breaks.append(b);
  }
  const body = $("tradeRows"); body.replaceChildren();
  if (!jdata.trades.length) { const tr = el("tr"), td = el("td", "note", "No trades yet."); td.colSpan = 10; tr.append(td); body.append(tr); }
  for (const t of jdata.trades) {
    const tr = el("tr"); tr.onclick = () => openTrade(t);
    const pl = t.status === "open" ? el("span", "", "open") : el("span", cls(t.pnl_usd), usd(t.pnl_usd) + (t.pnl_pct == null ? "" : " (" + pct(t.pnl_pct) + ")"));
    const cells = [new Date(t.opened_at * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"}),
      "$" + t.symbol + (t.source === "manual" ? "" : " · " + t.source), t.setup || "—", usd(t.size_usd),
      (t.entry_price ? price(t.entry_price) : "—") + " → " + (t.exit_price ? price(t.exit_price) : "…"), pl,
      t.followed_plan == null ? "—" : t.followed_plan ? "yes" : "no", (t.mistakes || "—").split(",").join(", "),
      (t.emotion || "—") + (t.rating ? " · " + "★".repeat(t.rating) : ""), t.notes || ""];
    cells.forEach((c, i) => { const td = el("td", i === 9 ? "note" : ""); typeof c === "string" ? td.textContent = c : td.append(c); tr.append(td); });
    body.append(tr);
  }
}
function drawCurve(points) {
  const svg = $("curve"); svg.replaceChildren();
  const NS = "http://www.w3.org/2000/svg", mk = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); svg.append(e); return e; };
  if (points.length < 2) { const t = mk("text", {x: 500, y: 85, "text-anchor": "middle", fill: "#5b6577", "font-size": 13}); t.textContent = "Your equity curve appears after two closed trades."; return; }
  const ys = [0, ...points.map(p => p.equity)], lo = Math.min(...ys), hi = Math.max(...ys), span = hi - lo || 1;
  const X = i => 10 + i * 980 / (points.length), Y = v => 150 - (v - lo) / span * 140;
  mk("line", {x1: 0, x2: 1000, y1: Y(0), y2: Y(0), stroke: "#1e2733", "stroke-dasharray": "4 4"});
  const d = "M" + X(0) + " " + Y(0) + points.map((p, i) => " L" + X(i + 1) + " " + Y(p.equity)).join("");
  const last = points[points.length - 1].equity;
  mk("path", {d, fill: "none", stroke: last >= 0 ? "#10b981" : "#f43f5e", "stroke-width": 2, "vector-effect": "non-scaling-stroke"});
}
function chips(box, options, chosen, multi) {
  box.replaceChildren();
  for (const o of options) {
    const c = el("span", "chip" + (chosen.includes(o) ? " on" : ""), o);
    c.onclick = () => { if (!multi) box.querySelectorAll(".chip").forEach(x => x !== c && x.classList.remove("on")); c.classList.toggle("on"); };
    box.append(c);
  }
}
const picked = box => [...box.querySelectorAll(".chip.on")].map(c => c.textContent);
function openTrade(t) {
  t = t || {}; const f = $("tform");
  $("tTitle").textContent = t.id ? "$" + t.symbol + " trade" : "Add a trade";
  for (const name of ["id", "symbol", "setup", "entry_price", "exit_price", "size_usd", "fees_usd", "notes", "address"]) f.elements[name].value = t[name] == null ? "" : t[name];
  f.elements.followed_plan.value = t.followed_plan == null ? "" : String(t.followed_plan);
  f.elements.rating.value = t.rating == null ? "" : String(t.rating);
  chips($("mistakeChips"), jdata.mistakes, (t.mistakes || "").split(","), true);
  chips($("emotionChips"), jdata.emotions, [t.emotion || ""], false);
  $("tDelete").style.display = t.id ? "" : "none";
  $("tdlg").showModal();
}
$("addTrade").onclick = () => openTrade(null);
$("tCancel").onclick = () => $("tdlg").close();
$("tSave").onclick = async () => {
  const f = $("tform"), body = {};
  for (const name of ["id", "symbol", "setup", "entry_price", "exit_price", "size_usd", "fees_usd", "notes", "address", "followed_plan", "rating"]) body[name] = f.elements[name].value.trim();
  if (!body.id) delete body.id;
  body.symbol = body.symbol.replace(/^\$/, "");
  body.mistakes = picked($("mistakeChips")).join(","); body.emotion = picked($("emotionChips"))[0] || "";
  const existing = jdata.trades.find(t => String(t.id) === body.id);
  if (body.exit_price && !(existing && existing.closed_at)) body.closed_at = Date.now() / 1000;
  if (!body.exit_price) body.closed_at = "";
  try { await post("/api/journal/save", body); $("tdlg").close(); loadJournal(); } catch (e) { say(e.message); }
};
$("tDelete").onclick = async () => {
  if (!confirm("Delete this trade from your journal?")) return;
  try { await post("/api/journal/delete", {id: $("tform").elements.id.value}); $("tdlg").close(); loadJournal(); } catch (e) { say(e.message); }
};

// ---------------- wallet P&L ----------------
async function loadPnl() {
  let r;
  try { r = await (await fetch("/api/pnl", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { return; }
  const periods = $("periods"); periods.replaceChildren();
  if (!r.now) {
    $("pnlNow").textContent = "";
    const d = el("div", "period"); d.append(el("b", "", "Not tracking yet"),
      el("small", "", "Connect a wallet (Phantom or Jupiter) in Settings → Wallet, or add a public address there. The app values it every 5 minutes; profit shows from then on."));
    periods.append(d);
  } else {
    $("pnlNow").textContent = "Worth " + usd(r.now.total_usd) + " now · " + r.now.sol.toFixed(3) + " SOL @ " + usd(r.now.sol_price) + " + coins " + usd(r.now.tokens_usd) + " · tracking since " + new Date(r.now.since * 1000).toLocaleDateString();
    for (const [key, label] of [["today", "Today"], ["week", "This week"], ["month", "This month"], ["all", "All time"]]) {
      const p = r.periods[key], d = el("div", "period");
      d.append(el("b", "", label), el("span", "big " + cls(p.pnl_usd), usd(p.pnl_usd)));
      d.append(el("small", "", (p.pnl_pct == null ? "" : pct(p.pnl_pct) + " · ") + "from " + usd(p.start_usd) + (p.flows_usd ? " · moved in/out " + usd(p.flows_usd) : "")));
      periods.append(d);
    }
  }
  drawValue(r.curve || []); drawDays(r.days || []);
  const hints = $("pnlHints"); hints.replaceChildren();
  const toCheck = r.flows.filter(f => f.status === "suggested").length;
  $("tabJournal").textContent = "P&L / Journal" + (toCheck ? " (" + toCheck + " to check)" : "");
  if (toCheck) hints.append(el("div", "hint", toCheck + (toCheck > 1 ? " balance moves look" : " balance move looks") + " like money moved in or out, not a trade. Flip the switch below if it was; it isn't counted until you do."));
  const list = $("flows"); list.replaceChildren();
  for (const f of r.flows.filter(f => f.status !== "dismissed" || f.note.endsWith("?")).slice(0, 15)) {
    const counted = f.status === "confirmed", row = el("div", f.status === "suggested" ? "check" : "");
    const kind = f.amount_usd > 0 ? "deposit" : "withdrawal";
    row.append(el("span", "", new Date(f.t * 1000).toLocaleString()), el("span", cls(f.amount_usd), (f.amount_usd > 0 ? "+" : "-") + usd(Math.abs(f.amount_usd)).replace("-", "")),
               el("span", "", f.note.endsWith("?") ? "spotted by the app" : f.note || "added by you"));
    const sw = el("button", "switch" + (counted ? " on" : ""), counted ? "✓ " + kind + " (not profit)" : "✗ not a " + kind + " (counts as profit/loss)");
    sw.title = "Click to change"; sw.onclick = () => flowStatus(f.id, counted ? "dismissed" : "confirmed");
    row.append(sw);
    if (!f.note.endsWith("?")) { const del = el("button", "", "remove"); del.onclick = () => flowStatus(f.id, "deleted"); row.append(del); }
    list.append(row);
  }
}
async function flowStatus(id, status) { try { await post("/api/pnl/flow/status", {id, status}); loadPnl(); } catch (e) { say(e.message); } }
async function addFlow(sign) {
  const v = Math.abs(parseFloat($("flowAmt").value));
  if (!v) { say("Enter the amount in USD"); return; }
  try { await post("/api/pnl/flow", {amount_usd: sign * v, note: $("flowNote").value}); $("flowAmt").value = ""; $("flowNote").value = ""; loadPnl(); } catch (e) { say(e.message); }
}
$("addDeposit").onclick = () => addFlow(1); $("addWithdraw").onclick = () => addFlow(-1);
function svgIn(id) { const svg = $(id); svg.replaceChildren(); const NS = "http://www.w3.org/2000/svg";
  return (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text) e.textContent = text; svg.append(e); return e; }; }
function drawValue(pts) {
  const mk = svgIn("valueChart");
  if (pts.length < 2) { mk("text", {x: 500, y: 90, "text-anchor": "middle", fill: "#5b6577", "font-size": 13}, "The value line appears after the second snapshot (about 5 minutes)."); return; }
  const vs = pts.map(p => p.total_usd), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1, t0 = pts[0].t, tspan = pts[pts.length - 1].t - t0 || 1;
  const X = t => 8 + (t - t0) / tspan * 984, Y = v => 160 - (v - lo) / span * 150;
  const d = pts.map((p, i) => (i ? "L" : "M") + X(p.t) + " " + Y(p.total_usd)).join(" ");
  mk("path", {d: d + ` L${X(pts[pts.length - 1].t)} 170 L${X(t0)} 170 Z`, fill: "rgba(34,211,238,.08)"});
  mk("path", {d, fill: "none", stroke: "#22d3ee", "stroke-width": 2, "vector-effect": "non-scaling-stroke"});
}
function drawDays(days) {
  const mk = svgIn("dayChart");
  if (!days.length) { mk("text", {x: 150, y: 90, "text-anchor": "middle", fill: "#5b6577", "font-size": 12}, "No days yet."); return; }
  const m = Math.max(1, ...days.map(d => Math.abs(d.pnl_usd))), w = 300 / days.length, mid = 85;
  mk("line", {x1: 0, x2: 300, y1: mid, y2: mid, stroke: "#1e2733"});
  days.forEach((d, i) => { const h = Math.abs(d.pnl_usd) / m * 75;
    const r = mk("rect", {x: i * w + w * .15, width: w * .7, y: d.pnl_usd >= 0 ? mid - h : mid, height: Math.max(h, .5), fill: d.pnl_usd >= 0 ? "#10b981" : "#f43f5e"});
    const t = document.createElementNS("http://www.w3.org/2000/svg", "title"); t.textContent = d.day + ": " + usd(d.pnl_usd); r.append(t); });
}
setInterval(() => { if (!document.hidden && view === "journal" && !$("tdlg").open) { loadJournal(); loadPnl(); } }, 15000);

// ---------------- paper trading ----------------
async function loadPaper() {
  let r, cfg;
  try { r = await (await fetch("/api/paper", {headers: {"X-Token": TOKEN}})).json(); cfg = await (await fetch("/api/config", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { return; }
  $("paperNote").textContent = "Started with " + usd(r.start_usd) + " on " + new Date(r.started_at * 1000).toLocaleDateString() + " · runs automatically in both modes" + (cfg.paper_unlimited ? " · unlimited balance: every call is taken" : "");
  const unl = !!cfg.paper_unlimited, U = (r.mode_stats || {}).unlimited;
  $("paperCards").style.display = unl ? "none" : "";
  $("unlBox").style.display = unl ? "" : "none";
  if (unl && U) renderUnlimited(U, cfg);
  loadSims(); loadSolo();
  const cards = $("paperCards"); cards.replaceChildren();
  const box = (label, big, c, small) => { const d = el("div", "period"); d.append(el("b", "", label), el("span", "big " + (c || ""), big)); if (small) d.append(el("small", "", small)); cards.append(d); };
  box("Paper balance", usd(r.equity_usd), cls(r.equity_usd - r.start_usd), "cash " + usd(r.cash_usd) + " · " + r.open.length + " open");
  for (const [k, label] of [["today", "Today"], ["week", "This week"], ["month", "This month"], ["all", "All time"]]) {
    const p = r.periods[k]; box(label, usd(p.pnl_usd), cls(p.pnl_usd), p.pnl_pct == null ? "" : pct(p.pnl_pct));
  }
  box("Closed trades", String(r.stats.trades), "", r.stats.win_rate_pct == null ? "none yet" : r.stats.win_rate_pct + "% won · fees paid " + usd(r.stats.fees_usd));
  const trims = (cfg.trims || []).map(t => { const [g, q] = t.split(":"); return "sell " + q + "% at +" + g + "%"; }).join(", ");
  $("paperRules").textContent = "Buys every BUY signal " + cfg.paper_buy_delay_s + "s after it fires (your reaction time) at the price then, sized so the stop costs " + cfg.risk_per_trade_pct + "% of the paper balance. " +
    (trims ? "Trims: " + trims + "; then the stop moves to break-even and the rest rides a " + cfg.trail_drop_pct + "% trailing stop. " : "") +
    "Sells " + cfg.paper_sell_delay_s + "s after each SELL / TRIM. Every fill pays " + cfg.paper_fee_pct + "% fee + $" + cfg.paper_tx_fee_usd + " network fee and price impact from the pool's size." +
    (r.stats.avg_reaction_move_pct ? " On average the price moved " + pct(r.stats.avg_reaction_move_pct) + " while 'you' reacted." : "");
  const pts = r.curve.map(c => ({t: c.t, total_usd: c.equity})); drawSeries("paperChart", pts);
  const open = $("paperOpen"); open.replaceChildren();
  if (!r.open.length) { const tr = el("tr"), td = el("td", "note", r.pending.length ? r.pending.length + " order(s) waiting out the reaction delay…" : "No open positions."); td.colSpan = 6; tr.append(td); open.append(tr); }
  for (const p of r.open) { const tr = el("tr");
    [ "$" + p.symbol, new Date(p.opened_at * 1000).toLocaleTimeString(), usd(p.cost_usd), Math.round(100 * p.qty / p.original_qty) + "% of buy", usd(p.value_usd)].forEach(t => tr.append(el("td", "", t)));
    const pl = el("td"); pl.append(el("span", cls(p.pnl_usd), usd(p.pnl_usd) + " (" + pct(p.pnl_pct) + ")")); tr.append(pl); open.append(tr); }
  const fills = $("paperFills"); fills.replaceChildren();
  if (!r.fills.length) { const tr = el("tr"), td = el("td", "note", "No fills yet. The first BUY signal will show up here " + cfg.paper_buy_delay_s + "s after it fires."); td.colSpan = 9; tr.append(td); fills.append(tr); }
  for (const f of r.fills) { const tr = el("tr");
    const moved = f.alert_price ? pct((f.price / f.alert_price - 1) * 100) : "—";
    [new Date(f.t * 1000).toLocaleString([], {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit"}), "$" + f.symbol, f.side.toUpperCase(), f.reason, price(f.price), moved, usd(f.usd), usd(f.fees_usd), f.impact_pct.toFixed(2) + "%"].forEach(t => tr.append(el("td", "", t)));
    fills.append(tr); }
}
function renderUnlimited(U, cfg) {
  const stake = cfg.trade_usd > 0 ? "a fixed " + usd(cfg.trade_usd) + " stake per call" : "a stake sized by bankroll and risk";
  $("unlNote").textContent = "Every BUY signal is taken at " + stake + " (less only when the pool is too small). Only trades opened in this mode count" +
    (U.first_trade_at ? ", since " + new Date(U.first_trade_at * 1000).toLocaleDateString() : "") + ".";
  const cards = $("unlCards"); cards.replaceChildren();
  const card = (label, value, c, small) => { const d = el("div", "card"); d.append(el("b", "", label), el("span", c || "", value)); if (small) d.append(el("small", "", small)); cards.append(d); };
  card("Total profit", usd(U.profit_usd), cls(U.profit_usd), U.profit_pct_of_staked == null ? "no trades yet" : pct(U.profit_pct_of_staked) + " of " + usd(U.staked_usd) + " staked" + (U.open_trades ? " · incl. " + U.open_trades + " open" : ""));
  card("Trades", String(U.trades), "", U.open_trades + " still open");
  card("Win rate", U.win_rate_pct == null ? "—" : U.win_rate_pct + "%", "", U.trades ? U.trades + " closed" : "none closed yet");
  card("Avg / trade", usd(U.avg_per_trade_usd), cls(U.avg_per_trade_usd), U.best_usd == null ? "" : "best " + usd(U.best_usd) + " · worst " + usd(U.worst_usd));
  card("Peak money needed", usd(U.peak_capital_usd), "", "most stakes open at once");
  card("Max drawdown", U.max_drawdown_usd ? usd(-U.max_drawdown_usd) : "$0.00", U.max_drawdown_usd ? "down" : "", U.max_drawdown_pct == null ? "of cumulative realized P&L" : U.max_drawdown_pct + "% of peak money");
  const body = $("unlCats"); body.replaceChildren();
  const names = Object.keys(U.by_category || {});
  if (!names.length) { const tr = el("tr"), td = el("td", "note", "No trades opened in this mode yet."); td.colSpan = 6; tr.append(td); body.append(tr); }
  for (const name of names) { const g = U.by_category[name], tr = el("tr");
    [name, g.trades + (g.open_trades ? " (+" + g.open_trades + " open)" : ""), g.win_rate_pct == null ? "—" : g.win_rate_pct + "%", usd(g.avg_per_trade_usd), usd(g.staked_usd)].forEach(t => tr.append(el("td", "", t)));
    const pl = el("td"); pl.append(el("span", cls(g.profit_usd), usd(g.profit_usd) + (g.profit_pct_of_staked == null ? "" : " (" + pct(g.profit_pct_of_staked) + ")"))); tr.append(pl); body.append(tr); }
}
function drawSeries(id, pts) {
  const mk = svgIn(id);
  if (pts.length < 2) { mk("text", {x: 500, y: 90, "text-anchor": "middle", fill: "#5b6577", "font-size": 13}, "The line appears after the first trades."); return; }
  const vs = pts.map(p => p.total_usd), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1, t0 = pts[0].t, tspan = pts[pts.length - 1].t - t0 || 1;
  const X = t => 8 + (t - t0) / tspan * 984, Y = v => 160 - (v - lo) / span * 150;
  const d = pts.map((p, i) => (i ? "L" : "M") + X(p.t) + " " + Y(p.total_usd)).join(" ");
  mk("path", {d, fill: "none", stroke: vs[vs.length - 1] >= vs[0] ? "#10b981" : "#f43f5e", "stroke-width": 2, "vector-effect": "non-scaling-stroke"});
}
$("paperReset").onclick = async () => {
  const v = prompt("Start the paper account again with how many USD? (all paper trades are cleared)", "1000");
  if (v === null) return;
  try { await post("/api/paper/reset", {start_usd: Number(v)}); loadPaper(); say("Paper account reset."); } catch (e) { say(e.message); }
};
async function loadSolo() {
  let r; try { r = await (await fetch("/api/solo", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { return; }
  const rows = r.specialists || [], body = $("soloRows"); body.replaceChildren();
  $("soloBox").style.display = rows.length ? "" : "none";
  $("soloNote").textContent = "Each voting specialist trades alone on paper: a coin is bought when that specialist's own vote clears the call line and the safety check does not veto. Same $" + (r.stake_usd || 25) + " stake, fees and exits as the replay lab. Evidence only.";
  for (const x of rows) {
    const tr = el("tr");
    const na = v => v == null ? "—" : v;
    tr.append(el("td", "", x.label), el("td", "", x.trades + (x.open ? " (+" + x.open + " open)" : "")),
      el("td", "", x.trades ? usd(x.profit_usd) : "—"), el("td", "", x.win_rate_pct == null ? "—" : x.win_rate_pct + "%"),
      el("td", "", x.avg_per_trade_usd == null ? "—" : usd(x.avg_per_trade_usd)), el("td", "", x.trades ? usd(-x.max_drawdown_usd) : "—"));
    if (x.note) tr.title = x.note;
    body.append(tr);
  }
}
async function loadSims() {
  let r; try { r = await (await fetch("/api/sims", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { return; }
  const rows = r.sims || [], body = $("simRows"); body.replaceChildren();
  $("simBox").style.display = rows.length ? "" : "none";
  $("simNote").textContent = "Unlimited paper books that see every coin the bot scores, calls and near-misses alike. Each has the live settings plus its own overrides (hover a name to see them) and exits by its own rules. Same fills, fees and price impact as the paper account. Evidence only: live settings never change.";
  const best = rows.find(x => x.profit_usd != null);
  for (const x of rows) {
    const tr = el("tr");
    if (x === best) tr.className = "best";
    const o = x.overrides || {}, keys = Object.keys(o);
    tr.title = keys.length ? keys.map(k => k + " = " + o[k]).join(", ") : "live settings, no overrides";
    if (x.error) { tr.append(el("td", "note", x.name + " is off: " + x.error)); tr.lastChild.colSpan = 9; body.append(tr); continue; }
    const na = v => v == null ? "—" : v;
    [String(x.rank), x.name, x.trades + (x.open ? " (+" + x.open + " open)" : ""), usd(x.profit_usd),
     x.profit_pct_of_staked == null ? "—" : pct(x.profit_pct_of_staked), x.win_rate_pct == null ? "—" : x.win_rate_pct + "%",
     usd(x.avg_per_trade_usd), usd(x.peak_money_usd), x.max_drawdown_usd ? usd(-x.max_drawdown_usd) : "$0.00"]
      .forEach(t => tr.append(el("td", "", na(t))));
    body.append(tr);
  }
}
setInterval(() => { if (!document.hidden && view === "paper") loadPaper(); }, 5000);

// ---------------- health ----------------
let report = "";
async function loadHealth() {
  let d; try { d = await (await fetch("/api/diagnostics", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { say("Engine not responding"); return; }
  report = d.report;
  const h = d.health, up = (Date.now() / 1000 - h.started) / 3600;
  $("hsum").textContent = "Engine up " + up.toFixed(1) + " h · " + h.polls + " scans · last scan " + h.last_poll_s.toFixed(1) + " s · " + h.poll_failures + " failed scans · logs: " + d.log_dir;
  const at = d.autotune || {};
  $("hauto").textContent = at.running ? "Running now: downloading charts and testing variations (a few minutes)…" : (at.report || "First training starts 10 minutes after the app opens, then every 6 hours (swing charts once a day), each followed by a backtest.");
  $("hautoRun").disabled = !!at.running; $("hautoUndo").disabled = !at.can_undo;
  const tips = $("htips"); tips.replaceChildren();
  if (!d.suggestions.length) tips.append(el("div", "m", "Nothing to suggest yet. Each suggestion needs at least 10–15 closed signals of its kind, so they start appearing after a few days."));
  for (const t of d.suggestions) {
    const box = el("div", "tip"); box.append(el("b", "", t.title), el("div", "m", t.why));
    const row = el("div", "actions"), yes = el("button", "primary", "Apply"), no = el("button", "", "Dismiss");
    yes.type = no.type = "button";
    yes.onclick = () => tipAction(t.id, "apply"); no.onclick = () => tipAction(t.id, "dismiss");
    row.append(yes, no); box.append(row); tips.append(box);
  }
  const probs = $("hprobs"); probs.replaceChildren();
  if (!d.problems.length) probs.append(el("div", "m", "No problems recorded."));
  for (const p of d.problems) {
    const r = el("div", "prob"); const lvl = el("span", p.level, p.level + " ");
    r.append(lvl, document.createTextNode(p.count + "× " + p.source.replace("callout.", "") + ": " + p.message + " · last " + new Date(p.last * 1000).toLocaleTimeString()));
    if (p.trace) r.append(el("pre", "", p.trace));
    probs.append(r);
  }
}
async function tipAction(id, action) {
  try { await post("/api/suggestion", {id, action}); say(action === "apply" ? "Applied." : "Dismissed."); loadHealth(); } catch (e) { say(e.message); }
}
$("hautoRun").onclick = async () => { try { await post("/api/autotune/run", {}); say("Backtest started - results here in a few minutes."); loadHealth(); } catch (e) { say(e.message); } };
$("hautoUndo").onclick = async () => { try { await post("/api/autotune/undo", {}); say("Undone."); loadHealth(); } catch (e) { say(e.message); } };
$("healthBtn").onclick = () => { if ($("dlg").open) $("dlg").close(); $("hpath").textContent = ""; loadHealth(); $("hdlg").showModal(); };
$("hclose").onclick = () => $("hdlg").close();
$("hcopy").onclick = async () => {
  try { await navigator.clipboard.writeText(report); $("hpath").textContent = "Copied - paste it into Claude Code."; }
  catch (e) { $("hpath").textContent = "Couldn't copy here - use Save report to file."; }
};
$("hsave").onclick = async () => { try { const r = await post("/api/report/save", {}); $("hpath").textContent = "Saved: " + r.path; } catch (e) { say(e.message); } };

// ---------------- VIP tweet alarm ----------------
let vipPosts = [], vipGone = new Set();
try { vipGone = new Set(JSON.parse(localStorage.getItem("vipGone") || "[]")); } catch (e) {}
function dismissVip(id) {
  vipGone.add(id);
  try { localStorage.setItem("vipGone", JSON.stringify([...vipGone].slice(-200))); } catch (e) {}
  renderVip(vipPosts);
}
function renderVip(posts) {
  vipPosts = posts || [];
  const box = $("vipBox"); box.replaceChildren();
  for (const p of vipPosts.filter(p => !vipGone.has(p.id)).slice(0, 3)) {
    const card = el("div", "vipcard");
    const head = el("div", "viphead"); head.append(el("span", "", "🚨 VIP tweet from @" + p.user), el("span", "m", ago(p.seen_at)));
    card.append(head, el("div", "vipbody", p.text));
    if (p.coins && p.coins.length) card.append(el("div", "vipcoins", "Coins: " + p.coins.map(c => "$" + c.symbol).join(" · ") + " (on the watch list; nothing is bought)"));
    const foot = el("div", "vipfoot");
    if (/^https:\/\//.test(p.url || "")) { const a = el("a", "", "Open the post"); a.href = p.url; a.target = "_blank"; a.rel = "noopener"; foot.append(a); }
    const x = el("button", "", "Dismiss"); x.onclick = () => dismissVip(p.id); foot.append(x);
    card.append(foot); box.append(card);
  }
}

// ---------------- whale watch ----------------
let whale = [], whaleSeen = null;
function whaleNodes() {
  const out = [];
  for (const p of whale) {
    const row = el("div", "row" + (p.matches.length ? " openrow" : "")), top = el("div", "top");
    const hunting = Date.now() / 1000 - p.seen_at < 1800;
    top.append(el("span", "sym", p.user), badge(p.matches.length ? p.matches.length + " coin" + (p.matches.length > 1 ? "s" : "") + " found" : hunting && p.keywords.length ? "hunting…" : "done", p.matches.length ? "call" : hunting ? "NEW" : "chain"),
               el("span", "score", p.time ? new Date(p.time).toLocaleTimeString() : ""));
    row.append(top, el("div", "sub", p.text.slice(0, 400)));
    if (p.keywords.length) row.append(el("div", "sub plan", "looking for: " + p.keywords.join(" · ")));
    for (const m of p.matches) {
      const line = el("div", "top"); line.style.marginTop = "6px";
      line.append(badge("CELEB", "MIGRATED"), el("span", "sym", "$" + m.symbol), el("span", "sub", m.name + " · for \"" + m.keyword + "\" · launched " + (m.after_post_s >= 0 ? m.after_post_s + "s after the post" : "just before the mirror saw it") + " · MC " + money(m.mcap || 0) + (m.copycats ? " · " + m.copycats + " copycats" : "")));
      row.append(line); links(row, {url: m.url, address: m.address, pair: m.pair, chain: m.chain});
    }
    if (p.url && p.url.startsWith("https://")) { const a = el("a", "", "Open post"); a.href = p.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.style.fontSize = "11px"; row.append(a); }
    out.push({t: (p.seen_at || 0) * 1000, node: row});
  }
  return out;
}

// ---------------- swing ----------------
let swingRows = [];
function renderSwing() {
  const body = $("swingRows"); body.replaceChildren();
  if (!swingRows.length) { const tr = el("tr"), td = el("td", "note", "The first scan runs a few minutes after the app starts."); td.colSpan = 5; tr.append(td); body.append(tr); return; }
  for (const r of swingRows) {
    const tr = el("tr"); tr.append(el("td", "", new Date(r.at * 1000).toLocaleTimeString()));
    const coin = el("td"); const a = el("a", "", "$" + r.symbol); if (r.url.startsWith("https://")) { a.href = r.url; a.target = "_blank"; a.rel = "noopener noreferrer"; } coin.append(a); tr.append(coin);
    tr.append(el("td", "", money(r.mcap)), el("td", r.chg24 >= 0 ? "up" : "down", r.chg24 == null ? "—" : pct(r.chg24)));
    tr.append(el("td", r.ok ? "up" : "note", (r.ok ? "📈 BUY: " : "skip: ") + r.why)); body.append(tr);
  }
}
let tractionRows = [];
function renderTraction() {
  const body = $("tractionRows"); body.replaceChildren();
  if (!tractionRows.length) { const tr = el("tr"), td = el("td", "note", "No coin has spiked at the same hours on most of the last 5 days yet. Needs 3+ days of history."); td.colSpan = 5; tr.append(td); body.append(tr); return; }
  for (const r of tractionRows) {
    const tr = el("tr"); const coin = el("td"); const a = el("a", "", "$" + r.symbol); if (r.url.startsWith("https://")) { a.href = r.url; a.target = "_blank"; a.rel = "noopener noreferrer"; } coin.append(a); tr.append(coin);
    tr.append(el("td", "", r.pattern), el("td", "", r.hits + " of " + r.days), el("td", "", r.score.toFixed(2)), el("td", r.active ? "up" : "", r.active ? "open now" : (r.next_start || "—")));
    body.append(tr);
  }
}
// ---- custom title bar (only inside the app window; a normal browser keeps its own) ----
if (window.__CALLOUT_SHELL__ && window.ipc) {
  document.body.classList.add("shell");
  const send = m => window.ipc.postMessage(m);
  const header = document.querySelector("header");
  const blank = t => t === header || t.tagName === "H1" || t.tagName === "SMALL" || t.classList.contains("spacer") || t.id === "status" || t.id === "msg";
  // Windows eats the dblclick event once a drag starts, so read the click count on the press itself.
  header.addEventListener("mousedown", e => { if (e.button === 0 && blank(e.target)) send(e.detail === 2 ? "maximize" : "drag"); });
  for (const b of document.querySelectorAll(".winbtns button")) b.onclick = () => send(b.dataset.win);
  for (const d of ["n", "s", "e", "w", "ne", "nw", "se", "sw"]) {
    const edge = document.createElement("div"); edge.className = "edge " + d;
    edge.addEventListener("mousedown", e => { if (e.button === 0) { e.preventDefault(); send("resize:" + d); } });
    document.body.append(edge);
  }
}
// ---------------- sidebar ----------------
(function () {
  const side = $("side");
  let open = false; try { open = localStorage.getItem("cm.side") === "1"; } catch (e) {}
  side.classList.toggle("open", open);
  $("sideToggle").onclick = () => { open = !open; side.classList.toggle("open", open); try { localStorage.setItem("cm.side", open ? "1" : "0"); } catch (e) {} };
  for (const b of document.querySelectorAll("#side .nav[data-view]")) b.onclick = () => showView(b.dataset.view);
  $("navHealth").onclick = () => $("healthBtn").click();
  $("navSettings").onclick = () => $("settingsBtn").click();
})();

// ---------------- morning summary: the first look after 06:00 local each day, dismissable ----------------
let morningAsked = false;
const dayKey = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
function morningDismissed(day) { try { return localStorage.getItem("cm.morningSeen") === day; } catch (e) { return false; } }
async function maybeMorning() {
  const now = new Date(), day = dayKey(now);
  if (morningAsked || now.getHours() < 6 || morningDismissed(day)) return;
  morningAsked = true;
  try { renderMorning(await (await fetch("/api/summary", {headers: {"X-Token": TOKEN}})).json(), day); }
  catch (e) { morningAsked = false; }
}
function signed(n) { return (n >= 0 ? "+" : "-") + "$" + Math.abs(n).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}); }
function renderMorning(s, day) {
  const box = $("morning"), p = s.paper || {};
  box.replaceChildren();
  const dayLabel = new Date(s.window.start * 1000).toLocaleDateString([], {weekday: "long", month: "short", day: "numeric"});
  const x = el("button", "", "Dismiss");
  const head = el("div", "mh"); head.append(el("span", "", "Morning summary · " + dayLabel), helpBtn("sec.morning"), x);
  box.append(head);
  if (s.night) box.append(nightBlock(s.night));
  const h = el("div", "mhead");
  if (p.trades) h.append("Yesterday's paper profit (unlimited book): ", el("b", p.profit_usd >= 0 ? "up" : "down", signed(p.profit_usd)),
    " on " + p.trades + " closed call" + (p.trades === 1 ? "" : "s") + ", " + p.wins + " won.");
  else h.append("No call closed yesterday, so there is no paper profit to report.");
  box.append(h);
  if (p.trades) {
    const row = el("div", "mrow");
    for (const [name, g] of Object.entries(p.by_type || {})) row.append(chip(name + " · " + g.trades + " · " + signed(g.profit_usd), g.profit_usd > 0 ? "g" : g.profit_usd < 0 ? "r" : ""));
    box.append(row);
    const b = p.best_call, w = p.worst_call, line = el("div", "mline");
    line.append("Best call ", el("b", "", "$" + b.symbol), " " + signed(b.pnl_usd) + (b.pnl_pct != null ? " (" + pct(b.pnl_pct) + ")" : ""),
      " · worst ", el("b", "", "$" + w.symbol), " " + signed(w.pnl_usd));
    box.append(line);
  }
  if (s.week && s.week.keep_or_cut_line) box.append(el("div", "mline", s.week.keep_or_cut_line));
  if (s.best_sim) box.append(el("div", "mline", "Best of the sims: " + s.best_sim.name + " " + signed(s.best_sim.profit_usd) + " over " + s.best_sim.trades + " trades (all time)."));
  if (s.learners && s.learners.length) {
    box.append(el("div", "mline", "What the learners changed in the last 24h:"));
    const ul = el("ul"); for (const c of s.learners.slice(0, 6)) ul.append(el("li", "", c.text)); box.append(ul);
  } else box.append(el("div", "mline", "The learners changed nothing in the last 24h."));
  x.onclick = () => { try { localStorage.setItem("cm.morningSeen", day); if (s.night) localStorage.setItem("cm.nightSeen", String(s.night.ended_at)); } catch (e) {} box.hidden = true; box.replaceChildren(); };
  box.hidden = false;
}

// ---------------- backtests view ----------------
// ---------------- "Is the bot getting better?" chart (inline SVG, no libraries) ----------------
function drawScores(scores) {
  const svg = $("scoreChart"), note = $("scoreNote"), NS = "http://www.w3.org/2000/svg";
  svg.replaceChildren();
  const pts = (Array.isArray(scores) ? scores : []).filter(p => p && Number.isFinite(p.t) && Number.isFinite(p.avg));
  if (pts.length < 2) { svg.style.display = "none"; note.textContent = "The chart appears after a few training runs (every 6 hours)."; return; }
  svg.style.display = "";
  note.textContent = "Average result of the bot's calls, measured after each training run. Red dots: that run was rolled back.";
  const W = 900, H = 240, L = 56, R = 16, T = 16, B = 30;
  const vals = [0, ...pts.map(p => p.avg)], lo = Math.min(...vals), hi = Math.max(...vals), pad = ((hi - lo) || 1) * .15;
  const y0 = lo - pad, y1 = hi + pad, t0 = pts[0].t, t1 = pts[pts.length - 1].t;
  const X = t => L + (t - t0) / ((t1 - t0) || 1) * (W - L - R), Y = v => T + (y1 - v) / ((y1 - y0) || 1) * (H - T - B);
  const mk = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; svg.append(e); return e; };
  const pct = v => (v >= 0 ? "+" : "") + v.toFixed(1) + "%";
  mk("line", {x1: L, x2: W - R, y1: Y(0), y2: Y(0), stroke: "#5b6577", "stroke-dasharray": "6 6"});
  mk("text", {x: L - 8, y: Y(0) + 4, "text-anchor": "end", fill: "#8b98a8", "font-size": 11}, "0%");
  mk("text", {x: L - 8, y: Y(hi) + 4, "text-anchor": "end", fill: "#5b6577", "font-size": 11}, pct(hi));
  mk("text", {x: L - 8, y: Y(lo) + 4, "text-anchor": "end", fill: "#5b6577", "font-size": 11}, pct(lo));
  mk("path", {d: pts.map((p, i) => (i ? "L" : "M") + X(p.t).toFixed(1) + " " + Y(p.avg).toFixed(1)).join(" "), fill: "none", stroke: "#22d3ee", "stroke-width": 2, "stroke-linejoin": "round"});
  for (const p of pts) {
    if (p.ok === false) {
      const c = mk("circle", {cx: X(p.t).toFixed(1), cy: Y(p.avg).toFixed(1), r: 6, fill: "#f43f5e", stroke: "#0b0f14", "stroke-width": 2});
      const ti = document.createElementNS(NS, "title"); ti.textContent = "Rolled back · " + pct(p.avg) + (Array.isArray(p.changed) && p.changed.length ? " · " + p.changed.join(", ") : ""); c.append(ti);
    } else mk("circle", {cx: X(p.t).toFixed(1), cy: Y(p.avg).toFixed(1), r: 3.5, fill: "#22d3ee"});
  }
  mk("text", {x: L, y: H - 8, fill: "#5b6577", "font-size": 11}, new Date(t0 * 1000).toLocaleDateString());
  mk("text", {x: W - R, y: H - 8, "text-anchor": "end", fill: "#5b6577", "font-size": 11}, new Date(t1 * 1000).toLocaleDateString());
}
async function loadBacktests() {
  // the training chart first, so it still shows when the report list fails
  try { drawScores((await (await fetch("/api/scores", {headers: {"X-Token": TOKEN}})).json()).scores); }
  catch (e) { try { drawScores([]); } catch (e2) {} }
  let d; try { d = await (await fetch("/api/backtests", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { $("btRuns").replaceChildren(el("div", "empty", "Engine not responding.")); return; }
  const at = d.autotune || {};
  $("btNote").textContent = at.running ? "running now…" : at.on ? "trains every 6h, backtests after each" : "auto-improve is off (Settings)";
  $("btRun").disabled = !!at.running; $("btUndo").disabled = !at.can_undo;
  const box = $("btRuns"); box.replaceChildren();
  if (at.running) box.append(el("div", "btrun", "A backtest is running now: downloading charts and testing variations. This takes a few minutes; results appear here."));
  if (!d.runs.length && !at.running) box.append(el("div", "empty", "No backtest has run yet. The first one starts 10 minutes after the app opens, or press Run a backtest now."));
  for (const r of d.runs) {
    const card = el("div", "btrun"), adopted = r.text.includes("ADOPTED");
    card.append(el("b", adopted ? "adopted" : "kept", r.date + (adopted ? " — rules updated" : " — rules kept")), el("pre", "", r.text.split("\n").slice(2).join("\n")));
    box.append(card);
  }
}
$("updBtn").onclick = async () => { try { const r = await post("/api/update/install", {}); say(r.installing ? "Installing the update - the app will close and reopen by itself." : "Nothing to install yet."); } catch (e) { say(e.message); } };
$("updCheck").onclick = async () => { try { await post("/api/update/check", {}); say("Checking for updates…"); } catch (e) { say(e.message); } };
$("btRun").onclick = async () => { try { await post("/api/autotune/run", {}); say("Backtest started - results here in a few minutes."); loadBacktests(); } catch (e) { say(e.message); } };
$("btUndo").onclick = async () => { try { await post("/api/autotune/undo", {}); say("Undone."); loadBacktests(); } catch (e) { say(e.message); } };

// ---------------- pulse column search ----------------
const colQuery = {calls: ""};
for (const q of document.querySelectorAll(".colq")) q.oninput = () => { colQuery[q.dataset.col] = q.value.trim().toLowerCase(); if (lastState) render(lastState); };
function matches(col, o) { const q = colQuery[col]; return !q || [o.symbol, o.name, o.address].some(x => (x || "").toLowerCase().includes(q)); }
// The page only asks for the state while it is on screen: a hidden window costs no requests.
refresh(); setInterval(() => { if (!document.hidden) refresh(); }, 3000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });

// ---------------- Bot calls: whales & tweets feed, 7-day strip, setup checklist ----------------
var lastTweets = [], feedKind = "all", appCfg = null, extCode = "", codeShown = false, checklistSig = "";
function vipRow(p) {
  const card = el("div", "vipcard"), head = el("div", "viphead");
  head.append(el("span", "", "🚨 VIP tweet from @" + p.user), el("span", "m", ago(p.seen_at)));
  card.append(head, el("div", "vipbody", p.text));
  if (p.coins && p.coins.length) card.append(el("div", "vipcoins", "Coins: " + p.coins.map(c => "$" + c.symbol).join(" · ") + " (on the watch list; nothing is bought)"));
  return card;
}
function feedItems() {
  const out = [];
  if (feedKind === "all" || feedKind === "whales") out.push(...whaleNodes());
  if (feedKind === "all" || feedKind === "vip") for (const p of vipPosts.filter(p => !vipGone.has(p.id))) out.push({t: (p.seen_at || 0) * 1000, node: vipRow(p)});
  if (feedKind === "all" || feedKind === "callers") for (const t of lastTweets) out.push({t: t.time || 0, node: tweetRow(t)});
  return out.sort((a, b) => b.t - a.t).slice(0, 80);
}
function renderFeed() {
  const box = $("feedList"), items = feedItems();
  box.replaceChildren();
  $("feedN").textContent = items.length ? String(items.length) : "";
  if (!items.length) box.append(el("div", "empty", feedKind === "all" ? "Nothing yet. Whale posts, VIP tweets and your callers' posts show up here, newest first." : "Nothing in this filter yet."));
  for (const it of items) box.append(it.node);
  for (const b of document.querySelectorAll("#feedFilter button")) b.className = b.dataset.kind === feedKind ? "on" : "";
}
for (const b of document.querySelectorAll("#feedFilter button")) b.addEventListener("click", () => { feedKind = b.dataset.kind; renderFeed(); });

async function loadWeek() {
  try {
    const s = await (await fetch("/api/summary", {headers: {"X-Token": TOKEN}})).json();
    const w = s.week || {};
    const cell = (label, value, note) => { const d = el("div", "wk"); d.append(el("b", "", label), el("span", "", value), el("small", "m", note)); return d; };
    $("weekStrip").replaceChildren(
      cell("Bot paper profit, 7 days", signed(w.bot_profit_usd || 0), (w.bot_trades || 0) + " closed call(s), unlimited paper book"),
      cell("Your wallet profit, 7 days", w.wallet_profit_usd == null ? "—" : signed(w.wallet_profit_usd),
           w.wallet_profit_usd == null ? "link a wallet in Settings to see it" : "your linked wallets at market price"));
  } catch (e) {}
}

function setupHidden() { try { return localStorage.getItem("cm.checklist") === "hidden"; } catch (e) { return false; } }
function setSetupHidden(on) { try { if (on) localStorage.setItem("cm.checklist", "hidden"); else localStorage.removeItem("cm.checklist"); } catch (e) {} }
function renderChecklist() {
  const wallets = (appCfg && appCfg.wallets) || [];
  const kind = walletKindName(appCfg && appCfg.wallet_kind);
  const custom = !!(appCfg && appCfg.watcher_rpc_ws && appCfg.watcher_rpc_ws !== "wss://api.mainnet-beta.solana.com");
  const paired = !!(lastState && lastState.ext_seen), hidden = setupHidden();
  const sig = [hidden, wallets.length, kind, custom, !!(appCfg && appCfg.x_bearer_token), paired].join("|");
  if (sig === checklistSig) return;   // rebuild only when a tick changes
  checklistSig = sig;
  const box = $("setupBox");
  box.replaceChildren();
  if (hidden) return;
  const items = [
    {done: wallets.length > 0, text: wallets.length ? "Wallet linked: " + kind : "Connect your Phantom or Jupiter wallet", note: "one harmless signature; public address only", btn: wallets.length ? "Change" : "Connect", act: () => openExternal(location.origin + "/connect")},
    {done: !!(appCfg && appCfg.x_bearer_token), text: "X key", note: "optional: caller tweets and the VIP alarm", btn: "X developer portal", act: () => openExternal("https://developer.x.com/en/portal/dashboard")},
    {done: custom, text: "Helius watcher URL", note: "optional: a faster chain watcher", btn: "Helius dashboard", act: () => openExternal("https://dashboard.helius.dev/")},
    {done: paired, text: "Install the browser extension", note: "ticks itself once the extension talks to the app", btn: "Open Extension", act: () => showView("ext")},
  ];
  const card = el("div", "setup"), head = el("div", "setuphead"), hide = el("button", "", "Hide");
  hide.type = "button";
  hide.onclick = () => { setSetupHidden(true); checklistSig = ""; renderChecklist(); };
  head.append(el("span", "", "Setup checklist"), helpBtn("sec.checklist"), hide);
  const ul = el("ul");
  for (const it of items) {
    const li = el("li", it.done ? "done" : ""), b = el("button", "", it.btn);
    b.type = "button"; b.onclick = it.act;
    li.append(el("span", "tick", it.done ? "✓" : "○"), el("span", "", it.text), el("small", "", it.note), b);
    ul.append(li);
  }
  card.append(head, ul);
  box.append(card);
}

async function loadAppCfg() {
  try {
    appCfg = await (await fetch("/api/config", {headers: {"X-Token": TOKEN}})).json();
    renderWallets(appCfg.wallets || [], appCfg.wallet_kind);
    renderChecklist();
  } catch (e) {}
}
function walletKindName(kind) { return kind === "jupiter" ? "Jupiter" : "Phantom"; }   // a missing kind is a Phantom link
function renderWallets(list, kind) {
  const box = $("walletList");
  if (!box) return;
  box.replaceChildren();
  if (!list.length) { box.append(el("div", "m", "No wallet linked yet. Press Connect a wallet and pick Phantom or Jupiter: your wallet signs one harmless message and only the public address is stored.")); return; }
  for (const addr of list) {
    const row = el("div", "wrow"), un = el("button", "", "Disconnect");
    un.type = "button";
    un.onclick = async () => { try { await post("/api/wallet/unlink", {address: addr}); await loadAppCfg(); say("Wallet disconnected."); } catch (e) { say(e.message); } };
    row.append(el("span", "", "Linked: " + walletKindName(kind) + " " + addr.slice(0, 6) + "…" + addr.slice(-4)), un);
    box.append(row);
  }
}
$("connectWallet").onclick = () => openExternal(location.origin + "/connect");
function renderWatch() {
  const box = $("watchStatus");
  if (!box) return;
  const w = lastState && lastState.health && lastState.health.watcher;
  box.textContent = !w ? "The chain watcher has not reported yet."
    : w.up ? "Watcher is answering" + (w.coins != null ? " · " + w.coins + " coins seen" : "") + "."
    : "Watcher is not answering" + (w.error ? " (" + w.error + ")" : "") + ". The app keeps working without it.";
}
$("watchShow").onclick = () => {
  const f = $("form").elements.watcher_rpc_ws, show = f.type === "password";
  f.type = show ? "text" : "password";
  $("watchShow").textContent = show ? "Hide" : "Show";
};
$("showChecklist").onclick = () => { setSetupHidden(false); checklistSig = ""; $("dlg").close(); renderChecklist(); showView("dash"); say("Setup checklist is back on Bot calls."); };

// ---------------- Extension tab: download, pairing code, alert sounds ----------------
function showCode(on) {
  codeShown = on;
  $("extCode").textContent = on && extCode ? extCode : "••••••••••••";
  $("extShow").textContent = on ? "Hide" : "Show";
}
$("extShow").onclick = () => showCode(!codeShown);
$("extReset").onclick = async () => {
  try { extCode = (await post("/api/ext/pairing/reset", {})).token || ""; showCode(true); say("New pairing code. Paste it into the extension options."); }
  catch (e) { say(e.message); }
};
const SOUND_SLOTS = [["buy", "Buy alert"], ["sell", "Sell alert"], ["vip", "VIP tweet alarm"]];
function readDataUrl(f) {
  return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result)); r.onerror = () => rej(new Error("could not read that file")); r.readAsDataURL(f); });
}
function renderSounds(list) {
  const box = $("soundRows");
  box.replaceChildren();
  for (const [slot, label] of SOUND_SLOTS) {
    const info = list.find(x => x.slot === slot) || {set: false}, row = el("div", "srow");
    const file = el("input"), up = el("button", "", "Upload"), pv = el("button", "", "Play");
    file.type = "file"; file.accept = ".mp3,.wav,.ogg,audio/*"; file.setAttribute("aria-label", label + " sound file");
    up.type = "button"; pv.type = "button";
    row.append(el("div", "", label + " · " + (info.set ? "your sound: " + info.file : "using the app's built-in sound")));
    up.onclick = async () => {
      const f = file.files && file.files[0];
      if (!f) return say("Pick a sound file first.");
      if (f.size > 1000000) return say("That file is over 1 MB. Pick a shorter one.");
      try { await post("/api/sounds", {slot, name: f.name, data: await readDataUrl(f)}); say(label + " sound saved."); loadExt(); }
      catch (e) { say(e.message); }
    };
    pv.onclick = async () => {
      try {
        const r = await fetch("/api/sounds/" + slot, {headers: {"X-Token": TOKEN}});
        if (!r.ok) return say("No custom sound for the " + label.toLowerCase() + " yet.");
        await new Audio(URL.createObjectURL(await r.blob())).play();
      } catch (e) { say("The browser blocked the sound preview."); }
    };
    row.append(file, up, pv);
    box.append(row);
  }
}
async function loadExt() {
  const hdr = {headers: {"X-Token": TOKEN}};
  $("extZip").href = "/api/ext/download?fmt=zip&t=" + encodeURIComponent(TOKEN);
  try { const info = await (await fetch("/api/ext/download?fmt=folder-info", hdr)).json(); $("extPath").textContent = info.found ? info.path : "not in this install: use the zip"; } catch (e) {}
  try { extCode = (await (await fetch("/api/ext/pairing", hdr)).json()).token || ""; } catch (e) {}
  showCode(codeShown);
  try { renderSounds((await (await fetch("/api/sounds", hdr)).json()).sounds || []); } catch (e) {}
  $("extPaired").textContent = lastState && lastState.ext_seen
    ? "Paired: the extension last talked to the app " + ago(lastState.ext_seen) + "."
    : "Not paired yet. Paste the code once in the extension, then it talks to the app.";
}

// ---------------- start: strip, checklist and feed fill in; the checklist and wallets refresh themselves ----------------
loadWeek(); setInterval(loadWeek, 300000);
loadAppCfg(); setInterval(loadAppCfg, 20000);
renderFeed();

// ---------------- Advanced: show what differs from the base model, reset + undo ----------------
let botDefaults = null;
const sameVal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
async function markChanged(cfg) {
  try { botDefaults = botDefaults || await (await fetch("/api/config/defaults", {headers: {"X-Token": TOKEN}})).json(); } catch (e) { return; }
  for (const f of $("form").elements) {
    if (!f.name || !(f.name in botDefaults)) continue;
    const lab = f.closest("label"); if (!lab) continue;
    let tag = lab.querySelector(".chg");
    const changed = !sameVal(cfg[f.name], botDefaults[f.name]);
    if (changed && !tag) { tag = el("span", "chg", "changed"); tag.title = "Default: " + JSON.stringify(botDefaults[f.name]); lab.prepend(tag); }
    if (!changed && tag) tag.remove();
  }
}
async function reloadForm() {
  const cfg = await (await fetch("/api/config", {headers: {"X-Token": TOKEN}})).json();
  for (const f of $("form").elements) if (f.name) { if (f.type === "checkbox") f.checked = !!cfg[f.name]; else f.value = Array.isArray(cfg[f.name]) ? cfg[f.name].join(", ") : cfg[f.name]; }
  appCfg = cfg; markChanged(cfg);
}
$("botReset").onclick = async () => {
  try { const r = await post("/api/config/reset_bot", {});
    $("botResetMsg").textContent = r.reset.length ? "Reset " + r.reset.length + " setting(s) to the default." : "Everything was already at the default.";
    $("botResetUndo").hidden = !r.reset.length; await reloadForm(); } catch (e) { say(e.message); }
};
$("botResetUndo").onclick = async () => {
  try { await post("/api/config/reset_bot", {undo: true}); $("botResetMsg").textContent = "Your previous values are back."; $("botResetUndo").hidden = true; await reloadForm(); } catch (e) { say(e.message); }
};
</script></body></html>
"""
