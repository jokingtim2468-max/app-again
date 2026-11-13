//! Native window for Callout Master.
//!
//! Starts the monitor engine (engine/callout-engine.exe, installed next to this file) on a
//! free local port and shows its page in the system WebView. The engine checks for updates
//! when the app opens and again when it closes.
//!
//! The window has no Windows title bar: the page draws its own (drag, double-click to
//! maximise, minimise / maximise / close, resize from the edges) and asks for those actions
//! over the webview's IPC channel.
#![cfg_attr(windows, windows_subsystem = "windows")]

use std::io::Write;
use std::net::{TcpListener, TcpStream};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder};
use tao::window::{Icon, ResizeDirection, WindowBuilder};
use wry::WebViewBuilder;

/// Exit code the engine returns when it has started an installer.
const UPDATE_LAUNCHED: i32 = 10;

/// Appends a line to %APPDATA%\CalloutMaster\logs\app.log (next to the engine's log).
fn log_line(msg: &str) {
    let base = std::env::var_os("APPDATA").map(std::path::PathBuf::from).unwrap_or_else(std::env::temp_dir);
    let dir = base.join("CalloutMaster").join("logs");
    let _ = std::fs::create_dir_all(&dir);
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(dir.join("app.log")) {
        let secs = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
        let _ = writeln!(f, "{secs} {msg}");
    }
}

fn engine(args: &[&str]) -> Command {
    let mut exe = std::env::current_exe().expect("own path");
    exe.pop();
    exe.push("engine");
    exe.push(if cfg!(windows) { "callout-engine.exe" } else { "callout-engine" });
    let mut cmd = Command::new(exe);
    cmd.args(args);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW: no console flash
    }
    cmd
}

/// The chain watcher (engine/watcher.exe, next to the engine). Optional: when it is missing or fails
/// to start, the app works as before. Its stdin pipe closes with this app, which stops it too.
fn start_watcher() -> Option<Child> {
    let mut exe = std::env::current_exe().ok()?;
    exe.pop();
    exe.push("engine");
    exe.push(if cfg!(windows) { "watcher.exe" } else { "watcher" });
    if !exe.exists() {
        return None;
    }
    let mut cmd = Command::new(exe);
    // stdout and stderr are not read here, so they go nowhere (the watcher logs to its own file)
    cmd.stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    match cmd.spawn() {
        Ok(child) => {
            log_line("chain watcher started");
            Some(child)
        }
        Err(e) => {
            log_line(&format!("chain watcher not started: {e}"));
            None
        }
    }
}

/// The browser extension looks for the app on 8765, so use it when it is free.
fn free_port() -> u16 {
    if TcpListener::bind("127.0.0.1:8765").is_ok() {
        return 8765;
    }
    TcpListener::bind("127.0.0.1:0")
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(8765)
}

/// Start the engine and wait until its page answers. None if it never comes up.
/// `progress` gets 0.0-1.0 of the way to the 30-second limit while it waits.
fn start_engine(port: u16, progress: &dyn Fn(f64)) -> Option<Child> {
    let me = std::process::id().to_string();
    let mut child = engine(&["serve", "--port", &port.to_string(), "--exit-with-parent", "--parent-pid", &me])
        .stdin(Stdio::piped()) // the engine stops when this pipe closes, even if we crash
        .spawn()
        .map_err(|e| log_line(&format!("could not start the engine: {e}")))
        .ok()?;
    let started = Instant::now();
    let limit = Duration::from_secs(30);
    while started.elapsed() < limit {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return Some(child);
        }
        if let Ok(Some(status)) = child.try_wait() {
            log_line(&format!("engine exited during start-up: {status}"));
            return None;
        }
        progress(started.elapsed().as_secs_f64() / limit.as_secs_f64());
        std::thread::sleep(Duration::from_millis(150));
    }
    log_line("engine did not answer within 30 seconds");
    let _ = child.kill();
    None
}

/// The loading screen: the logo centred with a progress bar under it. setProgress(fraction, text)
/// and showError(text) are called from Rust as start-up moves along.
const LOADING_HTML: &str = r##"<!doctype html><html><head><meta charset="utf-8"><style>
html,body{height:100%;margin:0;background:#06070a;color:#e4e6eb;font:12px/1.4 "Segoe UI",system-ui,sans-serif;
  -webkit-user-select:none;user-select:none;overflow:hidden}
