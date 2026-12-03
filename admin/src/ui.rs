//! Look and feel. Same palette as the main app (src/ui.rs) with amber as the
//! admin accent, so the two apps are not confused. Every control is painted
//! here (buttons, tabs, inputs, pills, dialogs) rather than using egui's
//! defaults. No emoji, no gradients.
use eframe::egui::{self, Align2, Color32, Context, FontId, Frame, Margin, Painter, Pos2, Rect, Response, RichText, Rounding, Sense, Shape, Stroke, Ui, Vec2};

pub const BG: u32 = 0x11130F;
pub const PANEL: u32 = 0x191C16;
pub const RAISED: u32 = 0x21251D;
pub const EDGE: u32 = 0x2C3227;
pub const HIGHLIGHT: u32 = 0x3A4233;
pub const TEXT: u32 = 0xECEFE6;
pub const MUTED: u32 = 0x8F9886;
pub const LEAF: u32 = 0x7BD389;
pub const AMBER: u32 = 0xE8A93B;
pub const AMBER_HOVER: u32 = 0xF0B651;
pub const AMBER_PRESSED: u32 = 0xC98B2C;
pub const RED: u32 = 0xE5604D;
pub const BUTTON: u32 = 0x252A20;
pub const BUTTON_HOVER: u32 = 0x2F3529;
pub const INPUT: u32 = 0x0D0F0B;
const DISABLED_FILL: u32 = 0x1E211A;
const DISABLED_TEXT: u32 = 0x5A6150;

pub fn hex(v: u32) -> Color32 {
    Color32::from_rgb((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

pub fn muted(text: impl Into<String>) -> RichText {
    RichText::new(text).color(hex(MUTED))
}

pub fn apply_theme(ctx: &Context) {
    let mut v = egui::Visuals::dark();
    v.panel_fill = hex(BG);
    v.window_fill = hex(RAISED);
    v.extreme_bg_color = hex(INPUT);
    v.faint_bg_color = hex(PANEL);
    v.override_text_color = Some(hex(TEXT));
    v.window_rounding = Rounding::same(14.0);
    v.menu_rounding = Rounding::same(8.0);
    v.window_stroke = Stroke::new(1.0_f32, hex(HIGHLIGHT));
    v.selection.bg_fill = Color32::from_rgba_unmultiplied(232, 169, 59, 70);
    v.selection.stroke = Stroke::new(1.0_f32, hex(AMBER));
    for w in [&mut v.widgets.noninteractive, &mut v.widgets.inactive, &mut v.widgets.hovered, &mut v.widgets.active, &mut v.widgets.open] {
        w.rounding = Rounding::same(6.0);
    }
    v.widgets.noninteractive.bg_stroke = Stroke::new(1.0_f32, hex(EDGE));
    v.widgets.inactive.weak_bg_fill = hex(BUTTON);
    v.widgets.inactive.bg_fill = hex(BUTTON);
    v.widgets.hovered.weak_bg_fill = hex(BUTTON_HOVER);
    v.widgets.hovered.bg_fill = hex(BUTTON_HOVER);
    v.widgets.active.weak_bg_fill = hex(EDGE);
    v.widgets.active.bg_fill = hex(EDGE);
    ctx.set_visuals(v);
    ctx.style_mut(|s| {
        s.spacing.item_spacing = Vec2::new(8.0, 8.0);
        s.spacing.button_padding = Vec2::new(12.0, 6.0);
        // Slim, always-visible scrollbars in the palette.
        s.spacing.scroll = egui::style::ScrollStyle::solid();
    });
}

fn logo_texture(ctx: &Context) -> Option<egui::TextureHandle> {
    let id = egui::Id::new("admin_logo_texture");
    if let Some(t) = ctx.data(|d| d.get_temp::<egui::TextureHandle>(id)) {
        return Some(t);
    }
    let img = image::load_from_memory(include_bytes!("../assets/icon-admin.png")).ok()?.to_rgba8();
    let size = [img.width() as usize, img.height() as usize];
    let colour = egui::ColorImage::from_rgba_unmultiplied(size, img.as_raw());
    let tex = ctx.load_texture("admin_logo", colour, egui::TextureOptions::LINEAR);
    ctx.data_mut(|d| d.insert_temp(id, tex.clone()));
    Some(tex)
}

/// The admin logo centred at `centre`. Falls back to a plain hexagon.
pub fn logo(ctx: &Context, p: &Painter, centre: Pos2, side: f32) {
    match logo_texture(ctx) {
        Some(t) => {
            let r = Rect::from_center_size(centre, Vec2::splat(side));
            p.image(t.id(), r, Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)), Color32::WHITE);
        }
        None => {
            let pts: Vec<Pos2> = (0..6)
                .map(|i| {
                    let a = (60.0 * i as f32 - 90.0).to_radians();
                    Pos2::new(centre.x + side * 0.45 * a.cos(), centre.y + side * 0.45 * a.sin())
                })
                .collect();
            p.add(Shape::convex_polygon(pts, hex(AMBER), Stroke::NONE));
        }
    }
}

/// Labelled button painted by hand. Kinds: Primary (amber), Secondary,
/// Danger (clay red), Ghost (text only). Disabled buttons are inert.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Primary,
    Secondary,
    Danger,
    Ghost,
}

