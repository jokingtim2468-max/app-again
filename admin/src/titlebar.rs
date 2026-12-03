//! Custom window title bar: the native Windows/macOS bar is turned off
//! (ViewportCommand::Decorations(false)) and this bar is drawn instead.
//! Drag to move, double-click to maximise, buttons for minimise, maximise and close.
//! A grip in the bottom-right corner resizes the window.

use eframe::egui::{self, Align2, Color32, Context, CursorIcon, FontId, Frame, Margin, Pos2, Rect, Sense, Stroke, Ui, Vec2, ViewportCommand};

pub const HEIGHT: f32 = 34.0;

/// Colours for the bar, taken from each app's own theme.
pub struct Style {
    pub bg: Color32,
    pub edge: Color32,
    pub text: Color32,
    pub muted: Color32,
    pub hover: Color32,
    pub close_hover: Color32,
}

/// Draws the bar as the topmost panel. Call before any other top panel.
/// `icon` paints the app mark in the given square.
pub fn show(ctx: &Context, title: &str, style: &Style, icon: impl FnOnce(&Ui, Rect)) {
    egui::TopBottomPanel::top("custom_title_bar")
        .exact_height(HEIGHT)
        .show_separator_line(false)
        .frame(Frame::none().fill(style.bg).inner_margin(Margin::ZERO))
        .show(ctx, |ui| {
            let bar = ui.max_rect();
            ui.painter().hline(bar.x_range(), bar.bottom() - 0.5, Stroke::new(1.0_f32, style.edge));

            // Whole bar is the drag area; buttons placed on top take their own clicks.
            let drag = ui.interact(bar, ui.id().with("title_drag"), Sense::click_and_drag());
            if drag.drag_started_by(egui::PointerButton::Primary) {
                ctx.send_viewport_cmd(ViewportCommand::StartDrag);
            }
            let maximized = ctx.input(|i| i.viewport().maximized.unwrap_or(false));
            if drag.double_clicked() {
                ctx.send_viewport_cmd(ViewportCommand::Maximized(!maximized));
            }

            let icon_rect = Rect::from_center_size(Pos2::new(bar.left() + 20.0, bar.center().y), Vec2::splat(18.0));
            icon(ui, icon_rect);
            ui.painter().text(
                Pos2::new(bar.left() + 36.0, bar.center().y),
                Align2::LEFT_CENTER,
                title,
                FontId::proportional(13.0),
                style.text,
            );

            let w = 46.0;
            let mut x = bar.right() - w;
            if button(ui, Rect::from_min_size(Pos2::new(x, bar.top()), Vec2::new(w, HEIGHT)), Glyph::Close, style).clicked() {
                ctx.send_viewport_cmd(ViewportCommand::Close);
            }
            x -= w;
            let glyph = if maximized { Glyph::Restore } else { Glyph::Maximize };
            if button(ui, Rect::from_min_size(Pos2::new(x, bar.top()), Vec2::new(w, HEIGHT)), glyph, style).clicked() {
                ctx.send_viewport_cmd(ViewportCommand::Maximized(!maximized));
            }
            x -= w;
            if button(ui, Rect::from_min_size(Pos2::new(x, bar.top()), Vec2::new(w, HEIGHT)), Glyph::Minimize, style).clicked() {
                ctx.send_viewport_cmd(ViewportCommand::Minimized(true));
            }
        });
}

/// A small resize grip in the bottom-right corner. Call after all panels.
pub fn resize_grip(ctx: &Context, style: &Style) {
    let screen = ctx.screen_rect();
    let size = 14.0;
    let rect = Rect::from_min_max(screen.max - Vec2::splat(size), screen.max);
    egui::Area::new(egui::Id::new("resize_grip"))
        .fixed_pos(rect.min)
        .order(egui::Order::Foreground)
        .show(ctx, |ui| {
            let r = ui.allocate_rect(Rect::from_min_size(rect.min, rect.size()), Sense::drag());
            let col = if r.hovered() { style.text } else { style.muted };
            for i in 1..=3 {
                let o = i as f32 * 4.0;
                ui.painter().line_segment(
                    [Pos2::new(rect.max.x - o, rect.max.y - 2.0), Pos2::new(rect.max.x - 2.0, rect.max.y - o)],
                    Stroke::new(1.0_f32, col),
                );
            }
            if r.hovered() {
                ctx.set_cursor_icon(CursorIcon::ResizeNwSe);
            }
            if r.drag_started() {
                ctx.send_viewport_cmd(ViewportCommand::BeginResize(egui::viewport::ResizeDirection::SouthEast));
            }
        });
}

#[derive(Clone, Copy)]
enum Glyph {
    Minimize,
    Maximize,
    Restore,
    Close,
}

fn button(ui: &mut Ui, rect: Rect, glyph: Glyph, style: &Style) -> egui::Response {
    let id = ui.id().with(("title_btn", glyph as u8));
    let r = ui.interact(rect, id, Sense::click());
    let p = ui.painter();
    if r.hovered() {
        let fill = if matches!(glyph, Glyph::Close) { style.close_hover } else { style.hover };
        p.rect_filled(rect, 0.0, fill);
    }
    let col = if r.hovered() { Color32::WHITE } else { style.text };
    let c = rect.center();
    let s = Stroke::new(1.0_f32, col);
    match glyph {
        Glyph::Minimize => {
            p.line_segment([Pos2::new(c.x - 5.0, c.y), Pos2::new(c.x + 5.0, c.y)], s);
        }
        Glyph::Maximize => {
            p.rect_stroke(Rect::from_center_size(c, Vec2::splat(10.0)), 0.0, s);
        }
        Glyph::Restore => {
            p.rect_stroke(Rect::from_center_size(c + Vec2::new(-1.5, 1.5), Vec2::splat(8.0)), 0.0, s);
            p.line_segment([Pos2::new(c.x - 3.5, c.y - 5.5), Pos2::new(c.x + 5.5, c.y - 5.5)], s);
            p.line_segment([Pos2::new(c.x + 5.5, c.y - 5.5), Pos2::new(c.x + 5.5, c.y + 3.5)], s);
        }
        Glyph::Close => {
            p.line_segment([c + Vec2::new(-5.0, -5.0), c + Vec2::new(5.0, 5.0)], s);
            p.line_segment([c + Vec2::new(5.0, -5.0), c + Vec2::new(-5.0, 5.0)], s);
        }
    }
    r
}
