//! GaitForge UI: loading screen, Designer, Train, Watch, Settings, log panel.
use crate::body::{presets, Creature, Part};
use crate::logging;
use crate::nn::{Mlp, Rng};
use crate::settings::{self, NamedConfig, Settings};
use crate::sim::{Sim, Task};
use crate::train::{self, SavedModel, TrainConfig, Trainer};
use crate::updater::{self, UpdateState};
use eframe::egui::{self, Color32, Pos2, Rect, Stroke, Vec2};
use std::time::{Duration, Instant};

const BG: Color32 = Color32::from_rgb(14, 18, 24);
const PANEL: Color32 = Color32::from_rgb(22, 28, 36);
const EMERALD: Color32 = Color32::from_rgb(32, 214, 160);
const CYAN: Color32 = Color32::from_rgb(64, 196, 255);
const AMBER: Color32 = Color32::from_rgb(245, 190, 60);
const RED: Color32 = Color32::from_rgb(240, 90, 90);
const MUTED: Color32 = Color32::from_rgb(140, 150, 165);

#[derive(PartialEq, Clone, Copy)]
enum Tab {
    Designer,
    Train,
    Watch,
    Settings,
}

const STAGES: [&str; 5] = ["Reading settings", "Preparing physics", "Loading saved brains", "Checking for updates", "Ready"];

pub struct GaitApp {
    started: Instant,
    stage: usize,
    loaded: bool,
    logo: Option<egui::TextureHandle>,
    tab: Tab,
    settings: Settings,
    creature: Creature,
    cfg: TrainConfig,
    trainer: Trainer,
    watch: Option<Sim>,
    watch_net: Option<Mlp>,
    watch_label: String,
    watch_speed: f32,
    watch_seed: u64,
    watch_acc: f32,
    last_frame: Instant,
    paused: bool,
    selected_part: usize,
    config_name: String,
    model_name: String,
    status: String,
    update: updater::Shared,
    rebinding: Option<usize>,
    recenter_frames: u8,
}

impl GaitApp {
    pub fn new(cc: &eframe::CreationContext<'_>) -> Self {
        let mut v = egui::Visuals::dark();
        v.panel_fill = PANEL;
        v.window_fill = PANEL;
        v.extreme_bg_color = BG;
        v.selection.bg_fill = EMERALD.gamma_multiply(0.45);
        v.hyperlink_color = CYAN;
        cc.egui_ctx.set_visuals(v);
        let tex = cc.egui_ctx.load_texture(
            "logo",
            egui::ColorImage::from_rgba_unmultiplied([128, 128], &crate::logo::rgba(128)),
            egui::TextureOptions::LINEAR,
        );
        GaitApp {
            started: Instant::now(),
            stage: 0,
            loaded: false,
            logo: Some(tex),
            tab: Tab::Designer,
            settings: Settings::default(),
            creature: presets::duck(),
            cfg: TrainConfig::default(),
            trainer: Trainer::idle(),
            watch: None,
            watch_net: None,
            watch_label: "No brain yet (random twitching)".into(),
            watch_speed: 1.0,
            watch_seed: 1,
            watch_acc: 0.0,
            last_frame: Instant::now(),
            paused: false,
            selected_part: 0,
            config_name: "my creature".into(),
            model_name: "my brain".into(),
            status: String::new(),
            update: Default::default(),
            rebinding: None,
            recenter_frames: 0,
        }
    }

    fn set_status(&mut self, s: impl Into<String>) {
        let s = s.into();
        logging::info(&s);
        self.status = s;
    }

