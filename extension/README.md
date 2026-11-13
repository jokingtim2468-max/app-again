# Callout Master Chrome extension

Alerts from the Callout Master app on this PC, in Chrome. It shows the coins that need a click, pings you
with a sound when one appears, and watches the creator wallets of open Solana calls for a dev sell.

It never trades, signs transactions or touches keys. It reads the app's local feed and shows alerts.
Everything runs on `127.0.0.1` and needs the pairing code.

## Install

The extension ships with the app. Either way, you load it once in Chrome:

1. Get the folder:
   - A zip of the folder: `GET /api/ext/download?fmt=zip` on the app (the app's Extension tab offers it). Unzip it anywhere.
   - Or the folder that ships with the app: `GET /api/ext/download?fmt=folder-info` gives its path ("Load unpacked from").
2. Open `chrome://extensions` in Chrome.
3. Turn on **Developer mode** (top right).
4. Click **Load unpacked** and pick the unzipped folder: the one with `manifest.json` directly inside it.
   You can also drag the zip onto the page after unzipping it, then choose the folder.
5. Pin **Callout Master** from the puzzle icon so the toolbar badge shows.

Updates: when the app updates, the folder it ships with is updated too. Download again to refresh a zip copy,
then press the reload arrow on the extension card in `chrome://extensions`.

## Pairing

The extension talks only to the app on this PC, and only with a pairing code the app gives it.

1. In the app, copy the **pairing code** (the app's Settings shows it; the endpoint is `GET /api/ext/pairing`).
2. In Chrome, right-click the Callout Master icon, choose **Options**, paste the code into **Pairing code**
   and press **Save**.
3. Press **Test connection**. It should say "Paired" and how many coins need a click.

The code stays the same across app restarts. To revoke it, reset it (`POST /api/ext/pairing/reset`); the extension then
shows "pairing code is wrong" until you paste the new one.

## What the popup shows

- **BUY**: a call the bot made that you have not taken yet.
- **SELL**: a coin you took that the bot has now closed (take profit, trailing stop, stop loss, dev sold,
  time up). It stays for 24 hours after the close, and goes away on its own once your wallet no longer holds the
  coin. Press **I already sold** to clear it sooner.
- **Wallet**: the dollar profit on that coin from your trades. Not the coin's percentage move.
- **Open on Axiom** opens the coin on Axiom. It reuses an Axiom tab that is already open (no second tab), and
  brings it forward. **I didn't take this trade** removes a BUY from the list; a later call on the same coin shows again.
- Nothing to do: "Nothing to do right now — the bot will ping you."

The badge on the toolbar icon shows how many coins need a click. `!` means not paired, `off` means the app is
not running.

## The sidebar on Axiom

On axiom.trade a sidebar sits on the right edge, below Axiom's header, with the same coins as the popup:
icon, symbol, market cap, BUY/SELL tag, the wallet gain in dollars, **Open** and the two buttons
(**I didn't take this** / **I already sold**). It overlays the page and pushes nothing.

- **X** collapses it into a small logo (our detective icon) right of Axiom's "Search by token or CA" bar.
  The logo shows how many coins need a click and pulses once when a new BUY or SELL arrives (not with
  reduced motion). Click the logo to open the sidebar again. The state is kept across reloads and tabs.
- **Open** in the sidebar moves that Axiom tab to the coin without a reload: the page's own router is asked
  (`page-nav.js` runs in the page, pushState + popstate). If the page does not switch within about 0.8 s, the
  tab loads the link normally. Nothing on Axiom is clicked: you still buy and sell there yourself.
- The sidebar gets the feed from the background worker (never from the app directly).

## Open from the app

The app's **Open** button on a call card posts `/api/ext/open {mint}`. With the extension running, the link is
queued; the worker picks it up on its next feed poll, opens or reuses the Axiom tab (asking the sidebar in that tab
to move without a reload, else `tabs.update`), and acknowledges it with `POST /api/ext/open/ack`. Requests the
extension does not pick up within a minute are dropped. If the extension has not been seen for 30 seconds, the
app opens the link in the default browser instead.

## Sounds

- Each alert has a slot: **buy**, **sell** and **vip** (the vip slot is the dev-sold alarm).
- A slot with an uploaded sound plays it. A slot without one plays a built-in tone.
- Sounds are uploaded to the app (`POST /api/sounds`): mp3, wav or ogg, 1 MB at most each.
- Volume and which alerts are on are in the extension's Options. **Play sound** tests a slot.

## Dev-sell watch

The extension watches the creator wallet of every open Solana call. If the creator balance drops by the
threshold (50% by default), it sends the dev-sold alarm and opens the coin in Axiom. Set your own RPC URL in
Options for faster alerts; the public one is slow.

## For developers

- `manifest.json`: Manifest V3. Host permission `http://127.0.0.1/*`, which covers the app's default port 8765.
- `core.js`: the pure logic (alert rules, badge, formatting). No Chrome calls, so it is testable under node.
- `background.js`: polls `/api/ext/feed` every 2 seconds, alerts on new items, keeps the badge; also polls
  `/api/state` for the dev-sell watch (`devwatch.js`) and trim alerts.
- `offscreen.html` / `offscreen.js`: plays sounds. Fetches `/api/sounds/<slot>`, falls back to a tone.
- `popup.html` / `popup.js`, `options.html` / `options.js`: the UI. `content.js`: the exit-plan panel on Axiom coin pages.
- `hud.js`: the sidebar and logo on axiom.trade (shadow DOM). `hud-core.js`: its pure logic (anchor, sidebar box,
  collapse state, soft-navigation check). `page-nav.js`: runs in the page's world to move its router. Both `core.js`
  and `hud-core.js` are listed in `web_accessible_resources` because content scripts import them dynamically.
- The app side is `callout_master/extension.py` and the routes in `callout_master/server.py`:
  - `GET /api/ext/feed`: the feed. Auth: `X-Ext-Token` (the pairing code) or the app token.
  - `POST /api/ext/dismiss` and `POST /api/ext/sold` with `{"mint": ...}`.
  - `POST /api/ext/open` (app token) with `{"mint": ...}`: queues an open for the extension; answers `{queued, url}`.
    `POST /api/ext/open/ack` (extension token) with `{"ids": [...]}` clears them. The feed carries `open: [{id, mint, url}]`.
  - `GET /api/ext/pairing` (app token): the code and the port. `POST /api/ext/pairing/reset` (app token) makes a new one.
  - `GET /api/sounds`, `GET /api/sounds/<slot>`: listing and bytes. `POST /api/sounds` (app token):
    `{"slot": "buy|sell|vip", "name": "x.mp3", "data": "<base64>"}`.
  - `GET /api/ext/download?fmt=zip` (zip of this folder, without tests) and `?fmt=folder-info` (its path).
- Tests: `python -m unittest discover -s tests` (the `ExtensionTests` and `AxiomHudTests` classes) and
  `node --test "extension/tests/*.test.js"` (`core`, `devwatch`, `hud`).
