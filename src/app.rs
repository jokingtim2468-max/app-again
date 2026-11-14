//! App state machine: Loading screen -> Menu -> (Menu + Overlay viewport).
use crate::config::{Config, ThemeKind};
use crate::discord::DiscordService;
use crate::media::MediaService;
use crate::theme::{self, palette};
use crate::updater::{self, UpdateState};
use crate::skins::{self, ArtCache};
use crate::widgets;
use crate::config::MediaSkin;
use eframe::egui::{self, Color32, RichText, ViewportCommand};
use std::sync::{Arc, Mutex};
use std::time::Instant;

#[derive(PartialEq, Clone, Copy)]
enum Tab { Home, Widgets, Media, Discord, Themes, Settings, Logs }

enum Phase { Loading, Menu }

pub struct App {
    cfg: Config,
    phase: Phase,
    started: Instant,
    tab: Tab,
    logo: egui::TextureHandle,
    update: Arc<Mutex<UpdateState>>,
    media: Option<MediaService>,
    discord: Option<DiscordService>,
    art: ArtCache,
    overlay_open: bool,
    edit_mode: bool,
    layout_gen: u32,
    log_file: std::path::PathBuf,
    menu_entered: Option<Instant>,
    spawn: Option<(u32, Config)>,
}

impl App {
    pub fn new(cc: &eframe::CreationContext, log_file: std::path::PathBuf) -> Self {
        let mut cfg = Config::load();
        cfg.voice_state = Default::default(); // every launch starts unmuted + undeafened
        apply_window_glass(cc, &cfg);
        theme::install_fonts(&cc.egui_ctx);
        crate::hotkey::start();
        theme::apply(&cc.egui_ctx, &cfg);
        let img = image::load_from_memory(include_bytes!("../assets/icon.png")).expect("logo").to_rgba8();
        let logo = cc.egui_ctx.load_texture("logo", egui::ColorImage::from_rgba_unmultiplied([img.width() as usize, img.height() as usize], img.as_raw()), egui::TextureOptions::LINEAR);
        let update = Arc::new(Mutex::new(UpdateState::Checking));
        if cfg.auto_update { updater::spawn(update.clone()); } else { *update.lock().unwrap() = UpdateState::UpToDate; }
        Self { cfg, phase: Phase::Loading, started: Instant::now(), tab: Tab::Home, logo, update, media: None, discord: None, art: ArtCache::default(), overlay_open: false, edit_mode: false, layout_gen: 0, log_file, menu_entered: None, spawn: None }
    }