    /// Runs one startup stage per frame; the loading screen shows at least 1.2 s.
    fn startup_step(&mut self, ctx: &egui::Context) {
        let min_per_stage = 1.25 / STAGES.len() as f32;
        if self.started.elapsed().as_secs_f32() < min_per_stage * (self.stage as f32 + 1.0) {
            ctx.request_repaint_after(Duration::from_millis(30));
            return;
        }
        match self.stage {
            0 => {
                self.settings = Settings::load();
                if let Some(name) = self.settings.pinned_config.clone() {
                    let p = settings::configs_dir().join(format!("{name}.json"));
                    match settings::load_json::<NamedConfig>(&p) {
                        Ok(c) => {
                            self.creature = c.creature;
                            self.cfg = c.train;
                            self.config_name = name.clone();
                            logging::info(&format!("Loaded pinned config '{name}'"));
                        }
                        Err(e) => logging::warn(&format!("Pinned config could not load: {e}")),
                    }
                }
            }
            1 => self.reset_watch(),
            2 => {
                let _ = std::fs::create_dir_all(settings::models_dir());
                let _ = std::fs::create_dir_all(settings::configs_dir());
            }
            3 => {
                if self.settings.check_updates {
                    updater::check(self.update.clone());
                }
            }
            _ => {
                self.loaded = true;
                ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
                ctx.send_viewport_cmd(egui::ViewportCommand::Resizable(true));
                ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(Vec2::new(1280.0, 800.0)));
                ctx.send_viewport_cmd(egui::ViewportCommand::Title(format!("GaitForge {}", updater::VERSION)));
                self.recenter_frames = 3;
                logging::info("Startup finished");
            }
        }
        self.stage += 1;
        ctx.request_repaint();
    }

    fn loading_screen(&mut self, ui: &mut egui::Ui) {
        let rect = ui.max_rect();
        let p = ui.painter();
        p.rect_filled(rect, 0.0, BG);
        p.rect_stroke(rect.shrink(1.0), 0.0, Stroke::new(1.0, EMERALD.gamma_multiply(0.4)), egui::StrokeKind::Inside);
        let c = rect.center();
        if let Some(t) = &self.logo {
            p.image(t.id(), Rect::from_center_size(c - Vec2::new(0.0, 40.0), Vec2::splat(120.0)), Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)), Color32::WHITE);
        }
        p.text(c + Vec2::new(0.0, 38.0), egui::Align2::CENTER_CENTER, "GaitForge", egui::FontId::proportional(22.0), Color32::WHITE);
        let bar = Rect::from_center_size(c + Vec2::new(0.0, 70.0), Vec2::new(300.0, 8.0));
        p.rect_filled(bar, 4.0, Color32::from_rgb(35, 42, 52));
        let frac = (self.stage as f32 / (STAGES.len() - 1) as f32).clamp(0.0, 1.0);
        p.rect_filled(Rect::from_min_size(bar.min, Vec2::new(bar.width() * frac, bar.height())), 4.0, EMERALD);
        let label = STAGES[self.stage.min(STAGES.len() - 1)];
        p.text(c + Vec2::new(0.0, 92.0), egui::Align2::CENTER_CENTER, format!("{label}…"), egui::FontId::proportional(13.0), MUTED);
        p.text(rect.right_bottom() - Vec2::new(10.0, 10.0), egui::Align2::RIGHT_BOTTOM, format!("v{} · {}", updater::VERSION, updater::BRANCH), egui::FontId::monospace(11.0), MUTED);
    }

    fn reset_watch(&mut self) {
        self.watch_seed = self.watch_seed.wrapping_add(1);
        let mut rng = Rng::new(self.watch_seed);
        if !self.creature.validate().is_empty() {
            self.watch = None;
            return;
        }
        let real = self.creature.realised(|| rng.sym());
        let target = train::target_for(&real, &self.cfg, &mut rng);
        self.watch = Some(Sim::new(real, self.cfg.task, target));
        if self.watch_net.as_ref().is_some_and(|n| n.sizes != train::net_sizes(&self.creature, self.cfg.hidden)) {
            self.watch_net = None;
            self.watch_label = "Brain did not fit this creature (different joints). Train a new one.".into();
        }
    }

    fn hotkey_pressed(ctx: &egui::Context, name: &str) -> bool {
        egui::Key::from_name(name).is_some_and(|k| ctx.input(|i| i.key_pressed(k)))
    }

    fn handle_hotkeys(&mut self, ctx: &egui::Context) {
        if ctx.egui_wants_keyboard_input() || self.rebinding.is_some() {
            return;
        }
        let hk = self.settings.hotkeys.clone();
        if Self::hotkey_pressed(ctx, &hk.toggle_training) {
            if self.trainer.is_running() { self.stop_training() } else { self.start_training(false) }
        }
        if Self::hotkey_pressed(ctx, &hk.reset_watch) {
            self.set_status("Watch reset (hotkey)");
            self.reset_watch();
        }
        if Self::hotkey_pressed(ctx, &hk.toggle_log) {
            self.settings.show_log = !self.settings.show_log;
            self.settings.save();
        }
    }

    fn start_training(&mut self, resume: bool) {
        let errs = self.creature.validate();
        if !errs.is_empty() {
            self.set_status(format!("Can't train yet: {}", errs[0]));
            return;
        }
        let init = if resume { self.trainer.shared.lock().unwrap().current.clone() } else { None };
        self.set_status(if resume { "Training continued" } else { "Training started from scratch" });
        self.trainer.start(self.creature.clone(), self.cfg.clone(), init, None);
    }

    fn stop_training(&mut self) {
        self.trainer.stop_and_wait();
        self.set_status("Training stopped");
    }

    // ---------------- Designer ----------------
    fn designer(&mut self, ui: &mut egui::Ui) {
        let mut changed = false;
        egui::Panel::left("parts").default_size(440.0).resizable(true).show(ui, |ui| {
            egui::ScrollArea::vertical().show(ui, |ui| {
                ui.heading("Creature");
                ui.horizontal_wrapped(|ui| {
                    ui.label("Start from:");
                    for p in presets::all() {
                        if ui.button(&p.name).clicked() {
                            self.set_status(format!("Loaded preset '{}'", p.name));
                            self.creature = p;
                            self.selected_part = 0;
                            changed = true;
                        }
                    }
                });
                ui.horizontal(|ui| {
                    ui.label("Name");
                    changed |= ui.text_edit_singleline(&mut self.creature.name).changed();
                });
                changed |= ui.add(egui::Slider::new(&mut self.creature.scale, 0.1..=5.0).text("overall size ×").logarithmic(true)).changed();
                changed |= ui.add(egui::Slider::new(&mut self.creature.size_jitter, 0.0..=0.4).text("size fluctuation ± (per episode)")).changed();
                changed |= ui.add(egui::Slider::new(&mut self.creature.mass_jitter, 0.0..=0.5).text("weight fluctuation ± (per episode)")).changed();
                ui.label(egui::RichText::new("Fluctuation makes the brain robust: every training run gets a slightly different body.").small().color(MUTED));
                ui.separator();
                ui.heading("Parts");
                let names: Vec<String> = self.creature.parts.iter().map(|p| p.name.clone()).collect();
                for (i, n) in names.iter().enumerate() {
                    let m = self.creature.parts[i].mass() * self.creature.scale.powi(3);
                    if ui.selectable_label(self.selected_part == i, format!("{n}  —  {}", fmt_mass(m))).clicked() {
                        self.selected_part = i;
                        logging::info(&format!("Selected part '{n}'"));
                    }
                }
                ui.horizontal(|ui| {
                    if ui.button("Add part").clicked() {
                        let parent = self.selected_part.min(self.creature.parts.len().saturating_sub(1));
                        self.creature.parts.push(Part { name: format!("part {}", self.creature.parts.len()), parent: if self.creature.parts.is_empty() { None } else { Some(parent) }, offset: [0.0, -0.1], joint_at: [0.0, 0.05], ..Default::default() });
                        self.selected_part = self.creature.parts.len() - 1;
                        changed = true;
                        logging::info("Added part");
                    }
                    let can_remove = self.selected_part > 0 && self.selected_part < self.creature.parts.len() && !self.creature.parts.iter().any(|p| p.parent == Some(self.selected_part));
                    if ui.add_enabled(can_remove, egui::Button::new("Remove selected")).on_disabled_hover_text("The body can't be removed, and parts with things attached must have those removed first.").clicked() {
                        let r = self.selected_part;
                        self.creature.parts.remove(r);
                        for p in &mut self.creature.parts {
                            if let Some(par) = p.parent.as_mut() {
                                if *par > r { *par -= 1; }
                            }
                        }
                        self.selected_part = r - 1;
                        changed = true;
                        logging::info("Removed part");
                    }
                });
                ui.separator();
                if let Some(p) = self.creature.parts.get_mut(self.selected_part) {
                    changed |= part_editor(ui, p, &names, self.selected_part);
                }
                ui.separator();
                self.config_panel(ui);
            });
        });
        egui::CentralPanel::default_margins().show(ui, |ui| {
            let c = &self.creature;
            let com = c.center_of_mass();
            let total = c.total_mass();
            let height = c.parts.iter().zip(c.rest_positions()).map(|(p, q)| q[1] + p.h * 0.5 * c.scale).fold(f32::MIN, f32::max) - c.lowest_point();
            ui.horizontal(|ui| {
                stat(ui, "Total weight", &fmt_mass(total));
                stat(ui, "Height", &format!("{:.2} m", height));
                stat(ui, "Centre of gravity", &format!("{:+.3}, {:+.3} m", com[0], com[1] - c.lowest_point()));
                stat(ui, "Motors", &format!("{}", c.joint_count()));
            });
            for e in c.validate() {
                ui.colored_label(RED, format!("{e}"));
            }
            let support = support_check(c);
            ui.colored_label(if support.0 { EMERALD } else { AMBER }, support.1);
            let (rect, _) = ui.allocate_exact_size(ui.available_size(), egui::Sense::hover());
            draw_rest_pose(ui.painter(), rect, c, self.selected_part);
        });
        if changed {
            self.reset_watch();
        }
    }

    fn config_panel(&mut self, ui: &mut egui::Ui) {
        ui.heading("Saved configs");
        ui.label(egui::RichText::new("A config = this creature + its training settings. Click a name to load it.").small().color(MUTED));
        ui.horizontal(|ui| {
            ui.text_edit_singleline(&mut self.config_name);
            if ui.button("Save as").clicked() {
                let name = settings::sanitize_name(&self.config_name);
                let r = settings::save_json(&settings::configs_dir().join(format!("{name}.json")), &NamedConfig { creature: self.creature.clone(), train: self.cfg.clone() });
                match r {
                    Ok(()) => self.set_status(format!("Saved config '{name}'")),
                    Err(e) => self.set_status(e),
                }
            }
        });
        for name in settings::list_json(&settings::configs_dir()) {
            ui.horizontal(|ui| {
                if ui.link(&name).clicked() {
                    match settings::load_json::<NamedConfig>(&settings::configs_dir().join(format!("{name}.json"))) {
                        Ok(c) => {
                            self.creature = c.creature;
                            self.cfg = c.train;
                            self.config_name = name.clone();
                            self.selected_part = 0;
                            self.reset_watch();
                            self.set_status(format!("Loaded config '{name}'"));
                        }
                        Err(e) => self.set_status(e),
                    }
                }
                let pinned = self.settings.pinned_config.as_deref() == Some(name.as_str());
                if ui.selectable_label(pinned, if pinned { "pinned" } else { "pin" }).on_hover_text("Load this config automatically at start").clicked() {
                    self.settings.pinned_config = if pinned { None } else { Some(name.clone()) };
                    self.settings.save();
                    logging::info(&format!("Pinned config: {:?}", self.settings.pinned_config));
                }
            });
        }
        if ui.button("Open configs folder").clicked() {
            settings::open_folder(&settings::configs_dir());
        }
    }

    // ---------------- Train ----------------
    fn train_tab(&mut self, ui: &mut egui::Ui) {
        let running = self.trainer.is_running();
        egui::Panel::left("train_cfg").default_size(360.0).show(ui, |ui| {
            egui::ScrollArea::vertical().show(ui, |ui| {
                ui.heading("What to learn");
                ui.add_enabled_ui(!running, |ui| {
                    ui.radio_value(&mut self.cfg.task, Task::Walk, "Walk forward");
                    ui.radio_value(&mut self.cfg.task, Task::ReachTarget, "Walk to the charger and stop on it");
                    if self.cfg.task == Task::ReachTarget {
                        ui.add(egui::Slider::new(&mut self.cfg.target_distance_bodies, 1.0..=20.0).text("charger distance (body sizes)"));
                    }
                    ui.separator();
                    ui.heading("Reward");
                    ui.add(egui::Slider::new(&mut self.cfg.reward.forward, 0.0..=3.0).text("progress"));
                    ui.add(egui::Slider::new(&mut self.cfg.reward.upright, 0.0..=2.0).text("stay upright"));
                    ui.add(egui::Slider::new(&mut self.cfg.reward.energy, 0.0..=0.5).text("energy penalty"));
                    ui.add(egui::Slider::new(&mut self.cfg.reward.fall, 0.0..=10.0).text("fall penalty"));
                    ui.separator();
                    ui.heading("Training");
                    ui.add(egui::Slider::new(&mut self.cfg.population, 8..=256).text("population"));
                    ui.add(egui::Slider::new(&mut self.cfg.sigma, 0.005..=0.3).text("exploration noise").logarithmic(true));
                    ui.add(egui::Slider::new(&mut self.cfg.learning_rate, 0.001..=0.2).text("learning rate").logarithmic(true));
                    ui.add(egui::Slider::new(&mut self.cfg.episode_seconds, 2.0..=30.0).text("episode length (s)"));
                    ui.add(egui::Slider::new(&mut self.cfg.episodes_per_eval, 1..=5).text("episodes per test"));
                    ui.add(egui::Slider::new(&mut self.cfg.hidden, 8..=128).text("brain size (neurons/layer)"));
                    let maxt = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4);
                    ui.add(egui::Slider::new(&mut self.cfg.threads, 1..=maxt).text("CPU threads"));
                });
                ui.separator();
                ui.horizontal(|ui| {
                    if !running {
                        if ui.button("Train from scratch").clicked() {
                            self.start_training(false);
                        }
                        let has = self.trainer.shared.lock().unwrap().current.is_some();
                        if ui.add_enabled(has, egui::Button::new("Continue")).clicked() {
                            self.start_training(true);
                        }
                    } else if ui.button("Stop").clicked() {
                        self.stop_training();
                    }
                });
                ui.separator();
                self.models_panel(ui);
            });
        });
        egui::CentralPanel::default_margins().show(ui, |ui| {
            let s = self.trainer.shared.lock().unwrap();
            ui.horizontal(|ui| {
                stat(ui, "Generation", &s.generation.to_string());
                stat(ui, "Best score", &if s.best.is_some() { format!("{:.2}", s.best_score) } else { "—".into() });
                stat(ui, "Status", if running { "training…" } else { "idle" });
            });
            ui.label(egui::RichText::new(&s.message).color(MUTED));
            ui.label(egui::RichText::new("Score is in body-lengths of progress, so big and small creatures compare fairly. Open the Watch tab any time to see the best brain so far.").small().color(MUTED));
            let (rect, _) = ui.allocate_exact_size(ui.available_size(), egui::Sense::hover());
            draw_chart(ui.painter(), rect, &s.history);
        });
        if running {
            ui.ctx().request_repaint_after(Duration::from_millis(250));
        }
    }

    fn models_panel(&mut self, ui: &mut egui::Ui) {
        ui.heading("Saved brains");
        ui.horizontal(|ui| {
            ui.text_edit_singleline(&mut self.model_name);
            let best = { let s = self.trainer.shared.lock().unwrap(); s.best.clone().map(|b| (b, s.best_score, s.generation)) };
            if ui.add_enabled(best.is_some(), egui::Button::new("Save best")).clicked() {
                let (net, score, generation_n) = best.unwrap();
                let name = settings::sanitize_name(&self.model_name);
                let m = SavedModel { app_version: updater::VERSION.into(), creature: self.creature.clone(), config: self.cfg.clone(), generation: generation_n, best_score: score, net };
                match settings::save_json(&settings::models_dir().join(format!("{name}.json")), &m) {
                    Ok(()) => self.set_status(format!("Saved brain '{name}'")),
                    Err(e) => self.set_status(e),
                }
            }
        });
        for name in settings::list_json(&settings::models_dir()) {
            if ui.link(&name).on_hover_text("Load this brain and its creature, then watch it").clicked() {
                match settings::load_json::<SavedModel>(&settings::models_dir().join(format!("{name}.json"))) {
                    Ok(m) => {
                        self.creature = m.creature;
                        self.cfg = m.config;
                        self.watch_net = Some(m.net);
                        self.watch_label = format!("Saved brain '{name}' (generation_n {}, score {:.2})", m.generation, m.best_score);
                        self.reset_watch();
                        self.tab = Tab::Watch;
                        self.set_status(format!("Loaded brain '{name}'"));
                    }
                    Err(e) => self.set_status(e),
                }
            }
        }
        if ui.button("Open brains folder").clicked() {
            settings::open_folder(&settings::models_dir());
        }
        ui.label(egui::RichText::new("Brains are plain JSON (layer sizes + weights), easy to load in Python/your robot.").small().color(MUTED));
    }

    // ---------------- Watch ----------------
    fn watch_tab(&mut self, ui: &mut egui::Ui) {
        ui.horizontal(|ui| {
            let best = self.trainer.shared.lock().unwrap().best.clone();
            if ui.add_enabled(best.is_some(), egui::Button::new("Use best brain from training")).clicked() {
                self.watch_net = best;
                self.watch_label = "Best brain from current training".into();
                self.reset_watch();
                self.set_status("Watching best brain");
            }
            if ui.button("Reset (new random body)").clicked() {
                self.set_status("Watch reset");
                self.reset_watch();
            }
            if ui.button(if self.paused { "Play" } else { "Pause" }).clicked() {
                self.paused = !self.paused;
            }
            ui.add(egui::Slider::new(&mut self.watch_speed, 0.1..=4.0).text("speed ×"));
            ui.label(egui::RichText::new(&self.watch_label).color(MUTED));
        });
        let now = Instant::now();
        let dt = (now - self.last_frame).as_secs_f32().min(0.1);
        self.last_frame = now;
        if let Some(sim) = self.watch.as_mut() {
            if !self.paused {
                self.watch_acc += dt * self.watch_speed;
                let mut steps = 0;
                while self.watch_acc >= crate::sim::DT && steps < 40 {
                    let a = match &self.watch_net {
                        Some(n) => n.forward(&sim.observe()),
                        None => (0..sim.joints.len()).map(|k| (sim.t * 3.0 + k as f32).sin() * 0.3).collect(),
                    };
                    sim.step(&a);
                    self.watch_acc -= crate::sim::DT;
                    steps += 1;
                }
                if sim.t > self.cfg.episode_seconds * 2.5 || (sim.fallen && sim.t > 1.0 && sim.t > self.cfg.episode_seconds) {
                    self.reset_watch();
                }
                ui.ctx().request_repaint();
            }
        }
        match &self.watch {
            Some(sim) => {
                ui.horizontal(|ui| {
                    stat(ui, "Time", &format!("{:.1} s", sim.t));
                    stat(ui, "Distance", &format!("{:+.2} m", sim.torso_x() - sim.start_x));
                    stat(ui, "Score", &format!("{:.2}", sim.score(&self.cfg.reward)));
                    stat(ui, "Weight", &fmt_mass(sim.creature.total_mass()));
                    if sim.fallen { ui.colored_label(RED, "Fell over"); }
                });
                let (rect, _) = ui.allocate_exact_size(ui.available_size(), egui::Sense::hover());
                draw_sim(ui.painter(), rect, sim);
            }
            None => {
                ui.colored_label(RED, "Fix the creature's problems in the Designer tab first.");
            }
        }
    }

    // ---------------- Settings ----------------
    fn settings_tab(&mut self, ui: &mut egui::Ui) {
        egui::ScrollArea::vertical().show(ui, |ui| {
            ui.heading("Startup");
            if ui.checkbox(&mut self.settings.start_with_os, "Start GaitForge when I log in").changed() {
                match settings::set_autostart(self.settings.start_with_os) {
                    Ok(()) => self.set_status(format!("Start with system: {}", self.settings.start_with_os)),
                    Err(e) => {
                        self.settings.start_with_os = !self.settings.start_with_os;
                        self.set_status(format!("Could not change start-up setting: {e}"));
                    }
                }
                self.settings.save();
            }
            ui.separator();
            ui.heading("Hotkeys");
            ui.label(egui::RichText::new("Click a key, then press the new key (Esc cancels).").small().color(MUTED));
            let mut keys = [self.settings.hotkeys.toggle_training.clone(), self.settings.hotkeys.reset_watch.clone(), self.settings.hotkeys.toggle_log.clone()];
            let labels = ["Start / stop training", "Reset watch view", "Show / hide log"];
            for i in 0..3 {
                ui.horizontal(|ui| {
                    ui.label(labels[i]);
                    let txt = if self.rebinding == Some(i) { "press a key…".to_string() } else { keys[i].clone() };
                    if ui.button(txt).clicked() {
                        self.rebinding = Some(i);
                    }
                });
            }
            if let Some(i) = self.rebinding {
                let pressed = ui.ctx().input(|inp| inp.events.iter().find_map(|e| if let egui::Event::Key { key, pressed: true, .. } = e { Some(*key) } else { None }));
                if let Some(k) = pressed {
                    if k != egui::Key::Escape {
                        keys[i] = k.name().to_string();
                        logging::info(&format!("Hotkey '{}' rebound to {}", labels[i], k.name()));
                    }
                    self.rebinding = None;
                    self.settings.hotkeys.toggle_training = keys[0].clone();
                    self.settings.hotkeys.reset_watch = keys[1].clone();
                    self.settings.hotkeys.toggle_log = keys[2].clone();
                    self.settings.save();
                }
            }
            ui.separator();
            ui.heading("Updates");
            ui.label(format!("Version {}  ·  branch {}", updater::VERSION, updater::BRANCH));
            if ui.checkbox(&mut self.settings.check_updates, "Check for updates at start").changed() {
                self.settings.save();
            }
            if ui.button("Check now").clicked() {
                updater::check(self.update.clone());
            }
            let st = self.update.lock().unwrap().clone();
            ui.label(match st {
                UpdateState::Idle => "Not checked yet".into(),
                UpdateState::Checking => "Checking…".into(),
                UpdateState::UpToDate => "You have the latest version.".into(),
                UpdateState::Available(v) => format!("Version {v} is available (see banner at the top)."),
                UpdateState::Downloading(p) => format!("Downloading {:.0}%", p * 100.0),
                UpdateState::Failed(e) => e,
            });
            ui.separator();
            ui.heading("Files");
            ui.label(format!("Data folder: {}", settings::data_dir().display()));
            ui.horizontal(|ui| {
                if ui.button("Open log folder").clicked() { settings::open_folder(&settings::log_dir()); }
                if ui.button("Configs").clicked() { settings::open_folder(&settings::configs_dir()); }
                if ui.button("Brains").clicked() { settings::open_folder(&settings::models_dir()); }
            });
        });
    }

    fn update_banner(&mut self, ui: &mut egui::Ui) {
        let st = self.update.lock().unwrap().clone();
        match st {
            UpdateState::Available(v) => {
                egui::Frame::new().fill(EMERALD.gamma_multiply(0.25)).inner_margin(6.0).show(ui, |ui| {
                    ui.horizontal(|ui| {
                        ui.label(format!("Update available: version {v} (you have {}).", updater::VERSION));
                        if ui.button("Download and install").clicked() {
                            self.trainer.stop_and_wait();
                            logging::info(&format!("User started update to {v}"));
                            updater::download_and_install(self.update.clone(), v.clone());
                        }
                    });
                });
            }
            UpdateState::Downloading(p) => {
                ui.add(egui::ProgressBar::new(p).text(format!("Downloading update… {:.0}%", p * 100.0)));
                ui.ctx().request_repaint_after(Duration::from_millis(200));
            }
            UpdateState::Checking => ui.ctx().request_repaint_after(Duration::from_millis(500)),
            _ => {}
        }
    }
}

