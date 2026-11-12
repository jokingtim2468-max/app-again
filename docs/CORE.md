---
title: Marketing Master - Core API
tags: [marketing-master, core, api]
---
# Core API

Pure Node.js (CommonJS, Node 20+). No Electron imports. Source lives in `src/core/`, tests in `test/`. The product contract is [[SPEC]] and the game is [[Monkee Mystery]] (set in `gameName`).

## Create the core

```js
const { createCore } = require('./src/core');
const core = createCore({ dataDir, logger? });
```

- `dataDir` (required): data lives in `data/*.json`, `conversations/*.json`, `skills/*.md` and `logs/app-YYYY-MM-DD.log`.
- `logger` (optional): any object with `debug/info/warn/error`. Defaults to the file logger.
- Every service method is `async` and returns JSON-serializable data, so it can cross the Electron IPC bridge.
- Triggers do not start by themselves. Call `core.remote.resume()` (starts the listeners only if `remoteAgentEnabled`) or `core.announce.triggers.start()`.
- `core.dispose()` stops the listeners. It does not change `remoteAgentEnabled`.
- `createCore` options for tests: `voice` (a fake transcriber), `discordClientFactory` (a fake discord.js client), `fetchImpl`.
- `createCore` options for video: `videoRoot` (the folder holding `blender/run.py`; the shell passes the unpacked path when packaged) and `onVideoEvent` (receives render progress).

Top-level keys: `logger`, `store`, `llm`, `leads`, `scoring`, `drafts`, `announce`, `conversations`, `skills`, `agent`, `remote`, `voice`, `video`, `editor`, `extractors`, `dispose`.

## Safety rules (apply to every service)
- The app never auto-DMs anyone. Nothing sends on its own: a message goes out only when the owner asks for it.
- The one exception is the Discord bot. `send_discord_dm` and `send_discord_channel_message` send only when the owner's latest message is a yes (`yes`, `send`, `go`, `do it`, ...) after a preview. They are refused unless that check passes, and at most one direct send is allowed per user turn. No bulk sending, no loops. Nothing touches TikTok or YouTube.
- Automatic posting only goes to the owner's own Discord announcement channel (through the bot, or the webhook as a fallback) and Telegram channel, and only when `autoPostAnnouncements` is on, or when `post_announcement` is called on a request to post.
- Chat never publishes unless asked. `publish_announcement` is refused unless the user's latest message explicitly asks to publish. `post_announcement` posts without a second step only when the latest message asks to post, announce or make an announcement.
- Secrets never reach logs. Telegram tokens, Discord bot tokens, webhook URLs, `key=` params and any setting whose name matches pass/token/secret/apiKey/webhook are redacted.
- Telegram accepts commands only from `telegramOwnerChatId`. Discord accepts commands only from `discordOwnerUserId` (DMs, or mentions in `discordGuildId`). Email accepts commands only from `allowedEmailSender` (empty means no email commands). Other senders are ignored and logged, and get no reply.

## logger
- `getRecent(n)` returns the last `n` entries (max 2000), oldest first. Each entry is `{ts, level, msg, scope?, meta?}`.
- Keeps the newest 14 `app-YYYY-MM-DD.log` files.
- Level comes from `MM_LOG_LEVEL` (default `info`).

## store
- `getSettings()` returns defaults merged with saved values.
- `updateSettings(patch)` accepts whitelisted keys only. Partial `smtp`/`imap` objects merge. Ports are validated. An empty string clears a value; leave a key out to keep it.
- `list(collection)`, `get(collection, id)`, `upsert(collection, item)`, `patch(collection, id, fields)`, `remove(collection, id)`. Collections: `leads`, `drafts`, `announcements`, `conversations`.
- `transact(collection, fn)` is for the main process only (takes a function). Writes are serialized per collection and atomic (temp file, fsync, rename). A corrupt file is moved aside (`*.corrupt-<ts>`) and the store starts empty.