pub fn button(ui: &mut Ui, label: &str, kind: Kind, enabled: bool) -> Response {
    let font = FontId::proportional(14.0);
    let text_size = ui.painter().layout_no_wrap(label.to_string(), font.clone(), Color32::WHITE).size();
    let size = Vec2::new(text_size.x + 28.0, text_size.y + 14.0);
    let (rect, resp) = ui.allocate_exact_size(size, if enabled { Sense::click() } else { Sense::hover() });
    let (base, hover, press, text, stroke) = match kind {
        Kind::Primary => (AMBER, AMBER_HOVER, AMBER_PRESSED, BG, AMBER),
        Kind::Secondary => (BUTTON, BUTTON_HOVER, EDGE, TEXT, EDGE),
        Kind::Danger => (RED, 0xF07A68, 0xC9503F, BG, RED),
        Kind::Ghost => (PANEL, BUTTON, EDGE, MUTED, PANEL),
    };
    let (fill, fg, edge) = if !enabled {
        (if kind == Kind::Ghost { PANEL } else { DISABLED_FILL }, DISABLED_TEXT, if kind == Kind::Ghost { PANEL } else { EDGE })
    } else if resp.is_pointer_button_down_on() {
        (press, text, stroke)
    } else if resp.hovered() {
        (hover, if kind == Kind::Ghost { TEXT } else { text }, stroke)
    } else {
        (base, text, stroke)
    };
    let p = ui.painter();
    p.rect(rect, Rounding::same(8.0), hex(fill), Stroke::new(1.0_f32, hex(edge)));
    if resp.has_focus() {
        p.rect_stroke(rect.expand(2.0), Rounding::same(10.0), Stroke::new(1.5_f32, hex(AMBER)));
    }
    p.text(rect.center(), Align2::CENTER_CENTER, label, font, hex(fg));
    if enabled {
        resp.on_hover_cursor(egui::CursorIcon::PointingHand)
    } else {
        resp
    }
}

/// Top-level tab. The active one gets an amber underline.
pub fn tab(ui: &mut Ui, label: &str, active: bool) -> Response {
    let font = FontId::proportional(14.0);
    let galley = ui.painter().layout_no_wrap(label.to_string(), font.clone(), Color32::WHITE);
    let size = Vec2::new(galley.size().x + 22.0, 34.0);
    let (rect, resp) = ui.allocate_exact_size(size, Sense::click());
    let color = if active {
        TEXT
    } else if resp.hovered() {
        TEXT
    } else {
        MUTED
    };
    let p = ui.painter();
    p.text(rect.center() - Vec2::new(0.0, 2.0), Align2::CENTER_CENTER, label, font, hex(color));
    if active {
        let line = Rect::from_min_max(Pos2::new(rect.left() + 8.0, rect.bottom() - 2.0), Pos2::new(rect.right() - 8.0, rect.bottom()));
        p.rect_filled(line, Rounding::same(1.0), hex(AMBER));
    }
    resp.on_hover_cursor(egui::CursorIcon::PointingHand)
}

/// Small rounded label, tinted with its colour.
pub fn pill(ui: &mut Ui, text: &str, colour: u32) {
    let font = FontId::proportional(12.0);
    let galley = ui.painter().layout_no_wrap(text.to_string(), font.clone(), hex(colour));
    let size = galley.size() + Vec2::new(14.0, 6.0);
    let (rect, _) = ui.allocate_exact_size(size, Sense::hover());
    let p = ui.painter();
    p.rect_filled(rect, Rounding::same(10.0), Color32::from_rgba_unmultiplied((colour >> 16) as u8, (colour >> 8) as u8, colour as u8, 38));
    p.text(rect.center(), Align2::CENTER_CENTER, text, font, hex(colour));
}

