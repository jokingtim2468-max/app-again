# Core dependencies

No `package.json` exists yet, so these are listed only (not installed). Versions were picked from the npm registry as the newest releases at least two weeks old.

| Package | Version | Used by | Notes |
|---|---|---|---|
| nodemailer | 10.2.1 | `src/core/announce/email.js` | SMTP send, SMTP verify |
| imapflow | 2.9.1 | `src/core/announce/email.js` | IMAP poll for owner commands |

Both packages are loaded lazily inside `email.js`, so `createCore()` and the tests run without them. Calls that need them return a clear "not installed" error.

Everything else uses Node 20+ built-ins: `fetch`, `AbortController`, `node:crypto`, `node:fs`, `node:test`, `node:vm` (tests only).
