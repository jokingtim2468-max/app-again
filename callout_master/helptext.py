"""Help texts for the app's "?" icons. One dict, HELP, served by GET /api/help and attached in the page by key
(data-help="key" on the element, or a card type's key "card.<TYPE>").

Each entry: "title" (the popover heading), "short" (the hover/focus tooltip, one or two sentences), and
optionally "steps" (the click popover: numbered instructions). Everything here is for the app as it is now.
Prices and plan limits change: where unsure, the text says to check the current price on the provider's site.
Never ask for, paste or store a private key or seed phrase anywhere: the app needs public addresses only."""

X_API = {
    "title": "X (Twitter) API bearer token",
    "short": "Optional. Lets the bot read the caller accounts you follow and the VIP alarm. Without it, both stay off.",
    "steps": [
        "Go to the X developer portal (developer.x.com) and sign in with the X account that will own the app.",
        "Sign up for a developer account when asked, and describe the use (personal monitoring of public posts).",
        "Create a Project, then an App inside it.",
        "Open the App's Keys and tokens page. Under Bearer Token, press Generate (or Regenerate). Copy it at once: X shows it only once.",
        "Paste it into the 'X API bearer token' box in Settings, then press Save. Keep it private: it is stored on this PC only.",
        "Read access to other accounts' posts is paid. X has changed its plans several times (pay-per-use credits in 2026, with the older Basic and Pro plans closed to new sign-ups). Check the current price and what the read limit is on developer.x.com before you buy credits; the app reads a few accounts every 2 minutes, so the bill grows with the accounts you follow.",
    ],
}

WALLET = {
    "title": "Wallet addresses (public only)",
    "short": "Your Solana wallet addresses, so the bot can watch your holdings and show the wallet profit and loss. Public addresses only.",
    "steps": [
        "NEVER enter a private key, a seed phrase or a recovery phrase. The app never needs them and must never see them.",
        "In Phantom: open the wallet, click the account name at the top, then the copy icon next to the address. It starts with letters and numbers, 32 to 44 characters.",
        "In Axiom: open the wallet panel (the wallet icon in the top bar) and copy the Solana address shown there.",
        "Paste one or more addresses, separated by commas, into 'Your Solana wallet addresses'. Press Save.",
        "Check the address starts with the same letters as the one in your wallet app. A wrong address shows no balance.",
    ],
}

TELEGRAM_DISCORD = {
    "title": "Phone alerts: Telegram or Discord",
    "short": "Optional. Real mode sends BUY / TRIM / SELL alerts to a Telegram chat and/or a Discord channel. Paper mode sends nothing.",
    "steps": [
        "Telegram: in the Telegram app, message @BotFather, send /newbot, follow the prompts, and copy the bot token it gives you.",
        "Paste the token into 'Telegram bot token'. Open your new bot in Telegram and press Start (send any message).",
        "Get your chat ID: message @userinfobot and copy the number it replies with. Paste it into 'Telegram chat ID'.",
        "Discord: open the channel's settings (gear icon) > Integrations > Webhooks > New Webhook > Copy Webhook URL. Paste it into 'Discord webhook URL'.",
        "Switch to Real mode to send the alerts (see the Paper/Real switch). Use the Save button, then wait for the next alert, or check the Alerts log.",
    ],
}

HELIUS = {
    "title": "Solana RPC (faster data)",
    "short": "The Solana node the wallet and watcher read from. The public default works but is slow and rate-limited; a free Helius account is faster.",
    "steps": [
        "Go to dashboard.helius.dev and sign up (free). Create a project. The free plan includes monthly credits and a few requests per second; check the current limits on helius.dev/pricing.",
        "Copy the API key shown for the project.",
        "Build the address: https://mainnet.helius-rpc.com/?api-key=YOUR_KEY for the normal RPC URL in 'Solana RPC URL'.",
        "For a websocket feed (the watcher, when it is on), use wss://mainnet.helius-rpc.com/?api-key=YOUR_KEY as watcher_rpc_ws in config.json (the Settings window does not have that box yet, so edit the file in the app's data folder while the app is closed). Websocket traffic is metered by Helius; check the current rate on the site.",
        "Paste the https URL into 'Solana RPC URL' and press Save. The key is a secret: do not share it or post it.",
    ],
}

RUGCHECK = {
    "title": "RugCheck (safety check)",
    "short": "An independent check of a Solana coin: is the creator able to rug it, how much of the supply the top wallets hold, is liquidity locked.",
    "steps": [
        "The app asks RugCheck about each Solana coin it is about to call. No account or key is needed.",
        "A coin RugCheck marks as dangerous is either never called (default) or called with a HIGH RISK tag, set in 'Coins RugCheck marks dangerous'.",
        "The top-10 holder share is compared with 'Flag HIGH RISK when top 10 wallets hold'. Higher than that is a warning on the card.",
        "If RugCheck is unreachable, the app still runs; it only loses that check for the time being.",
    ],
}

