//! Overlay widgets: media player, Discord DMs, voice status, clock.
use crate::config::{Config, WidgetCfg};
use crate::discord::{DiscordService, Status};
use crate::media::MediaService;
use crate::skins::{self, ArtCache};
use crate::theme::{self, palette};
use crate::voice::VoiceState;
use eframe::egui::{self, pos2, vec2, Align2, Color32, FontId, RichText, Sense, Stroke, Vec2};

pub const MARGIN: f32 = 12.0;

/// Places a widget window. Locked: fixed size, click-through. Edit: drag + resize, rect saved back.
pub fn place(ctx: &egui::Context, id: &str, w: &mut WidgetCfg, cfg: &Config, edit: bool, gen: u32, bare: bool, body: impl FnOnce(&mut egui::Ui, Vec2)) {
    if !w.enabled { return; }
    let opacity = if id == "discord" { w.opacity.max(0.82) } else { w.opacity };
    let margin = if bare { 0.0 } else { MARGIN };
    let frame = if bare { egui::Frame::none() } else { theme::glass_frame(cfg, opacity).inner_margin(margin) };
    let mut win = egui::Window::new(id).id(egui::Id::new((id, gen, edit))).title_bar(false).frame(frame)
        .default_pos(w.pos).movable(edit).interactable(true).collapsible(false);
    win = if edit { win.default_size(w.size).resizable(true).min_size([60.0, 30.0]) } else { win.fixed_size(w.size).resizable(false) };
    let resp = win.show(ctx, |ui| {
        let size = if edit { ui.available_size().max(vec2(40.0, 24.0)) } else { Vec2::from(w.size) };
        ui.set_opacity(if bare { opacity.max(0.3) } else { 1.0 });
        body(ui, size);
    });
    if let (true, Some(r)) = (edit, resp) {
        let rect = r.response.rect;
        w.pos = [rect.min.x, rect.min.y];
        w.size = [rect.width() - margin * 2.0, rect.height() - margin * 2.0];
        ctx.debug_painter().rect_stroke(rect.expand(3.0), cfg.corner_radius + 3.0, Stroke::new(1.5, theme::with_alpha(palette(cfg).accent, 0.9)));
    }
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

pub fn discord(ui: &mut egui::Ui, size: Vec2, cfg: &Config, scale: f32, svc: &DiscordService) {
    let p = palette(cfg);
    ui.set_min_size(size);
    ui.set_max_width(size.x);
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
            let d = 26.0 * scale;
            let (r, _) = ui.allocate_exact_size(Vec2::splat(d), Sense::hover());
            ui.painter().rect_filled(r, d * 0.3, avatar_color(&m.author));
            let init: String = m.author.chars().next().map(|c| c.to_uppercase().collect()).unwrap_or_default();
            ui.painter().text(r.center(), Align2::CENTER_CENTER, init, theme::bold(13.0 * scale), Color32::WHITE);
            ui.vertical(|ui| {
                ui.horizontal(|ui| {
                    ui.label(RichText::new(&m.author).font(theme::bold(12.5 * scale)).color(p.text));
                    ui.label(RichText::new(&m.at).font(FontId::monospace(9.5 * scale)).color(p.dim));
                });
                ui.add(egui::Label::new(RichText::new(&m.text).size(12.0 * scale).color(theme::with_alpha(p.text, 0.85))).truncate());
            });
        });
        ui.add_space(6.0 * scale);
    }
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
    for (i, (label, on, key)) in [("Mic", v.muted || v.deafened, "mute"), ("Sound", v.deafened, "deaf")].into_iter().enumerate() {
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