    fn loading(&mut self, ctx: &egui::Context) {
        let p = palette(&self.cfg);
        let t = self.started.elapsed().as_secs_f32();
        // init steps happen while the bar fills
        if t > 0.3 && self.media.is_none() { self.media = Some(MediaService::start(self.cfg.sources.clone())); }
        if t > 0.6 && self.discord.is_none() { self.discord = Some(DiscordService::start()); }
        let up = self.update.lock().unwrap().clone();
        let (status, upd_done, upd_frac) = match &up {
            UpdateState::Checking => ("Checking for updates…".to_string(), false, 0.0),
            UpdateState::UpToDate => ("Up to date".into(), true, 1.0),
            UpdateState::Failed(_) => ("Offline — skipping update".into(), true, 1.0),
            // a found update keeps building in the background; don't hold the app hostage
            UpdateState::Working { step, progress } => (format!("Update found: {step}…"), true, *progress),
            UpdateState::Installing(v) => (format!("Installing v{v}…"), true, 1.0),
        };
        let init = (t / 1.4).min(1.0);
        let frac = init * 0.6 + upd_frac * 0.4;
        let label = if init < 0.3 { "Loading config…".to_string() } else if init < 0.6 { "Starting media service…".into() } else if init < 1.0 { "Connecting Discord feed…".into() } else { status };
        egui::CentralPanel::default().frame(egui::Frame::none().fill(theme::with_alpha(p.bg, 0.92)).rounding(14.0)).show(ctx, |ui| {
            let r = ui.max_rect();
            let c = r.center();
            ui.painter().image(self.logo.id(), egui::Rect::from_center_size(c - egui::vec2(0.0, 50.0), egui::vec2(140.0, 140.0)), egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)), Color32::WHITE);
            ui.painter().text(c + egui::vec2(0.0, 40.0), egui::Align2::CENTER_CENTER, "QOL Overlay", theme::bold(24.0), p.text);
            let bar = egui::Rect::from_center_size(c + egui::vec2(0.0, 80.0), egui::vec2(320.0, 8.0));
            ui.painter().rect_filled(bar, 4.0, theme::with_alpha(p.text, 0.12));
            let mut fill = bar; fill.set_width(bar.width() * frac);
            ui.painter().rect_filled(fill, 4.0, p.accent);
            ui.painter().text(c + egui::vec2(0.0, 104.0), egui::Align2::CENTER_CENTER, label, egui::FontId::proportional(13.0), p.dim);
            ui.painter().text(r.right_bottom() - egui::vec2(12.0, 12.0), egui::Align2::RIGHT_BOTTOM, format!("v{}", env!("CARGO_PKG_VERSION")), egui::FontId::monospace(11.0), p.dim);
        });
        if init >= 1.0 && upd_done {
            log::info!("loading finished");
            self.phase = Phase::Menu;
            self.menu_entered = Some(Instant::now());
            if self.cfg.launch_overlay_on_start { self.overlay_open = true; }
        }
        ctx.request_repaint();
    }

    fn title_bar(&mut self, ctx: &egui::Context) {
        let p = palette(&self.cfg);
        egui::TopBottomPanel::top("title").frame(egui::Frame::none().fill(theme::with_alpha(p.panel, 0.7)).inner_margin(8.0)).show(ctx, |ui| {
            let resp = ui.interact(ui.max_rect(), egui::Id::new("drag"), egui::Sense::click_and_drag());
            if resp.drag_started() { ctx.send_viewport_cmd(ViewportCommand::StartDrag); }
            if resp.double_clicked() { let m = ctx.input(|i| i.viewport().maximized.unwrap_or(false)); ctx.send_viewport_cmd(ViewportCommand::Maximized(!m)); }
            ui.horizontal(|ui| {
                ui.add(egui::Image::new(&self.logo).fit_to_exact_size(egui::vec2(20.0, 20.0)));
                ui.label(RichText::new("QOL Overlay").font(theme::bold(14.0)).color(p.text));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("X").clicked() { ctx.send_viewport_cmd(ViewportCommand::Close); }
                    if ui.button("□").clicked() { let m = ctx.input(|i| i.viewport().maximized.unwrap_or(false)); ctx.send_viewport_cmd(ViewportCommand::Maximized(!m)); }
                    if ui.button("—").clicked() { ctx.send_viewport_cmd(ViewportCommand::Minimized(true)); }
                });
            });
        });
        // resize grip (window is undecorated)
        egui::Area::new("grip".into()).anchor(egui::Align2::RIGHT_BOTTOM, [0.0, 0.0]).show(ctx, |ui| {
            let (r, resp) = ui.allocate_exact_size(egui::vec2(16.0, 16.0), egui::Sense::drag());
            ui.painter().line_segment([r.right_top(), r.left_bottom()], (1.0, p.dim));
            if resp.drag_started() { ctx.send_viewport_cmd(ViewportCommand::BeginResize(egui::ResizeDirection::SouthEast)); }
        });
    }

    fn menu(&mut self, ctx: &egui::Context) {
        self.title_bar(ctx);
        let p = palette(&self.cfg);
        egui::SidePanel::left("nav").exact_width(170.0).frame(egui::Frame::none().fill(theme::with_alpha(p.panel, 0.55)).inner_margin(10.0)).show(ctx, |ui| {
            for (t, n) in [(Tab::Home, "Home"), (Tab::Widgets, "Widgets"), (Tab::Media, "Media Player"), (Tab::Discord, "Discord"), (Tab::Themes, "Themes"), (Tab::Settings, "Settings"), (Tab::Logs, "Logs")] {
                let sel = self.tab == t;
                let (r, resp) = ui.allocate_exact_size(egui::vec2(150.0, 34.0), egui::Sense::click());
                let hov = resp.hovered();
                if sel || hov { ui.painter().rect_filled(r, 7.0, theme::with_alpha(p.accent, if sel { 0.16 } else { 0.07 })); }
                if sel { ui.painter().rect_filled(egui::Rect::from_min_size(r.min + egui::vec2(0.0, 8.0), egui::vec2(3.0, 18.0)), 2.0, p.accent); }
                ui.painter().text(r.left_center() + egui::vec2(14.0, 0.0), egui::Align2::LEFT_CENTER, n, if sel { theme::bold(14.0) } else { egui::FontId::proportional(14.0) }, if sel || hov { p.text } else { p.dim });
                if resp.clicked() { self.tab = t; }
                ui.add_space(2.0);
            }
            ui.with_layout(egui::Layout::bottom_up(egui::Align::LEFT), |ui| {
                ui.label(RichText::new(format!("v{}", env!("CARGO_PKG_VERSION"))).color(p.dim).monospace());
            });
        });
        let before = self.cfg.clone_json();
        // the one motion moment: menu content rises in after the loading screen
        let t = self.menu_entered.map(|s| (s.elapsed().as_secs_f32() / 0.45).min(1.0)).unwrap_or(1.0);
        let ease = 1.0 - (1.0 - t).powi(3);
        if t < 1.0 { ctx.request_repaint(); }
        egui::CentralPanel::default().frame(egui::Frame::none().fill(theme::with_alpha(p.bg, if self.cfg.glass { 0.55 } else { 1.0 })).inner_margin(18.0)).show(ctx, |ui| {
            ui.multiply_opacity(ease);
            ui.add_space((1.0 - ease) * 24.0);
            egui::ScrollArea::vertical().show(ui, |ui| egui::Frame::none().inner_margin(egui::Margin { left: 3.0, right: 6.0, top: 3.0, bottom: 10.0 }).show(ui, |ui| match self.tab {
                Tab::Home => self.tab_home(ui),
                Tab::Widgets => self.tab_widgets(ui),
                Tab::Media => self.tab_media(ui),
                Tab::Discord => self.tab_discord(ui),
                Tab::Themes => self.tab_themes(ui),
                Tab::Settings => self.tab_settings(ui),
                Tab::Logs => self.tab_logs(ui),
            }));
        });
        if before != self.cfg.clone_json() {
            theme::apply(ctx, &self.cfg);
            if let Some(m) = &self.media { *m.sources.lock().unwrap() = self.cfg.sources.clone(); }
            self.cfg.save();
        }
    }

    fn heading(ui: &mut egui::Ui, t: &str, p: theme::Palette) { ui.label(RichText::new(t).font(theme::bold(24.0)).color(p.text)); ui.add_space(8.0); }

    fn tab_home(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Overlay", p);
        ui.label(RichText::new("Draws your widgets on top of the game. Switch the game to Borderless or Windowed fullscreen first; exclusive fullscreen hides every overlay, Discord's included.").color(p.dim));
        ui.add_space(12.0);
        let txt = if self.overlay_open { "■  Close Overlay" } else { "▶  Launch Overlay" };
        if ui.add(egui::Button::new(RichText::new(txt).font(theme::bold(18.0))).fill(theme::with_alpha(p.accent, 0.8)).min_size(egui::vec2(240.0, 48.0))).clicked() {
            self.overlay_open = !self.overlay_open;
            log::info!("overlay {}", if self.overlay_open { "opened" } else { "closed" });
        }
        ui.add_space(8.0);
        if self.overlay_open {
            let t = if self.edit_mode { "✔  Lock widgets (click-through)" } else { "✥  Edit layout (move / resize)" };
            if ui.button(RichText::new(t).size(15.0)).clicked() { self.edit_mode = !self.edit_mode; }
            ui.label(RichText::new(if cfg!(windows) { "In-game, press Insert to grab widgets, then Insert again to make them click-through" } else { "Toggle edit mode here" }).color(p.dim));
        }
        ui.checkbox(&mut self.cfg.launch_overlay_on_start, "Open overlay automatically on launch");
        ui.checkbox(&mut self.cfg.clickable_widgets, "Media buttons and mute / deafen clickable during play")
            .on_hover_text("Off = every widget is click-through until you press Insert");
    }

    fn widget_editor(ui: &mut egui::Ui, name: &str, w: &mut crate::config::WidgetCfg) {
        egui::CollapsingHeader::new(RichText::new(name).size(15.0).strong()).default_open(true).show(ui, |ui| {
            ui.checkbox(&mut w.enabled, "Enabled");
            ui.add(egui::Slider::new(&mut w.scale, 0.5..=2.5).text("Content scale"));
            ui.add(egui::Slider::new(&mut w.opacity, 0.1..=1.0).text("Opacity"));
            ui.horizontal(|ui| {
                ui.add(egui::DragValue::new(&mut w.size[0]).range(120.0..=1600.0).prefix("W "));
                ui.add(egui::DragValue::new(&mut w.size[1]).range(40.0..=1200.0).prefix("H "));
                ui.add(egui::DragValue::new(&mut w.pos[0]).prefix("X "));
                ui.add(egui::DragValue::new(&mut w.pos[1]).prefix("Y "));
            });
        });
    }

    fn tab_widgets(&mut self, ui: &mut egui::Ui) {
        Self::heading(ui, "Widgets", palette(&self.cfg));
        Self::widget_editor(ui, "Media Player", &mut self.cfg.media);
        Self::widget_editor(ui, "Discord DMs", &mut self.cfg.discord);
        Self::widget_editor(ui, "Clock", &mut self.cfg.clock);
        ui.add_space(8.0);
        if ui.button("Apply size / position to overlay").clicked() { self.layout_gen += 1; }
        if ui.button("Reset layout").clicked() {
            let d = Config::default();
            self.cfg.media = d.media; self.cfg.discord = d.discord; self.cfg.clock = d.clock;
            self.cfg.media.size = self.cfg.media_skin.default_size();
            self.layout_gen += 1;
        }
    }

    fn tab_media(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Media Player", p);
        ui.label(RichText::new("Shows music only. A YouTube video or Twitch stream playing in another tab won't replace your song.").color(p.dim));
        let s = &mut self.cfg.sources;
        ui.checkbox(&mut s.spotify, "Spotify");
        ui.checkbox(&mut s.apple_music, "Apple Music / iTunes");
        ui.checkbox(&mut s.soundcloud_browser, "SoundCloud (desktop or browser tab)");
        ui.checkbox(&mut s.other_players, "Other music players (Tidal, Deezer, YT Music, Amazon Music, foobar2000, AIMP, VLC)");
        ui.add_space(8.0);
        ui.add(egui::Slider::new(&mut self.cfg.eq_sensitivity, 0.1..=1.0).text("Equalizer sensitivity").show_value(false))
            .on_hover_text("How hard the bars react to the music. Left = calm, right = jumpy.");
        ui.add_space(14.0);
        ui.label(RichText::new("Look").font(theme::bold(17.0)));
        ui.label(RichText::new("Pick how the player appears in-game. Click a card to use it.").color(p.dim));
        ui.add_space(6.0);
        let live = self.media.as_ref().and_then(|m| m.current());
        let shown = live.clone().unwrap_or_else(skins::sample);
        ui.horizontal_wrapped(|ui| {
            for skin in MediaSkin::ALL {
                let mut c = self.cfg.clone(); c.media_skin = skin;
                let sz = skin.default_size();
                let k = (150.0 / sz[1]).min(260.0 / sz[0]).min(1.0);
                let card = egui::vec2(272.0, 196.0);
                let (r, resp) = ui.allocate_exact_size(card, egui::Sense::click());
                let sel = self.cfg.media_skin == skin;
                ui.painter().rect_filled(r, 10.0, theme::with_alpha(p.panel, 0.85));
                ui.painter().rect_stroke(r, 10.0, egui::Stroke::new(if sel { 2.0 } else { 1.0 }, if sel { p.accent } else { theme::with_alpha(p.text, if resp.hovered() { 0.25 } else { 0.1 }) }));
                ui.painter().text(r.left_bottom() + egui::vec2(12.0, -10.0), egui::Align2::LEFT_BOTTOM, skin.name(), theme::bold(13.0), if sel { p.accent } else { p.text });
                let area = egui::Rect::from_center_size(r.center() - egui::vec2(0.0, 12.0), egui::vec2(sz[0], sz[1]) * k);
                let mut child = ui.new_child(egui::UiBuilder::new().max_rect(area));
                child.set_clip_rect(r.shrink(2.0));
                if !skin.bare() { child.painter().rect_filled(area.expand(6.0), 8.0, theme::with_alpha(palette(&c).panel, 0.9)); }
                skins::draw(&mut child, area.size(), &c, k, Some(&shown), &mut self.art, None);
                if resp.clicked() && !sel {
                    self.cfg.media_skin = skin;
                    self.cfg.media.size = skin.default_size();
                    self.layout_gen += 1;
                    log::info!("media look -> {}", skin.name());
                }
            }
        });
        ui.add_space(14.0);
        ui.label(RichText::new("Live").font(theme::bold(17.0)));
        if let Some(m) = &self.media {
            let cfg = self.cfg.clone();
            let sz = egui::Vec2::from(cfg.media_skin.default_size());
            if cfg.media_skin.bare() { widgets::media(ui, sz, &cfg, 1.0, m, &mut self.art, true); }
            else { theme::glass_frame_at(&cfg, 0.9, theme::Elevation::Inline).show(ui, |ui| widgets::media(ui, sz, &cfg, 1.0, m, &mut self.art, true)); }
            if let Some(np) = m.current() {
                if ui.button("Copy song name").on_hover_text("Copies Artist - Title so you can paste it to a friend").clicked() { ui.ctx().copy_text(format!("{} - {}", np.artist, np.title)); }
            }
        }
    }

    fn tab_discord(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Discord", p);
        ui.label(RichText::new("Your latest Discord DMs, read from Windows notifications. Server messages and @everyone spam are dropped. Leave desktop notifications on in Discord; no token or login needed.").color(p.dim));
        ui.add(egui::Slider::new(&mut self.cfg.discord_max_messages, 1..=15).text("Messages shown"));
        let diag = crate::discord::DIAG.lock().unwrap().clone();
        if !diag.is_empty() { ui.label(RichText::new(diag).size(11.5).color(p.dim)); }
        ui.label(RichText::new("No DMs showing? Check Discord > Settings > Notifications > Enable Desktop Notifications, and that Windows Do Not Disturb isn't hiding Discord.").size(11.5).color(p.dim));
        ui.add_space(12.0);
        if let Some(d) = &self.discord {
            let cfg = self.cfg.clone();
            theme::glass_frame_at(&cfg, 0.95, theme::Elevation::Inline).show(ui, |ui| { let mut v = cfg.voice_state.clone(); widgets::discord(ui, egui::vec2(380.0, 250.0), &cfg, 1.0, d, &mut v, true); self.cfg.voice_state = v; });
        }
        ui.add_space(18.0);
        ui.label(RichText::new("Mute and deafen").font(theme::bold(17.0)));
        ui.label(RichText::new("These buttons press your Discord keybinds. One-time setup in Discord: Settings > Keybinds, add Toggle Mute = Ctrl+Shift+M and Toggle Deafen = Ctrl+Shift+D. They sit at the bottom of the DM card; in-game, press Insert to make them clickable.").color(p.dim));
        ui.checkbox(&mut self.cfg.discord_voice, "Show mute / deafen under DMs");
    }

    fn tab_themes(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Themes", p);
        ui.horizontal_wrapped(|ui| {
            for t in ThemeKind::ALL {
                let mut c = self.cfg.clone(); c.theme = t; c.accent_override = None;
                let tp = palette(&c);
                let (r, resp) = ui.allocate_exact_size(egui::vec2(150.0, 90.0), egui::Sense::click());
                ui.painter().rect_filled(r, 10.0, tp.bg);
                let band = egui::Rect::from_min_size(r.min + egui::vec2(10.0, 50.0), egui::vec2(130.0, 8.0));
                ui.painter().rect_filled(band, 4.0, tp.accent);
                ui.painter().rect_filled(band.translate(egui::vec2(0.0, 14.0)).with_max_x(band.min.x + 80.0), 4.0, tp.accent2);
                ui.painter().text(r.min + egui::vec2(10.0, 12.0), egui::Align2::LEFT_TOP, t.name(), theme::bold(12.5), tp.text);
                ui.painter().text(r.min + egui::vec2(10.0, 30.0), egui::Align2::LEFT_TOP, t.subtitle(), egui::FontId::proportional(10.5), tp.dim);
                let sel = self.cfg.theme == t;
                ui.painter().rect_stroke(r, 10.0, egui::Stroke::new(if sel { 2.5 } else { 1.0 }, if sel { p.accent } else { theme::with_alpha(p.text, 0.2) }));
                if resp.clicked() { self.cfg.theme = t; self.cfg.accent_override = None; }
            }
        });
        ui.add_space(12.0);
        ui.label(RichText::new("Liquid glass").font(theme::bold(17.0)));
        ui.checkbox(&mut self.cfg.glass, "Transparency + blur");
        ui.add_enabled(self.cfg.glass, egui::Slider::new(&mut self.cfg.glass_strength, 0.0..=1.0).text("Glass strength"));
        ui.add(egui::Slider::new(&mut self.cfg.corner_radius, 0.0..=24.0).text("Corner radius"));
        ui.add(egui::Slider::new(&mut self.cfg.ui_scale, 0.75..=2.0).text("UI scale"));
        ui.horizontal(|ui| {
            let mut has = self.cfg.accent_override.is_some();
            if ui.checkbox(&mut has, "Custom accent").changed() { self.cfg.accent_override = has.then(|| { let a = palette(&self.cfg).accent; [a.r(), a.g(), a.b()] }); }
            if let Some(c) = &mut self.cfg.accent_override { ui.color_edit_button_srgb(c); }
        });
    }

    fn tab_settings(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Settings", p);
        ui.checkbox(&mut self.cfg.auto_update, "Auto-update on launch");
        ui.label(RichText::new(format!("Update channel: {} @ {} (build {})", updater::REPO, updater::BRANCH, &env!("QOL_GIT_SHA")[..env!("QOL_GIT_SHA").len().min(7)])).color(p.dim).monospace());
        ui.label(RichText::new("Updates use git, Rust and Inno Setup on this PC, the same tools the install command set up.").color(p.dim));
        let st = self.update.lock().unwrap().clone();
        let (msg, col) = match &st {
            UpdateState::Checking => ("Checking for updates…".to_string(), p.dim),
            UpdateState::UpToDate => (format!("You're on the latest version (v{}).", env!("CARGO_PKG_VERSION")), Color32::from_rgb(87, 242, 135)),
            UpdateState::Working { step, progress } => (format!("Updating ({:.0}%): {step}… The app restarts by itself when it's done.", progress * 100.0), p.accent),
            UpdateState::Installing(v) => (format!("Installing v{v}, restarting…"), p.accent),
            UpdateState::Failed(e) => (format!("Couldn't update: {e}"), Color32::from_rgb(255, 170, 60)),
        };
        ui.add(egui::Label::new(RichText::new(msg).color(col)).wrap());
        if !matches!(st, UpdateState::Working { .. } | UpdateState::Installing(_)) && ui.button("Check for updates now").clicked() { *self.update.lock().unwrap() = UpdateState::Checking; updater::spawn(self.update.clone()); }
    }

    fn tab_logs(&mut self, ui: &mut egui::Ui) {
        let p = palette(&self.cfg);
        Self::heading(ui, "Logs", p);
        ui.label(RichText::new(self.log_file.display().to_string()).monospace().color(p.dim));
        if ui.button("Open log folder").clicked() { open_path(self.log_file.parent().unwrap()); }
        let text = std::fs::read_to_string(&self.log_file).unwrap_or_default();
        let tail: Vec<&str> = text.lines().rev().take(200).collect();
        egui::Frame::none().fill(theme::with_alpha(p.panel, 0.8)).rounding(8.0).inner_margin(8.0).show(ui, |ui| {
            for l in tail.into_iter().rev() { ui.label(RichText::new(l).monospace().size(11.0)); }
        });
    }

    /// Each widget is its own small borderless, always-on-top window. Nothing covers the
    /// whole screen, so if a GPU/driver can't do transparency you never get a black screen.
    fn overlay(&mut self, ctx: &egui::Context) {
        if self.spawn.as_ref().map(|(g, _)| *g) != Some(self.layout_gen) {
            self.spawn = Some((self.layout_gen, self.cfg.clone()));
        }
        let spawn = self.spawn.as_ref().unwrap().1.clone();
        let edit = self.edit_mode;
        let cfg = self.cfg.clone();
        let g = self.layout_gen;
        if let Some(m) = &self.media {
            let s = cfg.media.scale; let art = &mut self.art;
            if widgets::place(ctx, "media", &mut self.cfg.media, &spawn.media, &cfg, edit, cfg.clickable_widgets, g, cfg.media_skin.bare(), |ui, sz| widgets::media(ui, sz, &cfg, s, m, art, edit || cfg.clickable_widgets)) { self.edit_mode = false; }
        }
        if let Some(d) = &self.discord {
            let s = cfg.discord.scale;
            let mut v = self.cfg.voice_state.clone();
            if widgets::place(ctx, "discord", &mut self.cfg.discord, &spawn.discord, &cfg, edit, cfg.clickable_widgets && cfg.discord_voice, g, false, |ui, sz| widgets::discord(ui, sz, &cfg, s, d, &mut v, edit || cfg.clickable_widgets)) { self.edit_mode = false; }
            self.cfg.voice_state = v;
        }
        let s = cfg.clock.scale;
        if widgets::place(ctx, "clock", &mut self.cfg.clock, &spawn.clock, &cfg, edit, false, g, false, |ui, sz| widgets::clock(ui, sz, &cfg, s)) { self.edit_mode = false; }
    }

    fn poll_hotkey(&mut self) {
        if crate::hotkey::take() && self.overlay_open {
            self.edit_mode = !self.edit_mode;
            log::info!("edit mode {}", self.edit_mode);
            self.spawn = None;
            self.cfg.save();
        }
    }
}

