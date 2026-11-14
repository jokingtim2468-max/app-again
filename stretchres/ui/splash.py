"""Loading screen: logo in the middle, progress bar under it, status text."""
import tkinter as tk

from . import theme as t

W, H = 460, 300


class Splash:
    def __init__(self, root, version):
        self.root = root
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.configure(bg=t.BG)
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        cv = tk.Canvas(self.win, width=W, height=H, bg=t.BG, highlightthickness=0)
        cv.pack()
        cv.create_polygon(t.chamfer(1, 1, W - 2, H - 2, 14), fill="", outline=t.EDGE)
        t.draw_logo(cv, W / 2, 105, 110)
        cv.create_text(W / 2, 182, text="StretchRes", font=t.F_TITLE, fill=t.TEXT)
        # progress bar track
        self.bx0, self.bx1, self.by0, self.by1 = 60, W - 60, 215, 227
        cv.create_polygon(t.chamfer(self.bx0, self.by0, self.bx1, self.by1, 4), fill=t.PANEL_2, outline=t.EDGE)
        self.bar = cv.create_polygon(self._bar_pts(0), fill=t.CYAN, outline="")
        self.status = cv.create_text(W / 2, 250, text="Starting...", font=t.F_SMALL, fill=t.MUTED)
        cv.create_text(W - 14, H - 12, text=f"v{version}", font=t.F_SMALL, fill=t.MUTED, anchor="e")
        self.cv = cv
        self.win.update()

    def _bar_pts(self, frac):
        x1 = self.bx0 + max(8, (self.bx1 - self.bx0) * frac)
        return t.chamfer(self.bx0, self.by0, x1, self.by1, 4)

    def step(self, frac, text):
        self.cv.coords(self.bar, *self._bar_pts(frac))
        self.cv.itemconfig(self.status, text=text)
        self.win.update()

    def close(self):
        self.win.destroy()
