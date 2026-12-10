---
description: Run the local-business website pipeline for a niche and city
argument-hint: <niche-id | general:<business type>> <city, state>
---
Arguments: `$ARGUMENTS`. The FIRST word is the niche id (or `general:<type>`); everything after it is the city/area (e.g. `hvac Columbus, OH` -> niche `hvac`, area `Columbus, OH`). If either is missing, ask for it and stop.

Run the studio pipeline for that niche in that area. You are the orchestrator; use at most two subagents at a time.

1. **lead-scout** -> 30 leads into `data/leads.csv`.
2. Show me the top 10 by need score. WAIT for my pick.
3. For each picked lead, YOU (the orchestrator) look up its Google Maps profile and collect: name, address, phone, hours, rating, review count, services listed, 1-2 real review quotes (first name only), service area and what its photos show. Write these into the lead row yourself.
4. Assign the picked leads: split them evenly by writing `builder-1` or `builder-2` into `assigned_agent` in `data/leads.csv` (keep the same niche together when you can). Start two **site-builder** subagents at once, `builder-1` and `builder-2`, and paste each business's facts into its prompt yourself. Each loads `/anthropic-skills:interactive-website` and `/anthropic-skills:anti-vibe-polish`, builds the site, drafts the pitch, and delivers the site with a handoff.
5. For each delivered site, write an audit prompt with ONLY that business's name, reviews and Google Maps facts, and start a **site-auditor**. It checks the facts, runs the design checks, uses the whole site as a customer (every page, the game, the booking form, desktop and phone) and writes `audit.md` with problems and fixes. Send the report back to the builder that built the site; repeat build -> audit until it reports nothing serious.
6. Screenshot each site at 375px and 1280px wide; check for leftover `{{`. Show me with the audit summary.
7. Deploy each audited demo to Vercel (standing OK from the owner, 2026-12-07); set status `site_live` with the URL.
8. Show me each builder's pitch drafts (use **pitch-writer** only for any lead missing one).
9. Email review: an **email-auditor** subagent (haiku) checks every email before it goes: facts match the lead row, no invented claims, the client's own price only, postal address + opt-out line present, lead not in `data/suppression.csv`, tone plain and short. Fix and re-review until it passes. Then SEND it from the studio Gmail (standing OK from the owner, 2026-12-07). Log `sent_at` in the lead row. Max 10 new cold emails a day while the account is new; one follow-up after 4 days, then stop.
10. Later runs: **inbox-triage** on new replies.

Standing permissions (owner, 2026-12-07): Claude runs the studio, sends outreach and replies, and deploys demo sites without asking each time. Hard stops that remain: never charge or create live Stripe payments without the owner's OK; never send an email that has not passed the email-auditor; never send without a postal address in the footer (CAN-SPAM); stop at once for anyone who opts out and add them to `data/suppression.csv`; never invent reviews, licences, years or prices.

## Payment stage (after a lead replies "interested")
1. Confirm the quoted price in the lead row. Create ONE Stripe Checkout Session for that lead (test mode first, metadata lead_id, expires in 7 days) only after the user says OK in chat.
2. Log `checkout_id` and `link_expires` in `data/leads.csv`; status `link_sent`.
3. Payment is confirmed only by the `checkout.session.completed` webhook (signature verified). Then set `paid_at`, status `paid`.
4. Do not build the full site or go live until status is `paid`. Never show a client any price but their own.

## Hosting and go-live (owner's rule, 2026-12-10)
1. Demos and unpaid sites run on the free Vercel plan at a `*.vercel.app` address. Buy no domain before payment.
2. Only after the client's status is `paid` (confirmed by the webhook): get the owner's OK for the purchase, buy the client's domain through Vercel, attach it to the project, set the DNS, and check that HTTPS works.
3. Send the client a short, warm email (not robotic) that says: congrats, your site is ready, here's the link, and let me know if you want any changes. It still needs the email-auditor pass, the PO Box and the opt-out line.

## Site build standard
Builders must load `/anthropic-skills:interactive-website` and `/anthropic-skills:anti-vibe-polish` for every demo site, pass a **site-auditor** review, and pass its verification, `tools/audit-site.js` with zero FAILs, and the anti-vibe-polish audit before the screenshot/approval step.
