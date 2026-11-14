//! Linux (X11) test build, using xrandr. Stretch keeps the native mode and uses
//! `--scale-from WxH`, so the desktop is WxH stretched over the whole panel.
use std::collections::HashMap;
use std::process::Command;

use super::{Backend, Mode, Monitor};
use crate::config::Scaling;

#[derive(Default)]
pub struct LinuxBackend {
    native: HashMap<String, Mode>,
}

fn xrandr(args: &[&str]) -> Result<String, String> {
    let out = Command::new("xrandr").args(args).output().map_err(|e| format!("xrandr not found ({e})"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        let first = err.lines().next().unwrap_or("unknown error");
        return Err(format!("xrandr refused the change ({first}). Your X driver may not support scaling."));
    }
    Ok(String::from_utf8_lossy(&out.stdout).into_owned())
}

/// Parses `xrandr --query` output.
pub fn parse(text: &str) -> Vec<Monitor> {
    let mut mons: Vec<Monitor> = Vec::new();
    let mut in_connected = false;
    for line in text.lines() {
        if !line.starts_with(' ') {
            in_connected = false;
            let parts: Vec<&str> = line.split_whitespace().collect();
            if parts.len() >= 2 && parts[1] == "connected" {
                in_connected = true;
                let primary = parts.get(2) == Some(&"primary");
                let geo = parts.iter().find(|p| p.contains('x') && p.contains('+'));
                let current = geo
                    .and_then(|g| {
                        let wh = g.split('+').next()?;
                        let (w, h) = wh.split_once('x')?;
                        Some(Mode { width: w.parse().ok()?, height: h.parse().ok()?, refresh: 0 })
                    })
                    .unwrap_or_default();
                mons.push(Monitor { id: parts[0].into(), name: parts[0].into(), primary, current, native: Mode::default(), modes: vec![] });
            }
            continue;
        }
        if !in_connected {
            continue;
        }
        let Some(mon) = mons.last_mut() else { continue };
        let mut it = line.split_whitespace();
        let Some(res) = it.next() else { continue };
        let Some((w, h)) = res.trim_end_matches('i').split_once('x') else { continue };
        let (Ok(w), Ok(h)) = (w.parse::<u32>(), h.parse::<u32>()) else { continue };
        // xrandr prints each rate as "%6.2f" then '*' (current) or ' ', then '+' (preferred) or ' ',
        // so the marks can be glued to the number ("60.00*+") or stand alone ("59.95 +").
        let mut last: Option<Mode> = None;
        for tok in it {
            let num: String = tok.chars().take_while(|c| c.is_ascii_digit() || *c == '.').collect();
            let m = match num.parse::<f32>() {
                Ok(hz) => {
                    let m = Mode { width: w, height: h, refresh: hz.round() as u32 };
                    mon.modes.push(m);
                    last = Some(m);
                    m
                }
                Err(_) => match last {
                    Some(m) => m,
                    None => continue,
                },
            };
            if tok.contains('*') {
                mon.current = m;
            }
            if tok.contains('+') && mon.native.width == 0 {
                mon.native = m;
            }
        }
    }
    for m in &mut mons {
        if m.native.width == 0 {
            m.native = m.modes.first().copied().unwrap_or(m.current);
        }
    }
    if !mons.is_empty() && !mons.iter().any(|m| m.primary) {
        mons[0].primary = true;
    }
    mons
}

impl Backend for LinuxBackend {
    fn name(&self) -> &'static str {
        "Linux (X11 / xrandr)"
    }

    fn note(&self) -> String {
        if std::env::var("XDG_SESSION_TYPE").as_deref() == Ok("wayland") {
            "Wayland session: xrandr only affects X11 apps. Log in with an X11 session.".into()
        } else {
            String::new()
        }
    }

    fn list(&mut self) -> Result<Vec<Monitor>, String> {
        let mut mons = parse(&xrandr(&["--query"])?);
        for m in &mut mons {
            // Remember the first native mode we saw, so a stretched session reverts correctly.
            m.native = *self.native.entry(m.id.clone()).or_insert(m.native);
        }
        Ok(mons)
    }

    fn apply(&mut self, monitor: &Monitor, mode: Mode, scaling: Scaling) -> Result<(), String> {
        let native = self.native.get(&monitor.id).copied().unwrap_or(monitor.native);
        let target = format!("{}x{}", mode.width, mode.height);
        let mut args: Vec<String> = vec!["--output".into(), monitor.id.clone()];
        if scaling == Scaling::Stretch {
            args.extend(["--mode".into(), format!("{}x{}", native.width, native.height), "--scale-from".into(), target]);
        } else {
            if !monitor.modes.iter().any(|m| m.width == mode.width && m.height == mode.height) {
                return Err(format!("{target} is not a mode of {}; use Stretch.", monitor.id));
            }
            args.extend(["--mode".into(), target, "--scale".into(), "1x1".into()]);
        }
        if mode.refresh > 0 {
            args.extend(["--rate".into(), mode.refresh.to_string()]);
        }
        let refs: Vec<&str> = args.iter().map(String::as_str).collect();
        xrandr(&refs).map(|_| ())
    }

    fn revert(&mut self, id: &str, native: Option<Mode>) -> Result<(), String> {
        let native = native.or_else(|| self.native.get(id).copied());
        let mut args: Vec<String> = vec!["--output".into(), id.into(), "--scale".into(), "1x1".into()];
        match native {
            Some(n) if n.width > 0 => {
                args.extend(["--mode".into(), format!("{}x{}", n.width, n.height)]);
                if n.refresh > 0 {
                    args.extend(["--rate".into(), n.refresh.to_string()]);
                }
            }
            _ => args.push("--auto".into()),
        }
        let refs: Vec<&str> = args.iter().map(String::as_str).collect();
        xrandr(&refs).map(|_| ())
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn parses_xrandr() {
        let text = [
            "Screen 0: minimum 8 x 8, current 4480 x 1440",
            "HDMI-1 connected primary 1920x1080+0+0 (normal) 527mm x 296mm",
            "   1920x1080     60.00*+ 144.00   59.94  ",
            "   1440x1080     60.00  ",
            "DP-1 connected 2560x1440+1920+0 (normal) 597mm x 336mm",
            "   2560x1440     59.95 +  165.00* ",
            "DP-2 disconnected (normal left inverted right x axis y axis)",
        ]
        .join("\n");
        let m = super::parse(&text);
        assert_eq!(m.len(), 2);
        assert!(m[0].primary);
        assert_eq!((m[0].current.width, m[0].current.refresh), (1920, 60));
        assert_eq!(m[0].modes.len(), 4);
        assert_eq!((m[1].current.refresh, m[1].native.refresh), (165, 60));
    }
}
