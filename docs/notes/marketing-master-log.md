---
title: Marketing Master - Build Log
tags: [marketing-master, monkee-mystery, log]
date: 2026-11-12
---
# Marketing Master build log
Fallback for the Obsidian vault, which wasn't connected this session. See [[SPEC]] and [[CORE]].

## Decisions
- The game name is a setting (`gameName`). The default is "Monkee Mystery".
- Local AI runs through Ollama with `qwen3:4b` as the default (about 3 GB of VRAM on an RTX 4060 8GB). `qwen3:8b` is optional.
- Human-in-the-loop: the app finds leads and drafts DMs, and the user sends them. No auto-DMs.
- The built-in browser (Electron WebContentsView, partition `persist:scout`) captures leads, so no API key is needed.
- The chat-first UI uses a modern AI-chat layout with its own branding.

## Design tokens
- Background #0B0F14, panel #121821, emerald #10B981, amber #F59E0B, plus cyan accents.
- Fonts: Space Grotesk (display), JetBrains Mono (numbers).
- Logo: faceted monkey head with a question mark, no circles (build/logo.svg).

## Verified
- Core: 66/66 tests pass (`npm test`).
- Linux `electron-builder --linux dir` builds, and the headless smoke test ran with no errors.
- Not verified: Windows/macOS installers, a live Ollama chat, live site capture, auto-update.