impl eframe::App for GaitApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        if !self.loaded {
            self.loading_screen(ui);
            self.startup_step(&ctx);
            return;
        }
        if self.recenter_frames > 0 {
            self.recenter_frames -= 1;
            if self.recenter_frames == 0 {
                if let Some(cmd) = egui::ViewportCommand::center_on_screen(&ctx) {
                    ctx.send_viewport_cmd(cmd);
                }
            } else {
                ctx.request_repaint();
            }
        }
        // Another launch asked us to come to the front.
        let req = settings::data_dir().join("focus.request");
        if req.exists() {
            let _ = std::fs::remove_file(&req);
            logging::info("Second launch detected, bringing window to front");
            ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
        }
        ctx.request_repaint_after(Duration::from_millis(700));
        self.handle_hotkeys(&ctx);

        egui::Panel::top("top").show(ui, |ui| {
            self.update_banner(ui);
            ui.horizontal(|ui| {
                if let Some(t) = &self.logo {
                    ui.add(egui::Image::new((t.id(), Vec2::splat(22.0))));
                }
                ui.strong("GaitForge");
                ui.separator();
                for (t, n) in [(Tab::Designer, "Designer"), (Tab::Train, "Train"), (Tab::Watch, "Watch"), (Tab::Settings, "Settings")] {
                    if ui.selectable_label(self.tab == t, n).clicked() && self.tab != t {
                        self.tab = t;
                        logging::info(&format!("Opened tab {n}"));
                        if t == Tab::Watch { self.last_frame = Instant::now(); }
                    }
                }
            });
        });
        egui::Panel::bottom("status").show(ui, |ui| {
            ui.horizontal(|ui| {
                if ui.selectable_label(self.settings.show_log, "Log").clicked() {
                    self.settings.show_log = !self.settings.show_log;
                    self.settings.save();
                }
                ui.label(egui::RichText::new(&self.status).color(MUTED));
            });
            if self.settings.show_log {
                egui::ScrollArea::vertical().max_height(160.0).stick_to_bottom(true).show(ui, |ui| {
                    for l in logging::recent() {
                        let c = if l.contains("ERROR") { RED } else if l.contains("WARN") { AMBER } else { MUTED };
                        ui.label(egui::RichText::new(l).monospace().size(11.0).color(c));
                    }
                });
            }
        });
        egui::CentralPanel::default_margins().show(ui, |ui| match self.tab {
            Tab::Designer => self.designer(ui),
            Tab::Train => self.train_tab(ui),
            Tab::Watch => self.watch_tab(ui),
            Tab::Settings => self.settings_tab(ui),
        });
    }

    fn on_exit(&mut self, _gl: Option<&eframe::glow::Context>) {
        self.trainer.stop_and_wait();
        self.settings.save();
        logging::info("Window closed");
    }
}

