"""Colors, fonts, the faceted logo and custom widgets (4 states: default, hover, pressed, disabled)."""
import sys
import tkinter as tk

BG = "#0E1116"
PANEL = "#161B22"
PANEL_2 = "#1C232D"
EDGE = "#2A313C"
TEXT = "#E6EDF3"
MUTED = "#8B949E"
CYAN = "#22D3EE"
CYAN_DARK = "#0891B2"
EMERALD = "#34D399"
AMBER = "#F59E0B"
RED = "#F87171"
DISABLED = "#3B4350"

if sys.platform == "win32":
    UI, MONO = "Segoe UI", "Consolas"
elif sys.platform == "darwin":
    UI, MONO = "Helvetica Neue", "Menlo"
else:
    UI, MONO = "DejaVu Sans", "DejaVu Sans Mono"

F_TITLE = (UI, 18, "bold")
F_H2 = (UI, 11, "bold")
F_BODY = (UI, 10)
F_SMALL = (UI, 9)
F_MONO = (MONO, 10)
F_MONO_BIG = (MONO, 16, "bold")


def chamfer(x0, y0, x1, y1, c):
    """Rectangle with cut corners (no curves) as a polygon point list."""
    return [x0 + c, y0, x1 - c, y0, x1, y0 + c, x1, y1 - c, x1 - c, y1, x0 + c, y1, x0, y1 - c, x0, y0 + c]


def draw_logo(cv, cx, cy, size):
    """Faceted tile with a double-headed stretch arrow. Polygons only."""
    s = size / 2
    cv.create_polygon(chamfer(cx - s, cy - s, cx + s, cy + s, s * 0.32), fill=PANEL, outline="")
    i = s * 0.88
    cv.create_polygon(chamfer(cx - i, cy - i, cx + i, cy + i, i * 0.32), fill="", outline=EMERALD, width=2)
    ah, aw, sh = s * 0.42, s * 0.36, s * 0.12   # arrow head half-height, head length, shaft half-height
    left, right = cx - s * 0.68, cx + s * 0.68
    # Shaft: top facet light, bottom facet dark
    cv.create_polygon(left + aw, cy - sh, right - aw, cy - sh, right - aw, cy, left + aw, cy, fill=CYAN, outline="")
    cv.create_polygon(left + aw, cy, right - aw, cy, right - aw, cy + sh, left + aw, cy + sh, fill=CYAN_DARK, outline="")
    for tip, base in ((left, left + aw), (right, right - aw)):
        cv.create_polygon(tip, cy, base, cy - ah, base, cy, fill=CYAN, outline="")
        cv.create_polygon(tip, cy, base, cy, base, cy + ah, fill=CYAN_DARK, outline="")


class Button(tk.Label):
    """Flat button with hover / pressed / disabled states."""

    STYLES = {
        "primary": (CYAN, "#5EEAF7", CYAN_DARK, BG),
        "danger": (RED, "#FCA5A5", "#DC2626", BG),
        "ghost": (PANEL_2, EDGE, BG, TEXT),
    }

    def __init__(self, master, text, command=None, style="ghost", width=None, **kw):
        self.normal, self.hover, self.pressed, self.fg = self.STYLES[style]
        super().__init__(master, text=text, bg=self.normal, fg=self.fg, font=(UI, 10, "bold"),
                         padx=14, pady=7, cursor="hand2", width=width, **kw)
        self.command = command
        self.enabled = True
        self.bind("<Enter>", lambda e: self.enabled and self.config(bg=self.hover))
        self.bind("<Leave>", lambda e: self.enabled and self.config(bg=self.normal))
        self.bind("<ButtonPress-1>", lambda e: self.enabled and self.config(bg=self.pressed))
        self.bind("<ButtonRelease-1>", self._release)

    def _release(self, e):
        if not self.enabled:
            return
        inside = 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()
        self.config(bg=self.hover if inside else self.normal)
        if inside and self.command:
            self.command()

    def set_enabled(self, on):
        self.enabled = on
        self.config(bg=self.normal if on else DISABLED, fg=self.fg if on else MUTED,
                    cursor="hand2" if on else "arrow")


class Segmented(tk.Frame):
    """Row of mutually exclusive options."""

    def __init__(self, master, options, value, command=None):
        super().__init__(master, bg=EDGE, padx=1, pady=1)
        self.value, self.command, self.btns = value, command, {}
        for key, label in options:
            b = tk.Label(self, text=label, font=(UI, 9, "bold"), padx=12, pady=5, cursor="hand2")
            b.pack(side="left", padx=(0, 1))
            b.bind("<Button-1>", lambda e, k=key: self.set(k, notify=True))
            b.bind("<Enter>", lambda e, k=key: k != self.value and self.btns[k].config(bg=EDGE))
            b.bind("<Leave>", lambda e: self._paint())
            self.btns[key] = b
        self._paint()

    def set(self, key, notify=False):
        self.value = key
        self._paint()
        if notify and self.command:
            self.command(key)

    def _paint(self):
        for k, b in self.btns.items():
            on = k == self.value
            b.config(bg=CYAN if on else PANEL_2, fg=BG if on else TEXT)


class Check(tk.Label):
    """Square checkbox drawn with text glyphs."""

    def __init__(self, master, text, value=False, command=None, bg=PANEL):
        super().__init__(master, font=F_BODY, bg=bg, fg=TEXT, cursor="hand2", anchor="w")
        self.text, self.value, self.command = text, value, command
        self.bind("<Button-1>", lambda e: self.toggle())
        self.bind("<Enter>", lambda e: self.config(fg=CYAN))
        self.bind("<Leave>", lambda e: self.config(fg=TEXT))
        self._paint()

    def toggle(self):
        self.value = not self.value
        self._paint()
        if self.command:
            self.command(self.value)

    def _paint(self):
        self.config(text=("▣  " if self.value else "□  ") + self.text)


def entry(master, width=8, **kw):
    return tk.Entry(master, width=width, bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat",
                    font=F_MONO, highlightthickness=1, highlightbackground=EDGE, highlightcolor=CYAN, **kw)


def card(master, title):
    outer = tk.Frame(master, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
    tk.Label(outer, text=title.upper(), font=(UI, 9, "bold"), bg=PANEL, fg=MUTED).pack(anchor="w", padx=14, pady=(10, 4))
    body = tk.Frame(outer, bg=PANEL)
    body.pack(fill="both", expand=True, padx=14, pady=(0, 12))
    return outer, body
