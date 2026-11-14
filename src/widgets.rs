//! Overlay widgets: media player, Discord DMs, voice status, clock.
use crate::config::{Config, WidgetCfg};
use crate::discord::{DiscordService, Status};
use crate::media::MediaService;
use crate::skins::{self, ArtCache};
use crate::theme::{self, palette};
use crate::voice::VoiceState;
use eframe::egui::{self, pos2, vec2, Align2, Color32, FontId, RichText, Sense, Stroke, Vec2};

pub const MARGIN: f32 = 12.0;

/// One widget = one native window. Locked: click-through. Edit (Insert): drag anywhere to move,
/// drag the corner grip to resize; the real window rect is saved back to the config.
/// Returns true if the user pressed the widget's "done" button.
#[allow(clippy::too_many_arguments)]
pub fn place(ctx: &egui::Context, id: &str, w: &mut WidgetCfg, spawn: &WidgetCfg, cfg: &Config, edit: bool, clickable: bool, gen: u32, bare: bool, body: impl FnOnce(&mut egui::Ui, Vec2)) -> bool {
    if !w.enabled { return false; }
    let opacity = if id == "discord" { w.opacity.max(0.82) } else { w.opacity };
    let margin = if bare { 0.0 } else { MARGIN };
    let vb = egui::ViewportBuilder::default()
        .with_title(format!("QOL {id}"))
        .with_position(spawn.pos)
        .with_inner_size(Vec2::from(spawn.size) + Vec2::splat(margin * 2.0))
        .with_decorations(false)
        .with_transparent(true)
        .with_always_on_top()
        .with_taskbar(false)
        .with_resizable(true)
        .with_min_inner_size([60.0, 30.0]);
    let mut done = false;
    let mut body = Some(body);
    ctx.show_viewport_immediate(egui::ViewportId::from_hash_of((id, gen)), vb, |ctx, _| {
        ctx.send_viewport_cmd(egui::ViewportCommand::MousePassthrough(!(edit || clickable)));
        egui::CentralPanel::default().frame(egui::Frame::none().inner_margin(margin)).show(ctx, |ui| {
            let full = ui.max_rect().expand(margin);
            if !bare {
                // card drawn 1px inside the window so the border is never clipped by the window edge
                let p = palette(cfg);
                let a = if cfg.glass { opacity * (1.0 - cfg.glass_strength * 0.4) } else { opacity.max(0.95) };
                let card = full.shrink(1.0);
                ui.painter().rect_filled(card, cfg.corner_radius, theme::with_alpha(p.panel, a));
                ui.painter().rect_stroke(card, cfg.corner_radius, Stroke::new(1.5, theme::with_alpha(p.text, 0.30)));
                ui.painter().rect_stroke(card.shrink(1.5), cfg.corner_radius - 1.5, Stroke::new(1.0, theme::with_alpha(p.accent, 0.18)));
            }
            if edit {
                let drag = ui.interact(full, ui.id().with("drag"), egui::Sense::drag());
                if drag.drag_started() { ctx.send_viewport_cmd(egui::ViewportCommand::StartDrag); }
            }
            let size = ui.available_size().max(vec2(40.0, 20.0));
            ui.set_opacity(if bare { opacity.max(0.3) } else { 1.0 });
            if let Some(b) = body.take() { b(ui, size); }
            if edit {
                let p = palette(cfg);
                ctx.debug_painter().rect_stroke(full.shrink(1.0), cfg.corner_radius, Stroke::new(2.0, p.accent));
                let grip = egui::Rect::from_min_size(full.right_bottom() - vec2(18.0, 18.0), vec2(16.0, 16.0));
                let gr = ui.interact(grip, ui.id().with("grip"), egui::Sense::drag());
                for k in 0..3 { let o = 4.0 + k as f32 * 4.0; ctx.debug_painter().line_segment([grip.right_bottom() - vec2(o, 2.0), grip.right_bottom() - vec2(2.0, o)], Stroke::new(1.5, p.accent)); }
                if gr.drag_started() { ctx.send_viewport_cmd(egui::ViewportCommand::BeginResize(egui::ResizeDirection::SouthEast)); }
                let ok = egui::Rect::from_min_size(full.right_top() + vec2(-46.0, 4.0), vec2(42.0, 18.0));
                if ui.put(ok, egui::Button::new(RichText::new("Done").size(11.0))).clicked() { done = true; }
            }
        });
        round_window(ctx, id, cfg.corner_radius, bare);
        if edit {
            if let Some(r) = ctx.input(|i| i.viewport().inner_rect) {
                w.pos = [r.min.x, r.min.y];
                w.size = [(r.width() - margin * 2.0).max(40.0), (r.height() - margin * 2.0).max(20.0)];
            }
        }
    });
    done
}

