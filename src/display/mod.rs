//! Platform display backends.
use serde::{Deserialize, Serialize};

use crate::config::Scaling;

#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "macos")]
mod mac;
#[cfg(windows)]
mod windows;

#[derive(Clone, Copy, PartialEq, Eq, Debug, Serialize, Deserialize, Default)]
pub struct Mode {
    pub width: u32,
    pub height: u32,
    pub refresh: u32,
}

impl std::fmt::Display for Mode {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}\u{00d7}{}", self.width, self.height)?;
        if self.refresh > 0 {
            write!(f, " @ {} Hz", self.refresh)?;
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub struct Monitor {
    pub id: String,
    pub name: String,
    pub primary: bool,
    pub current: Mode,
    /// The mode saved in the OS settings, which is what Revert goes back to.
    pub native: Mode,
    #[cfg_attr(not(target_os = "linux"), allow(dead_code))]
    pub modes: Vec<Mode>,
}

pub trait Backend: Send {
    fn name(&self) -> &'static str;
    /// Platform-specific advice shown under the scaling setting.
    fn note(&self) -> String {
        String::new()
    }
    fn list(&mut self) -> Result<Vec<Monitor>, String>;
    fn apply(&mut self, monitor: &Monitor, mode: Mode, scaling: Scaling) -> Result<(), String>;
    fn revert(&mut self, id: &str, native: Option<Mode>) -> Result<(), String>;
}

pub fn backend() -> Box<dyn Backend> {
    #[cfg(windows)]
    return Box::new(windows::WinBackend::new());
    #[cfg(target_os = "macos")]
    return Box::new(mac::MacBackend::default());
    #[cfg(target_os = "linux")]
    return Box::new(linux::LinuxBackend::default());
}