// ---------------- helpers ----------------

fn fmt_mass(kg: f32) -> String {
    if kg < 1.0 { format!("{:.0} g", kg * 1000.0) } else { format!("{:.2} kg", kg) }
}

fn stat(ui: &mut egui::Ui, label: &str, value: &str) {
    egui::Frame::new().fill(BG).corner_radius(4.0).inner_margin(egui::Margin::symmetric(8, 4)).show(ui, |ui| {
        ui.vertical(|ui| {
            ui.label(egui::RichText::new(label).small().color(MUTED));
            ui.label(egui::RichText::new(value).monospace().color(Color32::WHITE));
        });
    });
}

fn part_editor(ui: &mut egui::Ui, p: &mut Part, names: &[String], idx: usize) -> bool {
    let mut ch = false;
    ui.heading(format!("Edit: {}", p.name));
    egui::Grid::new("part_grid").num_columns(2).striped(true).show(ui, |ui| {
        ui.label("Name");
        ch |= ui.text_edit_singleline(&mut p.name).changed();
        ui.end_row();
        for (lab, v) in [("Length (m)", &mut p.w), ("Height (m)", &mut p.h), ("Depth (m)", &mut p.d)] {
            ui.label(lab);
            ch |= ui.add(egui::DragValue::new(v).speed(0.002).range(0.005..=5.0).fixed_decimals(3)).changed();
            ui.end_row();
        }
        ui.label("Weight");
        ui.horizontal(|ui| {
            let mut exact = p.mass_override.is_some();
            if ui.checkbox(&mut exact, "exact kg").changed() {
                p.mass_override = if exact { Some(p.mass()) } else { None };
                ch = true;
            }
            match p.mass_override.as_mut() {
                Some(m) => ch |= ui.add(egui::DragValue::new(m).speed(0.005).range(0.001..=2000.0).fixed_decimals(3).suffix(" kg")).changed(),
                None => {
                    ch |= ui.add(egui::DragValue::new(&mut p.density).speed(5.0).range(10.0..=20000.0).suffix(" kg/m³")).changed();
                    ui.label(egui::RichText::new(format!("= {}", fmt_mass(p.mass()))).color(MUTED));
                }
            }
        });
        ui.end_row();
        ui.label("Material");
        ui.horizontal_wrapped(|ui| {
            for (n, d) in [("foam", 50.0), ("wood", 600.0), ("PLA print", 1240.0), ("flesh", 1050.0), ("aluminium", 2700.0)] {
                if ui.small_button(n).clicked() {
                    p.density = d;
                    p.mass_override = None;
                    ch = true;
                }
            }
        });
        ui.end_row();
        ui.label("Centre of gravity\n(in part, -1..1)").on_hover_text("Where the weight sits inside this part. E.g. a battery low in the body: 0, -0.5");
        ui.horizontal(|ui| {
            ch |= ui.add(egui::DragValue::new(&mut p.com_offset[0]).speed(0.01).range(-1.0..=1.0).prefix("x ")).changed();
            ch |= ui.add(egui::DragValue::new(&mut p.com_offset[1]).speed(0.01).range(-1.0..=1.0).prefix("y ")).changed();
        });
        ui.end_row();
        if idx > 0 {
            ui.label("Attached to");
            let cur = p.parent.unwrap_or(0);
            egui::ComboBox::from_id_salt("parent").selected_text(names.get(cur).cloned().unwrap_or_default()).show_ui(ui, |ui| {
                for (j, n) in names.iter().enumerate().take(idx) {
                    if ui.selectable_label(cur == j, n).clicked() {
                        p.parent = Some(j);
                        ch = true;
                    }
                }
            });
            ui.end_row();
            ui.label("Position vs parent (m)");
            ui.horizontal(|ui| {
                ch |= ui.add(egui::DragValue::new(&mut p.offset[0]).speed(0.002).prefix("x ")).changed();
                ch |= ui.add(egui::DragValue::new(&mut p.offset[1]).speed(0.002).prefix("y ")).changed();
            });
            ui.end_row();
            ui.label("Joint point (m, in part)");
            ui.horizontal(|ui| {
                ch |= ui.add(egui::DragValue::new(&mut p.joint_at[0]).speed(0.002).prefix("x ")).changed();
                ch |= ui.add(egui::DragValue::new(&mut p.joint_at[1]).speed(0.002).prefix("y ")).changed();
            });
            ui.end_row();
            ui.label("Joint range (°)");
            ui.horizontal(|ui| {
                let mut a = p.limits[0].to_degrees();
                let mut b = p.limits[1].to_degrees();
                ch |= ui.add(egui::DragValue::new(&mut a).range(-179.0..=179.0).prefix("min ")).changed();
                ch |= ui.add(egui::DragValue::new(&mut b).range(-179.0..=179.0).prefix("max ")).changed();
                p.limits = [a.to_radians(), b.to_radians()];
            });
            ui.end_row();
            ui.label("Motor strength").on_hover_text("Max torque = strength × body weight × part length");
            ch |= ui.add(egui::Slider::new(&mut p.strength, 0.02..=3.0)).changed();
            ui.end_row();
            ui.label("Is a foot");
            ch |= ui.checkbox(&mut p.foot, "").changed();
            ui.end_row();
        }
    });
    ch
}

