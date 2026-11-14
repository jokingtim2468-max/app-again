//! Theme palettes + "liquid glass" styling.
use crate::config::{Config, ThemeKind};
use eframe::egui::{self, Color32, Rounding, Stroke};

#[derive(Clone, Copy)]
pub struct Palette {
    pub bg: Color32,
    pub panel: Color32,
    pub text: Color32,
    pub dim: Color32,
    pub accent: Color32,
    pub accent2: Color32,
    pub dark: bool,
}

pub fn palette(cfg: &Config) -> Palette {
    let mut p = match cfg.theme {
        ThemeKind::Neverlose => Palette { bg: rgb(6, 9, 18), panel: rgb(12, 17, 32), text: rgb(226, 233, 248), dim: rgb(120, 135, 165), accent: rgb(48, 140, 255), accent2: rgb(150, 95, 255), dark: true },
        ThemeKind::Dark => Palette { bg: rgb(18, 18, 20), panel: rgb(30, 30, 34), text: rgb(230, 230, 232), dim: rgb(140, 140, 148), accent: rgb(0, 200, 160), accent2: rgb(0, 170, 220), dark: true },
        ThemeKind::Light => Palette { bg: rgb(244, 244, 248), panel: rgb(255, 255, 255), text: rgb(20, 20, 28), dim: rgb(110, 110, 125), accent: rgb(70, 100, 255), accent2: rgb(130, 90, 255), dark: false },
        ThemeKind::Amoled => Palette { bg: rgb(0, 0, 0), panel: rgb(8, 8, 8), text: rgb(240, 240, 240), dim: rgb(120, 120, 120), accent: rgb(255, 180, 40), accent2: rgb(255, 120, 40), dark: true },
        ThemeKind::Monochrome => Palette { bg: rgb(0, 0, 0), panel: rgb(14, 14, 14), text: rgb(255, 255, 255), dim: rgb(150, 150, 150), accent: rgb(255, 255, 255), accent2: rgb(180, 180, 180), dark: true },
    };
    if let Some([r, g, b]) = cfg.accent_override { p.accent = rgb(r, g, b); }
    p
}

fn rgb(r: u8, g: u8, b: u8) -> Color32 { Color32::from_rgb(r, g, b) }

pub fn with_alpha(c: Color32, a: f32) -> Color32 {
    Color32::from_rgba_unmultiplied(c.r(), c.g(), c.b(), (a.clamp(0.0, 1.0) * 255.0) as u8)
}

pub fn apply(ctx: &egui::Context, cfg: &Config) {
    let p = palette(cfg);
    let mut v = if p.dark { egui::Visuals::dark() } else { egui::Visuals::light() };
    let glass_a = if cfg.glass { 1.0 - cfg.glass_strength * 0.55 } else { 1.0 };
    v.panel_fill = with_alpha(p.bg, glass_a);
    v.window_fill = with_alpha(p.panel, glass_a);
    v.extreme_bg_color = with_alpha(p.bg, 0.9);
    v.override_text_color = Some(p.text);
    v.selection.bg_fill = with_alpha(p.accent, 0.55);
    v.selection.stroke = Stroke::new(1.0, p.accent);
    v.hyperlink_color = p.accent2;
    let r = Rounding::same(cfg.corner_radius * 0.5);
    for w in [&mut v.widgets.inactive, &mut v.widgets.hovered, &mut v.widgets.active, &mut v.widgets.open] {
        w.rounding = r;
    }
    v.widgets.inactive.weak_bg_fill = with_alpha(p.panel, 0.8);
    v.widgets.inactive.bg_fill = with_alpha(p.accent, 0.25);
    v.widgets.hovered.weak_bg_fill = with_alpha(p.accent, 0.35);
    v.widgets.hovered.bg_stroke = Stroke::new(1.0, p.accent);
    v.widgets.active.weak_bg_fill = with_alpha(p.accent, 0.6);
    v.widgets.noninteractive.bg_stroke = Stroke::new(1.0, with_alpha(p.text, 0.08));
    v.window_rounding = Rounding::same(cfg.corner_radius);
    v.window_stroke = Stroke::new(1.0, with_alpha(p.text, 0.12));
    // physical press/hover: controls swell slightly instead of a flat colour swap
    v.widgets.hovered.expansion = 1.5;
    v.widgets.active.expansion = -0.5;
    ctx.set_visuals(v);
    ctx.set_pixels_per_point(cfg.ui_scale.clamp(0.6, 2.5) * ctx.native_pixels_per_point().unwrap_or(1.0));
}