.wrap{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px}
.logo{animation:rise .7s cubic-bezier(.2,.8,.2,1) both}
.bar{width:260px;height:3px;border-radius:2px;background:#16181e;overflow:hidden;animation:fade .6s .25s both}
.fill{height:100%;width:4%;border-radius:2px;background:linear-gradient(90deg,#526fff,#16c784);
  transition:width .45s cubic-bezier(.2,.8,.2,1)}
.msg{color:#6b7080;font-size:11px;letter-spacing:.02em;min-height:16px;animation:fade .6s .35s both;text-align:center;max-width:420px}
.err .fill{background:#ea3943}.err .msg{color:#ea3943}
.x{position:fixed;top:0;right:0;width:46px;height:32px;border:0;background:none;color:#6b7080;font-size:13px}
.x:hover{background:#c42b1c;color:#fff}
@keyframes rise{from{opacity:0;transform:translateY(8px) scale(.96)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
</style></head><body>
<button class="x" onclick="window.ipc.postMessage('close')">&#x2715;</button>
<div class="wrap" onmousedown="if(event.button===0)window.ipc.postMessage('drag')">
  <svg class="logo" width="84" height="84" viewBox="0 0 84 84" aria-label="Callout Master">
    <rect x="2" y="2" width="80" height="80" rx="18" fill="#0b0c10" stroke="#16181e" stroke-width="2"/>
    <path d="M18 58 L32 46 L41 52 L56 32" fill="none" stroke="#16c784" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M50 30 L60 28 L58 38" fill="none" stroke="#16c784" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="18" cy="58" r="3.5" fill="#526fff"/>
  </svg>
  <div class="bar"><div class="fill" id="fill"></div></div>
  <div class="msg" id="msg">Starting</div>
</div>
<script>
function setProgress(p, text){document.getElementById('fill').style.width=Math.max(4,Math.min(100,p*100))+'%';
  if(text)document.getElementById('msg').textContent=text;}
function showError(text){document.body.className='err';setProgress(1,text);}
</script></body></html>"##;

/// Port that only the running copy of the app holds. A second copy finds it taken, asks the
/// first one to come to the front, and exits.
const INSTANCE_PORT: u16 = 47_855;

fn main() -> wry::Result<()> {
    let instance = match TcpListener::bind(("127.0.0.1", INSTANCE_PORT)) {
        Ok(l) => l,
        Err(_) => {
            if let Ok(mut s) = TcpStream::connect(("127.0.0.1", INSTANCE_PORT)) {
                let _ = s.write_all(b"show\n");
            }
            log_line("already open: brought the open window to the front and exited");
            return Ok(());
        }
    };
    let event_loop = EventLoopBuilder::<String>::with_user_event().build();
    {
        let proxy = event_loop.create_proxy();
        std::thread::spawn(move || {
            for conn in instance.incoming() {
                if conn.is_ok() {
                    let _ = proxy.send_event("focus".to_string());
                }
            }
        });
    }
    let builder = WindowBuilder::new()
        .with_title("Callout Master")
        .with_window_icon(Icon::from_rgba(include_bytes!("../icons/app64.rgba").to_vec(), 64, 64).ok())
        .with_decorations(false)
        .with_inner_size(LogicalSize::new(1500.0, 920.0))
        .with_min_inner_size(LogicalSize::new(900.0, 600.0));
    #[cfg(windows)]
    let builder = {
        use tao::platform::windows::WindowBuilderExtWindows;
        builder.with_undecorated_shadow(true)
    };
    let window = builder.build(&event_loop).expect("create window");

    // The window shows the loading screen at once; the page draws its own title bar later.
    let ipc_proxy = event_loop.create_proxy();
    let webview = WebViewBuilder::new()
        .with_html(LOADING_HTML)
        .with_background_color((6, 7, 10, 255))
        .with_initialization_script("window.__CALLOUT_SHELL__ = true;")
        .with_ipc_handler(move |req| {
            let _ = ipc_proxy.send_event(req.body().to_string());
        })
        .build(&window)?;

    // Start-up work runs off the window's thread and reports back as "progress:<0-1>:<text>",
    // "ready:<port>", "failed" or "updating".
    let child: Arc<Mutex<Option<Child>>> = Arc::new(Mutex::new(None));
    let watch_child: Arc<Mutex<Option<Child>>> = Arc::new(Mutex::new(None));
    {
        let proxy = event_loop.create_proxy();
        let child = Arc::clone(&child);
        let watch_child = Arc::clone(&watch_child);
        std::thread::spawn(move || {
            let say = |p: f64, text: &str| {
                let _ = proxy.send_event(format!("progress:{p:.3}:{text}"));
            };
            // Update check on open runs alongside the engine start: if a newer release exists the
            // installer takes over (and relaunches us) whenever it answers.
            {
                let proxy = proxy.clone();
                std::thread::spawn(move || {
                    if let Ok(status) = engine(&["update", "--relaunch"]).status() {
                        if status.code() == Some(UPDATE_LAUNCHED) {
                            log_line("update found on open: installer started");
                            let _ = proxy.send_event("updating".to_string());
                        }
                    }
                });
            }
            say(0.15, "Starting the engine");
            let port = free_port();
            log_line(&format!("app opened, engine on port {port}"));
            let started = start_engine(port, &|f| say(0.15 + 0.75 * f.min(1.0), "Starting the engine"));
            if started.is_some() {
                *watch_child.lock().unwrap() = start_watcher();
            }
            let ok = started.is_some();
            *child.lock().unwrap() = started;
            if ok {
                say(0.96, "Loading your dashboard");
                let _ = proxy.send_event(format!("ready:{port}"));
            } else {
                let _ = proxy.send_event("failed".to_string());
            }
        });
    }

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        let close = match event {
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => true,
            Event::UserEvent(cmd) => {
                if let Some(rest) = cmd.strip_prefix("progress:") {
                    let (p, text) = rest.split_once(':').unwrap_or((rest, ""));
                    let text = text.replace('\\', "").replace('\'', "");
                    let _ = webview.evaluate_script(&format!("setProgress({p}, '{text}')"));
                    false
                } else if let Some(port) = cmd.strip_prefix("ready:") {
                    let _ = webview.evaluate_script("setProgress(1, 'Ready')");
                    let _ = webview.load_url(&format!("http://127.0.0.1:{port}/"));
                    false
                } else if cmd == "failed" {
                    let _ = webview.evaluate_script(
                        "showError('Callout Master could not start its engine. Reinstall it from the latest release, then open it again.')",
                    );
                    false
                } else if cmd == "updating" {
                    let _ = webview.evaluate_script("setProgress(1, 'Installing the update')");
                    true
                } else {
                    match cmd.as_str() {
                        "focus" => {
                            window.set_visible(true);
                            window.set_minimized(false);
                            window.set_focus();
                        }
                        "drag" => {
                            let _ = window.drag_window();
                        }
                        "minimize" => window.set_minimized(true),
                        "maximize" => window.set_maximized(!window.is_maximized()),
                        other => {
                            if let Some(dir) = other.strip_prefix("resize:") {
                                let d = match dir {
                                    "n" => Some(ResizeDirection::North),
                                    "s" => Some(ResizeDirection::South),
                                    "e" => Some(ResizeDirection::East),
                                    "w" => Some(ResizeDirection::West),
                                    "ne" => Some(ResizeDirection::NorthEast),
                                    "nw" => Some(ResizeDirection::NorthWest),
                                    "se" => Some(ResizeDirection::SouthEast),
                                    "sw" => Some(ResizeDirection::SouthWest),
                                    _ => None,
                                };
                                if let Some(d) = d {
                                    if !window.is_maximized() {
                                        let _ = window.drag_resize_window(d);
                                    }
                                }
                            }
                        }
                    }
                    cmd == "close"
                }
            }
            _ => false,
        };
        if close {
            let updating = child.lock().map(|c| c.is_none()).unwrap_or(true);
            if let Some(mut engine_proc) = child.lock().ok().and_then(|mut c| c.take()) {
                drop(engine_proc.stdin.take());
                let _ = engine_proc.kill();
                let _ = engine_proc.wait();
            }
            if let Some(mut watch_proc) = watch_child.lock().ok().and_then(|mut c| c.take()) {
                drop(watch_proc.stdin.take());
                let _ = watch_proc.kill();
                let _ = watch_proc.wait();
            }
            // Update on close: install quietly in the background, do not reopen the app.
            if !updating {
                let _ = engine(&["update"]).spawn();
            }
            *control_flow = ControlFlow::Exit;
        }
    });
}
