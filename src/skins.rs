//! Media player looks ("skins"). Each one paints into a fixed rect with egui's painter.
use crate::config::{Config, MediaSkin};
use crate::media::{Cmd, MediaService, NowPlaying};
use crate::theme::{self, palette};
use eframe::egui::{self, pos2, vec2, Align2, Color32, FontId, Pos2, Rect, Sense, Stroke, Ui, Vec2};
use std::f32::consts::TAU;

pub struct ArtCache {
    key: String,
    tex: Option<egui::TextureHandle>,
    pub tint: Option<Color32>,
    spin: f32,
    last: f64,
}
impl Default for ArtCache { fn default() -> Self { Self { key: "\u{0}".into(), tex: None, tint: None, spin: 0.0, last: 0.0 } } }

impl ArtCache {
    pub fn get(&mut self, ctx: &egui::Context, np: &NowPlaying) -> Option<egui::TextureHandle> {
        if self.key != np.art_key {
            self.key = np.art_key.clone();
            self.tint = None;
            self.tex = np.art.as_ref().and_then(|b| image::load_from_memory(b).ok()).map(|img| {
                let img = img.thumbnail(256, 256).to_rgba8();
                let (mut r, mut g, mut b, n) = (0u64, 0u64, 0u64, (img.width() * img.height()).max(1) as u64);
                for p in img.pixels() { r += p[0] as u64; g += p[1] as u64; b += p[2] as u64; }
                self.tint = Some(Color32::from_rgb((r / n) as u8, (g / n) as u8, (b / n) as u8));
                let ci = egui::ColorImage::from_rgba_unmultiplied([img.width() as usize, img.height() as usize], img.as_raw());
                ctx.load_texture("album-art", ci, egui::TextureOptions::LINEAR)
            });
        }
        self.tex.clone()
    }
    fn spin(&mut self, ctx: &egui::Context, playing: bool) -> f32 {
        let now = ctx.input(|i| i.time);
        let dt = (now - self.last).clamp(0.0, 0.1) as f32;
        self.last = now;
        if playing { self.spin = (self.spin + dt * TAU / 1.8) % TAU; ctx.request_repaint(); }
        self.spin
    }
}

pub fn sample() -> NowPlaying {
    NowPlaying { title: "Midnight Static".into(), artist: "Neon Harbor".into(), album: "Low Light".into(), source: "Spotify".into(), playing: true, position: 74.0, duration: 211.0, art: None, art_key: String::new() }
}

fn brand(src: &str, fallback: Color32) -> Color32 {
    match src {
        "Spotify" => Color32::from_rgb(30, 215, 96),
        "Apple Music" => Color32::from_rgb(250, 45, 72),
        "SoundCloud" => Color32::from_rgb(255, 85, 0),
        _ => fallback,
    }
}

fn fmt(t: f64) -> String { let t = t.max(0.0) as u64; format!("{}:{:02}", t / 60, t % 60) }
fn frac(np: &NowPlaying) -> f32 { if np.duration > 0.0 { (np.position / np.duration).clamp(0.0, 1.0) as f32 } else { 0.0 } }

/// Text clipped to a width with an ellipsis.
fn text_fit(ui: &Ui, pos: Pos2, anchor: Align2, s: &str, font: FontId, color: Color32, max_w: f32) {
    let mut s = s.to_string();
    let p = ui.painter();
    let width = |s: &str| ui.fonts(|f| f.layout_no_wrap(s.to_string(), font.clone(), color).size().x);
    if width(&s) > max_w {
        while !s.is_empty() && width(&format!("{s}…")) > max_w { s.pop(); }
        s.push('…');
    }
    p.text(pos, anchor, s, font, color);
}

