//! Persistent user settings (JSON in the OS config dir).
use serde::{Deserialize, Serialize};
use std::path::PathBuf;

#[derive(Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Debug)]
pub enum ThemeKind { Neverlose, Dark, Light, Amoled, Monochrome }

impl ThemeKind {
    pub const ALL: [ThemeKind; 5] = [Self::Neverlose, Self::Dark, Self::Light, Self::Amoled, Self::Monochrome];
    pub fn name(self) -> &'static str {
        match self {
            Self::Neverlose => "Neverlose",
            Self::Dark => "Dark",
            Self::Light => "White",
            Self::Amoled => "Black (AMOLED)",
            Self::Monochrome => "White & Black",
        }
    }
    pub fn subtitle(self) -> &'static str {
        match self {
            Self::Neverlose => "Navy, blue, purple",
            Self::Dark => "Graphite, teal",
            Self::Light => "Paper, indigo",
            Self::Amoled => "True black, amber",
            Self::Monochrome => "Pure contrast",
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Debug, Default)]
pub enum MediaSkin { #[default] Basic, RetroPod, Vinyl, Compact }

impl MediaSkin {
    pub const ALL: [MediaSkin; 4] = [Self::Basic, Self::RetroPod, Self::Vinyl, Self::Compact];
    pub fn name(self) -> &'static str {
        match self { Self::Basic => "Basic", Self::RetroPod => "Retro Pod", Self::Vinyl => "Vinyl", Self::Compact => "Compact" }
    }
    /// Size that suits the look, used when the user picks it.
    pub fn default_size(self) -> [f32; 2] {
        match self { Self::Basic => [380.0, 124.0], Self::RetroPod => [190.0, 306.0], Self::Vinyl => [400.0, 150.0], Self::Compact => [300.0, 48.0] }
    }
    pub fn bare(self) -> bool { self == Self::RetroPod }
}

#[derive(Clone, Serialize, Deserialize, Debug)]
pub struct WidgetCfg {
    pub enabled: bool,
    pub pos: [f32; 2],
    pub size: [f32; 2],
    pub scale: f32,
    pub opacity: f32,
}

impl WidgetCfg {
    fn new(pos: [f32; 2], size: [f32; 2]) -> Self {
        Self { enabled: true, pos, size, scale: 1.0, opacity: 0.75 }
    }
}

#[derive(Clone, Serialize, Deserialize, Debug)]
#[serde(default)]
pub struct Config {
    pub theme: ThemeKind,
    pub accent_override: Option<[u8; 3]>,
    pub glass: bool,
    pub glass_strength: f32,
    pub corner_radius: f32,
    pub ui_scale: f32,
    pub media: WidgetCfg,
    pub media_skin: MediaSkin,
    pub discord: WidgetCfg,
    pub clock: WidgetCfg,
    pub voice_state: crate::voice::VoiceState,
    pub discord_voice: bool,
    /// Media buttons + mute/deafen stay clickable while widgets are locked.
    pub clickable_widgets: bool,
    pub eq_sensitivity: f32,
    pub sources: Sources,
    pub discord_max_messages: usize,
    pub auto_update: bool,
    pub launch_overlay_on_start: bool,
}

#[derive(Clone, Serialize, Deserialize, Debug)]
#[serde(default)]
pub struct Sources {
    pub spotify: bool,
    pub apple_music: bool,
    pub soundcloud_browser: bool,
    pub other_players: bool,
}

impl Default for Sources {
    fn default() -> Self { Self { spotify: true, apple_music: true, soundcloud_browser: true, other_players: false } }
}

impl Default for Config {
    fn default() -> Self {
        Self {
            theme: ThemeKind::Neverlose,
            accent_override: None,
            glass: true,
            glass_strength: 0.6,
            corner_radius: 12.0,
            ui_scale: 1.0,
            media: WidgetCfg::new([24.0, 24.0], [380.0, 124.0]),
            media_skin: MediaSkin::Basic,
            discord: WidgetCfg::new([24.0, 196.0], [340.0, 250.0]),
            clock: { let mut c = WidgetCfg::new([24.0, 480.0], [160.0, 60.0]); c.enabled = false; c },
            voice_state: Default::default(),
            discord_voice: true,
            clickable_widgets: true,
            eq_sensitivity: 0.45,
            sources: Sources::default(),
            discord_max_messages: 5,
            auto_update: true,
            launch_overlay_on_start: false,
        }
    }
}

pub fn data_dir() -> PathBuf {
    dirs::data_local_dir().unwrap_or_else(std::env::temp_dir).join("qol-overlay")
}

fn path() -> PathBuf {
    dirs::config_dir().unwrap_or_else(std::env::temp_dir).join("qol-overlay").join("config.json")
}

impl Config {
    pub fn load() -> Self {
        match std::fs::read_to_string(path()) {
            Ok(s) => serde_json::from_str(&s).unwrap_or_else(|e| {
                log::warn!("config parse failed ({e}); using defaults");
                Self::default()
            }),
            Err(_) => Self::default(),
        }
    }
    pub fn save(&self) {
        let p = path();
        if let Some(d) = p.parent() { let _ = std::fs::create_dir_all(d); }
        match serde_json::to_string_pretty(self) {
            Ok(s) => if let Err(e) = std::fs::write(&p, s) { log::error!("config save failed: {e}") },
            Err(e) => log::error!("config serialize failed: {e}"),
        }
    }
}
