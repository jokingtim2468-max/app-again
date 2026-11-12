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
- Triggers do not start by themselves. Call `core.announce.triggers.start()`.
- `core.dispose()` stops the triggers.

Top-level keys: `logger`, `store`, `llm`, `leads`, `scoring`, `drafts`, `announce`, `conversations`, `skills`, `agent`, `extractors`, `dispose`.

## Safety rules (apply to every service)
- The app never auto-DMs anyone. The user sends every message. Nothing in core posts to TikTok, YouTube or Discord DMs.
- Automatic posting only goes to the owner's own Discord webhook and Telegram channel, and only when `autoPostAnnouncements` is on.
- Chat never publishes. `publish_announcement` is refused unless the user's latest message explicitly asks to publish.
- Secrets never reach logs. Telegram tokens, webhook URLs, `key=` params and any setting whose name matches pass/token/secret/apiKey/webhook are redacted.
- Telegram accepts commands only from `telegramOwnerChatId`. Email accepts commands only from `allowedEmailSender` (empty means no email commands).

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
  - Commands: `partner: NAME [- link]`, `update: TEXT`, anything else is free text.
  - `list({status?})`, `get(id)`, `publish(id)`, `reject(id)`, `updateText(id, text)`.
  - `publish` posts to Discord and to the Telegram channel, whichever are set. Status becomes `posted` or `failed`, with per-destination `results`.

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
- Up to 6 tool rounds. After that the model must answer without tools.
- Tools: `list_leads`, `add_leads_from_text`, `draft_dms`, `update_draft`, `create_announcement`, `publish_announcement`, `get_settings` (secrets redacted), and `youtube_search` (only when the key is set).
- The system prompt includes the game name and pitch, today's date, and the active skill text (capped at 6000 characters). It carries the hard rule: never claim a DM was sent.
- Ollama down: returns a message on how to start Ollama. DM requests still produce template drafts for `@handles` named in the message.
- Titles are generated after the first reply (LLM, falling back to the first 6 words).

## Tests
Run with a glob, because Node 22 does not accept a bare directory:

```
node --test test/*.test.js
```

`test/helpers.js` holds a fake Ollama server and temp-dir helpers.