/// Round icon button painted at `c`. Returns true when clicked.
fn icon_btn(ui: &mut Ui, id: &str, c: Pos2, r: f32, glyph: &str, fg: Color32, ring: Option<Color32>, enabled: bool) -> bool {
    let rect = Rect::from_center_size(c, Vec2::splat(r * 2.0));
    let resp = ui.interact(rect, ui.id().with(id), if enabled { Sense::click() } else { Sense::hover() });
    let hover = enabled && resp.hovered();
    let rr = if resp.is_pointer_button_down_on() { r * 0.92 } else if hover { r * 1.06 } else { r };
    if let Some(bg) = ring { ui.painter().circle_filled(c, rr, bg); }
    if hover { ui.painter().circle_filled(c, rr, theme::with_alpha(fg, 0.12)); }
    ui.painter().text(c, Align2::CENTER_CENTER, glyph, FontId::proportional(r * 1.05), fg);
    enabled && resp.clicked()
}

fn progress(ui: &Ui, r: Rect, f: f32, track: Color32, fill: Color32, knob: bool) {
    let p = ui.painter();
    p.rect_filled(r, r.height() / 2.0, track);
    let mut fr = r; fr.set_width((r.width() * f).max(r.height()));
    p.rect_filled(fr, r.height() / 2.0, fill);
    if knob { p.circle_filled(pos2(fr.right(), r.center().y), r.height() * 1.6, fill); }
}

fn art_or_placeholder(ui: &Ui, rect: Rect, tex: &Option<egui::TextureHandle>, rounding: f32, accent: Color32, fg: Color32) {
    match tex {
        Some(t) => { egui::Image::new(t).rounding(rounding).paint_at(ui, rect); }
        None => {
            ui.painter().rect_filled(rect, rounding, theme::with_alpha(accent, 0.28));
            // faceted note glyph: two angled plates instead of a round blob
            let c = rect.center(); let s = rect.width() * 0.18;
            ui.painter().add(egui::Shape::convex_polygon(vec![c + vec2(-s, s * 0.6), c + vec2(-s * 0.2, s * 0.2), c + vec2(0.2 * s, s), c + vec2(-s * 0.6, s * 1.4)], theme::with_alpha(fg, 0.85), Stroke::NONE));
            ui.painter().line_segment([c + vec2(0.1 * s, s * 0.6), c + vec2(0.1 * s, -s * 1.3)], Stroke::new(s * 0.28, theme::with_alpha(fg, 0.85)));
            ui.painter().line_segment([c + vec2(0.1 * s, -s * 1.3), c + vec2(s, -s * 0.9)], Stroke::new(s * 0.28, theme::with_alpha(fg, 0.85)));
        }
    }
}

/// Entry point. `np` None = nothing playing.
pub fn draw(ui: &mut Ui, size: Vec2, cfg: &Config, scale: f32, np: Option<&NowPlaying>, art: &mut ArtCache, media: Option<&MediaService>) {
    let (rect, _) = ui.allocate_exact_size(size, Sense::hover());
    let skin = cfg.media_skin;
    let Some(np) = np else { return empty(ui, rect, cfg, scale, skin) };
    let tex = art.get(ui.ctx(), np);
    let cmd = match skin {
        MediaSkin::Basic => basic(ui, rect, cfg, scale, np, &tex, art.tint, media.is_some()),
        MediaSkin::RetroPod => retro(ui, rect, scale, np, &tex, media.is_some()),
        MediaSkin::Vinyl => { let a = art.spin(ui.ctx(), np.playing); vinyl(ui, rect, cfg, scale, np, &tex, a, media.is_some()) }
        MediaSkin::Compact => compact(ui, rect, cfg, scale, np, &tex, media.is_some()),
    };
    if let (Some(c), Some(m)) = (cmd, media) { m.send(c); }
}

fn empty(ui: &Ui, rect: Rect, cfg: &Config, scale: f32, skin: MediaSkin) {
    let p = palette(cfg);
    if skin == MediaSkin::RetroPod { return retro_empty(ui, rect, scale); }
    let x = rect.left() + 4.0;
    ui.painter().text(pos2(x, rect.top() + 4.0), Align2::LEFT_TOP, "Silence for now", theme::bold(15.0 * scale), p.text);
    text_fit(ui, pos2(x, rect.top() + 26.0 * scale), Align2::LEFT_TOP, "Press play in Spotify, Apple Music or SoundCloud", FontId::proportional(11.5 * scale), p.dim, rect.width() - 8.0);
}

