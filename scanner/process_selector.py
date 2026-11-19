"""
process_selector.py

GUI process selector for the SA Memory Scanner (Windows).

Lists every running process (PID, process name, and window title when one
can be found), provides a live search filter, and returns the process the
user selected when "Start Scanning" is clicked.

Usage as a module:
    from process_selector import select_process

    info = select_process()          # blocks until the window closes
    if info:
        print(info["pid"], info["name"], info["window_title"])

Usage as a script:
    python process_selector.py
"""

import ctypes
import sys
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

import psutil

WINDOW_TITLE = "SA Memory Scanner — Select Process"

BG = "#1a1a2e"
FG = "#e0e0e0"
ACCENT = "#4a90d9"
ACCENT_HOVER = "#6aa5e6"
FIELD_BG = "#12122a"
HEADING_BG = "#23234a"
BUTTON_BG = "#24284a"
BUTTON_HOVER = "#2e3566"
MUTED = "#8a8fa8"
SEL_FG = "#ffffff"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")

IS_WINDOWS = sys.platform.startswith("win")


def _enable_dpi_awareness():
    """Make the window crisp on high-DPI displays (Windows only)."""
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _build_window_title_map():
    """
    Return {pid: window_title} for visible top-level windows that have a title.

    Uses user32.dll through ctypes, so pywin32 is not required. Returns an
    empty dict on non-Windows systems or if user32 cannot be loaded.
    """
    if not IS_WINDOWS:
        return {}

    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
    except OSError:
        return {}

    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    user32.EnumWindows.argtypes = [enum_proc_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD

    titles = {}

    def _callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title:
                return True
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            # Keep the first (topmost in Z-order) titled window per process.
            if pid.value and pid.value not in titles:
                titles[pid.value] = title
        except Exception:
            pass
        return True

    callback = enum_proc_type(_callback)
    try:
        user32.EnumWindows(callback, 0)
    except Exception:
        pass
    return titles


def list_processes():
    """Return a sorted list of dicts: pid, name, window_title (may be empty)."""
    titles = _build_window_title_map()
    rows = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pid = proc.info.get("pid")
            name = proc.info.get("name") or "(unknown)"
        except Exception:
            continue
        if pid is None:
            continue
        rows.append({
            "pid": pid,
            "name": name,
            "window_title": titles.get(pid, ""),
        })
    rows.sort(key=lambda r: (r["name"].lower(), r["pid"]))
    return rows


def _make_button(parent, text, command, primary=False):
    bg = ACCENT if primary else BUTTON_BG
    hover = ACCENT_HOVER if primary else BUTTON_HOVER
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=SEL_FG if primary else FG,
        activebackground=hover,
        activeforeground=SEL_FG,
        relief="flat",
        bd=0,
        padx=18,
        pady=7,
        cursor="hand2",
        font=FONT_BOLD if primary else FONT,
    )