impl Config {
    fn clone_json(&self) -> String { serde_json::to_string(self).unwrap_or_default() }
}

impl eframe::App for App {
    fn clear_color(&self, _v: &egui::Visuals) -> [f32; 4] { [0.0; 4] }

    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if let Ok(mut v) = crate::media::level::SENSITIVITY.lock() { *v = self.cfg.eq_sensitivity; }
        match self.phase {
            Phase::Loading => self.loading(ctx),
            Phase::Menu => {
                self.poll_hotkey();
                let was_edit = self.edit_mode;
                self.menu(ctx);
                if self.overlay_open { self.overlay(ctx); }
                if was_edit != self.edit_mode { self.spawn = None; self.cfg.save(); }
                if !self.overlay_open { self.spawn = None; }
                ctx.request_repaint_after(std::time::Duration::from_millis(if self.overlay_open { 100 } else { 500 }));
            }
        }
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.cfg.save();
        log::info!("exit");
    }
}


fn open_path(p: &std::path::Path) {
    let cmd = if cfg!(windows) { "explorer" } else if cfg!(target_os = "macos") { "open" } else { "xdg-open" };
    let _ = std::process::Command::new(cmd).arg(p).spawn();
}

#[allow(unused_variables)]
fn apply_window_glass(cc: &eframe::CreationContext, cfg: &Config) {
    if !cfg.glass { return; }
    #[cfg(windows)]
    {
        let r = window_vibrancy::apply_acrylic(cc, Some((10, 10, 20, 90))).or_else(|_| window_vibrancy::apply_blur(cc, Some((10, 10, 20, 90))));
        if let Err(e) = r { log::warn!("blur unavailable: {e}"); }
    }
    #[cfg(target_os = "macos")]
    {
        if let Err(e) = window_vibrancy::apply_vibrancy(cc, window_vibrancy::NSVisualEffectMaterial::HudWindow, None, Some(14.0)) { log::warn!("vibrancy unavailable: {e}"); }
    }
}