#[derive(Clone, Copy)]
pub enum Elevation { Inline, Floating }

pub const BOLD: &str = "bold";

/// Space Grotesk for UI, JetBrains Mono for numbers/time/logs.
pub fn install_fonts(ctx: &egui::Context) {
    let mut f = egui::FontDefinitions::default();
    f.font_data.insert("sg".into(), egui::FontData::from_static(include_bytes!("../assets/fonts/SpaceGrotesk_500Medium.ttf")));
    f.font_data.insert("sgb".into(), egui::FontData::from_static(include_bytes!("../assets/fonts/SpaceGrotesk_700Bold.ttf")));
    f.font_data.insert("jbm".into(), egui::FontData::from_static(include_bytes!("../assets/fonts/JetBrainsMono_500Medium.ttf")));
    f.families.get_mut(&egui::FontFamily::Proportional).unwrap().insert(0, "sg".into());
    f.families.get_mut(&egui::FontFamily::Monospace).unwrap().insert(0, "jbm".into());
    let mut bold = vec!["sgb".to_string()];
    bold.extend(f.families[&egui::FontFamily::Proportional].iter().skip(1).cloned());
    f.families.insert(egui::FontFamily::Name(BOLD.into()), bold);
    ctx.set_fonts(f);
}

pub fn bold(size: f32) -> egui::FontId { egui::FontId::new(size, egui::FontFamily::Name(BOLD.into())) }

/// Subtle grain tile (acrylic-style) so big flat surfaces don't look sterile.
pub fn grain_texture(ctx: &egui::Context) -> egui::TextureHandle {
    let n = 128usize;
    let mut seed: u32 = 0x9E3779B9;
    let px: Vec<Color32> = (0..n * n).map(|_| {
        seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
        let v = (seed & 0xFF) as u8;
        Color32::from_rgba_unmultiplied(v, v, v, 3)
    }).collect();
    ctx.load_texture("grain", egui::ColorImage { size: [n, n], pixels: px }, egui::TextureOptions { wrap_mode: egui::TextureWrapMode::Repeat, ..egui::TextureOptions::NEAREST })
}

pub fn paint_grain(ui: &egui::Ui, rect: egui::Rect, tex: &egui::TextureHandle) {
    let uv = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(rect.width() / 128.0, rect.height() / 128.0));
    ui.painter().image(tex.id(), rect, uv, Color32::WHITE);
}

/// Glass card. Floating = HUD widget over the game (strong lift, full radius);
/// Inline = card inside the menu (lighter shadow, tighter radius).
pub fn glass_frame(cfg: &Config, opacity: f32) -> egui::Frame { glass_frame_at(cfg, opacity, Elevation::Floating) }

pub fn glass_frame_at(cfg: &Config, opacity: f32, el: Elevation) -> egui::Frame {
    let p = palette(cfg);
    let a = if cfg.glass { opacity * (1.0 - cfg.glass_strength * 0.4) } else { opacity.max(0.95) };
    egui::Frame::none()
        .fill(with_alpha(p.panel, a))
        .rounding(Rounding::same(match el { Elevation::Floating => cfg.corner_radius, Elevation::Inline => cfg.corner_radius * 0.6 }))
        .stroke(Stroke::new(1.0, match el { Elevation::Floating => with_alpha(p.text, 0.16), Elevation::Inline => with_alpha(p.text, 0.08) }))
        .inner_margin(egui::Margin::same(12.0))
        .shadow(match el {
            Elevation::Floating => egui::epaint::Shadow { offset: egui::vec2(0.0, 10.0), blur: 32.0, spread: 0.0, color: Color32::from_black_alpha(90) },
            Elevation::Inline => egui::epaint::Shadow { offset: egui::vec2(0.0, 2.0), blur: 8.0, spread: 0.0, color: Color32::from_black_alpha(35) },
        })
}

pub fn sheen(ui: &egui::Ui, rect: egui::Rect, cfg: &Config) {
    if !cfg.glass { return; }
    let h = rect.height() * 0.45;
    let top = egui::Rect::from_min_size(rect.min, egui::vec2(rect.width(), h));
    ui.painter().rect_filled(top, Rounding { nw: cfg.corner_radius, ne: cfg.corner_radius, sw: 0.0, se: 0.0 }, Color32::from_white_alpha((14.0 * cfg.glass_strength) as u8));
}