## llm (Ollama)
- `isAvailable()` returns a boolean, with a 1.5 s timeout.
- `listModels()` returns model names, or `[]`.
- `chat(system, user, {timeoutMs?, temperature?})` returns text with `<think>` blocks stripped. It throws on failure. Callers fall back to templates.
- `chatRaw({messages, tools?})` returns `{content, toolCalls}`. Used by the agent.
- `chatStream({messages, tools?, onToken})` streams the same shape.
- Requests use `think: false`, `num_ctx: 8192`, and AbortController timeouts (90 s default).

## scoring
- `explain(lead)` returns `{score 0-100, explanation: string[], breakdown: {niche, size, activity}}`.
- `rescoreAll()` recomputes every saved lead.
- Score = niche keywords (max 40) + audience size (max 35, sweet spot 1k-200k) + contact/link/notes/activity (max 25).

## leads
Lead shape: `{id, platform, handle, name, url, followers, contact, notes, score, status, createdAt, explanation}`. Statuses: `new | contacted | replied | skipped`. Platforms: `youtube | tiktok | discord`.

Shared methods on every platform object: `list({status?, minScore?})`, `get(id)`, `setStatus(id, status)`, `setNotes(id, notes)`, `remove(id)`.

- `leads.tiktok.importFromText(text)`: accepts profile URLs, `@handle`, bare handles, and CSV lines `handle, followers, email, notes`. Returns `{added, skipped, errors}`.
- `leads.tiktok.searchUrls(keywords?)`: returns `tiktok.com/search` and `/tag` URLs for the user to open. Nothing is fetched.
- `leads.discord.importFromText(text)`: parses `discord.gg` and `discord.com/invite` links. Name is the text before the link, notes the text after, and `members` sets the size.
- `leads.youtube.search({keywords?, minSubscribers?, maxSubscribers?})`: optional fallback that uses the YouTube Data API. Needs `youtubeApiKey`.
- `leads.importCaptured(items)`: items from the built-in browser extractors, shaped `{platform, handle?, name?, url?, followers?, notes?}`. `followers` may be a string such as "12.3K". Normalizes, dedupes by platform+handle and by platform+url, scores, saves. Returns `{added, skipped}`.

## extractors (built-in browser)
- `extractors.script(hostname)` returns a self-contained IIFE string. The shell runs it in the page with `executeJavaScript`, and it evaluates to `[{platform, handle, name, url, followers, notes}]`.
- Supported hosts: `tiktok.com` (profile links, follower text), `youtube.com` (@handle and channel links, subscriber text), `disboard.org`, `top.gg`, `discord.com/servers` (listing name, invite or listing URL, member count, tags as notes).
- Anchors are matched by href pattern, not class names. Each anchor has its own try/catch, and any total failure returns `[]`.
- Unsupported hosts get a no-op script that returns `[]`.
- `parseCount("12.3K" | "1.2M" | "4,512")` is exported from `src/core/extractors.js`.

## drafts
- `generate(leadId, {tone?, context?})`: uses the LLM when Ollama is up, otherwise a template. Returns `{id, leadId, platform, subject, body, status, generatedBy: 'llm'|'template'}`. YouTube drafts are emails with a subject line.
- `list({leadId?, status?})`, `get(id)`, `update(id, {subject?, body?})`, `setStatus(id, status)`, `remove(id)`.
- Statuses: `draft | approved | sent | replied`. `sent` sets the lead to `contacted` and records `sentAt`. The user sets `sent` after sending it themselves.

## announce
- `discordWebhook.send(content)` and `test()`. Posts with `allowed_mentions: {parse: []}`, so no @everyone pings. Returns `{ok, status?, error?}` and never throws.
- `telegram.sendChannel(text)`, `sendOwner(text)`, `test()`. Never throws.
- `email.send({to, subject, text})`, `test()`. Never throws.
- `triggers`:
  - `start()` / `stop()` / `status()`. Telegram long-poll and an IMAP poll every 2 minutes.
  - `submit(text, source?)`: parses the command, creates a pending announcement, and auto-posts only if `autoPostAnnouncements` is on. Returns `{ok, reply, announcement?}`.
  - Commands: `partner: NAME [- link]` and `update: TEXT` save a pending announcement. Any other Telegram text, and any voice note, goes to the remote gateway (see below). Email free text still goes to `submit`.
  - `list({status?})`, `get(id)`, `publish(id)`, `reject(id)`, `updateText(id, text)`.
  - `createAnnouncementText({source, kind, input, text})`: saves a pending announcement whose text is already final (no LLM rewrite). Used by `post_announcement`.
  - `publish` posts to Discord and to the Telegram channel, whichever are set. Discord goes through the bot's announcement channel when the bot is online, otherwise through the webhook. Status becomes `posted` or `failed`, with per-destination `results`.

