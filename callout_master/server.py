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

from . import diagnostics, morning, overnight
from .helptext import HELP
from .monitor import Monitor
from .ui import PAGE


def make_server(monitor: Monitor, port: int) -> ThreadingHTTPServer:
    token = secrets.token_hex(16)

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

        def do_GET(self):
            if not self._local():
                return self._send(403, {"error": "forbidden"})
            if self.path == "/":
                return self._send(200, PAGE.replace("__TOKEN__", token), "text/html")
            if self.path == "/api/state":
                return self._send(200, {**monitor.state, "overnight": monitor.night.view(monitor.cfg)})
            if self.path == "/api/help":          # the "?" texts (helptext.py); no secrets in them
                return self._send(200, HELP)
            if self.path == "/api/overnight" and self._authed():
                return self._send(200, monitor.night.view(monitor.cfg))
            if self.path == "/api/config" and self._authed():
                return self._send(200, asdict(monitor.cfg))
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
            if not self._local() or not self._authed():
                return self._send(403, {"error": "forbidden"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path == "/api/watch":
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
