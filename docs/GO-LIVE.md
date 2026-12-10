# Going live: Gulfside Studio site and payments

Everything is built and tested in **test mode**. The only thing the owner has to do is swap Stripe's test keys for live keys (section 1). Claude does the rest (section 2).

## 1. Switch Stripe from test to live (the only owner steps)

1. **Get the live secret key.** In the Stripe dashboard, turn off **Test mode** (top right). Go to Developers, then API keys. Copy the **Secret key**. It starts with `sk_live_`.
2. **Add the webhook.** Still in live mode, go to Developers, then Webhooks, then **Add endpoint**.
   - Endpoint URL: `https://<your domain>/api/stripe-webhook`
   - Events to send: `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`, `customer.subscription.deleted`, `invoice.payment_failed`
   - Save, then click **Reveal** under Signing secret and copy it. It starts with `whsec_`.
3. **Hand both over safely.** Either:
   - give them to Claude through the **secure credential form** Claude opens for you (never paste keys into chat or email), or
   - run these yourself and paste each key when asked:
     ```
     cd api
     npx wrangler secret put STRIPE_SECRET_KEY      # the sk_live_ key
     npx wrangler secret put STRIPE_WEBHOOK_SECRET  # the whsec_ secret
     ```

That's it. The site works out by itself that the key is live: the test-only `test: true` flag disappears from checkout answers.

## 2. Every setting the server needs

| Name | What it is | Who sets it |
|---|---|---|
| `STRIPE_SECRET_KEY` | Stripe secret key (`sk_test_` now, `sk_live_` at launch) | Owner (section 1) |
| `STRIPE_WEBHOOK_SECRET` | Signing secret of the live webhook (`whsec_`) | Owner (section 1) |
| `SESSION_PEPPER` | Random secret mixed into sign-in sessions (64+ characters) | Claude generates it and sets it with `wrangler secret put` |
| `ADMIN_TOKEN` | Random secret that lets the studio create payment links (`POST /api/offer`) | Claude generates it and keeps it out of the repo |
| `SITE_ORIGIN` | The site address, e.g. `https://gulfsidestudio.com`, no trailing slash | Claude sets it in `api/wrangler.toml` |
| `MAILER` | Email sender binding for sign-in links | Claude wires it up (Cloudflare Email or a mail provider) |
| KV namespace `DB` | Storage for sessions, offers, payment status | Claude creates it and puts its id in `api/wrangler.toml` |

What Claude does, with the owner's OK to deploy:
1. Create the KV namespace, fill its id and `SITE_ORIGIN` in `api/wrangler.toml`, uncomment the route.
2. Generate and set `SESSION_PEPPER` and `ADMIN_TOKEN` (random, 32+ bytes).
3. Build the site: `ORIGIN=https://<domain> tools/build-deploy.sh`, then upload `dist/` to Cloudflare Pages.
4. Deploy the API: `cd api && npx wrangler deploy`.
5. Run the checks below.

## 3. Before the first real charge

- [ ] `node api/worker.test.mjs` passes.
- [ ] With the **test** key still in place: create an offer, open the `pay.html?t=...` link, pay with card `4242 4242 4242 4242`, land on `account.html?paid=1`.
- [ ] In Stripe (test mode), the webhook shows `checkout.session.completed` delivered with status 200.
- [ ] The same payment link now says it has expired or was already used.
- [ ] Stripe's "Send test webhook" for `invoice.payment_failed` and `customer.subscription.deleted` both return 200.
- [ ] Amounts on Stripe's page match `docs/notes/pricing.md` (founding setup is half price; monthly is right).
- [ ] Swap to live keys (section 1). Make one real charge on the cheapest plan to your own card, then refund it in Stripe.
- [ ] Check the site headers with securityheaders.com: the CSP is there and the browser console shows no blocked scripts.

## Making a payment link for a client

```
curl -X POST https://<domain>/api/offer \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "content-type: application/json" \
  -d '{"lead_id":"L123","email":"owner@theirbusiness.com","plan":"pro","founding":true,"days":7}'
```
The answer has a `url` to email the client. Only a hash of the token is stored. The link works once and for at most `days` days (1 to 30).
