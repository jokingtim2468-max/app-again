---
title: GaitForge
tags: [app, rust, egui, ml, physics, evolution-strategies]
created: 2026-12-02
---
# GaitForge — project notes

Fallback location (Obsidian vault not connected in the cloud session). Related: [[Desktop App Build Standard]].

## Architecture
- `src/body.rs` — `Part`/`Creature`: box parts (w,h,d m), density or `mass_override` kg, `com_offset` (fraction of half-size), parent/offset/joint_at, limits (rad), strength, foot. `realised(rnd)` bakes scale + jitter (mass of exact-weight parts scales by k³). `center_of_mass()` = Σ m·(pos + local_com) / Σ m. Presets: duck (0.95 kg body, CoG at [0.15,-0.35]), human (Dempster-style segment masses: trunk 35, head 5.6, thigh 7, shank 3.2, foot 1.0 kg), quadruped.
- `src/sim.rs` — rapier2d 0.36 `PhysicsWorld`, dt 1/60, g 9.81. Ground cuboid half-extents 2000×0.5, friction 0.9 (feet 1.2). Collision groups: creature only vs ground. `MassProperties::new(local_com, mass, inertia=m(w²+h²)/12)`. Revolute joints, contacts off, `set_motor_position(target, 4·τmax, 0.3·τmax)`, `set_motor_max_force(τmax)`, τmax = strength · total weight(N) · max(w,h). Fall = torso y < 45 % start or |tilt| > 1.3 rad.
- Observation (size 6 + 2·joints + feet + 3): sin/cos tilt, angvel·0.2, v/size·0.2, height ratio−1, joint rel angle & rel angvel·0.1, foot contact ±1, 1.5 Hz phase sin/cos, target dx (clamped ±3 sizes, /3; Walk = 1).
- Score = forward·progress(body-lengths) + upright·cos(tilt)·t − energy·Σ(Δa²+0.1a²)·dt − fall. ReachTarget progress = (d0−d)/size + 3 if within 0.5 size.
- `src/train.rs` — OpenAI-ES: antithetic pairs share the episode seed, rank-normalised to [-0.5,0.5], grad/(N·σ) − 0.005·θ, Adam(0.9,0.999). Defaults pop 48, σ 0.05, lr 0.03, 8 s episodes, hidden 32. Threads via `std::thread::scope`.
- `src/updater.rs` — tag rule `release_tag()`; raw.githubusercontent.com/<repo>/<branch>/version.json; assets `GaitForge-Setup-windows.exe`, `GaitForge-macos.dmg`, `GaitForge-linux.tar.gz`.
- `build.rs` — `GAITFORGE_BRANCH` env or `git rev-parse --abbrev-ref HEAD`; winresource icon on Windows.
- Single instance: `File::try_lock` on `instance.lock`; second launch writes `focus.request`, first instance polls (≤700 ms) and sends `ViewportCommand::Focus`.
- Loading screen: same window starts borderless 460×320, 5 stages ≥1.25 s, then Decorations(true) + 1280×800.
- egui 0.38 API: `App::ui(&mut self, ui, frame)`, `egui::Panel::top/left/bottom(..).show(ui, ..)`, `CentralPanel::default_margins()`, `on_exit(Option<&glow::Context>)`.

## Design tokens
BG #0E1218, panel #161C24, emerald #20D6A0, cyan #40C4FF, amber #F5BE3C (CoG), red #F05A5A, muted #8C96A5. Faceted shapes: chamfered boxes, octagon CoG marker and logo (no circles in branding).

## System changes
Only optional "start with OS" (HKCU Run / LaunchAgent / autostart .desktop), user-toggled and reversible. Nothing else is changed, so no restore-on-crash state file is needed.

## Verified (2026-12-02, Linux container)
- `cargo test --release`: 22 unit tests pass (mass/CoG maths, cubic scaling, JSON defaults, physics mass = design mass, joints stay connected, ES improves score, logging rotation, atomic settings, tag rule, version compare). `long_train_report` is `#[ignore]` (≈7 min).
- Learning results, 150 generations, defaults: duck walk 0.87 m in 8 s without falling; quadruped 6.2 m but ends fallen (lunging gait); duck charger task only +0.14 m of 1.74 m — needs much longer training (not yet good).
- Ran the release build under Xvfb, drove with xdotool, read screenshots: loading screen, Designer, Train (chart live), Watch (best brain walked 1.21 m in 5.3 s), Settings, log panel. Single instance: second launch exits 0 and first window gets focus request. Saving a brain wrote `models/my brain.json`.
- Memory ~120 MB RSS (Xvfb software GL). CPU idle 3 %, training ~310 % on 4 cores.
- `cargo check --target x86_64-pc-windows-gnu` passes. `x86_64-apple-darwin` cannot be checked here (ring needs Apple's C toolchain) — CI builds it.
- NOT verified: Windows installer, silent update relaunch, macOS DMG/desktop alias, update download (repo branch not on GitHub at test time; a private repo makes raw.githubusercontent.com return 404).

## Decisions
- rapier2d multibody joints (reduced coordinates): impulse joints let light feet separate from a heavy body.
- Force-based motors so torque is real N·m and capped at a servo-like limit.
- ES instead of PPO: no gradient library, embarrassingly parallel, robust for small brains.
- Space was the first training hotkey but egui uses Space to press the focused button → default F5.