/// Is the centre of gravity above the feet? A quick static-balance hint.
fn support_check(c: &Creature) -> (bool, String) {
    let pos = c.rest_positions();
    let feet: Vec<(f32, f32)> = c.parts.iter().zip(&pos).filter(|(p, _)| p.foot).map(|(p, q)| (q[0] - p.w * 0.5 * c.scale, q[0] + p.w * 0.5 * c.scale)).collect();
    if feet.is_empty() {
        return (false, "No part is marked as a foot — mark the parts that touch the ground.".into());
    }
    let lo = feet.iter().map(|f| f.0).fold(f32::MAX, f32::min);
    let hi = feet.iter().map(|f| f.1).fold(f32::MIN, f32::max);
    let x = c.center_of_mass()[0];
    if x >= lo && x <= hi {
        (true, "Centre of gravity is over the feet: it can stand still.".into())
    } else {
        (false, "Centre of gravity is outside the feet: it will tip over unless it learns to balance.".into())
    }
}

struct View {
    origin: Pos2,
    ppm: f32,
}
impl View {
    fn p(&self, x: f32, y: f32) -> Pos2 {
        Pos2::new(self.origin.x + x * self.ppm, self.origin.y - y * self.ppm)
    }
}

fn draw_box(p: &egui::Painter, v: &View, cx: f32, cy: f32, w: f32, h: f32, ang: f32, fill: Color32, stroke: Color32) {
    let (s, c) = ang.sin_cos();
    // Chamfered box (faceted corners) to match the GaitForge look.
    let k = (w.min(h) * 0.18).min(w * 0.5);
    let pts = [(-w / 2.0 + k, -h / 2.0), (w / 2.0 - k, -h / 2.0), (w / 2.0, -h / 2.0 + k), (w / 2.0, h / 2.0 - k), (w / 2.0 - k, h / 2.0), (-w / 2.0 + k, h / 2.0), (-w / 2.0, h / 2.0 - k), (-w / 2.0, -h / 2.0 + k)];
    let pts: Vec<Pos2> = pts.iter().map(|&(x, y)| v.p(cx + x * c - y * s, cy + x * s + y * c)).collect();
    p.add(egui::Shape::convex_polygon(pts, fill, Stroke::new(1.0, stroke)));
}

