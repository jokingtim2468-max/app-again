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
use std::time::{Duration, Instant};

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder};
use tao::window::{ResizeDirection, WindowBuilder};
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
fn start_engine(port: u16) -> Option<Child> {
    let mut child = engine(&["serve", "--port", &port.to_string(), "--exit-with-parent"])
        .stdin(Stdio::piped()) // the engine stops when this pipe closes, even if we crash
        .spawn()
        .map_err(|e| log_line(&format!("could not start the engine: {e}")))
        .ok()?;
    let deadline = Instant::now() + Duration::from_secs(30);
    while Instant::now() < deadline {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return Some(child);
        }
        if let Ok(Some(status)) = child.try_wait() {
            log_line(&format!("engine exited during start-up: {status}"));
            return None;
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    log_line("engine did not answer within 30 seconds");
    let _ = child.kill();
    None
}

fn main() -> wry::Result<()> {
    // Update on open: if a newer release exists the installer takes over and relaunches us.
    if let Ok(status) = engine(&["update", "--relaunch"]).status() {
        if status.code() == Some(UPDATE_LAUNCHED) {
            log_line("update found on open: installer started");
            return Ok(());
        }
    }

    let port = free_port();
    log_line(&format!("app opened, engine on port {port}"));
    let mut child = start_engine(port);

    let event_loop = EventLoopBuilder::<String>::with_user_event().build();
    let proxy = event_loop.create_proxy();
    let builder = WindowBuilder::new()
        .with_title("Callout Master")
        .with_decorations(false)
        .with_inner_size(LogicalSize::new(1500.0, 920.0))
        .with_min_inner_size(LogicalSize::new(900.0, 600.0));
    #[cfg(windows)]
    let builder = {
        use tao::platform::windows::WindowBuilderExtWindows;
        builder.with_undecorated_shadow(true)
    };
    let window = builder.build(&event_loop).expect("create window");

    // The page draws the title bar only when it knows it is inside this window.
    let shell_flag = "window.__CALLOUT_SHELL__ = true;";
    let webview = match child {
        Some(_) => WebViewBuilder::new().with_url(format!("http://127.0.0.1:{port}/")),
        None => WebViewBuilder::new().with_html(
            "<body style='background:#06070a;color:#e4e6eb;font:16px system-ui;padding:40px;margin:0'>\
             <div style='position:fixed;top:0;left:0;right:0;height:34px;display:flex;justify-content:flex-end' \
             onmousedown=\"if(event.target===this)window.ipc.postMessage('drag')\">\
             <button onclick=\"window.ipc.postMessage('close')\" style='background:none;border:0;color:#e4e6eb;\
             width:46px;font-size:16px;cursor:pointer'>&#x2715;</button></div>\
             <h2>Callout Master could not start its engine</h2>\
             <p>Reinstall the app from the latest release, then open it again.</p></body>",
        ),
    }
    .with_initialization_script(shell_flag)
    .with_ipc_handler(move |req| {
        let _ = proxy.send_event(req.body().to_string());
    });
    let _webview = webview.build(&window)?;

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        let close = match event {
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => true,
            Event::UserEvent(cmd) => {
                match cmd.as_str() {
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
            _ => false,
        };
        if close {
            if let Some(mut engine_proc) = child.take() {
                drop(engine_proc.stdin.take());
                let _ = engine_proc.kill();
                let _ = engine_proc.wait();
            }
            // Update on close: install quietly in the background, do not reopen the app.
            let _ = engine(&["update"]).spawn();
            *control_flow = ControlFlow::Exit;
        }
    });
}