## conversations
Saved as `conversations/<id>.json`: `{id, title, createdAt, updatedAt, skills: [ids], messages: [{role, content, toolCalls?, ts}]}`.

- `list()`: metas only (no messages), newest first.
- `get(id)`, `create({title?, skills?})`, `rename(id, title)`, `setSkills(id, skills)`, `remove(id)`.
- `search(query)`: case-insensitive, over titles and message text. Returns metas with a `snippet`.
- Ids must match `[A-Za-z0-9-]{8,64}`, which blocks path traversal.

Through `core.conversations`, `create()` with no skills turns on the default skills.

## skills
Markdown files with YAML frontmatter: `id`, `name`, `description`, `default: true|false`.
- Built-in: `src/core/skills/*.md` (`outreach-dm`, `persuasion-psychology`, `emoji-announcements`, `discord-partnerships`, `tiktok-hooks`, `youtube-creator-pitch`).
- User: `${dataDir}/skills/*.md`. A user skill with the same id overrides the built-in.
- `list()` (no bodies), `get(id)` (with body), `save(id, md)` (validates id, frontmatter match and size under 40 KB), `remove(id)` (user skills only), `defaultIds()`.

## agent (chat)
- `send(conversationId, text, {skills?})` runs the loop and returns `{conversationId, messages, offline}`.
- `sendStream(conversationId, text, opts, onEvent)` emits `{type: 'token'|'tool_call'|'tool_result'|'done'|'error', ...}`. Use this from the UI.
- `opts.channel` (`'telegram'` or `'discord'`) is set by the remote gateway. Only then does the system prompt get the remote rules: ask one follow-up question when info is missing, reply "Sent to announcements ✅" plus the text after posting, and the Discord send rules.
- Up to 6 tool rounds. After that the model must answer without tools.
- Tools: `list_leads`, `add_leads_from_text`, `draft_dms`, `update_draft`, `create_announcement`, `publish_announcement`, `post_announcement`, `get_settings` (secrets redacted), and `youtube_search` (only when the key is set). The Discord tools `find_discord_member`, `send_discord_dm` and `send_discord_channel_message` are offered only when `discordBotToken` and `discordOwnerUserId` are set.
- `find_discord_member {query}` returns candidates `{id, username, displayName}`. When several match, the model must ask which one.
- `send_discord_dm {userId, text, confirmed}` and `send_discord_channel_message {channelId, text, confirmed}`:
  - `confirmed` false (or missing) returns `{needsConfirmation: true, preview}`. Nothing is sent.
  - `confirmed: true` sends only if the owner's latest message matches a yes (`yes`, `yep`, `send`, `send it`, `go`, `do it`, `ok`, ... as the whole message). Otherwise it returns an error and sends nothing.
  - Arrays are refused, and at most one direct send per user turn (the second one returns an error).
- `post_announcement {text}` posts right away when the latest message asks to post, announce or make an announcement (`make an announcement about X`, `announce X`, `post it`, `publish`). Otherwise it saves a pending announcement and does not post.
- The system prompt includes the game name and pitch, today's date, and the active skill text (capped at 6000 characters). It carries the hard rule: never claim a message was sent unless a send tool returned `ok: true`.
- Ollama down: returns a message on how to start Ollama. DM requests still produce template drafts for `@handles` named in the message.
- Titles are generated after the first reply (LLM, falling back to the first 6 words).