#[allow(clippy::too_many_arguments)]
fn basic(ui: &mut Ui, rect: Rect, cfg: &Config, s: f32, np: &NowPlaying, tex: &Option<egui::TextureHandle>, tint: Option<Color32>, ctl: bool) -> Option<Cmd> {
    let p = palette(cfg);
    let b = brand(&np.source, p.accent);
    // album-colour wash on the left edge so each song tints the card a little differently
    if let Some(t) = tint {
        let mut m = egui::Mesh::default();
        let r = rect;
        let (c0, c1) = (theme::with_alpha(t, 0.30), Color32::TRANSPARENT);
        let i = m.vertices.len() as u32;
        m.colored_vertex(r.left_top(), c0); m.colored_vertex(pos2(r.center().x, r.top()), c1);
        m.colored_vertex(pos2(r.center().x, r.bottom()), c1); m.colored_vertex(r.left_bottom(), c0);
        m.add_triangle(i, i + 1, i + 2); m.add_triangle(i, i + 2, i + 3);
        ui.painter().add(m);
    }
    let side = rect.height().min(rect.width() * 0.38);
    let art_r = Rect::from_min_size(rect.min, Vec2::splat(side));
    art_or_placeholder(ui, art_r, tex, cfg.corner_radius * 0.55, b, p.text);
    let x = art_r.right() + 12.0 * s;
    let w = rect.right() - x;
    let mut y = rect.top() + 1.0;
    // source chip
    let chip_txt = if np.playing { np.source.clone() } else { format!("{} (paused)", np.source) };
    let gal = ui.fonts(|f| f.layout_no_wrap(chip_txt.clone(), FontId::proportional(10.0 * s), b));
    let chip = Rect::from_min_size(pos2(x, y), gal.size() + vec2(14.0 * s, 4.0 * s));
    ui.painter().rect_filled(chip, chip.height() / 2.0, theme::with_alpha(b, 0.16));
    ui.painter().circle_filled(pos2(chip.left() + 5.0 * s, chip.center().y), 2.4 * s, b);
    ui.painter().galley(pos2(chip.left() + 10.0 * s, chip.top() + 2.0 * s), gal, b);
    y = chip.bottom() + 5.0 * s;
    text_fit(ui, pos2(x, y), Align2::LEFT_TOP, &np.title, theme::bold(17.0 * s), p.text, w);
    y += 21.0 * s;
    text_fit(ui, pos2(x, y), Align2::LEFT_TOP, &np.artist, FontId::proportional(13.0 * s), p.dim, w);
    let room_for_controls = rect.height() >= 108.0 * s;
    let bar_y = if room_for_controls { rect.bottom() - 40.0 * s } else { rect.bottom() - 16.0 * s };
    if np.duration > 0.0 {
        progress(ui, Rect::from_min_size(pos2(x, bar_y), vec2(w, 3.0 * s)), frac(np), theme::with_alpha(p.text, 0.14), b, true);
        let tf = FontId::monospace(10.0 * s);
        ui.painter().text(pos2(x, bar_y + 7.0 * s), Align2::LEFT_TOP, fmt(np.position), tf.clone(), p.dim);
        ui.painter().text(pos2(rect.right(), bar_y + 7.0 * s), Align2::RIGHT_TOP, format!("-{}", fmt(np.duration - np.position)), tf, p.dim);
    }
    let mut out = None;
    if room_for_controls {
        let cy = rect.bottom() - 12.0 * s;
        let cx = x + w / 2.0;
        if icon_btn(ui, "prev", pos2(cx - 34.0 * s, cy), 11.0 * s, "⏮", p.text, None, ctl) { out = Some(Cmd::Prev); }
        if icon_btn(ui, "pp", pos2(cx, cy), 13.0 * s, if np.playing { "⏸" } else { "▶" }, p.bg, Some(p.text), ctl) { out = Some(Cmd::PlayPause); }
        if icon_btn(ui, "next", pos2(cx + 34.0 * s, cy), 11.0 * s, "⏭", p.text, None, ctl) { out = Some(Cmd::Next); }
    }
    out
}

