---
tags: [gulfside, security]
---
# Security model (Gulfside Studio)
Reference server: `api/worker.js` (Cloudflare Worker, not deployed; needs owner OK + API token via secure form). Tests: `node api/worker.test.mjs`.

- **Server-side only:** sign-in, session check, client data, payment confirmation (Stripe webhook with HMAC signature + 5 min replay window).
- **Rate limits** (per hashed IP, per route): sign-in 5/15 min, verify 10/15 min, contact 5/h, ticket 20/h, checkout 10/15 min, offer 30/15 min, other 60/min. Over the limit -> 429 with Retry-After and a plain message.
- **Sign-in:** emailed one-time link, 15 min, single use. Only the SHA-256 of the token is stored. Same answer whether or not the email exists (no account guessing).
- **Sessions:** random 256-bit value in an HttpOnly, Secure, SameSite=Strict cookie; stored only as a peppered hash; 7 days.
- **Passwords** (not used today): PBKDF2-SHA256, 210k rounds, random salt; stored as `pbkdf2$rounds$salt$hash`; compared in constant time; never returned or logged.
- **Checkout (`POST /api/checkout`, body `{token}`):** the token is a random per-lead value; KV keeps only `offer:<sha256(token)>` -> `{lead_id, plan, founding, email, expires}`. Prices come from the server table `PRICES` (cents, matches pricing.md); the browser never sends a price. Creates a Stripe Checkout Session (subscription: monthly line + one-time setup line), expiring at the earlier of the offer's end and 24 h. Missing/expired offer -> 404; no `STRIPE_SECRET_KEY` -> 503 "Payments are not switched on yet."; `test:true` in the answer while the key is `sk_test_`. Origin check applies. The offer is deleted once the webhook confirms payment (single use).
- **Offers (`POST /api/offer`, admin only):** needs `Authorization: Bearer <ADMIN_TOKEN>` (constant-time compare; refuses if the token is unset or under 32 chars). Returns the raw token and pay link once; only its hash is stored. 1-30 days.
- **Stripe webhook (`POST /api/stripe-webhook`):** HMAC signature + 5 min replay window. `checkout.session.completed` -> `paid:<lead>`, `sub:<subscription>` -> lead, `status:<lead>` active. `invoice.payment_failed` -> status payment_failed. `customer.subscription.deleted` -> status canceled.
- **Browser holds:** theme choice and the demo dashboard's sample tickets only. A real dashboard loads its own client's data from `/api/me`.
- **Pages:** pay.html and account.html have no inline scripts (pay.js, account.js), so the CSP in `templates/deploy/_headers` only allows `'self'` plus the one hashed theme line. Go-live steps: `docs/GO-LIVE.md`.
- **Other:** origin check on POSTs (except the signed webhook and the bearer-guarded offer route), no-store caching, nosniff, no-referrer, client text shown via textContent.
