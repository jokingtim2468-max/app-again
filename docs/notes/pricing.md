---
title: Gulfside Studio pricing and packages
tags: [gulfside, pricing, plan]
status: draft, prices not yet researched against the local market
---

# Gulfside Studio packages (decided 2026-12-09)

No games on any site by default, and games are not advertised (owner, 2026-12-09). If a client asks for one, build it as a custom extra, quoted on request with the owner's OK on the price.

| | Starter | Plus (decoy) | Pro |
|---|---|---|---|
| Setup, regular | $450 | $650 | $800 |
| Setup, founding (50% off) | $225 | $325 | $400 |
| Monthly | $35 | $55 | $69 |
| Custom site, hosting, web address | yes | yes | yes |
| Unlimited edits, first day after launch | yes | yes | yes |
| Edits after that | 1 a month | 3 a month | unlimited small edits |
| Support | within 1 business day | within 1 business day | inbox checked every hour, every day |
| Business email | no | no | free forwarding OR separate inbox (+$8/mo) |
| Google Business Profile help, monthly visitor report | no | no | yes |


Pro email:
- Free: info@theirdomain forwards to the personal inbox the client types into the go-live form (Cloudflare Email Routing).
- Separate inbox: +$8/mo (covers Google Workspace, about $7/user/mo; confirm price before selling).

## Founding 10
- 50% off setup on any plan.
- First 2 days after launch: unlimited edits and hourly support, whatever the plan.
- Monthly price locked for 12 months.
- In return: permission to show their site and review in the showcase.
- "X of 10 spots left" must match the real count.

## Rules
- "24/7" is written as "checked every hour, every day" (scheduled check, 1 hour minimum).
- Every reply goes through email-auditor; money or refund questions wait for the owner's OK.
- Hosting: Cloudflare Pages (free, business use allowed). Oracle Always Free skipped: card + ID, capacity and upkeep risk.
- Stripe fees about 2.9% + 30c per card payment.

## Revenue per client (after Stripe 2.9% + 30c, web address about $11/yr)
| | Starter | Plus | Pro |
|---|---|---|---|
| Founding setup, kept | $218 | $315 | $388 |
| Regular setup, kept | $437 | $631 | $777 |
| Monthly, kept | $33.69 | $53.10 | $66.70 |
| First year, founding | $611 | $942 | $1,177 |
| First year, regular | $830 | $1,257 | $1,566 |

All 10 founding spots filled, likely mix (6 Pro, 1 Plus, 3 Starter): $3,298 up front, $554/month, $9,841 first year.

## Switching plans (decided 2026-12-09)
- Clients switch any time from a "My account" page on our site.
- Upgrade: pay only the setup difference (credit for the setup already paid). Founding clients pay the difference between founding prices. Monthly changes at once, prorated by Stripe.
- Downgrade: monthly drops from the next bill; setup already paid is not refunded (the work is done). Features above the new plan stop at the next bill.
- Build: Stripe Customer Portal (sign in by emailed link, no passwords) for card, invoices, cancel. "Upgrade" button opens a Stripe Checkout for the setup difference; a Cloudflare Pages Function (free) gets the webhook and switches the subscription.

| Upgrade | Regular | Founding |
|---|---|---|
| Starter to Plus | $200 | $100 |
| Plus to Pro | $150 | $75 |
| Starter to Pro | $350 | $175 |

## Refunds (set 2026-12-09)
- Days 0–3 after paying: 100% of setup refunded.
- Days 4–7: 50% refunded.
- After 7 days: no refund. Refunds need the owner's OK.

## Studio contact
- Sender: Gulfside Studio <gulfsidesites@gmail.com>
- CAN-SPAM postal address: PO Box 541594, Orlando, FL 32854

## Stripe TEST-mode catalog (acct_1SQZ8rLqDKcqXpTf, created 2026-12-09)
| Item | Product | Monthly price | Setup | Setup (founding) |
|---|---|---|---|---|
| Starter | prod_VmLQKX3PeeWmSG | price_1UkmjNLqDKcqXpTfjPQrTM0r ($35) | starter_setup ($450) | starter_setup_founding ($225) |
| Plus | prod_VmLQTgq4WP7EOv | price_1UkmjPLqDKcqXpTfIJvga4Cx ($55) | plus_setup ($650) | plus_setup_founding ($325) |
| Pro | prod_VmLQRkHkSRHQSG | price_1UkmjSLqDKcqXpTfPDsq6X6F ($69) | pro_setup ($800) | pro_setup_founding ($400) |
| Game add-on | prod_VmLQOwSwoo6sqK | ARCHIVED 2026-12-09 | — | — |
| Separate inbox | prod_VmLRHfWw90u7h1 | price_1Ukmk8LqDKcqXpTfa4QsXAxG ($8/mo) | — | — |
- Setup prices are found by lookup_key. Upgrade = setup(new) − setup(old) charged as one-time price_data at checkout; monthly swapped with proration.
- Live mode: recreate the same catalog only after the owner's OK.

## Holiday deals and live counter (2026-12-09)
- Deals live in `data/deals.json` (% off setup only, never stacks with founding; client gets the bigger one). Amounts are PROPOSED, owner to confirm.
- `node tools/build-llms.js` counts real paid clients in `data/leads.csv` (paid_at set, or status paid/site_live/live), then rewrites `showcase/llms.txt` (from `llms.template.txt`), `showcase/status.json`, the home-page spots counter and a deal ribbon while a deal runs.
- `.github/workflows/llms-status.yml` runs it daily. Edit the template, never llms.txt directly.

## Talking with clients (owner rule, 2026-12-09)
- First email asks if they have an idea of what they'd want; fine if not. Always say we'll make any edits they want.
- Change requests: understand fully the first time. Restate the change back in one sentence; at most one question with concrete choices. Never make a client send three emails about one detail.
