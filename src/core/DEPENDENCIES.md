# Core dependencies

No `package.json` exists yet, so these are listed only (not installed). Versions were picked from the npm registry as the newest releases at least two weeks old.

| Package | Version | Used by | Notes |
|---|---|---|---|
| nodemailer | 10.2.1 | `src/core/announce/email.js` | SMTP send, SMTP verify |
| imapflow | 2.9.1 | `src/core/announce/email.js` | IMAP poll for owner commands |
| discord.js | 14.27.0 | `src/core/remote/discordBot.js` | Discord bot (DMs, channel posts, member search). Pinned exactly. 14.27.0 is the newest release at least two weeks old as of 2026-11-12 (14.28.0 is from 2026-10-30). |

Both email packages are loaded lazily inside `email.js`, and `discord.js` is loaded only when the Discord bot starts. So `createCore()` and the tests run without them. Calls that need them return a clear "not installed" error.

Everything else uses Node 20+ built-ins: `fetch`, `AbortController`, `node:crypto`, `node:fs`, `node:test`, `node:vm` (tests only).