PAPER_REAL = {
    "title": "Paper or Real mode",
    "short": "Paper: the bot trades every signal on a pretend account and nothing is sent to your phone. Real: signals come to you to trade yourself, and the paper account pauses.",
    "steps": [
        "Paper (the default): the paper account buys every BUY and sells on every exit, with your reaction time, fees and price impact built in. Use it to see what the bot would have done.",
        "Real: BUY / TRIM / SELL alerts go to your phone (Telegram / Discord) and the desktop, and you place the trades yourself on Axiom. The bot never trades for you.",
        "Switching to Real asks for confirmation. Overnight mode forces Paper; turn it off first to use Real.",
    ],
}

UNLIMITED = {
    "title": "Unlimited paper balance",
    "short": "On: the paper account takes every call at the fixed stake, ignoring the cash left, so you see the total profit of the bot. Off: the starting balance is a real limit.",
    "steps": [
        "On (default): every call is taken at 'Size per trade' (or the pool cap). The report shows total profit.",
        "Off: the paper balance is the limit; a buy the cash cannot cover is skipped. Reset the balance with the Reset button on the Paper view.",
        "The sims always use the unlimited book, so they can be compared with each other.",
    ],
}

SIMS = {
    "title": "The sims",
    "short": "Paper books that see the same coins as the live bot, each with one different setting (e.g. a stricter call line, a tighter stop). Evidence only: they never change your settings.",
    "steps": [
        "Open Paper > Sims to see them ranked by profit. Each row names the one setting it changes.",
        "A sim that keeps beating 'Live settings' over many trades is evidence for that setting. A few lucky trades are not.",
        "To use a sim's setting, change it yourself in Settings. The bot does not copy it.",
    ],
}

SPECIALISTS = {
    "title": "Specialists and votes",
    "short": "Five scorers each vote on a coin: order flow, chart, crowd (callers), coin model and smart wallets. The call score is their weighted average.",
    "steps": [
        "Each card shows the votes, e.g. 'Flow 78 · Chart 64 · Crowd 71'. A safety risk is shown in red.",
        "Paper > 'Each specialist alone' shows what each voter would have earned on its own.",
        "The weights are learned from the closed calls (see Learners). Turn voting off in config.json (specialists_on) to fall back to the plain point sum.",
    ],
}

LEARNERS = {
    "title": "Learners and Undo",
    "short": "After training, the bot tries new settings on its own closed calls. A change is kept only if it wins on calls it was not chosen on, and each one can be undone.",
    "steps": [
        "Which calls: learns buy filters that skip calls which lost on the older calls, and adopts them only if they win on newer calls.",
        "When to sell: learns sell rules (lock, trail, stop) from the real price paths and per call type.",
        "Missed coins: a shadow book trades the coins the bot did not call; a threshold loosens only after the shadow wins on newer data, one step at a time.",
        "Weights, mood, coin model: specialist weights, market-mood offsets and the swing coin model follow the same guard.",
        "Every training run ends with a backtest of the whole bot, old vs new together. If the new settings did worse, they are rolled back automatically.",
        "Every change is announced in the alerts with its numbers. To undo the last change: Health (sidebar) > Auto-improve > Undo.",
    ],
}

UNDO = {
    "title": "Undo the last auto-improve change",
    "short": "Puts back the settings the last learner or auto-improve run changed. Only the last run can be undone.",
    "steps": [
        "Open Health (the Health button in the sidebar).",
        "In the Auto-improve section, press Undo. The app says which settings it restored.",
    ],
}

BACKTESTS = {
    "title": "Backtests and replay lab",
    "short": "Reports from the backtests (swing rules, coin model, which calls, when to sell, missed coins, the backtest after training) and the replay lab.",
    "steps": [
        "The Backtests view lists every report, newest first. Read them as they are: a bad result is reported plainly.",
        "The replay lab replays the last 14 days of decisions with today's settings and compares the profit with the previous version. It runs after each update and, during overnight mode, after each training run.",
        "Backtests use the same rules as live trading, fees and price impact included, and never look at future candles.",
    ],
}

TRADE_MENU = {
    "title": "Trade menu and hotkeys",
    "short": "The Trade and Sell buttons on a Solana coin open the trade page (Axiom or the swap page) for that coin. Ctrl+Shift+B buys and Ctrl+Shift+S sells the coin in focus.",
    "steps": [
        "Press Trade on a card to open its menu: Axiom buys the coin, the swap link sells it. Stake is shown from the call.",
        "Ctrl+Shift+B opens the buy page for the coin you are in (the focus coin, the one alerts are about).",
        "Ctrl+Shift+S opens the sell page for the same coin.",
        "The trade link is set in Settings > 'Trade link for Solana coins' ({pair} or {address}).",
    ],
}

VIP = {
    "title": "VIP tweet alarm",
    "short": "A new post from one of the VIP accounts sounds a siren, is said out loud and shows a red banner. It never buys anything by itself.",
    "steps": [
        "Needs the X bearer token (see the X API help). Without it there are no posts to alarm on.",
        "Add or remove accounts in 'VIP accounts' (comma separated, no @).",
        "Turn it off with 'VIP tweet alarm'. In Real mode the alarm also goes to your phone.",
        "During overnight mode, sounds and speech are muted but the VIP siren still sounds (see Overnight mode).",
    ],
}