pub fn media(ui: &mut egui::Ui, size: Vec2, cfg: &Config, scale: f32, svc: &MediaService, art: &mut ArtCache, controls: bool) {
    let np = svc.current();
    skins::draw(ui, size, cfg, scale, np.as_ref(), art, controls.then_some(svc));
}

fn avatar_color(name: &str) -> Color32 {
    let h = name.bytes().fold(2166136261u32, |h, b| (h ^ b as u32).wrapping_mul(16777619));
    let hues = [(88, 101, 242), (235, 69, 158), (87, 242, 135), (254, 231, 92), (237, 66, 69), (52, 152, 219), (155, 89, 182), (230, 126, 34)];
    let (r, g, b) = hues[(h % hues.len() as u32) as usize];
    Color32::from_rgb(r, g, b)
}

pub fn discord(ui: &mut egui::Ui, size: Vec2, cfg: &Config, scale: f32, svc: &DiscordService, voice_state: &mut VoiceState, interactive: bool) {
    let p = palette(cfg);
    let full = egui::Rect::from_min_size(ui.cursor().min, size);
    ui.set_min_size(size);
    ui.set_max_width(size.x);
    // bottom user-panel strip with mute / deafen, like Discord's own
    let strip_h = if cfg.discord_voice { 40.0 * scale } else { 0.0 };
    if cfg.discord_voice {
        let sr = egui::Rect::from_min_max(pos2(full.left(), full.bottom() - strip_h), full.max);
        ui.painter().line_segment([sr.left_top() - vec2(0.0, 6.0 * scale), sr.right_top() - vec2(0.0, 6.0 * scale)], Stroke::new(1.0, theme::with_alpha(p.text, 0.08)));
        let mut child = ui.new_child(egui::UiBuilder::new().max_rect(sr));
        voice(&mut child, sr.size(), cfg, scale, voice_state, interactive);
    }
    let mut ui = ui.new_child(egui::UiBuilder::new().max_rect(egui::Rect::from_min_max(full.min, pos2(full.right(), full.bottom() - strip_h - 10.0 * scale))));
    let ui = &mut ui;
    let blurple = Color32::from_rgb(88, 101, 242);
    let msgs = svc.messages.lock().unwrap().clone();
    ui.horizontal(|ui| {
        ui.label(RichText::new("Direct messages").font(theme::bold(13.0 * scale)).color(p.text));
        if !msgs.is_empty() {
            ui.label(RichText::new(msgs.len().min(cfg.discord_max_messages).to_string()).font(theme::bold(10.0 * scale)).color(Color32::WHITE).background_color(blurple));
        }
    });
    ui.add_space(4.0 * scale);
    let note = |ui: &mut egui::Ui, t: &str| { ui.add(egui::Label::new(RichText::new(t).size(11.5 * scale).color(p.dim)).wrap()); };
    match svc.status.lock().unwrap().clone() {
        Status::Unsupported => return note(ui, "DMs are read from Windows notifications, so this fills on Windows. QOL_DEMO=1 previews it."),
        Status::Denied(_) => return note(ui, "Windows is blocking notification access. Settings > Privacy > Notifications, then allow QOL Overlay."),
        Status::Starting => return note(ui, "Asking Windows for notification access…"),
        Status::Ok => {}
    }
    if msgs.is_empty() { return note(ui, "Inbox is quiet. New DMs land here; server pings stay out."); }
    for m in msgs.iter().take(cfg.discord_max_messages) {
        if ui.available_height() < 30.0 * scale { break; }
        ui.horizontal_top(|ui| {
            let d = 28.0 * scale;
            let (r, _) = ui.allocate_exact_size(Vec2::splat(d), Sense::hover());
            let (label, key) = match &m.group { Some(g) => (crate::discord::initials(g), g.as_str()), None => (m.author.chars().next().map(|c| c.to_uppercase().collect()).unwrap_or_default(), m.author.as_str()) };
            ui.painter().rect_filled(r, d * 0.3, avatar_color(key));
            let fs = match label.chars().count() { 0 | 1 => 13.0, 2 => 11.0, _ => 9.0 } * scale;
            ui.painter().text(r.center(), Align2::CENTER_CENTER, label, theme::bold(fs), Color32::WHITE);
            ui.vertical(|ui| {
                ui.horizontal(|ui| {
                    ui.add(egui::Label::new(RichText::new(m.group.as_deref().unwrap_or(&m.author)).font(theme::bold(12.5 * scale)).color(p.text)).truncate());
                    ui.label(RichText::new(&m.at).font(FontId::monospace(9.5 * scale)).color(p.dim));
                });
                let body = if m.text.is_empty() && m.media_url.is_some() { "sent an image".to_string() } else { m.text.clone() };
                let mut job = egui::text::LayoutJob::default();
                if m.group.is_some() {
                    job.append(&format!("{}: ", m.author), 0.0, egui::TextFormat { font_id: theme::bold(12.0 * scale), color: p.accent, ..Default::default() });
                }
                job.append(&body, 0.0, egui::TextFormat { font_id: FontId::proportional(12.0 * scale), color: theme::with_alpha(p.text, 0.85), ..Default::default() });
                ui.add(egui::Label::new(job).truncate());
                if let Some(url) = &m.media_url { media_preview(ui, svc, url, scale); }
            });
        });
        ui.add_space(6.0 * scale);
    }
}