fn com_marker(p: &egui::Painter, at: Pos2) {
    let r = 7.0;
    let pts: Vec<Pos2> = (0..8).map(|i| { let a = i as f32 * std::f32::consts::TAU / 8.0 + 0.39; at + Vec2::new(a.cos(), a.sin()) * r }).collect();
    p.add(egui::Shape::convex_polygon(pts, AMBER, Stroke::new(1.5, Color32::BLACK)));
    p.line_segment([at - Vec2::new(r, 0.0), at + Vec2::new(r, 0.0)], Stroke::new(1.5, Color32::BLACK));
    p.line_segment([at - Vec2::new(0.0, r), at + Vec2::new(0.0, r)], Stroke::new(1.5, Color32::BLACK));
}

fn draw_rest_pose(p: &egui::Painter, rect: Rect, c: &Creature, sel: usize) {
    p.rect_filled(rect, 4.0, BG);
    let pos = c.rest_positions();
    let low = c.lowest_point();
    let (mut minx, mut maxx, mut maxy) = (f32::MAX, f32::MIN, f32::MIN);
    for (pt, q) in c.parts.iter().zip(&pos) {
        minx = minx.min(q[0] - pt.w * c.scale);
        maxx = maxx.max(q[0] + pt.w * c.scale);
        maxy = maxy.max(q[1] - low + pt.h * c.scale);
    }
    let ppm = (rect.width() * 0.7 / (maxx - minx).max(0.01)).min(rect.height() * 0.75 / maxy.max(0.01));
    let ground = rect.bottom() - 40.0;
    let v = View { origin: Pos2::new(rect.center().x - (minx + maxx) * 0.5 * ppm, ground), ppm };
    p.line_segment([Pos2::new(rect.left(), ground), Pos2::new(rect.right(), ground)], Stroke::new(2.0, MUTED));
    let maxm = c.parts.iter().map(|q| q.mass()).fold(0.0, f32::max).max(1e-6);
    for (i, (pt, q)) in c.parts.iter().zip(&pos).enumerate() {
        let shade = 0.35 + 0.65 * (pt.mass() / maxm);
        let fill = if i == sel { CYAN.gamma_multiply(0.7) } else { EMERALD.gamma_multiply(shade * 0.8) };
        draw_box(p, &v, q[0], q[1] - low, pt.w * c.scale, pt.h * c.scale, 0.0, fill, Color32::WHITE.gamma_multiply(0.5));
        if pt.parent.is_some() {
            let jp = v.p(q[0] + pt.joint_at[0] * c.scale, q[1] - low + pt.joint_at[1] * c.scale);
            p.circle_filled(jp, 3.0, Color32::WHITE);
        }
    }
    let com = c.center_of_mass();
    let at = v.p(com[0], com[1] - low);
    com_marker(p, at);
    p.line_segment([at, Pos2::new(at.x, ground)], Stroke::new(1.0, AMBER.gamma_multiply(0.6)));
    p.text(at + Vec2::new(10.0, -10.0), egui::Align2::LEFT_BOTTOM, format!("centre of gravity · {}", fmt_mass(c.total_mass())), egui::FontId::proportional(12.0), AMBER);
    // Scale bar
    let bar = 10f32.powf((0.25 * rect.width() / ppm).log10().floor());
    let a = Pos2::new(rect.left() + 20.0, rect.bottom() - 15.0);
    p.line_segment([a, a + Vec2::new(bar * ppm, 0.0)], Stroke::new(2.0, Color32::WHITE));
    p.text(a + Vec2::new(bar * ppm + 6.0, 0.0), egui::Align2::LEFT_CENTER, format!("{} m", bar), egui::FontId::monospace(11.0), Color32::WHITE);
}