OVERNIGHT = {
    "title": "Overnight mode",
    "short": "Runs the bot on paper for the night, with learners every 2 hours, and stops by itself at the wake time (default 07:00). PAPER ONLY: no real money.",
    "steps": [
        "Press 'Run overnight' on Bot Calls. The bar then says 'Paper only, no real money' and shows the wake time.",
        "While it runs: the mode is Paper, the paper balance is unlimited, learners run every 2 hours, the swing rules and coin model are tuned at start and then every 12 hours, and a replay runs after each training run.",
        "Every guard stays on: learner changes only win on newer calls, the backtest after training can roll back, and Undo works.",
        "Sounds and speech are muted (toggle 'Mute sounds'), but the VIP siren still sounds.",
        "It stops at the wake time (Settings > 'Overnight wake time'), or press Stop. The settings it changed are put back.",
        "The morning summary then shows the night: paper trades and profit by call type, the best sim, every learner change with its numbers, and any rollbacks.",
        "Keep the PC awake: Windows does not let the app block sleep. Set Settings > System > Power & battery > Screen and sleep > 'When plugged in, PC goes to sleep after' to Never for the night.",
    ],
}

SLEEP = {
    "title": "Keep Windows awake",
    "short": "The app cannot stop Windows from sleeping. Set sleep to Never for the night, or the bot stops watching while the PC sleeps.",
    "steps": [
        "Windows 11: Settings > System > Power & battery > Screen and sleep.",
        "Set 'When plugged in, PC goes to sleep after' to Never. Also set 'Turn off my screen after' if you want the screen off.",
        "Reset it to a normal time in the morning.",
    ],
}