// ---------- Retro Pod: white click-wheel player ----------
const POD_BODY: Color32 = Color32::from_rgb(238, 238, 241);
const POD_EDGE: Color32 = Color32::from_rgb(196, 198, 204);
const LCD: Color32 = Color32::from_rgb(200, 214, 222);
const LCD_INK: Color32 = Color32::from_rgb(28, 36, 44);

fn pod_body(ui: &Ui, rect: Rect) -> (Rect, Rect, Pos2, f32) {
    let h = rect.height().min(rect.width() / 0.62);
    let w = h * 0.62;
    let body = Rect::from_center_size(rect.center(), vec2(w, h));
    let p = ui.painter();
    p.rect_filled(body.translate(vec2(0.0, 3.0)), w * 0.1, Color32::from_black_alpha(70));
    p.rect_filled(body, w * 0.1, POD_EDGE);
    p.rect_filled(body.shrink(1.5), w * 0.095, POD_BODY);
    // top sheen plate
    let sheen = Rect::from_min_size(body.min + vec2(3.0, 3.0), vec2(w - 6.0, h * 0.18));
    p.rect_filled(sheen, w * 0.09, Color32::from_white_alpha(60));
    let screen = Rect::from_min_size(body.min + vec2(w * 0.09, h * 0.07), vec2(w * 0.82, h * 0.42));
    p.rect_filled(screen.expand(2.5), 5.0, Color32::from_rgb(60, 62, 66));
    p.rect_filled(screen, 3.0, LCD);
    let wheel_c = pos2(body.center().x, screen.bottom() + (body.bottom() - screen.bottom()) * 0.5);
    let wheel_r = (w * 0.36).min((body.bottom() - screen.bottom()) * 0.42);
    (body, screen, wheel_c, wheel_r)
}

fn retro_empty(ui: &Ui, rect: Rect, s: f32) {
    let (_, screen, c, r) = pod_body(ui, rect);
    ui.painter().text(screen.center(), Align2::CENTER_CENTER, "No song", theme::bold(12.0 * s), LCD_INK);
    wheel(ui, c, r);
}

fn wheel(ui: &Ui, c: Pos2, r: f32) {
    let p = ui.painter();
    p.circle_filled(c, r, Color32::from_rgb(250, 250, 252));
    p.circle_stroke(c, r, Stroke::new(1.0, POD_EDGE));
    p.circle_filled(c, r * 0.36, Color32::from_rgb(232, 232, 236));
    p.circle_stroke(c, r * 0.36, Stroke::new(1.0, POD_EDGE));
    let ink = Color32::from_rgb(150, 152, 158);
    let f = FontId::proportional(r * 0.2);
    p.text(c + vec2(0.0, -r * 0.7), Align2::CENTER_CENTER, "MENU", theme::bold(r * 0.16), ink);
    p.text(c + vec2(r * 0.7, 0.0), Align2::CENTER_CENTER, "⏭", f.clone(), ink);
    p.text(c + vec2(-r * 0.7, 0.0), Align2::CENTER_CENTER, "⏮", f.clone(), ink);
    p.text(c + vec2(0.0, r * 0.7), Align2::CENTER_CENTER, "▶", f, ink);
}

