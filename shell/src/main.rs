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
use tao::event_loop::{ControlFlow, EventLoop};
use tao::window::WindowBuilder;
use wry::WebViewBuilder;

const UPDATE_STARTED: i32 = 10;

const LOADING: &str = r#"<!doctype html><meta charset="utf-8">
<body style="margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
background:#0c0f11;color:#7d8890;font:15px 'Segoe UI',sans-serif">
<div id="m">Starting the trading engine</div>
<script>
let n=0;
(function go(){fetch('http://127.0.0.1:8000/api/status',{mode:'no-cors'})
 .then(()=>location.replace('http://127.0.0.1:8000'))
 .catch(()=>{if(++n>240)document.getElementById('m').textContent=
 'The engine did not start. Close this window and open Polybot again; if it repeats, send the file %LOCALAPPDATA%\\Polybot\\polybot.log';
 else setTimeout(go,250)})})();
</script>"#;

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

    let event_loop = EventLoop::new();
    let window = WindowBuilder::new()
        .with_title(concat!("Polybot ", env!("CARGO_PKG_VERSION")))
        .with_inner_size(LogicalSize::new(1340.0, 920.0))
        .with_min_inner_size(LogicalSize::new(900.0, 600.0))
        .build(&event_loop)
        .expect("window");
    let _webview = WebViewBuilder::new()
        .with_html(LOADING)
        .build(&window)
        .expect("WebView2 runtime is required (preinstalled on Windows 11)");

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        if let Event::WindowEvent { event: WindowEvent::CloseRequested, .. } = event {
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
