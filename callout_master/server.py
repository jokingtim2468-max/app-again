"""Local web server behind the app window. Listens on 127.0.0.1 only.

Reads come from Monitor.state; writes are queued to the monitor thread. Writes and the
settings (which hold your webhook and API tokens) need the per-launch token baked into the
page, and every request must be addressed to localhost, so other sites cannot drive it."""
from __future__ import annotations

import copy
import json
import logging
import secrets
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import diagnostics, extension, morning, overnight, walletlink
from .connect import CONNECT_HTML
from .helptext import HELP
from .monitor import Monitor
from .ui import PAGE


MAX_BODY = 2_000_000   # bytes; the largest body is a 1 MB alert sound, base64 encoded


# The "Advanced" settings in the app: the ones a reset puts back to the base model.
BOT_KEYS = ("autotune_on", "callout_score", "guard_day_loss_pct", "guard_in_paper", "guard_losses_in_row", "guard_on",
            "max_top10_pct", "migration_min_score", "min_liquidity_usd", "near_migration_pct", "paper_buy_delay_s",
            "paper_fee_pct", "paper_sell_delay_s", "paper_start_usd", "paper_tx_fee_usd", "paper_unlimited", "rug_mode",
            "stop_loss_pct", "take_profit_pct", "track_hours", "trader_min_trades", "trader_min_win_rate",
            "trail_arm_pct", "trail_drop_pct", "trims", "x_min_mentions")

