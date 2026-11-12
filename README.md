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
- Any other text (or a voice note) goes to the agent, the same as the chat tab. See
  [Remote agent](#remote-agent-telegram-discord-and-voice-notes).

The app drafts the announcement with the local model. It appears in Announcements as
pending for your approval. If you turn on **Post announcements without approval** in
Settings, it posts to the Discord webhook and the Telegram channel automatically.
Start the listeners from the Announcements tab.

## Remote agent (Telegram, Discord, and voice notes)

You can talk to the agent from your phone, by text or voice note, through your Telegram bot
or a Discord bot. Each channel gets its own conversation, and it also appears in the chat
sidebar as "Remote: Telegram" or "Remote: Discord".

Turn it on in **Settings > Remote agent**, then press **Start**. Turn on "Start the remote
agent when the app opens" to keep it running. Only your Telegram owner chat and your Discord
user ID can send commands. Everyone else is ignored.

Voice notes are transcribed on your computer by a local Whisper model (no cloud). The first
use downloads the model, and the Settings panel shows its progress. Replies and voice notes
are both kept in the conversation.

### Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and click
   **New Application**.
2. Open **Bot** in the left menu. Click **Reset Token** and copy the token. Paste it into
   Settings as **Discord bot token**. Keep it private.
3. On the same page, under **Privileged Gateway Intents**, turn on **Message Content Intent**
   and **Server Members Intent**. Save.
4. Open **OAuth2 > URL Generator**. Tick the **bot** scope. Under bot permissions, tick
   **Send Messages**. Open the generated URL and add the bot to your server.
   (The URL has this form: `https://discord.com/oauth2/authorize?client_id=APPLICATION_ID&scope=bot&permissions=2048`,
   where `APPLICATION_ID` is shown on the General Information page.)
5. Turn on **Developer Mode** in Discord (User Settings > Advanced). Then get the IDs you need
   by right-clicking:
   - Your user: **Copy User ID**. Paste it into **Your Discord user ID**.
   - Your server: **Copy Server ID**. Paste it into **Discord server ID**.
   - The announcement channel: **Copy Channel ID**. Paste it into **Discord announcement channel ID**.
6. Save the settings and press **Start**. The status line should say the bot is online.

For the bot to read your mentions and search members, it must be in the server, and the
announcement channel must let the bot send messages.

### Example commands

Send these as text or as a voice note:

- "Message Shrine from our bot's account." The agent looks up the member. If more than one
  matches, it asks which one. It then shows the message and asks "Send it?". Reply "yes" to
  send it. Only one message is sent per request.
- "Make a new announcement about the new partner Shrine, their link is discord.gg/shrine."
  The agent posts it to the announcement channel and the Telegram channel, then replies
  "Sent to announcements ✅" with the text.
- "Make a new announcement about the new partner we got." If the agent is missing details,
  it asks one question first, such as which partner it is.

Announcements are posted right away only when you ask to post, announce or make an
announcement. Otherwise they are saved as pending in the Announcements tab.

## Video (monkey clips)

The Video tab makes short clips of the monkey characters. The local AI plans a shot list
from your idea, and Blender renders it in the background. The monkeys have no legs: they
move by swinging on their arms.

### Install Blender 5.0

1. Download Blender 5.0 from [blender.org](https://www.blender.org/download/) and install it
   in the default folder. The app finds it at `C:\Program Files\Blender Foundation\Blender 5.0\blender.exe`
   on Windows and `/Applications/Blender.app` on macOS. Otherwise, click **Find Blender** in
   the Video tab.
2. The app starts Blender for each render in background mode, so you do not need to open it.

### Export the map from Unity

The planner places the monkeys inside the map, so it needs the level's geometry.

1. In Unity, export the level with a glTF exporter (for example UnityGLTF) as a binary
   `.glb`. Export only the level you want filmed, not the whole project.
2. Check the scale: one Unity unit must be one metre. Otherwise the shots will be too small
   or too far apart.
3. In the Video tab, click **Choose map**. `.gltf` and `.obj` also work. FBX maps are not read
   yet, so the planner uses default bounds and shows a warning.

Export one legless monkey model per character as `.glb`, `.fbx` or `.obj`, then add each one
under **Monkeys** with a short id (lowercase letters, digits and `_`, such as `mo`). Up to
8 monkeys.

### Make a video

1. Describe the video in the box and pick a format: **9:16** for TikTok and Shorts (15-45 s),
   **16:9** for YouTube (60-90 s), or **Both** for one of each (one plan, two renders).
2. Click **Plan shot list**. Read the shot list. It shows the camera and the actions of each
   shot. The first shot is a 1.5 s hook.
3. Click **Render it**. That click is your yes. Rendering takes minutes. The queue shows
   the progress of each render, and you can cancel one.
4. Finished videos appear under **Videos**. Play them there, then:
   - **Add captions** writes one caption per line, spread evenly over the clip, or with a
     start and end time. Vertical clips keep the text above the bottom third, where TikTok
     puts its caption and buttons. Captions make a new copy.
   - **Export TikTok**, **Export Shorts** or **Export YouTube** re-encodes the clip at the
     platform's frame size. A clip with the wrong shape gets black bars.
   - **Open videos folder** shows where the files are kept.

If Ollama is not running, the shot list comes from a built-in template, and the Video tab
says so. You can still render.

In the chat, ask for a video in the same way: "make a video about the monkeys racing to the
lantern". The agent shows the shot list and asks "Render it?". Only a yes in your next
message starts the render. From Telegram or Discord, the finished video is sent back to you
(up to 50 MB on Telegram, 25 MB on Discord). Larger files get a message with the local path.

## Editor (raw gameplay recordings)

The Editor turns a raw gameplay recording into a short post. Give it the recording and say
"edit this for posting" (in the app chat, or to the bot on Telegram or Discord). The editor
analyses the clip, plans the edit (hook, segments, music mood), and waits for you.

1. Get the recording in: attach it in the chat (paperclip), drop it on the **Editor** tab,
   send it to the bot (Telegram up to 20 MB, Discord up to 25 MB), or drop it in the **watch
   folder**. Bigger files: drop them in the watch folder. The app shows the folder path.
2. The plan shows the hook, a timeline (faster segments in cyan, slower in amber, zoomed in
   green on top) and the music mood. **Restyle** re-plans with another style.
3. Render only when you say yes: "Render it?" in the chat, or **Render** on the Editor tab.
   Rendering runs in the background. Telegram and Discord get the finished file back, then
   the question "Rate it 1-5?". Finished edits are in the gallery on the Editor tab.
4. Rate it with the stars and a note, or just tell the bot "that one was great" or "too many
   zooms". Ratings and notes are saved and shown in "Edit history and learned preferences".

Settings (Settings tab, Editor group): the music folder, the default platform (tiktok), the
watch folder (empty uses the default folder), and "Render right after planning" (off by
default, so you always get the "Render it?" step).

Music: use only your own music or royalty-free tracks, or the built-in generated tracks.
Do not use copyrighted songs.

"Learning" here means saved feedback: your ratings and notes are kept, and the best ones are
shown to the editor as examples. It is not model training. A LoRA training export may come
later; today "Export training set" writes the saved data.

The editor itself (analysis, planning, rendering) lives in `src/core/editor/`. If it is not
installed, the Editor tab says so and the rest of the app works as before.

## The no-auto-DM rule

The app never sends direct messages, comments, or posts on its own, and it never automates
TikTok or YouTube. The one exception is the Discord bot: you can ask the agent to send a
direct message or a channel message. It always shows a preview and sends only after you
reply "yes" to that preview, one message per request. For each lead:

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
