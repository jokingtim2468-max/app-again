"""Main window: stretched-resolution settings, monitor settings, when-to-apply, logs, updates."""
import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk

from .. import BUILD_BRANCH, __version__, logsys, updater
from . import theme as t

log = logging.getLogger("stretchres.ui")

PRESETS = [
    ("1440x1080", "4:3  1440x1080"),
    ("1280x960", "4:3  1280x960"),
    ("1024x768", "4:3  1024x768"),
    ("1280x1024", "5:4  1280x1024"),
    ("1680x1050", "16:10  1680x1050"),
    ("custom", "Custom"),
]


class MainWindow:
    def __init__(self, root, engine, cfg, log_path, update_info=None, on_quit=None):
        self.root, self.engine, self.cfg, self.log_path = root, engine, cfg, log_path
        self.on_quit = on_quit
        self._dirty = True
        self._logq = queue.Queue()
        self.update_info = update_info

        root.title(f"StretchRes {__version__}")
        root.configure(bg=t.BG)
        root.minsize(620, 600)
        root.geometry("660x820")

        self._build()
        self._load_cfg_into_ui()
        logsys.memory.listeners.append(lambda lvl, line: self._logq.put((lvl, line)))
        for lvl, line in list(logsys.memory.lines):
            self._logq.put((lvl, line))
        if update_info:
            self._show_update(update_info)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self._poll()

    # ------------------------------------------------------------------ layout
    def _build(self):
        r = self.root
        head = tk.Frame(r, bg=t.BG)
        head.pack(fill="x", padx=18, pady=(16, 8))
        cv = tk.Canvas(head, width=44, height=44, bg=t.BG, highlightthickness=0)
        cv.pack(side="left")
        t.draw_logo(cv, 22, 22, 42)
        tbox = tk.Frame(head, bg=t.BG)
        tbox.pack(side="left", padx=12)
        tk.Label(tbox, text="StretchRes", font=t.F_TITLE, bg=t.BG, fg=t.TEXT).pack(anchor="w")
        self.focus_lbl = tk.Label(tbox, text="", font=t.F_SMALL, bg=t.BG, fg=t.MUTED)
        self.focus_lbl.pack(anchor="w")
        self.pill = tk.Label(head, text="", font=(t.MONO, 10, "bold"), padx=12, pady=5)
        self.pill.pack(side="right")

        self.update_bar = tk.Frame(r, bg=t.AMBER)

        body = tk.Frame(r, bg=t.BG)
        body.pack(fill="both", expand=True, padx=18)
        self.body = body

        # --- Stretched resolution
        c, b = t.card(body, "Stretched resolution")
        c.pack(fill="x", pady=6)
        grid = tk.Frame(b, bg=t.PANEL)
        grid.pack(fill="x")
        self.preset_btns = {}
        for i, (key, label) in enumerate(PRESETS):
            btn = tk.Label(grid, text=label, font=(t.UI, 9, "bold"), padx=8, pady=6, cursor="hand2")
            btn.grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
            btn.bind("<Button-1>", lambda e, k=key: self._pick_preset(k))
            self.preset_btns[key] = btn
        for col in range(3):
            grid.columnconfigure(col, weight=1)

        row = tk.Frame(b, bg=t.PANEL)
        row.pack(fill="x", pady=(10, 0))
        tk.Label(row, text="Width", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left")
        self.w_ent = t.entry(row, 6)
        self.w_ent.pack(side="left", padx=(6, 4))
        tk.Label(row, text="x", font=t.F_MONO, bg=t.PANEL, fg=t.MUTED).pack(side="left")
        tk.Label(row, text="Height", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left", padx=(4, 0))
        self.h_ent = t.entry(row, 6)
        self.h_ent.pack(side="left", padx=6)
        tk.Label(row, text="Hz", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left", padx=(10, 0))
        self.hz_ent = t.entry(row, 4)
        self.hz_ent.pack(side="left", padx=6)
        tk.Label(row, text="0 = keep", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left")
        for e in (self.w_ent, self.h_ent, self.hz_ent):
            e.bind("<FocusOut>", lambda ev: self._save_res())
            e.bind("<Return>", lambda ev: self._save_res())

        row2 = tk.Frame(b, bg=t.PANEL)
        row2.pack(fill="x", pady=(10, 0))
        tk.Label(row2, text="Scaling", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left", padx=(0, 8))
        self.scale_seg = t.Segmented(row2, [("stretch", "Stretch (fill screen)"), ("aspect", "Keep aspect"),
                                            ("center", "Center")], self.cfg.scaling, self._set_scaling)
        self.scale_seg.pack(side="left")
        note = "Stretch fills the whole screen, so the game is not shrunk or boxed in."
        if self.engine.backend.note:
            note += "\n" + self.engine.backend.note
        tk.Label(b, text=note, font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED, justify="left",
                 wraplength=580).pack(anchor="w", pady=(8, 0))

        # --- Monitors
        c, b = t.card(body, "Monitors")
        c.pack(fill="x", pady=6)
        self.mon_box = tk.Frame(b, bg=t.PANEL)
        self.mon_box.pack(fill="x")
        mrow = tk.Frame(b, bg=t.PANEL)
        mrow.pack(fill="x", pady=(8, 0))
        tk.Label(mrow, text="Tick one, the other, or both. Nothing ticked = primary monitor.",
                 font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left")
        t.Button(mrow, "Refresh", self._refresh_monitors).pack(side="right")

        # --- When to apply
        c, b = t.card(body, "When to apply")
        c.pack(fill="x", pady=6)
        self.mode_seg = t.Segmented(b, [("auto", "Only while the game is focused"), ("manual", "Always (manual)")],
                                    self.cfg.mode, self._set_mode)
        self.mode_seg.pack(anchor="w")
        grow = tk.Frame(b, bg=t.PANEL)
        grow.pack(fill="x", pady=(10, 0))
        tk.Label(grow, text="Game program", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED).pack(side="left")
        self.game_ent = t.entry(grow, 28)
        self.game_ent.pack(side="left", padx=8)
        self.game_ent.bind("<FocusOut>", lambda e: self._save_game())
        self.game_ent.bind("<Return>", lambda e: self._save_game())
        t.Button(grow, "Pick running...", self._pick_program).pack(side="left")
        tk.Label(b, text="Part of the .exe name, comma separated. Alt-tab out and it switches back after "
                         f"{self.cfg.revert_delay_ms / 1000:.1f}s.", font=t.F_SMALL, bg=t.PANEL, fg=t.MUTED,
                 wraplength=580, justify="left").pack(anchor="w", pady=(6, 0))

        # --- Actions
        act = tk.Frame(body, bg=t.BG)
        act.pack(fill="x", pady=(8, 4))
        self.apply_btn = t.Button(act, "Apply now", self._apply, style="primary")
        self.apply_btn.pack(side="left")
        self.revert_btn = t.Button(act, "Revert", self._revert, style="danger")
        self.revert_btn.pack(side="left", padx=8)
        hk = "Ctrl+Alt+F9 toggle  |  Ctrl+Alt+F10 revert" if sys.platform == "win32" else ""
        tk.Label(act, text=hk, font=t.F_SMALL, bg=t.BG, fg=t.MUTED).pack(side="right")
        self.err_lbl = tk.Label(body, text="", font=t.F_SMALL, bg=t.BG, fg=t.RED, wraplength=600, justify="left")
        self.err_lbl.pack(anchor="w")

        # --- Logs
        c, b = t.card(body, "Log")
        c.pack(fill="both", expand=True, pady=(6, 4))
        lrow = tk.Frame(b, bg=t.PANEL)
        lrow.pack(side="bottom", fill="x", pady=(6, 0))
        self.log_txt = tk.Text(b, height=5, bg=t.BG, fg=t.MUTED, font=(t.MONO, 9), relief="flat",
                               highlightthickness=0, wrap="none", state="disabled")
        self.log_txt.pack(fill="both", expand=True)
        for tag, col in (("WARNING", t.AMBER), ("ERROR", t.RED), ("CRITICAL", t.RED), ("INFO", t.MUTED)):
            self.log_txt.tag_config(tag, foreground=col)
        t.Button(lrow, "Open log folder", self._open_logs).pack(side="left")
        t.Button(lrow, "Check for updates", self._check_updates).pack(side="left", padx=8)
        br = self._branch()
        br = br if len(br) <= 14 else br[:13] + "…"
        tk.Label(lrow, text=f"v{__version__}  |  {br}", font=t.F_SMALL,
                 bg=t.PANEL, fg=t.MUTED).pack(side="right")

    # ------------------------------------------------------------------ config <-> ui
    def _branch(self):
        return self.cfg.update_branch or BUILD_BRANCH

    def _load_cfg_into_ui(self):
        for ent, val in ((self.w_ent, self.cfg.width), (self.h_ent, self.cfg.height), (self.hz_ent, self.cfg.refresh)):
            ent.delete(0, "end")
            ent.insert(0, str(val))
        self.game_ent.delete(0, "end")
        self.game_ent.insert(0, ", ".join(self.cfg.game_exes))
        self._paint_presets()
        self._render_monitors()

    def _paint_presets(self):
        cur = f"{self.cfg.width}x{self.cfg.height}"
        active = cur if any(k == cur for k, _ in PRESETS) else "custom"
        for k, b in self.preset_btns.items():
            on = k == active
            b.config(bg=t.CYAN if on else t.PANEL_2, fg=t.BG if on else t.TEXT)

    def _pick_preset(self, key):
        if key == "custom":
            self.w_ent.focus_set()
            self.w_ent.select_range(0, "end")
            return
        w, h = key.split("x")
        self.w_ent.delete(0, "end"); self.w_ent.insert(0, w)
        self.h_ent.delete(0, "end"); self.h_ent.insert(0, h)
        self._save_res()

    def _save_res(self):
        try:
            w, h = int(self.w_ent.get()), int(self.h_ent.get())
            hz = int(self.hz_ent.get() or 0)
            if not (320 <= w <= 16384 and 200 <= h <= 16384 and 0 <= hz <= 1000):
                raise ValueError
        except ValueError:
            self.err_lbl.config(text="Width/height/Hz must be whole numbers (e.g. 1440 x 1080, 0 Hz).")
            return
        changed = (w, h, hz) != (self.cfg.width, self.cfg.height, self.cfg.refresh)
        self.cfg.width, self.cfg.height, self.cfg.refresh = w, h, hz
        self.cfg.save()
        self._paint_presets()
        self.err_lbl.config(text="")
        if changed:
            log.info("Stretched resolution set to %dx%d%s", w, h, f" @ {hz} Hz" if hz else "")
            self._reapply_if_active()

    def _set_scaling(self, key):
        self.cfg.scaling = key
        self.cfg.save()
        log.info("Scaling set to %s", key)
        self._reapply_if_active()

    def _set_mode(self, key):
        self.cfg.mode = key
        self.cfg.save()
        log.info("Mode set to %s", key)
        if key == "manual" and self.engine.is_applied:
            pass  # keep what's on screen; user decides
        self._dirty = True

    def _save_game(self):
        names = [n.strip() for n in self.game_ent.get().split(",") if n.strip()]
        if names != self.cfg.game_exes:
            self.cfg.game_exes = names
            self.cfg.save()
            log.info("Game programs: %s", ", ".join(names) or "(none)")

    def _reapply_if_active(self):
        if self.engine.is_applied:
            threading.Thread(target=lambda: (self.engine.revert(), self.engine.apply()), daemon=True).start()

    # ------------------------------------------------------------------ monitors
    def _render_monitors(self):
        for w in self.mon_box.winfo_children():
            w.destroy()
        if not self.engine.monitors:
            tk.Label(self.mon_box, text="No monitors found. " + (self.engine.backend.note or ""),
                     font=t.F_BODY, bg=t.PANEL, fg=t.AMBER, wraplength=580, justify="left").pack(anchor="w")
            return
        chosen = set(self.cfg.monitors)
        for m in self.engine.monitors:
            row = tk.Frame(self.mon_box, bg=t.PANEL)
            row.pack(fill="x", pady=2)
            t.Check(row, m.label, m.id in chosen, lambda v, mid=m.id: self._toggle_monitor(mid, v)).pack(side="left")
            tk.Label(row, text=f"now {m.current}   saved {m.native}", font=(t.MONO, 9),
                     bg=t.PANEL, fg=t.MUTED).pack(side="right")

    def _toggle_monitor(self, mid, on):
        ids = [i for i in self.cfg.monitors if i != mid]
        if on:
            ids.append(mid)
        self.cfg.monitors = ids
        self.cfg.save()
        log.info("Monitors selected: %s", ", ".join(ids) or "(primary)")

    def _refresh_monitors(self):
        self.engine.refresh_monitors()
        self._render_monitors()

    # ------------------------------------------------------------------ actions
    def _apply(self):
        self._save_res()
        if self.cfg.mode == "auto":
            log.info("Manual apply while in Auto mode: it will revert when the game is not focused.")
        threading.Thread(target=self.engine.apply, daemon=True).start()

    def _revert(self):
        threading.Thread(target=self.engine.revert, daemon=True).start()

    def _pick_program(self):
        from .. import focus
        top = tk.Toplevel(self.root)
        top.title("Pick the game")
        top.configure(bg=t.BG)
        top.geometry("420x420")
        tk.Label(top, text="Start the game first, then pick it here.", font=t.F_BODY, bg=t.BG,
                 fg=t.MUTED).pack(anchor="w", padx=12, pady=(12, 6))
        lb = tk.Listbox(top, bg=t.PANEL, fg=t.TEXT, selectbackground=t.CYAN, selectforeground=t.BG,
                        font=t.F_MONO, relief="flat", highlightthickness=0)
        lb.pack(fill="both", expand=True, padx=12)
        progs = focus.window_programs()
        for exe, title in progs:
            lb.insert("end", f"{exe}   {title[:30]}" if title else exe)

        def choose():
            sel = lb.curselection()
            if not sel:
                return
            exe = progs[sel[0]][0]
            name = os.path.splitext(exe)[0]
            self.game_ent.delete(0, "end")
            self.game_ent.insert(0, name)
            self._save_game()
            top.destroy()

        lb.bind("<Double-Button-1>", lambda e: choose())
        t.Button(top, "Use this program", choose, style="primary").pack(pady=10)

    def _open_logs(self):
        folder = os.path.dirname(self.log_path)
        try:
            if sys.platform == "win32":
                os.startfile(folder)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as e:
            log.error("Could not open %s: %s", folder, e)

    # ------------------------------------------------------------------ updates
    def _check_updates(self):
        def work():
            info = updater.check(self.cfg.update_branch)
            self.root.after(0, lambda: self._show_update(info) if info else log.info("You are on the latest version."))
        threading.Thread(target=work, daemon=True).start()

    def _show_update(self, info):
        for w in self.update_bar.winfo_children():
            w.destroy()
        tk.Label(self.update_bar, text=f"Update available: v{info['version']}", font=t.F_H2,
                 bg=t.AMBER, fg=t.BG).pack(side="left", padx=12, pady=6)
        self.upd_btn = t.Button(self.update_bar, "Install update", lambda: self._install_update(info), style="ghost")
        self.upd_btn.pack(side="right", padx=8, pady=4)
        self.update_bar.pack(fill="x", padx=18, pady=(0, 6), before=self.body)

    def _install_update(self, info):
        self.upd_btn.set_enabled(False)

        def work():
            try:
                path = updater.download(info, lambda f: self.root.after(0, lambda: self.upd_btn.config(
                    text=f"Downloading {int(f * 100)}%")))
                if updater.install(path):
                    self.root.after(0, self.quit)
                else:
                    self.root.after(0, lambda: self.upd_btn.config(text="Downloaded (see log)"))
            except Exception as e:
                log.error("Update failed: %s", e)
                self.root.after(0, lambda: (self.upd_btn.set_enabled(True), self.upd_btn.config(text="Retry update")))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ live refresh
    def mark_dirty(self):
        self._dirty = True

    def _poll(self):
        while True:
            try:
                lvl, line = self._logq.get_nowait()
            except queue.Empty:
                break
            tag = logging.getLevelName(lvl)
            self.log_txt.config(state="normal")
            self.log_txt.insert("end", line + "\n", tag)
            if int(self.log_txt.index("end-1c").split(".")[0]) > 500:
                self.log_txt.delete("1.0", "100.0")
            self.log_txt.see("end")
            self.log_txt.config(state="disabled")
        if self._dirty:
            self._dirty = False
            e = self.engine
            if e.is_applied:
                self.pill.config(text=f"STRETCHED {self.cfg.width}x{self.cfg.height}", bg=t.EMERALD, fg=t.BG)
            else:
                self.pill.config(text="NORMAL", bg=t.PANEL_2, fg=t.MUTED)
            game = "game focused" if e.game_focused else "game not focused"
            mode = "Auto" if self.cfg.mode == "auto" else "Manual"
            self.focus_lbl.config(text=f"{mode} mode  |  focused: {e.focused_exe or '-'}  ({game})")
            self.apply_btn.set_enabled(not e.is_applied)
            self.revert_btn.set_enabled(e.is_applied)
            self.err_lbl.config(text=e.last_error)
        self.root.after(200, self._poll)

    def quit(self):
        if self.on_quit:
            self.on_quit()
        self.root.destroy()