fn retro(ui: &mut Ui, rect: Rect, s: f32, np: &NowPlaying, tex: &Option<egui::TextureHandle>, ctl: bool) -> Option<Cmd> {
    let (_, sc, c, r) = pod_body(ui, rect);
    let p = ui.painter().clone();
    // header bar
    let head = Rect::from_min_size(sc.min, vec2(sc.width(), sc.height() * 0.16));
    p.rect_filled(head, 3.0, Color32::from_rgb(178, 194, 204));
    let hf = theme::bold((head.height() * 0.6).min(11.0 * s));
    p.text(head.left_center() + vec2(5.0, 0.0), Align2::LEFT_CENTER, if np.playing { "▶" } else { "⏸" }, hf.clone(), LCD_INK);
    p.text(head.center(), Align2::CENTER_CENTER, "Now Playing", hf, LCD_INK);
    let bat = Rect::from_min_size(head.right_center() + vec2(-18.0, -3.0), vec2(12.0, 6.0));
    p.rect_stroke(bat, 1.0, Stroke::new(1.0, LCD_INK));
    p.rect_filled(bat.shrink(1.5), 0.0, LCD_INK);
    // body: art + lines
    let pad = sc.width() * 0.05;
    let art_side = (sc.height() * 0.42).min(sc.width() * 0.34);
    let art = Rect::from_min_size(pos2(sc.left() + pad, head.bottom() + pad), Vec2::splat(art_side));
    art_or_placeholder(ui, art, tex, 2.0, LCD_INK, LCD);
    let tx = art.right() + pad;
    let tw = sc.right() - pad - tx;
    let fs = (sc.height() * 0.085).min(13.0 * s);
    text_fit(ui, pos2(tx, art.top()), Align2::LEFT_TOP, &np.title, theme::bold(fs), LCD_INK, tw);
    text_fit(ui, pos2(tx, art.top() + fs * 1.3), Align2::LEFT_TOP, &np.artist, FontId::proportional(fs * 0.9), LCD_INK, tw);
    text_fit(ui, pos2(tx, art.top() + fs * 2.5), Align2::LEFT_TOP, &np.album, FontId::proportional(fs * 0.85), Color32::from_rgb(70, 82, 92), tw);
    // progress: segmented LCD bar with a diamond playhead
    let by = sc.bottom() - sc.height() * 0.2;
    let bar = Rect::from_min_size(pos2(sc.left() + pad, by), vec2(sc.width() - pad * 2.0, sc.height() * 0.05));
    p.rect_stroke(bar, 0.0, Stroke::new(1.0, LCD_INK));
    let f = frac(np);
    let mut fill = bar.shrink(1.5); fill.set_width(fill.width() * f);
    p.rect_filled(fill, 0.0, LCD_INK);
    let d = pos2(bar.left() + bar.width() * f, bar.center().y); let k = bar.height() * 0.9;
    p.add(egui::Shape::convex_polygon(vec![d + vec2(0.0, -k), d + vec2(k, 0.0), d + vec2(0.0, k), d + vec2(-k, 0.0)], LCD_INK, Stroke::NONE));
    let tf = FontId::monospace(fs * 0.8);
    p.text(pos2(bar.left(), bar.bottom() + 3.0), Align2::LEFT_TOP, fmt(np.position), tf.clone(), LCD_INK);
    p.text(pos2(bar.right(), bar.bottom() + 3.0), Align2::RIGHT_TOP, format!("-{}", fmt(np.duration - np.position)), tf, LCD_INK);
    wheel(ui, c, r);
    if !ctl { return None; }
    // click zones on the wheel
    let resp = ui.interact(Rect::from_center_size(c, Vec2::splat(r * 2.0)), ui.id().with("wheel"), Sense::click());
    if let (true, Some(pos)) = (resp.clicked(), resp.interact_pointer_pos()) {
        let v = pos - c;
        if v.length() < r * 0.36 || v.y > v.x.abs() { return Some(Cmd::PlayPause); }
        if v.x > v.y.abs() { return Some(Cmd::Next); }
        if -v.x > v.y.abs() { return Some(Cmd::Prev); }
    }
    None
}