/// Shrunk image / animated GIF under the message.
fn media_preview(ui: &mut egui::Ui, svc: &DiscordService, url: &str, scale: f32) {
    use crate::discord::Media;
    let id = egui::Id::new(("media", url));
    let cached: Option<Vec<(egui::TextureHandle, f32)>> = ui.ctx().data(|d| d.get_temp(id));
    let frames = match cached {
        Some(f) => f,
        None => {
            let map = svc.media.lock().unwrap();
            match map.get(url) {
                Some(Media::Ready(fr)) => {
                    let t: Vec<_> = fr.iter().enumerate().map(|(i, (ci, dl))| (ui.ctx().load_texture(format!("{url}#{i}"), ci.clone(), egui::TextureOptions::LINEAR), *dl)).collect();
                    ui.ctx().data_mut(|d| d.insert_temp(id, t.clone()));
                    t
                }
                Some(Media::Loading) => { ui.label(RichText::new("Loading image…").size(10.5 * scale).weak()); return; }
                _ => return,
            }
        }
    };
    let total: f32 = frames.iter().map(|f| f.1).sum();
    let idx = if frames.len() > 1 && total > 0.0 {
        let mut t = (ui.ctx().input(|i| i.time) as f32) % total;
        ui.ctx().request_repaint();
        frames.iter().position(|f| { t -= f.1; t < 0.0 }).unwrap_or(0)
    } else { 0 };
    let tex = &frames[idx].0;
    let [w, h] = tex.size();
    let max = vec2((ui.available_width() * 0.75).min(200.0 * scale), 96.0 * scale);
    let k = (max.x / w as f32).min(max.y / h as f32).min(1.0);
    ui.add_space(2.0);
    ui.add(egui::Image::new(tex).fit_to_exact_size(vec2(w as f32, h as f32) * k).rounding(6.0 * scale));
}

pub fn clock(ui: &mut egui::Ui, size: Vec2, cfg: &Config, scale: f32) {
    let p = palette(cfg);
    let (r, _) = ui.allocate_exact_size(size, Sense::hover());
    let now = chrono::Local::now();
    ui.painter().text(r.left_center() - vec2(0.0, 6.0 * scale), Align2::LEFT_CENTER, now.format("%H:%M").to_string(), FontId::monospace(26.0 * scale), p.text);
    let w = ui.fonts(|f| f.layout_no_wrap(now.format("%H:%M").to_string(), FontId::monospace(26.0 * scale), p.text).size().x);
    ui.painter().text(r.left_center() + vec2(w + 3.0, -12.0 * scale), Align2::LEFT_TOP, now.format(":%S").to_string(), FontId::monospace(12.0 * scale), p.accent);
    ui.painter().text(r.left_center() + vec2(0.0, 14.0 * scale), Align2::LEFT_CENTER, now.format("%a %d %b").to_string(), FontId::proportional(11.0 * scale), p.dim);
}

/// Mute / deafen indicator + toggle buttons.
pub fn voice(ui: &mut egui::Ui, size: Vec2, cfg: &Config, scale: f32, v: &mut VoiceState, interactive: bool) {
    let p = palette(cfg);
    let (r, _) = ui.allocate_exact_size(size, Sense::hover());
    let red = Color32::from_rgb(237, 66, 69);
    let bw = (r.width() - 8.0 * scale) / 2.0;
    let mut toggled = None;
    for (i, (label, on, key)) in [("Mic", v.muted || v.deafened, "mute"), ("Deafen", v.deafened, "deaf")].into_iter().enumerate() {
        let br = egui::Rect::from_min_size(pos2(r.left() + i as f32 * (bw + 8.0 * scale), r.top()), vec2(bw, r.height()));
        let resp = ui.interact(br, ui.id().with(key), if interactive { Sense::click() } else { Sense::hover() });
        let fill = if on { theme::with_alpha(red, 0.22) } else { theme::with_alpha(p.text, if resp.hovered() { 0.12 } else { 0.06 }) };
        ui.painter().rect_filled(br, cfg.corner_radius * 0.5, fill);
        ui.painter().rect_stroke(br, cfg.corner_radius * 0.5, Stroke::new(1.0, if on { red } else { theme::with_alpha(p.text, 0.12) }));
        let fg = if on { red } else { p.text };
        let ic = pos2(br.left() + 16.0 * scale, br.center().y);
        draw_glyph(ui, ic, 7.0 * scale, i == 0, fg, on);
        let state = match (i, on) { (0, true) => "Muted", (0, false) => "Live", (_, true) => "Deafened", _ => "On" };
        ui.painter().text(pos2(ic.x + 14.0 * scale, br.center().y - 1.0), Align2::LEFT_BOTTOM, label, FontId::proportional(10.0 * scale), p.dim);
        ui.painter().text(pos2(ic.x + 14.0 * scale, br.center().y + 1.0), Align2::LEFT_TOP, state, theme::bold(12.5 * scale), fg);
        if resp.clicked() { toggled = Some(i); }
    }
    match toggled { Some(0) => v.toggle_mute(), Some(_) => v.toggle_deafen(), None => {} }
}

