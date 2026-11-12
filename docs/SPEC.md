---
title: Monkee Marketing Master - Spec
tags: [marketing-master, spec, electron]
---
# Marketing Master (for [[Monkee Mystery]])

Desktop app (Electron, plain JS, no TypeScript) that promotes a pre-release game.
Game name is a SETTING (`gameName`, default "Monkee Mystery"), never hard-coded.

## Hard rules
- Human-in-the-loop: the app NEVER auto-DMs anyone. Only exception: the owner asks the Discord bot to send ONE message, sees the exact preview and says yes. It finds leads,
  scores them, drafts a personalized message; the user clicks "Copy & open profile" / "Mark sent".
- Local AI via Ollama HTTP (`http://127.0.0.1:11434`). Default model `qwen3:4b` (fast on 8GB VRAM; `qwen3:8b` optional for better writing).
  Fallback when Ollama is down: template-based drafts (app must still work).
- Every module logs through `src/core/logger.js` (rotating file in userData/logs + console).
- Data: JSON files in Electron `app.getPath('userData')` (core takes a `dataDir` arg so it runs in plain Node tests).

## Layout (file ownership)
- Agent A (core, pure Node, no Electron imports): `src/core/**`, `test/**`
  - logger.js, store.js (JSON store: settings, leads, drafts, announcements, history)
  - llm.js (Ollama chat + `isAvailable()` + template fallback)
  - leads/youtube.js (YouTube Data API v3 search by keywords, subscriber range, contact from description)
  - leads/tiktok.js (import from pasted profile URLs / CSV; builds hashtag search URLs for the user to open; no scraping)
  - leads/discord.js (import partner servers from pasted invite links/notes; partner-request drafts)
  - scoring.js (fit score 0-100: niche keywords, size sweet-spot 1k-200k, activity)
  - drafts.js (LLM-personalized outreach per platform, status: draft/approved/sent/replied)
  - announce/discordWebhook.js, announce/telegram.js (Bot API send + long-poll getUpdates), announce/email.js (nodemailer SMTP send + imapflow IMAP poll)
  - announce/triggers.js: owner sends "partner: NAME" / "update: TEXT" / free text via Telegram (owner chat id only) or email (allowed sender only) -> LLM writes announcement -> queued for approval OR auto-post if `autoPostAnnouncements` true -> posts to Discord webhook + Telegram channel.
  - index.js exports `createCore({dataDir})` returning all services.
- Agent B (shell): `package.json`, `main.js`, `preload.js`, `src/ui/**`, `build/**`, `.github/workflows/**`, `assets/**`
  - Custom frameless UI (dark, emerald/amber accents, display font + monospace for numbers). Tabs: Dashboard, Leads, Drafts, Announcements, Content, Settings, Logs.
  - Splash/loading window: logo centered, progress bar BELOW logo, steps (init logs, load data, check Ollama, check updates).
  - IPC: `ipcMain.handle('core:<service>.<method>')` generic bridge to createCore.
  - electron-updater from GitHub Releases of `jokingtim2468-max/app-again`; channel = branch configured in package.json `build.publish`.
  - electron-builder: Windows NSIS wizard (oneClick:false, allowToChangeInstallationDirectory, desktop+start menu shortcuts, runAfterFinish), macOS dmg, Linux AppImage + dir (for testing).
  - GitHub Actions: build on push to the release branch, publish to Releases.