// ---------- Vinyl ----------
#[allow(clippy::too_many_arguments)]
fn vinyl(ui: &mut Ui, rect: Rect, cfg: &Config, s: f32, np: &NowPlaying, tex: &Option<egui::TextureHandle>, angle: f32, ctl: bool) -> Option<Cmd> {
    let p = palette(cfg);
    let d = rect.height().min(rect.width() * 0.45);
    let c = pos2(rect.left() + d / 2.0, rect.center().y);
    let r = d / 2.0;
    let pt = ui.painter().clone();
    pt.circle_filled(c + vec2(0.0, 2.0), r, Color32::from_black_alpha(80));
    pt.circle_filled(c, r, Color32::from_rgb(14, 14, 16));
    for i in 0..9 { pt.circle_stroke(c, r * (0.48 + i as f32 * 0.058), Stroke::new(0.6, Color32::from_white_alpha(10 + (i % 3) as u8 * 6))); }
    // light streak that rotates with the record so it reads as spinning
    for k in [0.0, std::f32::consts::PI] {
        let a = angle + k;
        let dir = vec2(a.cos(), a.sin());
        pt.line_segment([c + dir * r * 0.5, c + dir * r * 0.95], Stroke::new(r * 0.08, Color32::from_white_alpha(9)));
    }
    let lr = r * 0.42;
    match tex {
        Some(t) => {
            // textured triangle fan: circular, rotating label with the album art
            let mut m = egui::Mesh::with_texture(t.id());
            m.colored_vertex(c, Color32::WHITE);
            m.vertices[0].uv = pos2(0.5, 0.5);
            let n = 40;
            for i in 0..=n {
                let a = i as f32 / n as f32 * TAU;
                let mut v = egui::epaint::Vertex { pos: c + vec2(a.cos(), a.sin()) * lr, uv: pos2(0.5 + 0.5 * (a - angle).cos(), 0.5 + 0.5 * (a - angle).sin()), color: Color32::WHITE };
                v.uv = pos2(v.uv.x, v.uv.y);
                m.vertices.push(v);
                if i > 0 { m.add_triangle(0, i, i + 1); }
            }
            pt.add(m);
        }
        None => {
            let b = brand(&np.source, p.accent);
            pt.circle_filled(c, lr, b);
            let dir = vec2(angle.cos(), angle.sin());
            pt.line_segment([c - dir * lr * 0.8, c + dir * lr * 0.8], Stroke::new(lr * 0.12, Color32::from_black_alpha(50)));
        }
    }
    pt.circle_filled(c, r * 0.04, Color32::from_rgb(200, 200, 205));
    // tonearm: angled plates, lifts off when paused
    let pivot = pos2(c.x + r * 0.95, rect.top() + r * 0.12);
    let tip = if np.playing { c + vec2(r * 0.55, -r * 0.1) } else { c + vec2(r * 1.0, -r * 0.4) };
    pt.line_segment([pivot, tip], Stroke::new(r * 0.05, Color32::from_rgb(190, 192, 198)));
    pt.rect_filled(Rect::from_center_size(tip, Vec2::splat(r * 0.12)), 1.0, Color32::from_rgb(160, 162, 168));
    pt.rect_filled(Rect::from_center_size(pivot, Vec2::splat(r * 0.16)), 2.0, Color32::from_rgb(120, 122, 128));
    // text column
    let x = rect.left() + d + 14.0 * s;
    let w = rect.right() - x;
    let b = brand(&np.source, p.accent);
    pt.text(pos2(x, rect.top() + 2.0), Align2::LEFT_TOP, if np.playing { format!("Spinning on {}", np.source) } else { "Needle up".into() }, FontId::proportional(10.0 * s), b);
    text_fit(ui, pos2(x, rect.top() + 18.0 * s), Align2::LEFT_TOP, &np.title, theme::bold(17.0 * s), p.text, w);
    text_fit(ui, pos2(x, rect.top() + 40.0 * s), Align2::LEFT_TOP, &np.artist, FontId::proportional(13.0 * s), p.dim, w);
    if np.duration > 0.0 {
        let by = rect.top() + 64.0 * s;
        progress(ui, Rect::from_min_size(pos2(x, by), vec2(w, 3.0 * s)), frac(np), theme::with_alpha(p.text, 0.14), b, false);
        pt.text(pos2(x, by + 7.0 * s), Align2::LEFT_TOP, format!("{} / {}", fmt(np.position), fmt(np.duration)), FontId::monospace(10.0 * s), p.dim);
    }
    let mut out = None;
    if rect.height() >= 110.0 * s {
        let cy = rect.bottom() - 13.0 * s;
        if icon_btn(ui, "vprev", pos2(x + 11.0 * s, cy), 11.0 * s, "⏮", p.text, None, ctl) { out = Some(Cmd::Prev); }
        if icon_btn(ui, "vpp", pos2(x + 44.0 * s, cy), 13.0 * s, if np.playing { "⏸" } else { "▶" }, p.bg, Some(p.text), ctl) { out = Some(Cmd::PlayPause); }
        if icon_btn(ui, "vnext", pos2(x + 77.0 * s, cy), 11.0 * s, "⏭", p.text, None, ctl) { out = Some(Cmd::Next); }
    }
    out
}