## remote (Telegram, Discord and voice notes)
- `remote.start()`: saves `remoteAgentEnabled: true` and starts the listeners (Telegram long-poll through triggers, Discord bot). `remote.stop()` saves false and stops them. `remote.resume()` starts the listeners only if the flag is on, and is what the app calls at launch.
- `remote.status()`: `{listening, enabled, telegram: {configured, polling}, discord: {configured, online, username, lastError}, voice, whisperModel, whisperLanguage}`. `voice` is the `core.voice.status()` result.
- `remote.handleMessage({channel, ownerId, text?, audio?, reply})`: the gateway. `channel` is `'telegram'` or `'discord'`. `audio` is `{buffer, mime, filename}`. `reply` is an async function. It is in-process only, because the bots call it.
  - One conversation per channel and owner, titled "Remote: Telegram" or "Remote: Discord". Its id is kept in `dataDir/remote/conversations.json`.
  - Voice: `voice.transcribe` runs first, then the reply `🎙️ heard: <transcript>`. A failed transcription replies with the error and does not call the agent.
  - Messages for one conversation run in order (a per-conversation lock).
  - The reply is the agent's final text. Errors reply "Something went wrong: ...".
- Telegram bot (`remote/telegramBot.js`): `handleOwnerMessage(msg)` handles text, `voice` and `audio` (`getFile` through `telegram.downloadFile`, 20 MB limit). Triggers checks the owner chat first.
- Discord bot (`remote/discordBot.js`): discord.js 14.27.0, with intents Guilds, GuildMembers, GuildMessages, DirectMessages, MessageContent and partial Channel. It accepts only `discordOwnerUserId`, in DMs or with a mention in `discordGuildId`. Voice messages are `audio/ogg` attachments with the IS_VOICE_MESSAGE flag.
  - Outbound: `sendDM(userId, text)`, `sendChannel(channelId, text)`, `postAnnouncement(text)` (never throws), `findMembers(query)` (guild search). `status()`, `isOnline()`, `start()`, `stop()`.
  - Settings: `discordBotToken` (secret), `discordOwnerUserId`, `discordGuildId`, `discordAnnounceChannelId`.

## voice (optional)
`src/core/index.js` loads `./voice` (see [[VOICE]]) inside a try/catch. If the module is missing or fails to create, the core still works: `core.voice.status()` returns `{available: false, reason}`, and voice notes get a reply saying they are not available.
- `core.voice.transcribe(buffer, {mime, filename})`, `core.voice.status()`, `core.voice.warmup()`.
- Settings: `whisperModel` (default `onnx-community/whisper-base`), `whisperLanguage` (default `auto`).

