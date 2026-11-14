---
title: QOL Overlay
tags: [qol-overlay, rust, egui, overlay]
date: 2026-11-14
---

# QOL Overlay

A Rust desktop app (binary `qol-overlay`) that draws a small quality-of-life overlay on top of games and the desktop: now-playing media, Discord direct-message alerts, and a few utility widgets. Built with eframe/egui. Packaging follows [[App Packaging Standards]], and the color themes are defined in [[Theme Palettes]].

## Architecture

### Why a custom overlay instead of Discord's overlay

Discord's in-game overlay has no third-party widget API. Injecting into Discord's overlay process would mean hooking another app's internals, which is fragile and breaks on every Discord update. The app instead runs its own overlay window with eframe/egui, an immediate-mode GUI.

The overlay window is:

- transparent,
- borderless,
- always on top,
- click-through, so mouse input passes to the game underneath.

This works over borderless-windowed games and normal windows. It does not work over exclusive fullscreen, because the game then owns the display surface and no other window can be composited above it. The usual advice applies: run the game in borderless windowed mode.

## Media sources

Each platform reads now-playing information from a different source:

- **Windows:** the Global System Media Transport Controls (GSMTC) session list. Sessions are filtered by app id so only the chosen players (for example Spotify) appear.
- **Linux:** MPRIS over D-Bus. The app reads each player's metadata and playback state from the session bus.
- **macOS:** AppleScript, queried for Spotify and Music only. Other players are not read on macOS.

## Discord DMs

Direct-message alerts come from the Windows notification listener (`UserNotificationListener`). Windows delivers Discord's toast notifications to the app, and the app shows them in the overlay.

The app deliberately does not read DMs through Discord's API. Reading DMs that way needs a user token, which turns the client into a selfbot. Selfbots violate Discord's Terms of Service and can get the account banned. Notification capture needs no token and only sees what Windows already shows the user.

## Themes

The overlay ships five themes:

- **Neverlose:** purple and blue accents.
- **Dark:** neutral dark grey.
- **Light:** neutral light background for bright desktops.
- **Black (AMOLED):** pure black background, for OLED screens.
- **White/Black mono:** monochrome, high contrast.

Palette values live in [[Theme Palettes]]. Each theme is a set of color tokens, so adding a theme means adding one palette, not changing widget code.

## Liquid glass

The translucent "liquid glass" background is provided by the `window-vibrancy` crate:

- **Windows:** acrylic or mica backdrop, depending on the Windows build.
- **macOS:** the native vibrancy material on the window.

## Auto-updater

On startup the app reads `Cargo.toml` from the repository's raw file URL on the `vibe-coded/funny-bardeen-d37kek` branch and compares its version with the running build. If the remote version is newer, the app downloads the matching release asset for the current OS.

The release asset names and the update check both depend on the release workflow in `.github/workflows/release.yml`. The workflow creates a GitHub release tagged `v<version>` for every push to that branch.

## Logs

Logs are written to the OS data directory under `qol-overlay/logs`. The exact location depends on the platform's standard data-dir convention, so check the app's log path on first run when debugging.

## Related

- [[App Packaging Standards]]
- [[Theme Palettes]]
