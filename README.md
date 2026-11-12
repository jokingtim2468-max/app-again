# Marketing Master

A desktop assistant for promoting a pre-release game. It finds creators and partner
servers, writes personalized outreach drafts with a local AI, and posts announcements.
**It never sends a message on your behalf.** You copy each draft, paste it yourself, and
mark it sent.

The app opens to a chat. Ask it to find creators, draft messages, or write an
announcement. Its tools (lead search, drafting, announcements) are shown as cards you can
expand.

## Install

Download the latest build from the GitHub Releases page of `jokingtim2468-max/app-again`.

- **Windows**: run `Marketing Master Setup.exe`. The wizard lets you choose the install
  folder and creates desktop and Start menu shortcuts. It opens the app when it finishes.
- **macOS**: open the `.dmg` and drag Marketing Master into Applications.
- **Linux**: make the `.AppImage` executable (`chmod +x`) and run it.

The app checks for updates on startup and installs them when you quit.

## Set up local AI (Ollama)

The app talks to [Ollama](https://ollama.com) at `http://127.0.0.1:11434`. Without it, the
app still works and writes drafts from templates.

```sh
ollama pull qwen3:4b     # default: small and fast, runs on 8 GB of VRAM
ollama pull qwen3:8b     # optional: better writing if your GPU has the room
```

`qwen3:4b` is the default model. Pick `qwen3:8b` in Settings for better writing. Use
Settings > Test Ollama to check the connection.

## Built-in browser (Browser tab)

You do not need an API key to find leads. The Browser tab is a real browser window inside
the app.

1. Open the Browser tab and log in to TikTok, YouTube, or Discord once. The login is kept
   across restarts.
2. Use the quick searches. They are built from your game name and keywords, for TikTok,
   YouTube, Disboard, top.gg, and Discord server search.
3. Click **Capture leads on this page**. The app reads the profiles or servers on the page
   you have open and adds them to Leads, scored and de-duplicated.
4. Turn on **Auto-scroll & capture** to scroll slowly (every 2 to 5 seconds, up to 30
   scrolls) and capture as you go. It only scrolls and reads. It never clicks follow or
   message buttons and never sends anything. Switching tabs stops it.
5. **Send captured leads to chat** opens a chat with the captured handles, ready to draft
   messages.

The YouTube Data API search in Leads is optional. It needs an API key in Settings.

## Chat and skills

- **Chat** is the main view. Enter sends, Shift+Enter adds a line, and Stop cancels a reply
  in progress.
- **Skills** are markdown instructions the assistant follows when you select them as chips
  above the composer. Built-in skills are read-only. Use **Duplicate as my skill** to make
  an editable copy, or **New skill** to write your own.

## Telegram and email commands

Announcements can start from your own messages:

- Telegram: send to your bot from the owner chat set in Settings (`Owner chat ID`).
- Email: send from the allowed address set in Settings (`Allowed sender address`).

Commands:

- `partner: NAME` writes a partner announcement for NAME.
- `update: TEXT` writes an update from TEXT.
- Any other text is treated as a free-form announcement request.

The app drafts the announcement with the local model. It appears in Announcements as
pending for your approval. If you turn on **Post announcements without approval** in
Settings, it posts to the Discord webhook and the Telegram channel automatically.
Start the listeners from the Announcements tab.

## The no-auto-DM rule

The app never sends direct messages, comments, or posts to Discord, TikTok, or YouTube,
and it never automates those sites. For each lead:

1. Generate a draft (Leads or chat).
2. Review and edit it in Drafts, then approve it.
3. Click **Copy & open profile**. The text goes to your clipboard and the profile opens in
   your browser.
4. Paste and send it yourself, then click **Mark sent**, and later **Mark replied**.

## Develop

```sh
npm install
npm start                      # run the app
npm test                       # node --test test/
npm run dist:linux             # AppImage and unpacked dir
npm run dist:win               # Windows NSIS installer
npm run dist:mac               # macOS dmg and zip
```

Regenerate the logo and icons from `build/logo.svg` with
`NODE_PATH=/opt/node22/lib/node_modules node build/scripts/render-logo.js`, which uses
Playwright's Chromium. Regenerate the UI screenshot in `docs/screenshots/ui.png` with
`node build/scripts/screenshot-ui.js`.

Layout: `main.js` (window, splash, IPC, built-in browser, updater), `preload.js` (the
`window.api` bridge), `src/ui/` (chat, browser, leads, drafts, announcements, skills,
settings, logs), and `src/core/` (the services). Data is stored as JSON in the app's user
data folder. Logs are in the `logs` folder inside it.

## Releases

`.github/workflows/release.yml` builds Windows, macOS, and Linux on pushes to the release
branch and on `v*` tags, and publishes the artifacts to GitHub Releases.
