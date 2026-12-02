# GaitForge

Design a creature with **realistic sizes, weights and centre of gravity**, then let a
machine-learning trainer teach it to **walk** — or to **walk to a charger and stop on it**
(like the self-docking trick people train small duck-style robots to do).

## Install

| OS | Download (GitHub Releases) | What happens |
|---|---|---|
| Windows | `GaitForge-Setup-windows.exe` | Wizard installer, per-user (no admin). Adds Start Menu + desktop shortcut and launches GaitForge. |
| macOS | `GaitForge-macos.dmg` | Drag GaitForge to Applications. First launch adds a Desktop shortcut. Unsigned: right-click → Open the first time. |
| Linux (test build) | `GaitForge-linux.tar.gz` | `tar xzf GaitForge-linux.tar.gz && sh GaitForge/install.sh` — installs to `~/.local/share/gaitforge`, adds menu + desktop entries, an uninstaller, and launches. |

Releases: `main` → tag `vX.Y.Z`; other branches → `vX.Y.Z-<branch with / as ->`.

## How to use

**Designer tab**
- *Start from*: Duck-style biped (~44 cm, ~1.4 kg), Human-like biped (1.75 m, ~70 kg, real body-segment weights), or Quadruped (~12 kg).
- *Overall size ×*: scales everything. Weight grows with the cube of size, like real objects.
- *Size / weight fluctuation*: every training episode gets a randomly resized/reweighted body, so the learned brain copes with real-world differences.
- Per part: length/height/depth in metres; weight either from a **material density** (foam, wood, PLA print, flesh, aluminium, or any kg/m³) or an **exact kg** value; the **centre of gravity inside the part** (e.g. a battery low in the body); joint position, joint range, motor strength, and whether it's a foot.
- The preview shows the whole-body **centre of gravity** (amber octagon), total weight, height, and whether the creature can stand still (CoG over the feet).
- *Saved configs*: save under a name, click a name to load it, **pin** one to load automatically at start. Nothing auto-saves into a named config.

**Train tab** — pick *Walk forward* or *Walk to the charger*, tune rewards (progress, stay upright, energy, fall) and training (population, noise, learning rate, episode length, brain size, CPU threads). ▶ Train from scratch / ⏩ Continue / ⏹ Stop. The chart shows population mean and the current brain. *Save best* writes the brain as JSON.

**Watch tab** — runs the best brain live at real speed (0.1×–4×), camera follows the creature, live centre of gravity drawn, charger shown for the target task. Each reset is a new randomly-fluctuated body.

**Settings tab** — start with system, rebindable hotkeys (default F5 = start/stop training, R = reset watch, L = log), update check / version / branch, open log/config/brain folders.

## How it works
- Physics: [rapier2d] side-view rigid bodies. Each part's mass and centre of gravity are set explicitly (`MassProperties`), so the simulation weighs exactly what the Designer says.
- Motors: position-controlled joints; max torque = strength × body weight × part length, so a bigger/heavier creature needs proportionally stronger motors — just like real servos.
- Brain: 2-hidden-layer tanh MLP. Inputs: body tilt, spin, velocity, height, every joint angle/speed, foot contacts, a gait clock, and direction to the charger. Outputs: target angle per joint.
- Learning: OpenAI-style evolution strategies (antithetic noise, rank-normalised, Adam), multi-threaded.
- Score is measured in **body lengths**, so a duck and a human are compared fairly.

Brain JSON: `{ "net": { "sizes": [in, h, h, out], "params": [...] }, "creature": {...}, "config": {...} }` — params are per layer: weights row-major (`out × in`), then biases; tanh on every layer.

## Files
| | Windows | macOS | Linux |
|---|---|---|---|
| Settings, configs, brains | `%LOCALAPPDATA%\GaitForge` | `~/Library/Application Support/GaitForge` | `~/.config/gaitforge` |
| Logs (1 MB × 5, rotating) | `…\logs\gaitforge.log` | same folder `/logs` | same folder `/logs` |

## Updates
At start the app reads `version.json` from the branch it was built from and shows a banner if newer. *Download and install* fetches that branch's release asset, runs the installer silently (Windows) / opens the DMG (macOS) / runs `install.sh` (Linux), and exits. To ship an update: bump `version` in `version.json` and `Cargo.toml`, push.

CI needs GitHub Actions enabled: **Settings → Actions → Allow all actions**, and **Workflow permissions → Read and write**.

## Build locally
```bash
cargo test --release
```
```bash
cargo run --release
```
Linux needs `libxkbcommon-dev libgl1-mesa-dev`.

[rapier2d]: https://rapier.rs