fn draw_sim(p: &egui::Painter, rect: Rect, sim: &Sim) {
    p.rect_filled(rect, 4.0, BG);
    let size = sim.torso_height0.max(0.05);
    let ppm = rect.height() / (size * 4.0);
    let cam_x = sim.torso_x();
    let ground = rect.bottom() - rect.height() * 0.15;
    let v = View { origin: Pos2::new(rect.center().x - cam_x * ppm, ground), ppm };
    let p = p.with_clip_rect(rect);
    // Ground with distance ticks every body-size-ish metre step.
    p.rect_filled(Rect::from_min_max(Pos2::new(rect.left(), ground), rect.right_bottom()), 0.0, Color32::from_rgb(24, 30, 38));
    let step = 10f32.powf((size * 2.0).log10().floor());
    let x0 = ((cam_x - rect.width() / ppm) / step).floor() as i32;
    let x1 = ((cam_x + rect.width() / ppm) / step).ceil() as i32;
    for i in x0..=x1 {
        let x = v.p(i as f32 * step, 0.0).x;
        p.line_segment([Pos2::new(x, ground), Pos2::new(x, ground + 8.0)], Stroke::new(1.0, MUTED));
        if i % 5 == 0 {
            p.text(Pos2::new(x, ground + 10.0), egui::Align2::CENTER_TOP, format!("{:.1} m", i as f32 * step), egui::FontId::monospace(10.0), MUTED);
        }
    }
    p.line_segment([Pos2::new(rect.left(), ground), Pos2::new(rect.right(), ground)], Stroke::new(2.0, MUTED));
    // Charger target.
    if sim.task == Task::ReachTarget {
        let t = v.p(sim.target_x, 0.0);
        let w = size * 0.5 * ppm;
        p.rect_filled(Rect::from_min_max(Pos2::new(t.x - w, t.y - 6.0), Pos2::new(t.x + w, t.y)), 2.0, AMBER);
        p.text(t - Vec2::new(0.0, 10.0), egui::Align2::CENTER_BOTTOM, "charger", egui::FontId::proportional(13.0), AMBER);
    }
    for (i, &h) in sim.bodies.iter().enumerate() {
        let b = &sim.world.bodies[h];
        let pt = &sim.creature.parts[i];
        let tr = b.translation();
        let fill = if pt.foot { CYAN.gamma_multiply(0.7) } else { EMERALD.gamma_multiply(0.75) };
        draw_box(&p, &v, tr.x, tr.y, pt.w, pt.h, b.rotation().angle(), fill, Color32::WHITE.gamma_multiply(0.5));
    }
    let com = sim.com();
    let at = v.p(com[0], com[1]);
    com_marker(&p, at);
    p.line_segment([at, Pos2::new(at.x, ground)], Stroke::new(1.0, AMBER.gamma_multiply(0.5)));
}

