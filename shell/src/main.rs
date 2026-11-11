// Polybot desktop shell: a native window (system WebView2, no Electron) around the local engine.
// Open:  ask the engine to check for an update, start it, show the window.
// Close: stop the engine, check for an update again, exit.
#![cfg_attr(windows, windows_subsystem = "windows")]

use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command};
use std::time::Duration;

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder};
use tao::window::WindowBuilder;
use wry::WebViewBuilder;

const UPDATE_STARTED: i32 = 10;

// Custom title bar injected into every page: Windows' own frame is turned off.
const CHROME: &str = r##"(function(){
 if (window.__pbChrome) return; window.__pbChrome = true;
 const css = `#pb-bar{position:fixed;top:0;left:0;right:0;height:32px;z-index:2147483647;display:flex;align-items:center;
  background:#0c0f11;border-bottom:1px solid #1d2327;font:12px 'Segoe UI',sans-serif;color:#7d8890;user-select:none}
  #pb-bar .t{flex:1;padding-left:12px;height:100%;display:flex;align-items:center;letter-spacing:.02em}
  #pb-bar button{width:46px;height:32px;border:0;background:transparent;color:#a9b2b8;font:13px 'Segoe UI';cursor:default}
  #pb-bar button:hover{background:#1b2124;color:#dde2e5}#pb-bar .x:hover{background:#e0524a;color:#fff}
  html{padding-top:32px!important}body>header{top:32px!important}`;
 function mount(){
  if (document.getElementById('pb-bar')) return;
  const st=document.createElement('style'); st.textContent=css; document.head.appendChild(st);
  const b=document.createElement('div'); b.id='pb-bar';
  b.innerHTML='<div class="t">'+document.title+'</div><button data-a="min" title="Minimise">&#8212;</button><button data-a="max" title="Maximise">&#9633;</button><button class="x" data-a="close" title="Close">&#10005;</button>';
  b.querySelector('.t').addEventListener('mousedown',e=>{if(e.button===0)window.ipc.postMessage(e.detail===2?'max':'drag')});
  b.querySelectorAll('button').forEach(x=>x.addEventListener('click',()=>window.ipc.postMessage(x.dataset.a)));
  document.body.prepend(b);
 }
 document.readyState==='loading'?document.addEventListener('DOMContentLoaded',mount):mount();
})();"##;

enum UserEvent { Drag, Min, Max, Close }