/// Faceted mic / headphone glyphs (angled plates, no round blobs), slashed when off.
fn draw_glyph(ui: &egui::Ui, c: egui::Pos2, s: f32, mic: bool, col: Color32, slash: bool) {
    let st = Stroke::new(s * 0.28, col);
    let pt = ui.painter();
    if mic {
        pt.add(egui::Shape::convex_polygon(vec![c + vec2(-s * 0.35, -s), c + vec2(s * 0.35, -s), c + vec2(s * 0.45, -s * 0.8), c + vec2(s * 0.45, s * 0.1), c + vec2(s * 0.3, s * 0.3), c + vec2(-s * 0.3, s * 0.3), c + vec2(-s * 0.45, s * 0.1), c + vec2(-s * 0.45, -s * 0.8)], col, Stroke::NONE));
        pt.line_segment([c + vec2(-s * 0.75, -s * 0.1), c + vec2(-s * 0.55, s * 0.5)], st);
        pt.line_segment([c + vec2(-s * 0.55, s * 0.5), c + vec2(s * 0.55, s * 0.5)], st);
        pt.line_segment([c + vec2(s * 0.55, s * 0.5), c + vec2(s * 0.75, -s * 0.1)], st);
        pt.line_segment([c + vec2(0.0, s * 0.5), c + vec2(0.0, s)], st);
    } else {
        pt.line_segment([c + vec2(-s * 0.8, s * 0.2), c + vec2(-s * 0.8, -s * 0.3)], st);
        pt.line_segment([c + vec2(-s * 0.8, -s * 0.3), c + vec2(-s * 0.35, -s * 0.85)], st);
        pt.line_segment([c + vec2(-s * 0.35, -s * 0.85), c + vec2(s * 0.35, -s * 0.85)], st);
        pt.line_segment([c + vec2(s * 0.35, -s * 0.85), c + vec2(s * 0.8, -s * 0.3)], st);
        pt.line_segment([c + vec2(s * 0.8, -s * 0.3), c + vec2(s * 0.8, s * 0.2)], st);
        for x in [-1.0f32, 1.0] { pt.rect_filled(egui::Rect::from_center_size(c + vec2(x * s * 0.75, s * 0.45), vec2(s * 0.45, s * 0.8)), s * 0.1, col); }
    }
    if slash { pt.line_segment([c + vec2(-s, s), c + vec2(s, -s)], Stroke::new(s * 0.3, col)); }
}

/// Clip the native window to a rounded rectangle so corners are round even when the
/// GPU/driver can't make the window background transparent (otherwise the corners show black).
#[cfg(windows)]
fn round_window(ctx: &egui::Context, id: &str, radius: f32, bare: bool) {
    use windows::core::HSTRING;
    use windows::Win32::Foundation::RECT;
    use windows::Win32::Graphics::Gdi::{CreateRoundRectRgn, SetWindowRgn};
    use windows::Win32::UI::WindowsAndMessaging::{FindWindowW, GetClientRect};
    let ppp = ctx.pixels_per_point();
    let key = egui::Id::new(("rgn", id));
    unsafe {
        let Ok(hwnd) = FindWindowW(None, &HSTRING::from(format!("QOL {id}"))) else { return };
        let mut rc = RECT::default();
        if GetClientRect(hwnd, &mut rc).is_err() { return; }
        let (w, h) = (rc.right - rc.left, rc.bottom - rc.top);
        let r = if bare { 0 } else { (radius * 2.0 * ppp) as i32 };
        let sig = (w, h, r);
        if ctx.data(|d| d.get_temp::<(i32, i32, i32)>(key)) == Some(sig) { return; }
        let rgn = CreateRoundRectRgn(0, 0, w + 1, h + 1, r, r);
        SetWindowRgn(hwnd, rgn, true); // the window takes ownership of rgn
        ctx.data_mut(|d| d.insert_temp(key, sig));
    }
}
#[cfg(not(windows))]
fn round_window(_: &egui::Context, _: &str, _: f32, _: bool) {}