class ProcessSelector(tk.Tk):
    """Main window. After mainloop() returns, `self.result` holds the choice."""

    def __init__(self):
        super().__init__()
        self.title(WINDOW_TITLE)
        self.configure(bg=BG)
        self.geometry("980x600")
        self.minsize(680, 400)

        self.result = None
        self._all_rows = []
        self._rows_by_iid = {}

        self._setup_styles()
        self._build_ui()

        self.bind("<Return>", self._start)
        self.bind("<Escape>", lambda _e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.refresh()
        self.search_entry.focus_set()

    # ----------------------------------------------------------------- styling
    def _setup_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Dark.Treeview",
            background=FIELD_BG,
            fieldbackground=FIELD_BG,
            foreground=FG,
            bordercolor=BG,
            lightcolor=BG,
            darkcolor=BG,
            borderwidth=0,
            rowheight=26,
            font=FONT,
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", ACCENT)],
            foreground=[("selected", SEL_FG)],
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=HEADING_BG,
            foreground=ACCENT,
            relief="flat",
            borderwidth=0,
            font=FONT_BOLD,
            padding=(8, 6),
        )
        style.map(
            "Dark.Treeview.Heading",
            background=[("active", BUTTON_HOVER)],
        )
        style.configure(
            "Dark.Vertical.TScrollbar",
            background=BUTTON_BG,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=FG,
            lightcolor=BUTTON_BG,
            darkcolor=BUTTON_BG,
        )
        style.map(
            "Dark.Vertical.TScrollbar",
            background=[("active", BUTTON_HOVER)],
        )

    # ------------------------------------------------------------------ layout
    def _build_ui(self):
        # Header: search bar + count
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(16, 8))

        tk.Label(top, text="Search", bg=BG, fg=MUTED, font=FONT).pack(side="left", padx=(0, 10))

        self.search_var = tk.StringVar(self)
        self.search_var.trace_add("write", lambda *_: self._apply_filter())

        self.search_entry = tk.Entry(
            top,
            textvariable=self.search_var,
            bg=FIELD_BG,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BUTTON_BG,
            highlightcolor=ACCENT,
            font=FONT,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=6)

        self.count_var = tk.StringVar(self, value="")
        tk.Label(top, textvariable=self.count_var, bg=BG, fg=MUTED, font=FONT).pack(
            side="right", padx=(12, 0)
        )

        # Table: PID | Process Name | Window Title
        middle = tk.Frame(self, bg=BG)
        middle.pack(fill="both", expand=True, padx=16, pady=8)

        columns = ("pid", "name", "title")
        self.tree = ttk.Treeview(
            middle,
            columns=columns,
            show="headings",
            style="Dark.Treeview",
            selectmode="browse",
        )
        self.tree.heading("pid", text="PID", anchor="e")
        self.tree.heading("name", text="Process Name", anchor="w")
        self.tree.heading("title", text="Window Title", anchor="w")
        self.tree.column("pid", width=90, minwidth=70, anchor="e", stretch=False)
        self.tree.column("name", width=300, minwidth=160, anchor="w", stretch=False)
        self.tree.column("title", width=520, minwidth=200, anchor="w", stretch=True)

        scrollbar = ttk.Scrollbar(
            middle, orient="vertical", command=self.tree.yview, style="Dark.Vertical.TScrollbar"
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-Button-1>", self._start)

        # Footer: status on the left, buttons on the right
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=16, pady=(8, 16))

        self.status_var = tk.StringVar(self, value="")
        tk.Label(
            bottom,
            textvariable=self.status_var,
            bg=BG,
            fg=MUTED,
            font=FONT,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        _make_button(bottom, "Cancel", self._cancel).pack(side="right", padx=(8, 0))
        _make_button(bottom, "Start Scanning", self._start, primary=True).pack(side="right", padx=(8, 0))
        _make_button(bottom, "Refresh", self.refresh).pack(side="right", padx=(8, 0))

    # ------------------------------------------------------------------- logic
    def refresh(self):
        """Re-read the process list and re-apply the current search filter."""
        self.status_var.set("Scanning processes...")
        self.update_idletasks()
        self._all_rows = list_processes()
        self._apply_filter()

    def _apply_filter(self):
        terms = self.search_var.get().strip().lower().split()

        previous = self._current_row()
        previous_iid = str(previous["pid"]) if previous else None

        self.tree.delete(*self.tree.get_children())
        self._rows_by_iid = {}

        shown = 0
        for row in self._all_rows:
            haystack = f'{row["pid"]} {row["name"]} {row["window_title"]}'.lower()
            if terms and not all(term in haystack for term in terms):
                continue
            iid = str(row["pid"])
            self._rows_by_iid[iid] = row
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(row["pid"], row["name"], row["window_title"]),
            )
            shown += 1

        if previous_iid and previous_iid in self._rows_by_iid:
            self.tree.selection_set(previous_iid)
            self.tree.see(previous_iid)

        self.count_var.set(f"{shown} of {len(self._all_rows)} processes")
        self._update_status(self._current_row())

    def _current_row(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return self._rows_by_iid.get(selection[0])

    def _on_select(self, _event=None):
        self._update_status(self._current_row())

    def _update_status(self, row):
        if row is None:
            self.status_var.set("No process selected. Click a row to select it.")
            return
        title = row["window_title"] or "no window title"
        self.status_var.set(f'Selected: PID {row["pid"]}  |  {row["name"]}  |  {title}')

    def _start(self, _event=None):
        row = self._current_row()
        if row is None:
            self.status_var.set("Select a process first.")
            return
        self.result = {
            "pid": row["pid"],
            "name": row["name"],
            "window_title": row["window_title"],
        }
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()


def select_process():
    """
    Open the selector and block until it closes.

    Returns a dict {"pid": int, "name": str, "window_title": str} for the
    selected process, or None if the user cancelled.
    """
    _enable_dpi_awareness()
    app = ProcessSelector()
    app.mainloop()
    return app.result


if __name__ == "__main__":
    chosen = select_process()
    if chosen is None:
        print("No process selected.")
        sys.exit(1)
    print(f'PID: {chosen["pid"]}')
    print(f'Process Name: {chosen["name"]}')
    print(f'Window Title: {chosen["window_title"]}')


# ---------------------------------------------------------------------------
# Required pip installs (Windows, Python 3.8+):
#
#   pip install psutil
#
# That is the only pip package this file needs. Window titles are read with
# ctypes against user32.dll, so pywin32 is NOT required. tkinter ships with
# the standard python.org Windows installer (keep "tcl/tk and IDLE" ticked).
# Run from an elevated prompt if you need to see titles or names of
# processes owned by other users.
# ---------------------------------------------------------------------------