const LOADING: &str = r##"<!doctype html><html><head><meta charset="utf-8"><title>Polybot</title>
<style>
html,body{margin:0;height:100%;background:#0c0f11;color:#7d8890;font:13px 'Segoe UI',sans-serif;overflow:hidden}
body::before{content:"";position:fixed;inset:0;pointer-events:none;opacity:.05;mix-blend-mode:overlay;
 background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='160' height='160' filter='url(%23n)'/%3E%3C/svg%3E")}
.wrap{position:fixed;inset:32px 0 0 0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px}
.logo{display:flex;flex-direction:column;align-items:center;gap:14px}
.logo svg{width:84px;height:84px}
.logo b{color:#dde2e5;font-size:22px;font-weight:600;letter-spacing:.04em}
.bar{width:280px;height:4px;border-radius:2px;background:#1b2124;overflow:hidden}
.fill{height:100%;width:0;background:#2fb36b;border-radius:2px;transition:width .35s cubic-bezier(.2,.7,.2,1)}
#m{min-height:18px;text-align:center;max-width:420px;line-height:1.45}
@media(prefers-reduced-motion:no-preference){.logo .c{transform-origin:center;animation:rise 1.6s ease-in-out infinite}
 .logo .c:nth-child(2){animation-delay:.2s}.logo .c:nth-child(3){animation-delay:.4s}
 @keyframes rise{0%,100%{transform:scaleY(1)}50%{transform:scaleY(.82)}}}
</style></head><body>
<div class="wrap">
 <div class="logo">
  <svg viewBox="0 0 84 84" aria-hidden="true">
   <rect x="1" y="1" width="82" height="82" rx="18" fill="#13171a" stroke="#252c31"/>
   <g class="c"><line x1="26" y1="22" x2="26" y2="62" stroke="#e0524a" stroke-width="2"/><rect x="20" y="30" width="12" height="22" rx="2" fill="#e0524a"/></g>
   <g class="c"><line x1="42" y1="16" x2="42" y2="58" stroke="#2fb36b" stroke-width="2"/><rect x="36" y="24" width="12" height="26" rx="2" fill="#2fb36b"/></g>
   <g class="c"><line x1="58" y1="12" x2="58" y2="50" stroke="#2fb36b" stroke-width="2"/><rect x="52" y="18" width="12" height="22" rx="2" fill="#2fb36b"/></g>
  </svg>
  <b>Polybot</b>
 </div>
 <div class="bar"><div class="fill" id="f"></div></div>
 <div id="m">Starting the trading engine</div>
</div>
<script>
// Real milestones: engine answering, then its status, market feed and price feed. The bar only
// moves when a milestone is reached (plus a slow creep while waiting so it never looks frozen).
const f=document.getElementById('f'),m=document.getElementById('m'),B='http://127.0.0.1:8000';
let pct=0,floor=0,t0=Date.now();
const set=(p,msg)=>{floor=Math.max(floor,p);pct=Math.max(pct,p);f.style.width=pct+'%';if(msg)m.textContent=msg};
setInterval(()=>{if(pct<floor+12&&pct<92){pct+=0.4;f.style.width=pct+'%'}},120);
async function j(u){const r=await fetch(B+u,{cache:'no-store'});if(!r.ok)throw 0;return r.json()}
async function go(){
 try{await j('/api/status');}catch(e){
  if(Date.now()-t0>60000){m.textContent='The engine did not start. Close Polybot and open it again. If it keeps happening, send %LOCALAPPDATA%\\Polybot\\polybot.log';return}
  set(Math.min(30,(Date.now()-t0)/400),'Starting the trading engine');return setTimeout(go,250)}
 set(45,'Loading your trades and bots');
 try{await j('/api/bots')}catch(e){}
 set(65,'Connecting to the live market');
 for(let i=0;i<20;i++){try{const k=await j('/api/market');if(k.ok)break}catch(e){}await new Promise(r=>setTimeout(r,400))}
 set(85,'Opening the price feed');
 try{await j('/api/candles?since=0')}catch(e){}
 set(100,'Ready');setTimeout(()=>location.replace(B),380);
}
go();
</script></body></html>"##;

fn engine(args: &[&str]) -> Command {
    let mut p: PathBuf = std::env::current_exe().expect("exe path");
    p.pop();
    p.push("backend");
    p.push(if cfg!(windows) { "PolybotBackend.exe" } else { "PolybotBackend" });
    let mut c = Command::new(p);
    c.args(args);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        c.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    c
}

fn engine_up() -> bool {
    TcpStream::connect_timeout(&"127.0.0.1:8000".parse().unwrap(), Duration::from_millis(300)).is_ok()
}

fn main() {
    if let Ok(s) = engine(&["--check-update"]).status() {
        if s.code() == Some(UPDATE_STARTED) {
            return; // the installer replaces the files and reopens the app
        }
    }
    // If an engine is already listening, another Polybot window owns it: just show it.
    let mut child: Option<Child> = if engine_up() { None } else { engine(&["--serve"]).spawn().ok() };

    let event_loop = EventLoopBuilder::<UserEvent>::with_user_event().build();
    let proxy = event_loop.create_proxy();
    let window = WindowBuilder::new()
        .with_decorations(false)
        .with_title(concat!("Polybot ", env!("CARGO_PKG_VERSION")))
        .with_inner_size(LogicalSize::new(1340.0, 920.0))
        .with_min_inner_size(LogicalSize::new(900.0, 600.0))
        .build(&event_loop)
        .expect("window");
    let _webview = WebViewBuilder::new()
        .with_html(LOADING)
        .with_initialization_script(CHROME)
        .with_ipc_handler(move |req| {
            let ev = match req.body().as_str() {
                "drag" => UserEvent::Drag,
                "min" => UserEvent::Min,
                "max" => UserEvent::Max,
                "close" => UserEvent::Close,
                _ => return,
            };
            let _ = proxy.send_event(ev);
        })
        .build(&window)
        .expect("WebView2 runtime is required (preinstalled on Windows 11)");

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        let closing = match event {
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => true,
            Event::UserEvent(UserEvent::Close) => true,
            Event::UserEvent(UserEvent::Drag) => { let _ = window.drag_window(); false }
            Event::UserEvent(UserEvent::Min) => { window.set_minimized(true); false }
            Event::UserEvent(UserEvent::Max) => { window.set_maximized(!window.is_maximized()); false }
            _ => false,
        };
        if closing {
            window.set_visible(false);
            if let Some(mut c) = child.take() {
                let _ = c.kill();
                let _ = c.wait();
            }
            let _ = engine(&["--check-update", "--no-relaunch"]).status();
            *control_flow = ControlFlow::Exit;
        }
    });
}