HELP = {
    # ----- sections -----
    "sec.calls": {"title": "Bot Calls", "short": "Every coin the bot called, with its status, the exit plan and the paper result. The main page.",
                  "steps": ["Each card is one call: its type badge, score, what the bot did, and the open or closed result.",
                            "Click a card to open the coin view: its chart, the signals it passed and the alerts sent.",
                            "Search by ticker or name in the box on the right."]},
    "sec.newpairs": {"title": "New Pairs", "short": "Brand-new Solana and other pairs the scanner sees right now, before they are called.",
                     "steps": ["Scanner is under More in the sidebar.", "A coin appears here while it is watched; it is called only if it passes the filters and the call line."]},
    "sec.finalstretch": {"title": "Final Stretch", "short": "Pump.fun coins close to graduating (the bonding curve is nearly full).",
                         "steps": ["'About-to-migrate alert at' in Settings sets when a coin shows here (default 85% of the curve)."]},
    "sec.migrated": {"title": "Migrated", "short": "Coins that just graduated from their launchpad to a DEX.",
                     "steps": ["A coin migrated within the last hour gets the 'Fresh-migration callout score' (lower than the normal call line)."]},
    "sec.callers": {"title": "Callers & alerts", "short": "Who is calling coins, the caller leaderboard, the caller posts and every alert the bot sent.",
                    "steps": ["Leaderboards show which callers' coins did well.", "Caller posts come from the X accounts you follow and the Telegram channels.", "The alert list is the full history of what was sent, including quiet notes."]},
    "sec.leaders": {"title": "Leaderboards", "short": "Caller results ranked by profit and win rate, so you can see which callers pay.",
                    "steps": ["Use it to decide which X accounts and Telegram channels to keep in Settings."]},
    "sec.caller_posts": {"title": "Caller posts", "short": "The newest posts from followed callers (X accounts and Telegram channels) that name a coin.",
                         "steps": ["A coin is watched only after enough callers mention it ('Callers needed before a coin is watched')."]},
    "sec.alerts_log": {"title": "Every alert the bot sent", "short": "The full alert history, newest first. Quiet entries were kept in the app only (no phone, no sound).",
                       "steps": ["Learner lines (LEARNED, BACKTEST AFTER TRAINING, REPLAY) appear here with their numbers."]},
    "sec.backtests": {"title": "Backtests & auto-improve", "short": "Every backtest and learner report, newest first, and the state of auto-improve.", "steps": ["See the Backtests and Learners help for what each report means."]},
    "sec.scorecard": {"title": "Is the bot getting better?", "short": "The average result of the bot's calls after each training run, as a chart.",
                      "steps": ["A rising line means the learners' changes are helping on newer calls. A flat or falling line means they are not; check the rollbacks."]},
    "sec.suggestions": {"title": "Suggested changes", "short": "Changes the app suggests from its own results. Nothing changes until you press Apply.",
                        "steps": ["Press Apply to make the change, or Dismiss to hide the suggestion for good."]},
    "sec.problems": {"title": "Problems", "short": "Errors and warnings the app logged in the last hours, with the time they happened.",
                     "steps": ["'Errors' are things that failed (for example an API that did not answer). Most clear by themselves.", "Use 'Save report' to write a report file you can send to someone who can help."]},
    "sec.autoimprove": {"title": "Auto-improve", "short": "The daily backtest of the swing rules, and the training runs of the learners.",
                        "steps": ["A change is kept only if it wins on charts it was not chosen on. Every change is announced with its numbers.", "Undo is at the bottom of this section."]},
    "sec.fixclaude": {"title": "Fix it with Claude", "short": "Copies a report of the app's state that you can paste into Claude to get help fixing a problem.",
                      "steps": ["Press Copy report, open Claude, and paste it with your question. The report holds no keys or private data."]},
    "sec.whale": {"title": "Whale watch", "short": "Famous accounts' posts mirrored from public Telegram channels, and the new coins that launched right after a post mentioned them.",
                  "steps": ["Celebrity coins are called as CELEB with their own exit plan (half size, bigger trims).", "'Send Whale alerts to my phone even in Paper mode' controls phone alerts."]},
    "sec.traction": {"title": "Multi-day traction",
                     "short": "Coins whose volume jumps in the same 2-4 hour window of the UTC day on most of the last 5 days (for example the Asian session).",
                     "steps": ["Score = how often the window spikes x how big the spike is. A coin needs a spike on 3+ of the last 5 days, at 2x its usual hourly volume.", "30 minutes before a strong window opens: a ⏰ SESSION heads-up. Those coins are watched through the window and called only if they pass the normal call line."]},
    "sec.swing": {"title": "Swing trades", "short": "Coins worth holding for hours to days, checked against the swing rules on their charts.",
                  "steps": ["Swing calls use the swing rules (trims, stop, trailing stop) and are learned and backtested by auto-improve."]},
    "sec.paper": {"title": "Paper trading", "short": "The paper account: balance, the sims, the specialists alone, open positions and every fill.",
                  "steps": ["'How it trades' lists the paper rules in plain words.", "The paper account runs in both modes."]},
    "sec.unlimited": {"title": "Unlimited balance", "short": "The total profit of taking every call at a fixed stake.", "steps": None},
    "sec.sims": {"title": "Sims", "short": "Paper books, each with one different setting, ranked by profit.", "steps": None},
    "sec.solo": {"title": "Each specialist alone", "short": "What each voting specialist would have earned if it traded on its own.", "steps": None},
    "sec.paperchart": {"title": "Paper balance", "short": "The paper account's balance over time.", "steps": None},
    "sec.rules": {"title": "How it trades", "short": "The paper rules in plain words: entry, exits, stop, trims and fees.", "steps": None},
    "sec.positions": {"title": "Open positions", "short": "Paper positions still open, with their current result.", "steps": None},
    "sec.fills": {"title": "Every fill", "short": "Every paper buy and sell, with the price after your reaction time and the fees.", "steps": None},
    "sec.pnl": {"title": "Wallet profit & loss", "short": "The value of your public wallets over time, and the profit by day.",
                "steps": ["Add cash in or out with the flow buttons so the profit is not confused with deposits."]},
    "sec.walletvalue": {"title": "Wallet value", "short": "The total value of the watched wallets over time.", "steps": None},
    "sec.profitday": {"title": "Profit by day", "short": "Profit per day for the last 30 days.", "steps": None},
    "sec.journal": {"title": "Trading journal", "short": "Your own trades, with notes. Add a trade by hand, or take a bot call into the journal.",
                    "steps": ["Export CSV saves the whole journal as a spreadsheet file.", "Journal rows never change the bot."]},
    "sec.health": {"title": "Health & improvements", "short": "Errors and warnings in the last hour, the suggestions, the auto-improve state and the problems log.",
                   "steps": None},
    "sec.settings_views": {"title": "Views", "short": "Jump straight to a view from the Settings window.", "steps": None},
    "sec.updates": {"title": "Updates", "short": "The app checks GitHub for a newer release about every 30 minutes and installs it when you press Install.",
                    "steps": ["'Check for updates now' checks at once."]},
    "sec.tools": {"title": "Tools", "short": "Watch a coin by contract address, the sound switch, Health, and updates.", "steps": None},
    "sec.money": {"title": "Your money", "short": "Settings that decide how much a trade is and when the bot stops buying.",
                  "steps": ["Size per trade is what each paper buy (and the size shown on alerts) uses.", "The loss guard pauses BUY alerts after a losing streak in Real mode."]},
    "sec.overnight": {"title": "Overnight mode", "short": OVERNIGHT["short"], "steps": OVERNIGHT["steps"]},
    "sec.morning": {"title": "Morning summary", "short": "Shown once a day after 06:00, and after an overnight run. Yesterday's paper results, the best sim, and what the learners changed.",
                    "steps": ["After an overnight run it also shows the night: trades, profit by call type, the best sim, every learner change and rollbacks.", "Dismiss hides it until the next day."]},

    # ----- card types -----
    "card.NEW PAIR": {"title": "NEW PAIR card", "short": "A pair less than 24 hours old, called on its first strength (liquidity, buyers, safety).",
                      "steps": ["New pairs are never ruled out for being new; short-term calls have their own exit rules."]},
    "card.LAUNCH": {"title": "LAUNCH card", "short": "A pump.fun coin watched from its launch, before it migrates. Its sell rules are learned separately.", "steps": None},
    "card.MIGRATED": {"title": "MIGRATED card", "short": "A coin that just graduated its launchpad to a DEX (the migration bonus is added to its score).", "steps": None},
    "card.ESTABLISHED": {"title": "ESTABLISHED card", "short": "A coin 24 hours or older. The fake-token filter applies here (its daily volume must be a fair share of its market cap).", "steps": None},
    "card.NEWS": {"title": "NEWS card", "short": "A coin named after a news story (see the news keywords). Tracked separately so you can see how news coins do.", "steps": None},
    "card.BONDING": {"title": "BONDING card", "short": "A coin still on a pump.fun bonding curve. Shown for watching; the call rules decide.", "steps": None},
    "card.SWING": {"title": "SWING card", "short": "A coin to hold for hours to days, called by the swing rules and the coin model.", "steps": ["Its sell rules are the swing rules: trims, stop and trailing stop."]},
    "card.CELEB": {"title": "CELEB card", "short": "A coin launched right after a famous account's post (Whale watch). Half size, bigger trims, its own stop.", "steps": None},
    "card.SESSION": {"title": "SESSION card",
                     "short": "A coin whose volume and price keep jumping in the same hours of the day (for example every Asian session) on most of the last 5 days. Watched from 30 minutes before its window.",
                     "steps": ["A heads-up (⏰ SESSION) comes 30 minutes before the window opens. The call itself still needs a normal score.", "Judged on its own by the learners and the sims, so it shows whether session coins really pay."]},
    "card.INU": {"title": "INU card",
                 "short": "A coin with INU in its symbol or name (Shiba Inu style). Every INU coin is watched while it keeps trading, and the 'INU only' sim shows how these calls do.",
                 "steps": ["It gets no score bonus: the normal call line decides. Whether INU coins really go up more is for the data to show, not a rule."]},
    "card.MY BAG": {"title": "MY BAG card", "short": "A coin in one of your own wallets. It gets the same sell signals but is not paper-traded as a call.", "steps": None},
    "card.HIGH RISK": {"title": "HIGH RISK tag", "short": "RugCheck or the holder check flagged this coin. Called only if 'Coins RugCheck marks dangerous' is set to flag it.", "steps": None},
    "card.STRONG": {"title": "STRONG level", "short": "A call scoring at or above 'Strong' (80 by default). The strongest calls.", "steps": None},
    "card.CALLOUT": {"title": "CALLOUT level", "short": "A call that passed the call line (65 by default) but not the strong line.", "steps": None},

    # ----- settings fields -----
    "set.discord_webhook_url": dict(TELEGRAM_DISCORD, title="Discord webhook URL",
                                    short="Where Real-mode alerts and the daily summary go in Discord. Blank = off.",
                                    steps=[TELEGRAM_DISCORD["steps"][3], "Press Save. Real-mode alerts then appear in that channel."]),
    "set.telegram_bot_token": dict(TELEGRAM_DISCORD, title="Telegram bot token",
                                   short="The token from @BotFather that lets the app send alerts to your Telegram chat. Blank = off."),
    "set.telegram_chat_id": dict(TELEGRAM_DISCORD, title="Telegram chat ID",
                                 short="The number of the chat that receives the alerts (from @userinfobot)."),
    "set.tg_channels": {"title": "Telegram caller channels",
                        "short": "Public Telegram channels that post coin addresses. Free: the app reads their public web page.",
                        "steps": ["Type the channel's username without the @, comma separated.", "The caller leaderboard shows which channels pay off; drop the ones that do not."]},
    "set.celeb_channels": {"title": "Whale watch channels",
                           "short": "Public Telegram mirrors of famous accounts' posts, used by Whale watch.",
                           "steps": ["Type the usernames without @, comma separated. Public channels only."]},
    "set.celeb_alerts_always": {"title": "Whale alerts to phone in Paper",
                                "short": "On: Whale watch alerts still go to your phone while in Paper mode. Off: only in Real mode.",
                                "steps": ["Overnight mode does not change this; turn it off if the phone should stay quiet at night."]},
    "set.vip_alarm": VIP,
    "set.vip_accounts": dict(VIP, title="VIP accounts", short="The accounts whose new posts sound the VIP alarm. Needs the X token."),
    "set.x_accounts": dict(X_API, title="X accounts to follow",
                           short="The caller accounts whose posts are read for coin mentions. Needs a paid X read access.",
                           steps=["Type the handles without @, comma separated.", "Reading them needs the X API bearer token (see its help) and paid read access."]),
    "set.x_bearer_token": dict(X_API),
    "set.x_min_mentions": {"title": "Callers needed",
                           "short": "How many different callers must mention a coin in the window before the bot watches it. Default 2.",
                           "steps": ["Higher means fewer, stronger caller-led coins."]},
    "set.callout_score": {"title": "Callout score",
                          "short": "The call line: a coin needs this score (0 to 100) to be called. Default 65. STRONG is 80.",
                          "steps": ["Lower calls more coins; higher calls fewer. The learners can raise it per market mood.", "Use the Sims to test stricter or looser lines."]},
    "set.migration_min_score": {"title": "Fresh-migration callout score",
                                "short": "The call line for a coin that graduated in the last hour. Default 45, lower than the normal line.", "steps": None},
    "set.near_migration_pct": {"title": "About-to-migrate alert",
                               "short": "Shows a pump.fun coin in Final Stretch once its bonding curve is this % full (default 85).", "steps": None},
    "set.min_liquidity_usd": {"title": "Minimum liquidity",
                              "short": "A coin with less pool liquidity than this (USD, default 15,000) is never called.", "steps": None},
    "set.rug_mode": {"title": "RugCheck dangerous coins",
                     "short": "What to do with a coin RugCheck marks dangerous. 'Never call out' (default) skips it; 'Call out as HIGH RISK' calls it with a red tag.",
                     "steps": RUGCHECK["steps"]},
    "set.take_profit_pct": {"title": "Sell target",
                            "short": "The gain (%) at which a call is sold in full, when no trims are set. Default 100 (double).", "steps": None},
    "set.stop_loss_pct": {"title": "Stop loss",
                          "short": "The loss (%) at which a call is sold. Enter a negative number. Default -30.", "steps": None},
    "set.trail_arm_pct": {"title": "Trailing stop arms at",
                          "short": "Once a call is up this much (%), a trailing stop is armed. Default 60.", "steps": None},
    "set.trail_drop_pct": {"title": "Trailing stop drop",
                           "short": "After the trailing stop is armed, sell when the price falls this % from its high. Default 35.", "steps": None},
    "set.trims": {"title": "Trims",
                  "short": "Partial sells, as 'gain%:sell%' steps of the original position, comma separated, e.g. 100:33, 400:33. Empty = sell all at the sell target.",
                  "steps": ["After the first trim the stop moves up to break-even."]},
    "set.paper_unlimited": dict(UNLIMITED, title="Unlimited paper balance"),
    "set.paper_start_usd": {"title": "Paper starting balance",
                            "short": "The paper balance used when you press Reset on the Paper view (default 100 USD).", "steps": None},
    "set.paper_buy_delay_s": {"title": "Reaction time to buy",
                              "short": "Seconds between the alert and your buy in the paper trade (default 20): seeing it, opening Axiom, clicking buy.", "steps": None},
    "set.paper_sell_delay_s": {"title": "Reaction time to sell",
                               "short": "Seconds between a sell alert and your sell in the paper trade (default 10).", "steps": None},
    "set.paper_fee_pct": {"title": "Platform fee per side",
                          "short": "The trading platform fee, charged on each side of a paper trade (default 1%).", "steps": None},
    "set.paper_tx_fee_usd": {"title": "Network fee per transaction",
                             "short": "Network and priority fee per transaction in USD (default 0.05).", "steps": None},
    "set.track_hours": {"title": "Max hold",
                        "short": "How many hours a fast call is tracked before it is closed at the time limit (default 24).", "steps": None},
    "set.one_coin_at_a_time": {"title": "One coin at a time",
                               "short": "While you are in one trade, other calls are tracked quietly: no alerts, no sound. Keeps you on one coin.", "steps": None},
    "set.speak_alerts": {"title": "Spoken alerts",
                         "short": "Windows says 'Buy <coin>' and 'Sell <coin>' out loud. Off = the siren and beep only.", "steps": None},
    "set.autotune_on": {"title": "Auto-improve",
                        "short": "Backtests the swing rules every day and keeps a better set only if it proves itself on charts it was not chosen on.",
                        "steps": [LEARNERS["steps"][-1]]},
    "set.trade_usd": {"title": "Size per trade",
                      "short": "USD per buy: the paper stake and the size shown on alerts. 0 = size from the bankroll and risk instead.", "steps": None},
    "set.bankroll_usd": {"title": "Bankroll",
                         "short": "Your total trading money in USD. Only used when 'Size per trade' is 0.", "steps": None},
    "set.risk_per_trade_pct": {"title": "Risk per trade",
                               "short": "The % of the bankroll you lose if the stop is hit. Sizes the buy when 'Size per trade' is 0.", "steps": None},
    "set.guard_losses_in_row": {"title": "Loss guard: losing streak",
                                "short": "Pause BUY alerts after this many losses in a row (default 3). 0 = off.", "steps": None},
    "set.guard_day_loss_pct": {"title": "Loss guard: bad day",
                               "short": "Pause BUY alerts if the signals lose this % in 24 hours (default 40). 0 = off.", "steps": None},
    "set.guard_on": {"title": "Loss guard in Real mode",
                     "short": "On (default): the pause applies in Real mode.", "steps": None},
    "set.guard_in_paper": {"title": "Loss guard in Paper mode",
                           "short": "Off (default): paper tests every signal. On: the pause applies to paper too.", "steps": None},
    "set.summary_hour": {"title": "Daily summary hour",
                         "short": "The hour (0 to 23) the daily summary is sent to Discord or Telegram. -1 = off. Default 22.", "steps": None},
    "set.max_top10_pct": {"title": "HIGH RISK holder share",
                          "short": "A Solana coin whose top 10 wallets hold this % or more of the supply is marked HIGH RISK (default 50).", "steps": RUGCHECK["steps"][2:3]},
    "set.wallets": WALLET,
    "set.traders": {"title": "Traders to follow",
                    "short": "Traders' public wallets, as Name:Address, comma separated. Their buys alert you once they are proven winners.",
                    "steps": ["Use only public wallet addresses of traders whose results you can check.", "Each trader needs the minimum trades and win rate below before alerts start."]},
    "set.trader_min_trades": {"title": "Trader: closed trades needed",
                              "short": "How many closed trades a followed trader needs before their buys alert you (default 5).", "steps": None},
    "set.trader_min_win_rate": {"title": "Trader: win rate needed",
                                "short": "The win rate (%) a followed trader needs before their buys alert you (default 55).", "steps": None},
    "set.solana_rpc": HELIUS,
    "set.terminal_url": {"title": "Trade link",
                         "short": "The page the Trade button opens for a Solana coin. {pair} or {address} is replaced with the coin. Default: Axiom.",
                         "steps": ["Keep the placeholders as they are. The default works with Axiom."]},
    "set.overnight_wake": {"title": "Overnight wake time",
                           "short": "The time (24-hour, HH:MM, default 07:00) overnight mode stops by itself.",
                           "steps": ["Takes effect at once if overnight mode is already on."]},
    "set.overnight_mute": {"title": "Mute sounds at night",
                           "short": "On (default): overnight mode is silent except the VIP siren. Off: all sounds and speech play.", "steps": None},

    # ----- tools, buttons and topics -----
    "tool.sound": {"title": "Sound", "short": "Plays the alert sounds and the spoken lines. Turn it off to stay silent; the banner still shows.",
                   "steps": ["Overnight mode mutes sounds too, except the VIP siren (its own toggle)."]},
    "tool.health": {"title": "Health", "short": "Errors, warnings, suggestions, auto-improve and problems. The dot turns red when something failed in the last hour.", "steps": None},
    "tool.watch": {"title": "Watch a coin",
                   "short": "Paste a Solana (or other chain) contract address to watch it. It shows on the radar once it passes the safety filters.",
                   "steps": ["Paste the contract address (the long string from the coin's page), then press Watch.", "Only public contract addresses; never paste a wallet's private key."]},
    "tool.updates": {"title": "Check for updates", "short": "Looks for a newer release now (the app also checks about every 30 minutes).", "steps": None},
    "topic.paper_real": PAPER_REAL,
    "topic.mode_switch": dict(PAPER_REAL, title="Paper / Real switch"),
    "topic.unlimited": UNLIMITED,
    "topic.sims": SIMS,
    "topic.specialists": SPECIALISTS,
    "topic.learners": LEARNERS,
    "topic.undo": UNDO,
    "topic.backtests": BACKTESTS,
    "topic.trade_menu": TRADE_MENU,
    "topic.vip": VIP,
    "topic.overnight": OVERNIGHT,
    "topic.sleep": SLEEP,
    "topic.x_api": X_API,
    "topic.wallets": WALLET,
    "topic.telegram_discord": TELEGRAM_DISCORD,
    "topic.helius": HELIUS,
    "topic.rugcheck": RUGCHECK,
    "btn.overnight": dict(OVERNIGHT, title="Run overnight",
                          short="Starts overnight mode: paper only, learners every 2 hours, stops at the wake time.",
                          steps=OVERNIGHT["steps"][:2]),
    "btn.overnight_stop": {"title": "Stop overnight",
                           "short": "Stops overnight mode now. The settings it changed are put back and the night's report is kept.", "steps": None},
}