/// Single-line text input with a custom frame. Returns the inner widget's response.
pub fn text_input(ui: &mut Ui, text: &mut String, hint: &str, password: bool, mono: bool, width: f32) -> Response {
    let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 38.0), Sense::hover());
    ui.painter().rect_filled(rect, Rounding::same(8.0), hex(INPUT));
    // Centre one line of text vertically in the 38 px box.
    let inner = Rect::from_min_size(Pos2::new(rect.left() + 12.0, rect.center().y - 10.0), Vec2::new(rect.width() - 24.0, 20.0));
    let font = if mono { FontId::monospace(15.0) } else { FontId::proportional(15.0) };
    let resp = ui
        .allocate_new_ui(egui::UiBuilder::new().max_rect(inner), |ui| {
            ui.add(
                egui::TextEdit::singleline(text)
                    .frame(false)
                    .password(password)
                    .font(font)
                    .hint_text(RichText::new(hint).color(hex(MUTED)))
                    .desired_width(inner.width())
                    .margin(Margin::ZERO),
            )
        })
        .inner;
    let edge = if resp.has_focus() { AMBER } else { EDGE };
    ui.painter().rect_stroke(rect, Rounding::same(8.0), Stroke::new(1.0_f32, hex(edge)));
    resp
}

/// Surface for grouped content.
pub fn card(ui: &mut Ui, add: impl FnOnce(&mut Ui)) {
    Frame::none()
        .fill(hex(PANEL))
        .stroke(Stroke::new(1.0_f32, hex(EDGE)))
        .rounding(Rounding::same(12.0))
        .inner_margin(Margin::same(16.0))
        .show(ui, add);
}

pub fn banner(ui: &mut Ui, colour: u32, text: &str) {
    Frame::none()
        .fill(Color32::from_rgba_unmultiplied((colour >> 16) as u8, (colour >> 8) as u8, colour as u8, 30))
        .stroke(Stroke::new(1.0_f32, hex(colour)))
        .rounding(Rounding::same(8.0))
        .inner_margin(Margin::symmetric(12.0, 8.0))
        .show(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.label(RichText::new(text).color(hex(TEXT)));
        });
}

/// Dimmed backdrop plus a centred box. Clicks outside the box are absorbed.
pub fn modal(ctx: &Context, id: &str, width: f32, add: impl FnOnce(&mut Ui)) {
    let screen = ctx.screen_rect();
    egui::Area::new(egui::Id::new((id, "scrim"))).order(egui::Order::Foreground).fixed_pos(screen.min).show(ctx, |ui| {
        let (rect, _) = ui.allocate_exact_size(screen.size(), Sense::click_and_drag());
        ui.painter().rect_filled(rect, 0.0, Color32::from_black_alpha(150));
    });
    egui::Area::new(egui::Id::new((id, "box"))).order(egui::Order::Tooltip).anchor(Align2::CENTER_CENTER, Vec2::ZERO).show(ctx, |ui| {
        Frame::none()
            .fill(hex(RAISED))
            .stroke(Stroke::new(1.0_f32, hex(HIGHLIGHT)))
            .rounding(Rounding::same(14.0))
            .inner_margin(Margin::same(20.0))
            .show(ui, |ui| {
                ui.set_width(width);
                add(ui);
            });
    });
}

/// Sets the system clipboard.
pub fn copy(ui: &Ui, text: impl Into<String>) {
    let text = text.into();
    ui.output_mut(|o| o.copied_text = text);
}

/// Loading screen: logo, progress bar under it, stage text, version.
pub fn draw_boot(ctx: &Context, stage: usize, stages: &[&str], frac: f32, version: &str) {
    egui::CentralPanel::default().frame(Frame::none().fill(hex(BG))).show(ctx, |ui| {
        let rect = ui.max_rect();
        let p = ui.painter();
        let cx = rect.center().x;
        logo(ctx, p, Pos2::new(cx, rect.top() + 74.0), 96.0);
        let bar = Rect::from_center_size(Pos2::new(cx, rect.top() + 146.0), Vec2::new(280.0, 6.0));
        p.rect_filled(bar, Rounding::same(3.0), hex(EDGE));
        let filled = Rect::from_min_size(bar.min, Vec2::new(bar.width() * frac.clamp(0.0, 1.0), bar.height()));
        p.rect_filled(filled, Rounding::same(3.0), hex(AMBER));
        p.text(Pos2::new(cx, rect.top() + 172.0), Align2::CENTER_CENTER, stages[stage.min(stages.len() - 1)], FontId::proportional(14.0), hex(MUTED));
        p.text(Pos2::new(rect.left() + 12.0, rect.bottom() - 10.0), Align2::LEFT_BOTTOM, "Greenhouse Admin", FontId::proportional(12.0), hex(MUTED));
        p.text(Pos2::new(rect.right() - 12.0, rect.bottom() - 10.0), Align2::RIGHT_BOTTOM, format!("v{version}"), FontId::proportional(12.0), hex(MUTED));
    });
}

/// Colours for the custom title bar (see titlebar.rs).
pub fn title_style() -> crate::titlebar::Style {
    crate::titlebar::Style {
        bg: hex(PANEL),
        edge: hex(EDGE),
        text: hex(TEXT),
        muted: hex(MUTED),
        hover: hex(BUTTON_HOVER),
        close_hover: hex(0xC42B1C),
    }
}
