---
description: Run the local-business website pipeline for a niche and city
argument-hint: <niche-id | general:<business type>> <city, state>
---
Arguments: `$ARGUMENTS`. The FIRST word is the niche id (or `general:<type>`); everything after it is the city/area (e.g. `hvac Columbus, OH` -> niche `hvac`, area `Columbus, OH`). If either is missing, ask for it and stop.

Run the studio pipeline for that niche in that area. You are the orchestrator; use at most two subagents at a time.

1. **lead-scout** -> 30 leads into `data/leads.csv`.
2. Show me the top 10 by need score. WAIT for my pick.
3. Assign the picked leads: split them evenly by writing `builder-1` or `builder-2` into `assigned_agent` in `data/leads.csv` (keep the same niche together when you can). Then start two **site-builder** subagents at once, one named `builder-1` and one `builder-2`. Each builds sites AND drafts pitches for only its own businesses.
4. Screenshot each site at 375px and 1280px wide; check for leftover `{{`. Show me.
5. After I approve, deploy each to Vercel; set status `site_live` with the URL.
6. Show me each builder's pitch drafts (use **pitch-writer** only for any lead missing one).
7. After I approve, create Gmail drafts (if connected). I send.
8. Later runs: **inbox-triage** on new replies.

Hard stops: never send email, never deploy, never charge without my explicit OK in this chat. Always honor `data/suppression.csv`.

## Payment stage (after a lead replies "interested")
1. Confirm the quoted price in the lead row. Create ONE Stripe Checkout Session for that lead (test mode first, metadata lead_id, expires in 7 days) only after the user says OK in chat.
2. Log `checkout_id` and `link_expires` in `data/leads.csv`; status `link_sent`.
3. Payment is confirmed only by the `checkout.session.completed` webhook (signature verified). Then set `paid_at`, status `paid`.
4. Do not build the full site or go live until status is `paid`. Never show a client any price but their own.

## Site build standard
Builders must load `/anthropic-skills:interactive-website` for every demo site and pass its verification, `tools/audit-site.js` with zero FAILs, and the anti-vibe-polish audit before the screenshot/approval step.
