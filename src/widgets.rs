//! Overlay widgets: media player, Discord DMs, clock. Each is a resizable glass card.
use crate::config::{Config, WidgetCfg};
use crate::media::{Cmd, MediaService, NowPlaying};
use crate::theme::{self, palette};
use crate::discord::{DiscordService, Status};
use eframe::egui::{self, Color32, RichText, Vec2};

pub struct ArtCache { key: String, tex: Option<egui::TextureHandle> }
impl Default for ArtCache { fn default() -> Self { Self { key: "\u{0}".into(), tex: None } } }

impl ArtCache {
    fn get(&mut self, ctx: &egui::Context, np: &NowPlaying) -> Option<&egui::TextureHandle> {
        if self.key != np.art_key {
            self.key = np.art_key.clone();
            self.tex = np.art.as_ref().and_then(|b| image::load_from_memory(b).ok()).map(|img| {
                let img = img.thumbnail(256, 256).to_rgba8();
                let ci = egui::ColorImage::from_rgba_unmultiplied([img.width() as usize, img.height() as usize], img.as_raw());
                ctx.load_texture("album-art", ci, egui::TextureOptions::LINEAR)
            });
        }
        self.tex.as_ref()
    }
}

/// Places a widget window. In edit mode it can be dragged / resized and the new rect is saved.
pub fn place(ctx: &egui::Context, id: &str, w: &mut WidgetCfg, cfg: &Config, edit: bool, gen: u32, body: impl FnOnce(&mut egui::Ui)) {
    if !w.enabled { return; }
    // text-heavy widgets get a floor on opacity so messages stay readable over bright games
    let opacity = if id == "discord" { w.opacity.max(0.82) } else { w.opacity };
    let frame = theme::glass_frame(cfg, opacity);
    let resp = egui::Window::new(id)
        .id(egui::Id::new((id, gen)))
        .title_bar(false)
        .frame(frame)
        .default_pos(w.pos)
        .default_size(w.size)
        .min_size([120.0, 40.0])
        .resizable(edit)
        .movable(edit)
        .interactable(edit)
        .show(ctx, |ui| {
            ui.set_min_size(Vec2::from(w.size) - Vec2::splat(20.0));
            body(ui);
        });
    if let (true, Some(r)) = (edit, resp) {
        let rect = r.response.rect;
        w.pos = [rect.min.x, rect.min.y];
        w.size = [rect.width(), rect.height()];
        ctx.debug_painter().rect_stroke(rect.expand(2.0), cfg.corner_radius, egui::Stroke::new(1.5, palette(cfg).accent2));
    }
}

fn fmt(t: f64) -> String { let t = t.max(0.0) as u64; format!("{}:{:02}", t / 60, t % 60) }

pub fn media(ui: &mut egui::Ui, cfg: &Config, scale: f32, media: &MediaService, art: &mut ArtCache, controls: bool) {
    let p = palette(cfg);
    let Some(np) = media.current() else {
        ui.label(RichText::new("Silence for now").font(theme::bold(15.0 * scale)));
        ui.label(RichText::new("Hit play in Spotify, Apple Music or SoundCloud and it shows up here.").size(11.5 * scale).color(p.dim));
        return;
    };
    ui.horizontal(|ui| {
        let side = 72.0 * scale;
        if let Some(tex) = art.get(ui.ctx(), &np) {
            ui.add(egui::Image::new(tex).fit_to_exact_size(Vec2::splat(side)).rounding(cfg.corner_radius * 0.6));
        } else {
            let (r, _) = ui.allocate_exact_size(Vec2::splat(side), egui::Sense::hover());
            ui.painter().rect_filled(r, cfg.corner_radius * 0.6, theme::with_alpha(p.accent, 0.35));
            ui.painter().text(r.center(), egui::Align2::CENTER_CENTER, "♪", egui::FontId::proportional(28.0 * scale), p.text);
        }
        ui.vertical(|ui| {
            ui.label(RichText::new(if np.playing { format!("Playing on {}", np.source) } else { format!("Paused in {}", np.source) }).size(10.5 * scale).color(p.accent));
            ui.add(egui::Label::new(RichText::new(&np.title).font(theme::bold(16.0 * scale))).truncate());
            ui.add(egui::Label::new(RichText::new(&np.artist).size(13.0 * scale).color(p.dim)).truncate());
            if np.duration > 0.0 {
                let frac = (np.position / np.duration).clamp(0.0, 1.0) as f32;
                let (r, _) = ui.allocate_exact_size(egui::vec2(ui.available_width(), 4.0 * scale), egui::Sense::hover());
                ui.painter().rect_filled(r, 2.0, theme::with_alpha(p.text, 0.15));
                let mut f = r; f.set_width(r.width() * frac);
                ui.painter().rect_filled(f, 2.0, p.accent);
                ui.label(RichText::new(format!("{} / {}", fmt(np.position), fmt(np.duration))).size(10.0 * scale).color(p.dim).monospace());
            }
            if controls {
                ui.horizontal(|ui| {
                    if ui.button(RichText::new("⏮").size(14.0 * scale)).clicked() { media.send(Cmd::Prev); }
                    if ui.button(RichText::new(if np.playing { "⏸" } else { "▶" }).size(14.0 * scale)).clicked() { media.send(Cmd::PlayPause); }
                    if ui.button(RichText::new("⏭").size(14.0 * scale)).clicked() { media.send(Cmd::Next); }
                });
            }
        });
    });
}

pub fn discord(ui: &mut egui::Ui, cfg: &Config, scale: f32, svc: &DiscordService) {
    let p = palette(cfg);
    ui.label(RichText::new("Direct messages").font(theme::bold(12.0 * scale)).color(Color32::from_rgb(88, 101, 242)));
    match svc.status.lock().unwrap().clone() {
        Status::Unsupported => { ui.label(RichText::new("DMs come from Windows notifications, so this feed only fills on Windows. Run with QOL_DEMO=1 to preview the layout.").size(12.0 * scale).color(p.dim)); return; }
        Status::Denied(e) => { ui.label(RichText::new(format!("Windows is blocking notification access. Open Settings > Privacy > Notifications and allow QOL Overlay. ({e})")).size(12.0 * scale).color(p.dim)); return; }
        Status::Starting => { ui.label(RichText::new("Asking Windows for notification access…").size(12.0 * scale).color(p.dim)); return; }
        Status::Ok => {}
    }
    let msgs = svc.messages.lock().unwrap().clone();
    if msgs.is_empty() { ui.label(RichText::new("Inbox is quiet. New DMs land here; server pings stay out.").size(12.0 * scale).color(p.dim)); }
    for m in msgs.iter().take(cfg.discord_max_messages) {
        ui.separator();
        ui.horizontal(|ui| {
            ui.label(RichText::new(&m.author).font(theme::bold(13.0 * scale)));
            ui.label(RichText::new(&m.at).size(10.0 * scale).monospace().color(p.dim));
        });
        ui.add(egui::Label::new(RichText::new(&m.text).size(12.0 * scale)).wrap());
    }
}

pub fn clock(ui: &mut egui::Ui, cfg: &Config, scale: f32) {
    let now = chrono::Local::now();
    ui.label(RichText::new(now.format("%H:%M:%S").to_string()).size(26.0 * scale).monospace().color(palette(cfg).text));
}