// ---------- Compact pill ----------
fn compact(ui: &mut Ui, rect: Rect, cfg: &Config, s: f32, np: &NowPlaying, tex: &Option<egui::TextureHandle>, ctl: bool) -> Option<Cmd> {
    let p = palette(cfg);
    let b = brand(&np.source, p.accent);
    let h = rect.height().min(44.0 * s);
    let row = Rect::from_min_size(pos2(rect.left(), rect.center().y - h / 2.0), vec2(rect.width(), h));
    let art = Rect::from_min_size(row.min, Vec2::splat(h));
    art_or_placeholder(ui, art, tex, h * 0.25, b, p.text);
    // live equalizer
    let t = ui.ctx().input(|i| i.time) as f32;
    let show_btns = rect.width() >= 230.0 * s;
    let btn_w = if show_btns { 84.0 * s } else { 0.0 };
    let eq_x = row.right() - 18.0 * s - btn_w;
    for i in 0..4 {
        let amp = crate::media::level::bar(i, np.playing).map(|v| 0.12 + 0.88 * v)
            .unwrap_or(if np.playing { 0.35 + 0.65 * ((t * (5.0 + i as f32 * 1.7)).sin() * 0.5 + 0.5) } else { 0.2 });
        let bh = h * 0.5 * amp;
        let bx = eq_x + i as f32 * 4.5 * s;
        ui.painter().rect_filled(Rect::from_min_max(pos2(bx, row.center().y + h * 0.25 - bh), pos2(bx + 3.0 * s, row.center().y + h * 0.25)), 1.0, b);
    }
    if np.playing { ui.ctx().request_repaint(); }
    let x = art.right() + 10.0 * s;
    let w = eq_x - x - 10.0 * s;
    text_fit(ui, pos2(x, row.center().y - 1.0), Align2::LEFT_BOTTOM, &np.title, theme::bold(14.0 * s), p.text, w);
    text_fit(ui, pos2(x, row.center().y + 1.0), Align2::LEFT_TOP, &np.artist, FontId::proportional(11.5 * s), p.dim, w);
    if np.duration > 0.0 {
        progress(ui, Rect::from_min_size(pos2(x, row.bottom() - 2.0), vec2(row.right() - x - btn_w, 2.0)), frac(np), theme::with_alpha(p.text, 0.1), b, false);
    }
    let mut out = None;
    if show_btns {
        let cy = row.center().y;
        let bx = row.right() - btn_w / 2.0;
        if icon_btn(ui, "cprev", pos2(bx - 28.0 * s, cy), 10.0 * s, "⏮", p.text, None, ctl) { out = Some(Cmd::Prev); }
        if icon_btn(ui, "cpp", pos2(bx, cy), 12.0 * s, if np.playing { "⏸" } else { "▶" }, p.bg, Some(p.text), ctl) { out = Some(Cmd::PlayPause); }
        if icon_btn(ui, "cnext", pos2(bx + 28.0 * s, cy), 10.0 * s, "⏭", p.text, None, ctl) { out = Some(Cmd::Next); }
    }
    out
}
