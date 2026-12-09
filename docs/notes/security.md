---
tags: [gulfside, security]
---
# Security model (Gulfside Studio)
Reference server: `api/worker.js` (Cloudflare Worker, not deployed; needs owner OK + API token via secure form). Tests: `node api/worker.test.mjs`.

- **Server-side only:** sign-in, session check, client data, payment confirmation (Stripe webhook with HMAC signature + 5 min replay window).
- **Rate limits** (per hashed IP, per route): sign-in 5/15 min, verify 10/15 min, contact 5/h, ticket 20/h, other 60/min. Over the limit -> 429 with Retry-After and a plain message.
- **Sign-in:** emailed one-time link, 15 min, single use. Only the SHA-256 of the token is stored. Same answer whether or not the email exists (no account guessing).
- **Sessions:** random 256-bit value in an HttpOnly, Secure, SameSite=Strict cookie; stored only as a peppered hash; 7 days.
- **Passwords** (not used today): PBKDF2-SHA256, 210k rounds, random salt; stored as `pbkdf2$rounds$salt$hash`; compared in constant time; never returned or logged.
- **Browser holds:** theme choice and the demo dashboard's sample tickets only. A real dashboard loads its own client's data from `/api/me`.
- **Other:** origin check on POSTs, no-store caching, nosniff, no-referrer, client text shown via textContent.
