"""
app.py — Main orchestrator.

Ties together:
  - ConfigManager   (config_manager.py)  — JSON profile system
  - VisionEngine    (vision.py)          — screen capture + detection loop
  - InputEngine     (input_exec.py)      — cursor control from tracking vectors
  - WebSocket bridge                     — real-time link to menu.html overlay

Launch:
    python app.py              # starts backend + opens menu at http://localhost:8765
    python app.py --no-vision  # UI-only mode (skip capture loop)
"""

import argparse
import asyncio
import json
import logging
import signal
import sys
import threading
import webbrowser
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import websockets

from config_manager import ConfigManager
from vision import VisionEngine
from input_exec import InputEngine
from color_detector import ColorDetector
from ml_detector import MLDetector

# ---------------------------------------------------------------- logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-14s  %(levelname)-5s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("app")

# ---------------------------------------------------------------- globals
ROOT = Path(__file__).parent
config = ConfigManager(ROOT / "config.json")

WS_PORT = 8767
HTTP_PORT = 8765


def _build_detector():
    """MLDetector when its model loads; ColorDetector if it cannot."""
    ml = MLDetector()
    try:
        ml.load()
        return ml
    except Exception as e:
        logger.warning("MLDetector unavailable (%s) — falling back to ColorDetector", e)
        return ColorDetector()


# ============================================================ WebSocket API
# Every message is JSON: { "type": "<cmd>", ... }
# Menu → Backend commands:
#   get_state           → returns full config snapshot
#   set_field           → { key, value } on active profile
#   switch_profile      → { name }
#   create_profile      → { name }
#   delete_profile      → { name }
#   reset_profile       → resets active profile
#   get_stats           → returns fps / frame time
# Backend → Menu pushes:
#   state_update        → full snapshot after any mutation
#   stats               → periodic fps / frame_time

connected_clients: set = set()
vision: VisionEngine | None = None
input_eng: InputEngine | None = None


def _active() -> dict:
    return config.active_profile


async def _broadcast(msg: dict):
    payload = json.dumps(msg)
    for ws in list(connected_clients):
        try:
            await ws.send(payload)
        except websockets.ConnectionClosed:
            connected_clients.discard(ws)


async def _handle(ws):
    connected_clients.add(ws)
    logger.info("Menu connected (%d clients)", len(connected_clients))
    try:
        # Send initial state
        await ws.send(json.dumps({"type": "state_update", "data": config.get_full_state()}))

        async for raw in ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            cmd = msg.get("type", "")

            if cmd == "get_state":
                await ws.send(json.dumps({"type": "state_update", "data": config.get_full_state()}))

            elif cmd == "set_field":
                key = msg.get("key")
                val = msg.get("value")
                if key is not None:
                    config.set(key, val)
                    await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "switch_profile":
                config.switch_profile(msg.get("name", "default"))
                await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "create_profile":
                config.create_profile(msg.get("name", "new"))
                await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "delete_profile":
                config.delete_profile(msg.get("name", ""))
                await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "reset_profile":
                config.reset_profile()
                await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "load_config":
                config.reload()
                await _broadcast({"type": "state_update", "data": config.get_full_state()})

            elif cmd == "debug_capture":
                if vision:
                    result = vision.latest_result
                    frame = None
                    # Grab a fresh frame with detections annotated
                    try:
                        import mss as _mss
                        from color_detector import debug_frame
                        with _mss.mss() as sct:
                            monitor = sct.monitors[0]
                            cfg = config.active_profile
                            fov = int(cfg.get("fov_radius", 320))
                            half = fov // 2
                            cx, cy = monitor["width"] // 2, monitor["height"] // 2
                            left = max(cx - half, 0)
                            top_ = max(cy - half, 0)
                            right = min(cx + half, monitor["width"])
                            bottom = min(cy + half, monitor["height"])
                            region = {"left": left, "top": top_, "width": right - left, "height": bottom - top_}
                            shot = sct.grab(region)
                            import numpy as _np
                            frame_bgra = _np.asarray(shot)
                            abs_region = (left, top_, right - left, bottom - top_)
                            import os, time as _time
                            debug_dir = os.path.join(os.path.expanduser("~"), "Desktop", "NeverMiss_Logs")
                            os.makedirs(debug_dir, exist_ok=True)
                            out_path = os.path.join(debug_dir, f"debug_{int(_time.time())}.png")
                            debug_frame(frame_bgra, result.detections, abs_region, out_path)
                            await ws.send(json.dumps({"type": "debug_saved", "path": out_path, "detections": len(result.detections)}))
                    except Exception as e:
                        await ws.send(json.dumps({"type": "debug_error", "error": str(e)}))
                else:
                    await ws.send(json.dumps({"type": "debug_error", "error": "Vision engine not running (--no-vision?)"}))

            elif cmd == "get_stats":
                fps = vision.fps if vision else 0.0
                ft = vision.latest_result.frame_time_ms if vision else 0.0
                await ws.send(json.dumps({
                    "type": "stats",
                    "fps": round(fps, 1),
                    "frame_time_ms": round(ft, 2),
                }))

    except websockets.ConnectionClosed:
        pass
    finally:
        connected_clients.discard(ws)
        logger.info("Menu disconnected (%d clients)", len(connected_clients))


# -------------------------------------------------------- stats broadcaster
async def _stats_loop():
    """Push stats to all clients every 500 ms."""
    while True:
        await asyncio.sleep(0.5)
        if connected_clients and vision:
            await _broadcast({
                "type": "stats",
                "fps": round(vision.fps, 1),
                "frame_time_ms": round(vision.latest_result.frame_time_ms, 2),
            })


# ---------------------------------------------------------- HTTP file server
class MenuHandler(SimpleHTTPRequestHandler):
    """Serve menu/ directory on HTTP_PORT."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "menu"), **kwargs)

    def log_message(self, fmt, *args):
        pass  # silence per-request logs


def _run_http():
    srv = HTTPServer(("127.0.0.1", HTTP_PORT), MenuHandler)
    logger.info("Menu UI  →  http://127.0.0.1:%d/menu.html", HTTP_PORT)
    srv.serve_forever()


# ================================================================= main
async def _main(args):
    global vision, input_eng

    # HTTP server for the menu overlay
    http_thread = threading.Thread(target=_run_http, daemon=True)
    http_thread.start()

    # Vision + Input engines
    if not args.no_vision:
        detector = _build_detector()
        vision = VisionEngine(config_getter=_active, detector=detector)
        input_eng = InputEngine(vision_engine=vision, config_getter=_active)
        try:
            vision.start()
            input_eng.start()
        except Exception as e:
            logger.warning("Vision start skipped: %s", e)
            vision = None
            input_eng = None

    # WebSocket server
    logger.info("WebSocket  →  ws://127.0.0.1:%d", WS_PORT)
    async with websockets.serve(_handle, "127.0.0.1", WS_PORT):
        # Open menu in default browser
        webbrowser.open(f"http://127.0.0.1:{HTTP_PORT}/menu.html")
        logger.info("Backend running.  Press Ctrl+C to exit.")
        await _stats_loop()   # runs forever


def main():
    parser = argparse.ArgumentParser(description="NeverMiss Backend")
    parser.add_argument("--no-vision", action="store_true", help="Skip vision capture (UI-only mode)")
    args = parser.parse_args()

    try:
        asyncio.run(_main(args))
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        if vision:
            vision.stop()
        if input_eng:
            input_eng.stop()


if __name__ == "__main__":
    main()