## video (monkey clips)
Plans a shot list with the local AI, renders it with Blender 5.0 in the background, and adds captions and platform exports with ffmpeg. Code: `src/core/video/`. The Blender pipeline is in `video/blender/` (its interface is in [[#video-blender-interface]]).

Modules:
- `director.js`: `planVideo({prompt, format, characters, mapInfo, llm})`. The LLM answers with JSON only (`format: 'json'`). Every plan is validated against the shot rules; the LLM gets the problems back and may repair up to 2 times. If Ollama is down, or the plan still fails, a deterministic template plan is used and `fallbackReason` says why. Characters are monkeys with no legs: the rules tell the model to use arm locomotion only.
- `jobs.js`: `buildJobs(plan, {mapPath, videosDir})` returns one job per format. For `both`, the plan is made to the 16:9 length (60-90 s) and the 9:16 job is cut from it (middle shots dropped, the hook and last shot kept) to 15-45 s. `validateJob` checks a job against `job.schema.json` and the Blender action rules before render.
- `renderer.js`: `render(job, onProgress)` spawns Blender headless (`--background --python video/blender/run.py -- --job <file>`) and parses `PROGRESS <0-100> <message>` lines. One render at a time (a queue). `cancel(id)` removes a queued job or kills a running one and deletes the partial output. The job id is the output file name, `<id>.mp4`. Blender is found in `blenderPath`, then the usual install folders, then `blender` on PATH.
- `mapInfo.js`: reads the map's bounding box for the planner (`.glb`, `.gltf`, `.obj`). The box is converted to Blender's frame (Z up). Unreadable or FBX maps use default bounds and a warning. Node transforms are not applied, so the box is approximate.
- `ffmpeg.js`: `probe`, `captionVideo` (ASS subtitles burned in with the libass `subtitles` filter, bold, bottom-centered, 30% of the height above the bottom for vertical clips), `exportForPlatform` (exact frame size; letterboxed when the aspect differs). The Linux ffmpeg-static build has no `drawtext`, so captions use ASS.
- `index.js`: `createVideo(...)`, the service behind `core.video`. Records are kept in `dataDir/videos/videos.json`.

Files under `dataDir/videos`: `plans/<planId>.json` (the validated shot list), `jobs/<id>.json` (the Blender job), `<id>.mp4` (renders and captioned copies), `exports/<id>-<platform>.mp4`.

API (`core.video`, all async):
- `plan({prompt, format})` → `{planId, format, jobs:[{format, seconds}], shotLines, source: 'llm'|'template', fallbackReason, warnings, needsConfirmation: true}`. Saves the plan; renders nothing. `format` is `9:16`, `16:9` or `both`, and defaults to `defaultVideoFormat`.
- `renderPlan(planId, {notify?})` → `{planId, jobs: [records]}`. Queues one render per job and returns at once. Refused when no map is set, when the map changed since planning, or while the plan is already rendering.
- `list({kind?})`, `status(id)` (adds `queue`), `cancel(id)`, `remove(id)` (refused while active; deletes the files).
- `addCaptions(videoId, lines)`: lines are strings (spread evenly) or `{text, start, end}` in seconds. Makes a new captioned copy (max 12 lines).
- `exportForPlatform(videoId, 'tiktok' | 'youtube_shorts' | 'youtube')` → `{path, width, height, seconds, warnings}`. TikTok and Shorts are 1080x1920; YouTube is 1920x1080.
- `readiness()`: Blender (found, verified, path), render script present, ffmpeg present, map source and warnings, monkeys, default format, queue.
- Record: `{id, kind: 'render'|'captioned', planId, sourceId, title, format, seconds, status: queued|rendering|done|failed|cancelled, progress, message, output, bytes, error, notify, createdAt, updatedAt}`.
- Progress: `createCore({onVideoEvent})` receives `{type:'record', record}` on every change. The Electron shell forwards these to the renderer as `video:progress`.
- `dispose()` cancels running renders and waits for the pending writes.

Remote owners: when a render started from Telegram or Discord finishes, the mp4 is sent back to the owner. Telegram `sendVideo` takes up to 50 MB; a Discord DM attachment takes up to 25 MB. Larger files, and failures, get a text note with the local path.

Agent tools (see the `agent` section):
- `make_video {prompt, format}` plans only. It returns the shot list and asks for confirmation.
- `render_video {planId}` renders only when the owner's latest message is a yes (the same check as the Discord sends). Otherwise it returns `{error, needsConfirmation: true}` and nothing is queued.
- `video_status {jobId}`.

Settings: `blenderPath` (empty = autodetect), `mapPath` (the map exported from Unity), `characterModels` (`[{id, path}]`, up to 8; ids match `^[a-z][a-z0-9_]{0,31}$`), `defaultVideoFormat` (`9:16` by default; `16:9`; `both`).

<a id="video-blender-interface"></a>
### Blender interface and checks in use
- Job JSON: `{format, map, characters:[{id, model, start}], shots:[{duration, camera:{type, target}, actions:[{character, action, params}]}], output}`, as in `video/blender/job.schema.json`. The tests validate generated jobs with that schema's `schema_check.py` when Python 3 is available.
- Positions are metres, Z up. A character's `start` is the floor point under its root.
- Actions and params follow `video/blender/motion.py`. The planner uses `climb {target, height}` as the spec describes. The job sends climb as `{points: [target]}`, because `motion.validate_action` requires `points` and rejects `target`/`height`. `height` is checked against the map and not sent. This needs confirming with the Blender side.

## editor (raw recordings -> posts)
Turns a raw gameplay recording into a post: analyse, plan (hook, segments, music), render on a yes, rate.
Code: `src/core/editing.js` (the flows, state, uploads, delivery, logs), `src/core/editingWatch.js` (watch folder).
The editor itself is in `src/core/editor/` and is optional. `core.editor` works without it: `status().available`
is false with the reason, the editor tools say "not available", and the rest of the core is unchanged.

`src/core/index.js` loads it lazily inside a try/catch: `createEditor({dataDir, logger, llm, voice, getSettings})`.
Tests inject a fake with `createCore({editorModule: {createEditor}})`.

The editor contract it expects: `analyze(file)` -> `{id}`; `plan(analysisId, {platform, request, styleId?})` ->
`{id, styleId, styleName, hook, segments[], music, durationSec}`; `render(planId, onProgress)` -> `{editId}` with
`onProgress({percent, message})`; `get(id)` -> `{output, title}`; `list()`, `history(n)`, `styles()`,
`feedback(editId, {rating, notes})`, `cancel(id)`, `exportTrainingSet()`. Optional: `platforms` (an array).
Finished files are expected under `${dataDir}/editor/out` (served as `mmvideo://edit/<file>`).

API (`core.editor`, all async):
- `status()`: `{available, reason, platforms, defaultPlatform, autoRender, musicDir, watchDir, inboxDir, outDir, watching, rendering[]}`.
- `overview()`: `{status, history (20), learned: {ratedCount, byStyle, rules[], examples[]}, styles}`.
- `startEdit({file?, platform?, request?, style?})`: analyses and plans. Returns the plan summary (`planId`, `styleName`,
  `hook`, `segmentCount`, `durationSec`, `musicMood`) and `rendering` (true only when `editorAutoRender` is on).
- `planView(planId)`: hook, segments (compact), music, duration. For the timeline.
- `recentPlans(n)`: plans from any channel, newest first, with `rendered`.
- `renderPlan(planId)`: starts the render in the background and returns `{planId, status:'rendering'}`. Progress and the result
  arrive as `onEditorEvent` events: `{type:'progress'|'done'|'error'|'plan'|'watch', ...}`. Remote owners get the file back.
- `restyle(planId, {style?})`: re-plans with a different style (never the same one). Renders nothing.
- `feedback(editId?, {rating 1-5, notes})`: saves a rating. Without an editId, rates the most recent edit.
- `noteFile(path, source)`: makes a recording "the most recent one" (the chat paperclip and the Editor's drop/browse call it).
- `analyze(file)`, `plan(analysisId, opts)`, `cancel(id)`, `list()`, `get(id)`, `history(n)`, `styles()`, `exportTrainingSet()`: the editor's own calls, file-checked.
- `paths()`, `start()`, `stop()`: the watch folder. The shell calls `start()` at launch.

Which file is "this video": the file must be one the owner gave us. Accepted: a chat attachment, a remote upload,
a file in the inbox or the watch folder, or a file picked in the app. Any other path is refused, so a remote message
cannot point the editor at an arbitrary file.

Agent tools (`src/core/agent.js`):
- `edit_video {file?, platform?, request?, style?}`: analyses and plans. Replies with the summary and asks "Render it?"
  unless `editorAutoRender` is on. Without `file`, uses the most recent recording.
- `render_edit {planId}`: renders only when the owner's latest message is a whole-message yes (the same check as the Discord sends).
  Otherwise it returns `{error, needsConfirmation: true}` and queues nothing.
- `restyle_edit {planId, style?}`: re-plans with a different style and music.
- `rate_edit {editId?, rating 1-5, notes?}`: the model infers the rating from the owner's words ("that was perfect" is 5).
- `list_edit_styles`.
The system prompt says the same: plan, ask, render only on a yes, and ask "Rate it 1-5?" after delivery.

Remote input (`remote/telegramBot.js`, `remote/discordBot.js`, `remote/gateway.js`):
- Telegram: a video or a video document from the owner is downloaded with getFile (20 MB limit). Over 20 MB, the bot replies
  with the watch-folder message and the folder path; nothing is downloaded.
- Discord: an owner video attachment is downloaded from its URL (25 MB limit, the same over-limit message).
- Uploads are saved to `${dataDir}/editor/inbox/` (validated: mp4, mov, mkv, webm, m4v, and a size cap per channel),
  noted as the most recent recording, and sent to the agent as `[attached video: name]`. With no text, the bot
  replies "Saved ... Tell me what to do with it" and does not start an edit.
- A finished edit goes back to the owner: Telegram `sendVideo` (50 MB), Discord `sendFileDM` (25 MB); larger files, or a
  failed send, get a note with the saved path. Then "Rate it 1-5? (edit id: ...)" is sent and written into the owner's remote
  conversation, so a later reply knows which edit it means. A delivery failure does not mark the render as failed.

Chat attachments: the paperclip on the composer (IPC `editor:pick`, mp4/mov/mkv/webm) sends `attachment: {path, name}` with the
message. The core notes the file as the most recent recording, and the message text carries `[attached video: name]`.

Watch folder (`editingWatch.js`): `${dataDir}/editor/watch` (or `editorWatchDir`). `fs.watch` plus a debounce. A file is queued
once its size has not changed for 5 s (`stableMs`), so partial copies are never analysed. Files that are already in the folder
when the watch starts are not queued. A queued file is planned, and rendered when `editorAutoRender` is on. Nothing is sent to
the owner for a watch-folder edit: it has no remote channel, so the plan and the finished edit show in the Editor tab (and
"Recent plans" lists the plan). Only edits started from Telegram or Discord are sent back there.

Settings: `musicDir` (your own or royalty-free tracks, or empty), `editorDefaultPlatform` (default `tiktok`, a short lowercase
name), `editorWatchDir` (empty = default folder), `editorAutoRender` (default false).

Logs: `editor: ...`, `editing ...` and `remote: upload` lines (in the log files). Each upload is logged with its `uploadId`, each
tool call as `editor tool` with `planId` (and `editId` for rate and render), and each render with `planId` and `editId`. The
editor assigns edit ids itself, so an `editId` exists only after the render has finished. Before that, the lines carry the
`planId`.

Learning: ratings and notes are saved through `feedback`, and the best ones are passed to the editor as examples. `learned`
summarises the saved ratings per style (a plain average). This is not model training. A LoRA export can come later; the
current `exportTrainingSet()` returns whatever the editor exports.

Electron: `mmvideo://edit/<file>` serves `${dataDir}/editor/out/<file>` (mp4, webm, mov only). Drag-and-drop uses
`webUtils.getPathForFile` in the preload, because sandboxed pages have no `File.path`.

## Settings added for the remote agent
`discordBotToken`, `discordOwnerUserId`, `discordAnnounceChannelId`, `discordGuildId`, `remoteAgentEnabled` (default false), `whisperModel`, `whisperLanguage`. `discordBotToken` is redacted in logs and in `get_settings`.

## Tests
Run with a glob, because Node 22 does not accept a bare directory:

```
node --test test/*.test.js
```

`test/helpers.js` holds a fake Ollama server and temp-dir helpers. `test/remote.test.js` and `test/agent-remote.test.js` cover the gateway (text, voice, lock), the owner checks for Telegram and Discord, the DM confirmation rules, `post_announcement` and the follow-up question. They use fake Discord clients and fake transcribers, so they need no network.

Editor tests (`test/editor-integration.test.js`, fakes only: the editor, Ollama, Telegram and Discord): the agent tools and the yes gate, the rating from a fake tool call, the Telegram 20 MB and Discord limits, the remote upload end to end, the watch folder (a stable file is queued once), restyle, the missing-editor path and the settings.

Video tests (no Blender, no network): `test/video-director.test.js` (validation, repair, fallback, "both", the Blender schema check), `test/video-renderer.test.js` (PROGRESS parsing, the queue, cancel, failures; a fake Blender is a small Node script), `test/video-service.test.js` (map bounds, settings rules, captions and exports with a real ffmpeg when it is available, the render lifecycle, delivery, restart recovery, and the chat's yes gate). Shared helpers are in `test/video-helpers.js`.