def make_server(monitor: Monitor, port: int) -> ThreadingHTTPServer:
    token = secrets.token_hex(16)
    store = extension.ExtStore(monitor.data_dir / "callouts.db")   # extension dismiss / sold marks
    pairing = {"token": extension.pairing_token(monitor.data_dir)}   # the code the extension is paired with
    links = walletlink.NonceStore()   # one-time nonces for the wallet link page (walletlink.py)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet
            pass

        def _send(self, code: int, body, ctype="application/json"):
            data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _local(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost")

        def _authed(self) -> bool:
            return secrets.compare_digest(self.headers.get("X-Token") or "", token)

        def _ext_authed(self) -> bool:
            """The extension's pairing code (X-Ext-Token or Authorization: Bearer) or the app's own token."""
            sent = self.headers.get("X-Ext-Token") or ""
            if not sent and (self.headers.get("Authorization") or "").startswith("Bearer "):
                sent = self.headers["Authorization"][7:]
            return (bool(sent) and secrets.compare_digest(sent, pairing["token"])) or self._authed()

        def _bytes(self, data: bytes, ctype: str, headers: dict | None = None):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._local():
                return self._send(403, {"error": "forbidden"})
            route = urlsplit(self.path)
            if route.path == "/api/ext/download":   # like the journal CSV: header or ?t= token
                query = parse_qs(route.query)
                if not (self._authed() or secrets.compare_digest((query.get("t") or [""])[0], token)):
                    return self._send(403, {"error": "forbidden"})
                fmt = (query.get("fmt") or ["zip"])[0]
                folder = extension.extension_dir()
                if fmt == "folder-info":
                    return self._send(200, extension.folder_info(folder))
                if fmt != "zip":
                    return self._send(400, {"error": "fmt must be zip or folder-info"})
                if folder is None:
                    return self._send(404, {"error": "the extension folder is not in this install"})
                return self._bytes(extension.extension_zip(folder), "application/zip",
                                   {"Content-Disposition": 'attachment; filename="callout-master-extension.zip"'})
            if self.path == "/api/ext/pairing":
                if not self._authed():
                    return self._send(403, {"error": "forbidden"})
                port_now = self.server.server_address[1]
                return self._send(200, {"token": pairing["token"], "port": port_now,
                                        "url": f"http://127.0.0.1:{port_now}"})
            if self.path in ("/api/ext/feed", "/api/sounds") or self.path.startswith("/api/sounds/"):
                if not self._ext_authed():
                    return self._send(403, {"error": "forbidden"})
                if self.path == "/api/ext/feed":
                    pairing["seen"] = time.time()   # the setup checklist ticks "extension installed" from this
                    return self._send(200, extension.feed(monitor, store))
                if self.path == "/api/sounds":
                    return self._send(200, {"sounds": extension.list_sounds(monitor.data_dir)})
                found = extension.sound_path(monitor.data_dir, self.path.rsplit("/", 1)[1])
                if found is None:
                    return self._send(404, {"error": "no sound set for that slot"})
                return self._bytes(found[0].read_bytes(), found[1])
            if self.path == "/":
                return self._send(200, PAGE.replace("__TOKEN__", token), "text/html")
            if self.path == "/connect":   # the wallet-link page; opened in your browser by "Connect a wallet"
                if not walletlink.is_local(self.client_address[0]):
                    return self._send(403, {"error": "forbidden"})
                return self._send(200, CONNECT_HTML.replace("__TOKEN__", token), "text/html")
            if self.path == "/api/wallet/nonce":
                if not (self._authed() and walletlink.is_local(self.client_address[0])):
                    return self._send(403, {"error": "forbidden"})
                nonce = links.issue()
                return self._send(200, {"nonce": nonce, "message": walletlink.message_for(nonce).decode(),
                                        "expires_in": walletlink.NONCE_SECONDS})
            if self.path == "/api/state":
                return self._send(200, {**monitor.state, "overnight": monitor.night.view(monitor.cfg),
                                        "ext_seen": pairing.get("seen")})
            if self.path == "/api/help":          # the "?" texts (helptext.py); no secrets in them
                return self._send(200, HELP)
            if self.path == "/api/overnight" and self._authed():
                return self._send(200, monitor.night.view(monitor.cfg))
            if self.path == "/api/config" and self._authed():
                return self._send(200, asdict(monitor.cfg))
            if self.path == "/api/config/defaults" and self._authed():   # the base model, for "changed" tags
                from .config import Config as _C
                return self._send(200, {k: v for k, v in asdict(_C()).items() if k in BOT_KEYS})
            if self.path == "/api/diagnostics" and self._authed():
                rows = monitor.tracker.db.execute("SELECT * FROM callouts").fetchall()
                return self._send(200, {
                    "health": monitor.health, "log_dir": str(monitor.log_dir),
                    "autotune": {**monitor.autotune_last, "running": monitor.autotune_running,
                                 "can_undo": bool(monitor.cfg.autotune_prev), "on": monitor.cfg.autotune_on},
                    "problems": diagnostics.RECORDER.recent(),
                    "suggestions": diagnostics.suggest(monitor.cfg, rows, monitor.paper.report()),
                    "report": diagnostics.build_report(monitor)})
            if self.path.startswith("/api/coin?a=") and self._authed():
                addr = self.path.split("=", 1)[1].split("&")[0]
                if not addr.isalnum() or len(addr) > 64:
                    return self._send(400, {"error": "bad address"})
                return self._send(200, monitor.coin_overview(addr))
            if self.path == "/api/backtests" and self._authed():
                folder = monitor.data_dir / "reports"
                kinds = {"model": "coin model", "autotune": "swing","learn": "which calls", "sell": "when to sell", "misses": "missed coins",
                         "check": "backtest after training", "replay": "replay lab", "mood": "market mood"}
                files = sorted([f for k in kinds for f in folder.glob(f"{k}-*.md")],
                               key=lambda f: (f.stem.split("-", 1)[1], f.stem), reverse=True)[:30]
                runs = [{"date": f.stem.split("-", 1)[1] + " · " + kinds[f.stem.split("-", 1)[0]],
                         "text": f.read_text(encoding="utf-8")} for f in files]
                return self._send(200, {"runs": runs, "autotune": {
                    "running": monitor.autotune_running, "can_undo": bool(monitor.cfg.autotune_prev),
                    "on": monitor.cfg.autotune_on}})
            if self.path == "/api/scores" and self._authed():
                rows = []
                path = monitor.data_dir / "reports" / "scores.jsonl"
                if path.exists():
                    for line in path.read_text(encoding="utf-8").splitlines():
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(row, dict):
                            rows.append(row)
                return self._send(200, {"scores": rows[-60:]})
            if self.path == "/api/summary" and self._authed():
                summary = morning.build(monitor, time.time())   # yesterday only (morning.py)
                night = monitor.night.last_report(time.time())  # the night just ended, if any (overnight.py)
                if night:
                    summary["night"] = night
                return self._send(200, summary)
            if self.path == "/api/paper" and self._authed():
                return self._send(200, monitor.paper.report())
            if self.path == "/api/sims" and self._authed():
                return self._send(200, {"sims": monitor.sims.view})   # ranked by profit, built each scan
            if self.path == "/api/solo" and self._authed():
                return self._send(200, monitor.solo.view)   # each voting specialist alone, built each scan
            if self.path == "/api/pnl" and self._authed():
                return self._send(200, monitor.book.report())
            if self.path == "/api/journal" and self._authed():
                return self._send(200, monitor.journal.report())
            if self.path.startswith("/api/journal.csv?t=") and secrets.compare_digest(self.path.split("=", 1)[1], token):
                data = monitor.journal.csv().encode("utf-8-sig")  # BOM so Excel reads the emoji/accents
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="trading-journal.csv"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._send(404, {"error": "not found"})

        def do_POST(self):
            ext_post = self.path in ("/api/ext/dismiss", "/api/ext/sold", "/api/ext/open/ack")   # the extension's own calls
            allowed = self._ext_authed() if ext_post else self._authed()
            if not self._local() or not allowed:
                return self._send(403, {"error": "forbidden"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    if length <= 8 * MAX_BODY:
                        self.rfile.read(length)   # drain it so the sender gets this reply, not a reset
                    return self._send(413, {"error": "that is too big (2 MB at most)"})
                body = json.loads(self.rfile.read(length) or b"{}")
                if self.path == "/api/config/reset_bot":   # put the Advanced bot settings back to the base model
                    from .config import Config as _C
                    base, cur = asdict(_C()), asdict(monitor.cfg)
                    if body.get("undo"):
                        prev = getattr(monitor, "_reset_prev", None)
                        if not prev:
                            return self._send(400, {"error": "nothing to undo"})
                        monitor.apply_settings(prev); monitor._reset_prev = None
                        return self._send(200, {"restored": sorted(prev)})
                    changed = {k: cur[k] for k in BOT_KEYS if k in cur and cur[k] != base.get(k)}
                    if changed:
                        monitor._reset_prev = changed
                        monitor.apply_settings({k: base[k] for k in changed})
                    return self._send(200, {"reset": sorted(changed)})
                if self.path == "/api/open":   # open a link in the user's default browser (the app window blocks popups)
                    url = str(body.get("url") or "")
                    if not (url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost")) \
                            or len(url) > 2000 or any(c in url for c in "\r\n\x00 "):
                        return self._send(400, {"error": "only web links can be opened"})
                    import webbrowser
                    return self._send(200, {"opened": bool(webbrowser.open(url))})
                if self.path == "/api/ext/dismiss":
                    extension.dismiss(store, body.get("mint"))
                elif self.path == "/api/ext/sold":
                    extension.sold(store, body.get("mint"))
                elif self.path == "/api/ext/open":   # the app's Open buttons (app token): queued for the extension
                    mint = extension._mint(body.get("mint"))
                    url = extension.open_url(monitor, mint)
                    live = time.time() - (pairing.get("seen") or 0) < extension.LIVE_S
                    if live:
                        store.queue_open(mint, url)
                    return self._send(200, {"queued": live, "url": url})   # not live: the app opens the link itself
                elif self.path == "/api/ext/open/ack":
                    store.ack_opens(body.get("ids") or [])
                elif self.path == "/api/ext/pairing/reset":
                    pairing["token"] = extension.pairing_token(monitor.data_dir, reset=True)
                    return self._send(200, {"token": pairing["token"]})
                elif self.path == "/api/wallet/link":
                    if not walletlink.is_local(self.client_address[0]):
                        return self._send(403, {"error": "forbidden"})
                    try:
                        kind = walletlink.check_kind(body.get("kind"))
                    except ValueError as e:
                        return self._send(400, {"error": str(e)})
                    address = walletlink.verify_link(body.get("address", ""), body.get("signature", ""),
                                                     body.get("nonce", ""), links)
                    # Only the PUBLIC address and its kind are stored; the signature proved ownership and is dropped.
                    # One linked wallet at a time: this replaces any Phantom or Jupiter link.
                    monitor.apply_settings({"wallets": walletlink.only_linked(address), "wallet_kind": kind})
                    return self._send(200, {"address": address, "kind": kind, "wallets": monitor.cfg.wallets})
                elif self.path == "/api/wallet/unlink":
                    address = str(body.get("address", "")).strip()
                    rest = walletlink.remove_address(monitor.cfg.wallets, address)
                    monitor.apply_settings({"wallets": rest, "wallet_kind": monitor.cfg.wallet_kind if rest else ""})
                elif self.path == "/api/sounds":
                    data = body.get("data") or body.get("data_b64") or ""
                    return self._send(200, extension.save_sound(monitor.data_dir, body.get("slot"), body.get("name"), data))
                elif self.path == "/api/watch":
                    address = str(body.get("address", "")).strip()
                    if not 32 <= len(address) <= 44:
                        raise ValueError("that does not look like a contract address")
                    monitor.commands.put(("watch", {"address": address}))
                elif self.path == "/api/journal/save":
                    return self._send(200, {"id": monitor.journal.save(body)})
                elif self.path == "/api/suggestion":
                    rows = monitor.tracker.db.execute("SELECT * FROM callouts").fetchall()
                    tip = next((t for t in diagnostics.suggest(monitor.cfg, rows, monitor.paper.report())
                                if t["id"] == body.get("id")), None)
                    if tip is None:
                        raise ValueError("that suggestion no longer applies")
                    if body.get("action") == "apply":
                        monitor.apply_settings(tip["change"])
                        logging.getLogger("callout.suggestions").info("applied: %s", tip["title"])
                    monitor.apply_settings({"dismissed_suggestions": [*monitor.cfg.dismissed_suggestions, tip["id"]]})
                elif self.path == "/api/report/save":
                    return self._send(200, {"path": str(diagnostics.save_report(monitor))})
                elif self.path == "/api/update/check":
                    monitor.check_updates()
                    return self._send(200, {"started": True})
                elif self.path == "/api/update/install":
                    return self._send(200, {"installing": monitor.updates.install()})
                elif self.path == "/api/autotune/run":
                    return self._send(200, {"started": monitor.start_autotune()})
                elif self.path == "/api/autotune/undo":
                    return self._send(200, {"undone": monitor.undo_autotune()})
                elif self.path == "/api/paper/reset":
                    monitor.paper.reset(float(body.get("start_usd") or monitor.cfg.paper_start_usd))
                elif self.path == "/api/pnl/flow":
                    return self._send(200, {"id": monitor.book.add_flow(body["amount_usd"], body.get("note", ""))})
                elif self.path == "/api/pnl/flow/status":
                    monitor.book.set_flow(int(body["id"]), str(body["status"]))
                elif self.path == "/api/journal/delete":
                    monitor.journal.delete(int(body["id"]))
                elif self.path == "/api/journal/take":
                    return self._send(200, {"id": monitor.journal.take(int(body["signal_id"]), monitor.cfg.round_trip_cost_pct)})
                elif self.path == "/api/config":
                    if monitor.night.on and body.get("mode") == "real":
                        raise ValueError("Overnight mode is paper only. Turn it off first to trade in Real.")
                    if "overnight_wake" in body:
                        body["overnight_wake"] = overnight.check_wake(str(body["overnight_wake"]))
                    copy.deepcopy(monitor.cfg).apply(body)  # validate first: a bad value changes nothing
                    monitor.apply_settings(body)
                elif self.path == "/api/overnight":
                    if body.get("on"):
                        wake = overnight.check_wake(str(body.get("wake") or monitor.cfg.overnight_wake))
                        mute = body.get("mute")
                        return self._send(200, monitor.night_start(wake, None if mute is None else bool(mute)))
                    return self._send(200, monitor.night_stop())
                else:
                    return self._send(404, {"error": "not found"})
            except (ValueError, TypeError, AttributeError, KeyError) as exc:
                return self._send(400, {"error": str(exc)})
            except Exception:
                logging.getLogger("callout.server").exception("request %s failed", self.path)
                return self._send(500, {"error": "something went wrong - it is in the log"})
            self._send(200, {"ok": True})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.token = token
    return server
