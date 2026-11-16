#![cfg_attr(not(windows), allow(dead_code, unused_imports))]
//! System tray icon (Windows): left-click or "Show Strecher" brings the window back,
//! "Quit" really exits. The window is hidden/shown with Win32 directly, because eframe
//! stops running frames for a hidden window.
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering};
use std::sync::Arc;

pub struct Tray {
    #[cfg(windows)]
    _icon: tray_icon::TrayIcon,
    hwnd: Arc<AtomicIsize>,
    pub quitting: Arc<AtomicBool>,
}

#[cfg(windows)]
#[link(name = "user32")]
extern "system" {
    fn ShowWindow(hwnd: isize, cmd: i32) -> i32;
    fn SetForegroundWindow(hwnd: isize) -> i32;
}

impl Tray {
    #[cfg(windows)]
    pub fn create(cc: &eframe::CreationContext<'_>) -> Option<Tray> {
        use raw_window_handle::{HasWindowHandle, RawWindowHandle};
        use tray_icon::menu::{Menu, MenuEvent, MenuItem};
        use tray_icon::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};

        let hwnd = match cc.window_handle().ok()?.as_raw() {
            RawWindowHandle::Win32(h) => h.hwnd.get(),
            _ => return None,
        };
        let hwnd = Arc::new(AtomicIsize::new(hwnd));
        let quitting = Arc::new(AtomicBool::new(false));

        let img = image::load_from_memory(include_bytes!("../assets/icon.png")).ok()?.to_rgba8();
        let img = image::imageops::resize(&img, 32, 32, image::imageops::FilterType::Lanczos3);
        let icon = tray_icon::Icon::from_rgba(img.into_raw(), 32, 32).ok()?;

        let show = MenuItem::new("Show Strecher", true, None);
        let quit = MenuItem::new("Quit", true, None);
        let menu = Menu::new();
        menu.append(&show).ok()?;
        menu.append(&quit).ok()?;
        let built = TrayIconBuilder::new().with_tooltip("Strecher").with_icon(icon).with_menu(Box::new(menu)).build();
        let tray_icon = match built {
            Ok(t) => t,
            Err(e) => {
                crate::lerror!("Tray icon failed: {e}");
                return None;
            }
        };

        let (show_id, quit_id) = (show.id().clone(), quit.id().clone());
        let ctx = cc.egui_ctx.clone();
        let (h, q) = (Arc::clone(&hwnd), Arc::clone(&quitting));
        MenuEvent::set_event_handler(Some(move |e: MenuEvent| {
            if e.id == show_id {
                show_window(h.load(Ordering::Relaxed));
                ctx.request_repaint();
            } else if e.id == quit_id {
                q.store(true, Ordering::Relaxed);
                show_window(h.load(Ordering::Relaxed)); // eframe must run a frame to close cleanly
                ctx.send_viewport_cmd(eframe::egui::ViewportCommand::Close);
                ctx.request_repaint();
            }
        }));
        let ctx2 = cc.egui_ctx.clone();
        let h2 = Arc::clone(&hwnd);
        TrayIconEvent::set_event_handler(Some(move |e: TrayIconEvent| {
            if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = e {
                show_window(h2.load(Ordering::Relaxed));
                ctx2.request_repaint();
            }
        }));
        Some(Tray { _icon: tray_icon, hwnd, quitting })
    }

    #[cfg(not(windows))]
    pub fn create(_cc: &eframe::CreationContext<'_>) -> Option<Tray> {
        None
    }

    pub fn hide(&self) {
        #[cfg(windows)]
        unsafe {
            ShowWindow(self.hwnd.load(Ordering::Relaxed), 0); // SW_HIDE
        }
        crate::linfo!("Hidden to the tray; Strecher keeps running");
    }
}

#[cfg(windows)]
fn show_window(hwnd: isize) {
    unsafe {
        ShowWindow(hwnd, 5); // SW_SHOW
        ShowWindow(hwnd, 9); // SW_RESTORE (if minimized)
        SetForegroundWindow(hwnd);
    }
}