# Layout keys: Bot calls (7-day strip, checklist, Whales & tweets feed), Extension tab, Settings sections,
# the wallet link (Phantom or Jupiter). Read by the "?" icons in ui.py.
HELP.update({
    "sec.week": {"title": "Last 7 days",
                 "short": "Bot paper profit: the unlimited paper book's realised profit over the last 7 days. Wallet profit: "
                          "your linked wallets' profit over the same 7 days, with deposits and withdrawals taken out.",
                 "steps": None},
    "sec.feed": {"title": "Whales & tweets",
                 "short": "One feed in time order: celebrity posts that point at a new coin (whales), VIP account tweets, "
                          "and your callers' posts. The chips show one kind at a time.",
                 "steps": None},
    "sec.checklist": {"title": "Setup checklist",
                      "short": "The steps to get everything working. Each tick is read from the app itself. The optional steps "
                               "can be skipped. Hide it here; Settings brings it back.",
                      "steps": None},
    "btn.checklist_show": {"title": "Setup checklist",
                           "short": "Shows the setup checklist on Bot calls again after you hid it.", "steps": None},
    "sec.extension": {"title": "Browser extension",
                      "short": "Download, the pairing code, your own alert sounds and the install steps. The extension talks "
                               "to this app while the app is running on this computer.",
                      "steps": None},
    "ext.download": {"title": "1. Download",
                     "short": "Get the extension as a zip, or load the folder the app already has. Chrome and Edge load it the same way.",
                     "steps": None},
    "ext.pairing": {"title": "2. Pairing code",
                    "short": "A code only this app and your extension know. Paste it into the extension's options once. "
                             "Reset it if it leaked: the old code stops working at once.",
                    "steps": None},
    "ext.sounds": {"title": "3. Alert sounds",
                   "short": "Upload an mp3, wav or ogg up to 1 MB for the buy, sell or VIP alarm slot. Play checks it. "
                            "Without one, the app's built-in sound is used.",
                   "steps": None},
    "ext.hud": {"title": "5. The panel on Axiom",
                "short": "On axiom.trade the extension shows the same calls as its popup, in a sidebar on the right edge "
                         "below Axiom's header. It lays over the page and pushes nothing. Open moves that tab to the coin without a reload; "
                         "the two buttons on a row only tell the app you did not take the call or already sold it. "
                         "The X collapses the sidebar into a small logo beside Axiom's search bar. Click the logo to open it again. "
                         "Nothing on Axiom is clicked for you: you still buy and sell there yourself.",
                "steps": None},
    "ext.open": {"title": "Open on Axiom",
                 "short": "Open loads the coin on Axiom. With the extension running, it uses the Axiom tab already open in Chrome "
                          "(no second tab) and moves it to the coin without a reload. Without the extension running, the link opens in your browser.",
                 "steps": None},
    "ext.install": {"title": "4. Install step by step",
                    "short": "Load the unpacked extension once, then paste the pairing code.",
                    "steps": ["Download the zip and unzip it into a folder you keep.",
                              "In Chrome or Edge, open the extensions page and switch on Developer mode.",
                              "Press Load unpacked and choose the folder that has manifest.json directly inside it (if you see another folder of the same name inside, pick that inner one).",
                              "Open the extension's options and paste the pairing code."]},
    "sec.wallet": {"title": "Wallet",
                   "short": "Linked wallets are read-only public addresses. The app never asks for a private key or a seed phrase.",
                   "steps": None},
    "btn.connect": {"title": "Connect a wallet",
                    "short": "Opens a local page in your browser with two options: Phantom or Jupiter Wallet (both browser "
                             "extensions). Your wallet signs one harmless message, and only your public address is stored. "
                             "Only one wallet is linked at a time: linking another one replaces it. Never paste a key or seed phrase anywhere.",
                    "steps": ["Press Connect a wallet, then Connect with Phantom or Connect with Jupiter.",
                              "Approve the connection in that wallet.",
                              "Approve the signature. It moves no money.",
                              "To remove the link, press Disconnect under Wallet in Settings."]},
    "sec.stake": {"title": "Stake", "short": "How much each trade is worth, and whether one coin is taken at a time.", "steps": None},
    "sec.alerts_s": {"title": "Alerts", "short": "Where alerts go (Discord, Telegram), the sounds and the daily summary hour.", "steps": None},
    "sec.keys": {"title": "Keys", "short": "API keys and tokens. They stay in this app's local config and are only sent to the service they belong to.",
                 "steps": None},
    "sec.overnight_s": {"title": "Overnight", "short": "Paper-only mode that stops by itself at the wake time.", "steps": None},
    "sec.watcher": {"title": "Watcher",
                    "short": "The optional chain watcher, a Solana websocket. Paste a provider URL with its key here. It is kept in "
                             "local config only, and the app works without it.",
                    "steps": None},
    "set.watcher_rpc_ws": {"title": "Chain watcher websocket",
                           "short": "A Solana websocket URL, usually a provider link with its key. Optional. Shown as a password: press Show to read it.",
                           "steps": None},
    "sec.callers_s": {"title": "Callers & alerts",
                      "short": "Which caller channels, celebrity mirrors, VIP accounts and traders to follow, plus the leaderboards and the alert log.",
                      "steps": None},
    "sec.advanced": {"title": "Advanced",
                     "short": "Settings the learners adjust themselves (call lines, buy filters, sell rules, weights), the loss guard "
                              "and the paper account. Change them only if you know why.",
                     "steps": None},
    "sec.guards": {"title": "Loss guard", "short": "Pauses buy alerts after a losing streak or a bad day.", "steps": None},
    "sec.paper_account": {"title": "Paper account",
                          "short": "The paper balance, and the reaction times and fees used to simulate fills.", "steps": None},
})
for _dead in ("sec.newpairs", "sec.finalstretch", "sec.migrated", "sec.whale", "sec.settings_views", "sec.caller_posts", "sec.money"):
    HELP.pop(_dead, None)   # the Scanner, Whale watch and Views tabs are gone