fn draw_chart(p: &egui::Painter, rect: Rect, hist: &[(f32, f32)]) {
    p.rect_filled(rect, 4.0, BG);
    if hist.len() < 2 {
        p.text(rect.center(), egui::Align2::CENTER_CENTER, "Press Train to start. Progress appears here.", egui::FontId::proportional(14.0), MUTED);
        return;
    }
    let r = rect.shrink(30.0);
    let lo = hist.iter().map(|h| h.0.min(h.1)).fold(f32::MAX, f32::min);
    let hi = hist.iter().map(|h| h.0.max(h.1)).fold(f32::MIN, f32::max).max(lo + 1e-3);
    let pt = |i: usize, y: f32| Pos2::new(r.left() + r.width() * i as f32 / (hist.len() - 1) as f32, r.bottom() - r.height() * (y - lo) / (hi - lo));
    let mean: Vec<Pos2> = hist.iter().enumerate().map(|(i, h)| pt(i, h.0)).collect();
    let cur: Vec<Pos2> = hist.iter().enumerate().map(|(i, h)| pt(i, h.1)).collect();
    p.add(egui::Shape::line(mean, Stroke::new(1.5, CYAN)));
    p.add(egui::Shape::line(cur, Stroke::new(2.0, EMERALD)));
    p.text(r.left_top(), egui::Align2::LEFT_BOTTOM, format!("{hi:.2}"), egui::FontId::monospace(11.0), MUTED);
    p.text(r.left_bottom(), egui::Align2::LEFT_TOP, format!("{lo:.2}"), egui::FontId::monospace(11.0), MUTED);
    p.text(r.right_top(), egui::Align2::RIGHT_BOTTOM, "— current brain   — population mean", egui::FontId::proportional(12.0), EMERALD);
}

/// macOS: the DMG install has no shortcut step, so make a Desktop alias on first run.
#[cfg(target_os = "macos")]
pub fn mac_first_run_shortcut() {
    let flag = settings::data_dir().join("desktop_shortcut_done");
    if flag.exists() {
        return;
    }
    if let (Ok(exe), Some(home)) = (std::env::current_exe(), std::env::var_os("HOME")) {
        // exe = /Applications/GaitForge.app/Contents/MacOS/gaitforge
        if let Some(app) = exe.ancestors().nth(3) {
            let link = std::path::PathBuf::from(home).join("Desktop/GaitForge.app");
            let _ = std::os::unix::fs::symlink(app, &link);
            logging::info(&format!("Created desktop shortcut {}", link.display()));
        }
    }
    let _ = std::fs::write(flag, b"1");
}
