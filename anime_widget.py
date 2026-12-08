"""
Anime Widget - a desktop widget for Windows 11.

Shows the anime from your Watching / Plan to Watch lists (MyAnimeList or AniList)
that are about to air or have new episodes, with a countdown, and sends native
Windows notifications for new episodes, premieres and newly announced seasons.

Run:   pythonw anime_widget.py      (or AnimeWidget.exe after building)
Right-click the widget for the menu (settings, start with Windows, always on top, exit...).
Drag the header (the "Anime" area) to move it.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging
import logging.handlers
import os
import queue
import shutil
import sys
import threading
import time
import webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import font as tkfont

import anime_core as core

try:
    from PIL import Image, ImageDraw, ImageOps, ImageTk
    HAVE_PIL = True
except Exception:  # noqa: BLE001 - Pillow is optional (without it there are no covers)
    HAVE_PIL = False

log = logging.getLogger("anime_widget")

# --------------------------------------------------------------------------- #
# colors / themes
# --------------------------------------------------------------------------- #
# Every theme defines the same keys. apply_palette() copies the chosen theme into the
# module-level color names below, then the widget rebuilds itself with the new colors.
BG = BG_HOVER = BG_DLG = BG_FIELD = BORDER = LINE = FG = FG_DIM = FG_FAINT = ""
C_WATCH = C_PLAN = C_SEQ = C_NEW = C_SOON = C_TODAY = C_ERR = BTN_FG = BTN_ACTIVE = ""
IS_DARK = True
GRAD = None          # (color, color) gradient line under the header, or None for a plain line
EMBLEM = "dot"       # header symbol: dot | flower | star | leaf | sun | wave | sparkle | snow | moon

_DARK_ACCENTS = dict(C_WATCH="#3db4f2", C_PLAN="#8d8d9e", C_SEQ="#ffa94d", C_NEW="#51cf66",
                     C_SOON="#ffd43b", C_TODAY="#8fd3ff", C_ERR="#ff6b6b",
                     BTN_FG="#0b1620", BTN_ACTIVE="#68c6f5")
THEMES = {
    "dark": dict(_DARK_ACCENTS, IS_DARK=True, GRAD=None, EMBLEM="dot",
                 BG="#15151b", BG_HOVER="#22222b", BG_DLG="#1c1c23", BG_FIELD="#2a2a34",
                 BORDER="#2c2c36", LINE="#26262f", FG="#ececf1", FG_DIM="#9a9aa8", FG_FAINT="#6c6c7a"),
    "light": dict(IS_DARK=False, GRAD=None, EMBLEM="dot",
                  BG="#f7f7fa", BG_HOVER="#eaeaf1", BG_DLG="#ffffff", BG_FIELD="#eeeef3",
                  BORDER="#d6d6e0", LINE="#e2e2ea", FG="#1b1b22", FG_DIM="#5b5b6a", FG_FAINT="#8a8a98",
                  C_WATCH="#0b8bd3", C_PLAN="#8a8a9c", C_SEQ="#e8590c", C_NEW="#2b9a46",
                  C_SOON="#d97706", C_TODAY="#1864ab", C_ERR="#e03131",
                  BTN_FG="#ffffff", BTN_ACTIVE="#3aa3e3"),
    "amoled": dict(_DARK_ACCENTS, IS_DARK=True, GRAD=None, EMBLEM="dot",
                   BG="#000000", BG_HOVER="#141417", BG_DLG="#0b0b0d", BG_FIELD="#1c1c21",
                   BORDER="#26262c", LINE="#1a1a1f", FG="#f4f4f7", FG_DIM="#9c9caa", FG_FAINT="#5f5f6b"),
    "sakura": dict(IS_DARK=True, GRAD=("#ff8fc8", "#ffd6ea"), EMBLEM="flower",
                   BG="#221a21", BG_HOVER="#30232e", BG_DLG="#261d25", BG_FIELD="#35283a",
                   BORDER="#3d2d3a", LINE="#33252f", FG="#f8ecf3", FG_DIM="#c9aabd", FG_FAINT="#8c7082",
                   C_WATCH="#ff8fc8", C_PLAN="#ab95a6", C_SEQ="#ffb38a", C_NEW="#7fe0a7",
                   C_SOON="#ffe08a", C_TODAY="#ffc2e2", C_ERR="#ff6b81",
                   BTN_FG="#2a1020", BTN_ACTIVE="#ffb3dc"),
    "neon": dict(IS_DARK=True, GRAD=("#ff2fd0", "#00e5ff"), EMBLEM="star",
                 BG="#0e0b1a", BG_HOVER="#1b1530", BG_DLG="#130f22", BG_FIELD="#221a3a",
                 BORDER="#2e2450", LINE="#241c3e", FG="#f3eefe", FG_DIM="#a99cc9", FG_FAINT="#6d6290",
                 C_WATCH="#00e5ff", C_PLAN="#9d8fc4", C_SEQ="#ff2fd0", C_NEW="#39ff88",
                 C_SOON="#ffe14d", C_TODAY="#7af3ff", C_ERR="#ff4d6d",
                 BTN_FG="#0e0b1a", BTN_ACTIVE="#6ff0ff"),
    "matcha": dict(IS_DARK=True, GRAD=("#9bd17c", "#f0e6a8"), EMBLEM="leaf",
                   BG="#161d18", BG_HOVER="#212b23", BG_DLG="#19211b", BG_FIELD="#263229",
                   BORDER="#2c3a2f", LINE="#243027", FG="#eef5ec", FG_DIM="#a8bba8", FG_FAINT="#6d806f",
                   C_WATCH="#9bd17c", C_PLAN="#93a596", C_SEQ="#f0b86e", C_NEW="#6ee7a8",
                   C_SOON="#f5e17a", C_TODAY="#c3e8a8", C_ERR="#ef6f6c",
                   BTN_FG="#142012", BTN_ACTIVE="#b8e39f"),
    "sunset": dict(IS_DARK=True, GRAD=("#ff9e64", "#ff6b9a"), EMBLEM="sun",
                   BG="#1e1520", BG_HOVER="#2b1e2d", BG_DLG="#221824", BG_FIELD="#322434",
                   BORDER="#3a2a3c", LINE="#2f2231", FG="#fbeee8", FG_DIM="#cfaab0", FG_FAINT="#8e6d78",
                   C_WATCH="#ff9e64", C_PLAN="#ad949f", C_SEQ="#ff6b9a", C_NEW="#8ee59b",
                   C_SOON="#ffd36e", C_TODAY="#ffc29e", C_ERR="#ff5c6c",
                   BTN_FG="#2a1310", BTN_ACTIVE="#ffbb8f"),
    "ocean": dict(IS_DARK=True, GRAD=("#4fc3f7", "#5ee6b5"), EMBLEM="wave",
                  BG="#0e1a24", BG_HOVER="#172735", BG_DLG="#11202c", BG_FIELD="#1b2f3f",
                  BORDER="#223a4d", LINE="#1a2d3c", FG="#e8f4fb", FG_DIM="#9db7c8", FG_FAINT="#5f7a8c",
                  C_WATCH="#4fc3f7", C_PLAN="#8aa1b1", C_SEQ="#ffb46b", C_NEW="#5ee6b5",
                  C_SOON="#ffe27a", C_TODAY="#9be0ff", C_ERR="#ff6b7a",
                  BTN_FG="#0a1822", BTN_ACTIVE="#85d6fb"),
    "lavender": dict(IS_DARK=False, GRAD=("#7c5cff", "#e0569b"), EMBLEM="sparkle",
                     BG="#f6f2fc", BG_HOVER="#ece4f8", BG_DLG="#ffffff", BG_FIELD="#efe8f9",
                     BORDER="#dcd0ef", LINE="#e6dcf4", FG="#2a2140", FG_DIM="#6b5f86", FG_FAINT="#9a8fb3",
                     C_WATCH="#7c5cff", C_PLAN="#9a8fb3", C_SEQ="#e0569b", C_NEW="#2f9e6e",
                     C_SOON="#d98a06", C_TODAY="#5b3fd6", C_ERR="#d6336c",
                     BTN_FG="#ffffff", BTN_ACTIVE="#9a82ff"),
    "nord": dict(IS_DARK=True, GRAD=("#88c0d0", "#b48ead"), EMBLEM="snow",
                 BG="#2e3440", BG_HOVER="#3b4252", BG_DLG="#2e3440", BG_FIELD="#3b4252",
                 BORDER="#434c5e", LINE="#3b4252", FG="#eceff4", FG_DIM="#b4bccb", FG_FAINT="#7b8597",
                 C_WATCH="#88c0d0", C_PLAN="#8f99ad", C_SEQ="#d08770", C_NEW="#a3be8c",
                 C_SOON="#ebcb8b", C_TODAY="#8fbcbb", C_ERR="#bf616a",
                 BTN_FG="#2e3440", BTN_ACTIVE="#a3d0dc"),
    "dracula": dict(IS_DARK=True, GRAD=("#bd93f9", "#ff79c6"), EMBLEM="moon",
                    BG="#282a36", BG_HOVER="#343746", BG_DLG="#282a36", BG_FIELD="#343746",
                    BORDER="#44475a", LINE="#343746", FG="#f8f8f2", FG_DIM="#b8bacb", FG_FAINT="#6272a4",
                    C_WATCH="#8be9fd", C_PLAN="#a4a8bd", C_SEQ="#ffb86c", C_NEW="#50fa7b",
                    C_SOON="#f1fa8c", C_TODAY="#bd93f9", C_ERR="#ff5555",
                    BTN_FG="#282a36", BTN_ACTIVE="#b0f1ff"),
}
THEME_CHOICES = [("auto", "Auto (follow Windows)"), ("dark", "Dark"), ("light", "Light"),
                 ("amoled", "AMOLED black"), ("sakura", "Sakura"), ("neon", "Neon Tokyo"),
                 ("matcha", "Matcha"), ("sunset", "Sunset"), ("ocean", "Ocean"),
                 ("lavender", "Lavender"), ("nord", "Nord"), ("dracula", "Dracula")]
FILTERS = [("show_watching", "Watching", "Watching"), ("show_planning", "Plan", "Plan to Watch"),
           ("show_sequels", "New season", "New seasons (not in my list)")]   # key, legend, menu
REMIND_CHOICES = [(24, "1 day before"), (3, "3 hours before"), (1, "1 hour before"),
                  (0.25, "15 minutes before")]


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def draw_emblem(kind, size, color, color2=None):
    """Small header symbol for a theme, drawn with Pillow (4x supersampled)."""
    import math
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col, col2 = _hex(color), _hex(color2 or color)
    c = s / 2

    def poly_star(points, r_out, r_in, rot=-90):
        pts = []
        for i in range(points * 2):
            r = r_out if i % 2 == 0 else r_in
            a = math.radians(rot + i * 180 / points)
            pts.append((c + r * math.cos(a), c + r * math.sin(a)))
        return pts

    if kind == "flower":                       # sakura: 5 petals + center
        for i in range(5):
            a = math.radians(-90 + i * 72)
            px_, py_ = c + s * 0.24 * math.cos(a), c + s * 0.24 * math.sin(a)
            r = s * 0.2
            d.ellipse((px_ - r, py_ - r, px_ + r, py_ + r), fill=col)
        r = s * 0.11
        d.ellipse((c - r, c - r, c + r, c + r), fill=col2)
    elif kind == "star":
        d.polygon(poly_star(5, s * 0.48, s * 0.2), fill=col)
    elif kind == "sparkle":
        d.polygon(poly_star(4, s * 0.48, s * 0.13, rot=-90), fill=col)
    elif kind == "sun":
        r = s * 0.22
        d.ellipse((c - r, c - r, c + r, c + r), fill=col)
        for i in range(8):
            a = math.radians(i * 45)
            d.line((c + s * 0.32 * math.cos(a), c + s * 0.32 * math.sin(a),
                    c + s * 0.47 * math.cos(a), c + s * 0.47 * math.sin(a)), fill=col, width=int(s * 0.08))
    elif kind == "moon":
        d.ellipse((s * 0.06, s * 0.06, s * 0.94, s * 0.94), fill=col)
        d.ellipse((s * 0.32, s * -0.04, s * 1.12, s * 0.76), fill=(0, 0, 0, 0))
    elif kind == "snow":
        for i in range(3):
            a = math.radians(90 + i * 60)
            dx, dy = s * 0.45 * math.cos(a), s * 0.45 * math.sin(a)
            d.line((c - dx, c - dy, c + dx, c + dy), fill=col, width=int(s * 0.09))
        r = s * 0.1
        d.ellipse((c - r, c - r, c + r, c + r), fill=col)
    elif kind == "leaf":
        leaf = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(leaf).ellipse((s * 0.28, s * 0.02, s * 0.72, s * 0.98), fill=col)
        im = leaf.rotate(-40, resample=Image.BICUBIC)
        ImageDraw.Draw(im).line((s * 0.2, s * 0.85, s * 0.72, s * 0.3), fill=col2, width=int(s * 0.06))
    elif kind == "wave":                       # water drop
        r = s * 0.3
        d.ellipse((c - r, s * 0.38, c + r, s * 0.38 + 2 * r), fill=col)
        d.polygon([(c, s * 0.02), (c - r * 0.92, s * 0.56), (c + r * 0.92, s * 0.56)], fill=col)
    else:                                      # dot
        r = s * 0.32
        d.ellipse((c - r, c - r, c + r, c + r), fill=col)
    return im.resize((size, size), Image.LANCZOS)


def gradient_line(width, height, c1, c2):
    a, b = _hex(c1), _hex(c2)
    im = Image.new("RGBA", (width, height))
    px_ = im.load()
    for x in range(width):
        t = x / max(width - 1, 1)
        col = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))
        for y in range(height):
            px_[x, y] = col
    return im
KIND_COLOR, URGENCY_COLOR = {}, {}


def windows_uses_light_theme():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 1
    except OSError:
        return False


def resolve_theme(name):
    if name == "auto":
        return "light" if windows_uses_light_theme() else "dark"
    return name if name in THEMES else "dark"


def apply_palette(name):
    """Copy a theme's colors into the module-level color names. Returns the resolved theme."""
    resolved = resolve_theme(name)
    globals().update(THEMES[resolved])
    KIND_COLOR.update({"CURRENT": C_WATCH, "REPEATING": C_WATCH, "PLANNING": C_PLAN, "SEQUEL": C_SEQ})
    URGENCY_COLOR.update({"aired": C_NEW, "soon": C_SOON, "today": C_TODAY, "later": FG, "tba": FG_FAINT})
    return resolved


apply_palette("dark")

ICON_CALENDAR, ICON_LIST = "", ""     # Segoe Fluent Icons / MDL2 Assets

ICON_REFRESH, ICON_MORE = "", ""     # Segoe Fluent Icons / MDL2 Assets

# --------------------------------------------------------------------------- #
# Win32
# --------------------------------------------------------------------------- #
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
HWND_BOTTOM = 1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
SPI_GETWORKAREA = 0x0030

user32.GetParent.argtypes = [wt.HWND]
user32.GetParent.restype = wt.HWND
user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wt.UINT]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
_SetWindowLongPtr = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
_SetWindowLongPtr.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
_SetWindowLongPtr.restype = ctypes.c_ssize_t
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = wt.HANDLE


def set_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)      # system DPI aware
    except Exception:  # noqa: BLE001
        try:
            user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def dpi_scale(root):
    try:
        return max(1.0, user32.GetDpiForSystem() / 96.0)
    except Exception:  # noqa: BLE001
        return max(1.0, root.winfo_fpixels("1i") / 96.0)


def work_area():
    r = wt.RECT()
    if user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0):
        return r.left, r.top, r.right, r.bottom
    return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1) - 48


def virtual_screen():
    x, y = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    return x, y, x + user32.GetSystemMetrics(78), y + user32.GetSystemMetrics(79)


def single_instance():
    handle = kernel32.CreateMutexW(None, False, "Local\\AnimeDesktopWidget")
    if ctypes.get_last_error() == 183:          # ERROR_ALREADY_EXISTS
        return None
    return handle


def resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def ensure_icon_files():
    os.makedirs(core.DATA_DIR, exist_ok=True)
    out = {}
    for name in ("icon.png", "icon.ico"):
        src, dst = resource(name), os.path.join(core.DATA_DIR, name)
        if os.path.exists(src) and (not os.path.exists(dst)
                                    or os.path.getsize(src) != os.path.getsize(dst)):
            try:
                shutil.copyfile(src, dst)
            except OSError:
                pass
        if not os.path.exists(dst) and HAVE_PIL:
            try:
                from make_icon import save_icons
                if name.endswith(".ico"):
                    save_icons(ico_path=dst)
                else:
                    save_icons(png_path=dst)
            except Exception:  # noqa: BLE001
                log.exception("could not generate the icon")
        out[name] = dst if os.path.exists(dst) else None
    return out["icon.png"], out["icon.ico"]


def file_mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def system_uptime():
    """Seconds since Windows started."""
    try:
        kernel32.GetTickCount64.restype = ctypes.c_ulonglong
        return kernel32.GetTickCount64() / 1000.0
    except (AttributeError, OSError):
        return 1e9


# --------------------------------------------------------------------------- #
# the widget
# --------------------------------------------------------------------------- #

class AnimeWidget:
    def __init__(self, icon_ico=None):
        self.icon_ico = icon_ico
        self.exit_requested = False
        self.cfg = core.load_config()
        self.cfg_mtime = file_mtime(core.CONFIG_PATH)
        self.state = core.load_state(self.cfg)
        self.snapshot = self.state.get("snapshot")
        self.q = queue.Queue()
        self.fetching = False
        self.last_error = None
        self.next_fetch = time.time() + 1
        self.last_tick = time.time()
        # After a start or a wake from sleep, wait (up to 90 s) for fresh data before
        # working out what was missed, so it all arrives in one go with correct numbers.
        self.events_hold_until = time.time() + 90
        upd = self.state.get("update_available")
        self.update_info = (tuple(upd) if isinstance(upd, list) and len(upd) == 2
                            and core._version_tuple(upd[0]) > core._version_tuple(core.VERSION) else None)
        self.row_key = None
        self.rows = []
        self.photos = {}
        self.dragging = False
        self.menu_open = False
        self.settings = None
        self.calendar_dlg = None
        self.hwnd = None
        self._geo = None
        self._theme = apply_palette(self.cfg.get("theme", "dark"))

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.report_callback_exception = self._tk_error
        self.root.title(core.APP_NAME)
        self.S = dpi_scale(self.root)
        self._make_fonts()
        self.root.overrideredirect(True)
        self.root.configure(bg=BG)
        self._apply_opacity()
        self._build()
        self.render(force=True)
        self.root.deiconify()
        self.root.update_idletasks()
        self._setup_win32()
        self._apply_topmost()
        self._place()

        self.root.after(250, self._poll_queue)
        self.root.after(1500, self._zorder_loop)
        self.root.after(1000, self._tick)
        if not (self.cfg.get("username") or "").strip():
            self.root.after(600, self.open_settings)

    # ------------------------------------------------------------------ setup
    def px(self, n):
        return max(1, int(round(n * self.S)))

    def _make_fonts(self):
        fams = set(tkfont.families(self.root))
        base = "Segoe UI Variable Text" if "Segoe UI Variable Text" in fams else "Segoe UI"
        semi = next((f for f in ("Segoe UI Variable Text Semibold", "Segoe UI Semibold") if f in fams), None)
        icon = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), None)

        def F(size, bold=False, family=None):
            fam = family or (semi if bold and semi else base)
            weight = "bold" if bold and not semi and family is None else "normal"
            return tkfont.Font(root=self.root, family=fam, size=-self.px(size), weight=weight)

        self.f_head = F(14, True)
        self.f_title = F(13, True)
        self.f_sub = F(11.5)
        self.f_cd = F(12.5, True)
        self.f_small = F(11)
        self.f_tiny = F(10.5)
        self.f_badge = F(10.5, True)
        self.f_day = F(10.5, True)
        self.has_icon_font = icon is not None
        self.f_icon = F(12.5, family=icon) if icon else F(13)

    def _apply_opacity(self):
        try:
            op = float(self.cfg.get("opacity", 0.92))
        except (TypeError, ValueError):
            op = 0.92
        self.root.attributes("-alpha", min(max(op, 0.3), 1.0))

    def _setup_win32(self):
        try:
            hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            self.hwnd = hwnd
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
            # owner = the desktop -> the widget stays visible when you press Win+D
            progman = user32.FindWindowW("Progman", None)
            if progman:
                _SetWindowLongPtr(hwnd, GWLP_HWNDPARENT, progman)
            # rounded corners on Windows 11
            pref = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 33, ctypes.byref(pref), 4)
        except Exception:  # noqa: BLE001
            log.exception("win32 setup")

    def _on_top(self):
        return bool(self.cfg.get("always_on_top", False))

    def _apply_topmost(self):
        on = self._on_top()
        try:
            self.root.attributes("-topmost", on)
        except tk.TclError:
            pass
        if not on:
            self._push_bottom()

    def _push_bottom(self):
        if self.hwnd:
            user32.SetWindowPos(self.hwnd, HWND_BOTTOM, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _zorder_loop(self):
        # "always on bottom" mode: when you're not using the widget, send it below every window
        try:
            if (not self._on_top() and not self.dragging and not self.menu_open
                    and user32.GetForegroundWindow() != self.hwnd):
                self._push_bottom()
        except Exception:  # noqa: BLE001
            pass
        self.root.after(1500, self._zorder_loop)

    def _tk_error(self, exc, val, tb):
        log.error("UI error", exc_info=(exc, val, tb))

    # ------------------------------------------------------------------ UI
    def _build(self):
        px = self.px
        self.frame = tk.Frame(self.root, bg=BG, highlightthickness=1,
                              highlightbackground=BORDER, highlightcolor=BORDER)
        self.frame.pack(fill="both", expand=True)

        hdr = tk.Frame(self.frame, bg=BG)
        hdr.pack(fill="x", padx=px(12), pady=(px(10), px(6)))
        self._deco = []                 # keeps the theme images alive
        if HAVE_PIL and EMBLEM != "dot":
            img = ImageTk.PhotoImage(draw_emblem(EMBLEM, px(15), C_WATCH,
                                                 C_SOON if EMBLEM == "flower" else BG),
                                     master=self.root)
            self._deco.append(img)
            dot = tk.Label(hdr, image=img, bg=BG, bd=0)
        else:
            d = px(8)
            dot = tk.Canvas(hdr, width=d, height=d, bg=BG, highlightthickness=0)
            dot.create_oval(0, 0, d - 1, d - 1, fill=C_WATCH, outline="")
        dot.pack(side="left", padx=(0, px(7)))
        self.lbl_head = tk.Label(hdr, text="Anime", font=self.f_head, fg=FG, bg=BG)
        self.lbl_head.pack(side="left")
        self.lbl_user = tk.Label(hdr, text="", font=self.f_small, fg=FG_FAINT, bg=BG)
        self.lbl_user.pack(side="left", padx=(px(6), 0), pady=(px(2), 0))
        self.btn_menu = tk.Label(hdr, text=ICON_MORE if self.has_icon_font else "⋯",
                                 font=self.f_icon, fg=FG_DIM, bg=BG, cursor="hand2")
        self.btn_menu.pack(side="right")
        self.btn_refresh = tk.Label(hdr, text=ICON_REFRESH if self.has_icon_font else "⟳",
                                    font=self.f_icon, fg=FG_DIM, bg=BG, cursor="hand2")
        self.btn_refresh.pack(side="right", padx=(0, px(10)))
        self.btn_view = tk.Label(hdr, text="", font=self.f_icon, fg=FG_DIM, bg=BG, cursor="hand2")
        self.btn_view.pack(side="right", padx=(0, px(10)))
        self._update_view_button()
        for w in (self.btn_menu, self.btn_refresh, self.btn_view):
            w.bind("<Enter>", lambda e: e.widget.config(fg=FG))
            w.bind("<Leave>", lambda e: e.widget.config(fg=C_WATCH if (e.widget is self.btn_refresh and self.fetching) else FG_DIM))
        self.btn_refresh.bind("<ButtonRelease-1>", lambda e: self.refresh_now())
        self.btn_view.bind("<ButtonRelease-1>", lambda e: self.toggle_view())
        self.btn_menu.bind("<ButtonRelease-1>", self.show_menu)
        for w in (hdr, dot, self.lbl_head, self.lbl_user):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
            w.configure(cursor="fleur")

        if HAVE_PIL and GRAD:
            img = ImageTk.PhotoImage(gradient_line(self._width() - 2 - 2 * px(12), px(2), *GRAD),
                                     master=self.root)
            self._deco.append(img)
            tk.Label(self.frame, image=img, bg=BG, bd=0).pack(padx=px(12), anchor="w")
        else:
            tk.Frame(self.frame, bg=LINE, height=1).pack(fill="x", padx=px(12))
        self.rows_frame = tk.Frame(self.frame, bg=BG)
        self.rows_frame.pack(fill="x", pady=px(4))
        tk.Frame(self.frame, bg=LINE, height=1).pack(fill="x", padx=px(12))

        foot = tk.Frame(self.frame, bg=BG)
        foot.pack(fill="x", padx=px(12), pady=(px(5), px(8)))
        self.lbl_status = tk.Label(foot, text="", font=self.f_tiny, fg=FG_FAINT, bg=BG,
                                   anchor="w", justify="left")
        self.lbl_status.pack(side="left", fill="x", expand=True)
        self.legend = tk.Frame(foot, bg=BG)
        self.legend.pack(side="right")
        # the legend is also the filter: click a category to hide / show it
        # (Font(font=..., overstrike=1) would ignore overstrike: copy, then configure)
        self.f_tiny_off = self.f_tiny.copy()
        self.f_tiny_off.configure(overstrike=1)
        colors = {"show_watching": C_WATCH, "show_planning": C_PLAN, "show_sequels": C_SEQ}
        for key, text, _ in FILTERS:
            color = colors[key]
            on = bool(self.cfg.get(key, True))
            s = px(7)
            c = tk.Canvas(self.legend, width=s, height=s, bg=BG, highlightthickness=0, cursor="hand2")
            c.create_oval(1, 1, s - 2, s - 2, fill=color if on else BG, outline=color)
            c.pack(side="left", padx=(px(7), px(3)))
            lbl = tk.Label(self.legend, text=text, font=self.f_tiny if on else self.f_tiny_off,
                           fg=FG_DIM if on else FG_FAINT, bg=BG, cursor="hand2")
            lbl.pack(side="left")
            for w in (c, lbl):
                w.bind("<ButtonRelease-1>", lambda e, k=key: self.toggle_filter(k))
        self._bind_context(self.frame)

    def _rebuild_ui(self):
        """Recreate every widget (used after a theme change)."""
        self.frame.destroy()
        self.root.configure(bg=BG)
        self._build()
        self.row_key = None
        self._geo = None
        self.render(force=True)

    def toggle_filter(self, key):
        self.cfg[key] = not self.cfg.get(key, True)
        self._save_cfg()
        self._rebuild_ui()

    def set_theme(self, name):
        self.cfg["theme"] = name
        self._save_cfg()
        self._theme = apply_palette(name)
        self._rebuild_ui()

    def _bind_context(self, widget):
        widget.bind("<Button-3>", self.show_menu)
        for ch in widget.winfo_children():
            self._bind_context(ch)

    def _width(self):
        try:
            return self.px(max(260, int(self.cfg.get("width", 340))))
        except (TypeError, ValueError):
            return self.px(340)

    def _ellipsize(self, text, font, maxw):
        if maxw <= 0 or font.measure(text) <= maxw:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.measure(text[:mid].rstrip() + "…") <= maxw:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo].rstrip() + "…"

    def _thumb_size(self):
        return self.px(30), self.px(42)

    def _photo(self, it):
        tw, th = self._thumb_size()
        key = (it["id"], tw, th)
        if key in self.photos:
            return self.photos[key]
        if not (HAVE_PIL and it.get("cover")):
            return None
        path = core.image_path(it["id"], it["cover"])
        if not os.path.exists(path):
            return None
        try:
            im = ImageOps.fit(Image.open(path).convert("RGB"), (tw, th), Image.LANCZOS).convert("RGBA")
            big = Image.new("L", (tw * 4, th * 4), 0)
            ImageDraw.Draw(big).rounded_rectangle((0, 0, tw * 4 - 1, th * 4 - 1),
                                                  radius=self.px(5) * 4, fill=255)
            im.putalpha(big.resize((tw, th), Image.LANCZOS))
            ph = ImageTk.PhotoImage(im, master=self.root)
            self.photos[key] = ph
            return ph
        except Exception:  # noqa: BLE001
            log.warning("cover %s could not be opened", path)
            return None

    def _message_row(self, text, color=None, command=None):
        lbl = tk.Label(self.rows_frame, text=text, font=self.f_sub, fg=color or FG_DIM, bg=BG,
                       anchor="w", justify="left", wraplength=self._width() - self.px(32))
        lbl.pack(fill="x", padx=self.px(14), pady=self.px(10))
        if command:
            lbl.configure(cursor="hand2")
            lbl.bind("<ButtonRelease-1>", lambda e: command())

    def _row_texts(self, it, avail_text):
        cd_w = max(self.f_cd.measure(it["countdown"]),
                   self.f_badge.measure(it["badge"]) if it["badge"] else 0)
        maxw = avail_text - cd_w - self.px(12)
        return (self._ellipsize(it["title"], self.f_title, maxw),
                self._ellipsize(it["sub"], self.f_sub, maxw))

    def _avail_text(self):
        w = self._width() - self.px(2 + 12 + 3 + 10 + 10)
        if self.cfg.get("show_covers", True) and HAVE_PIL:
            w -= self._thumb_size()[0] + self.px(10)
        return w

    def _build_rows(self, items, extra):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        self.rows = []
        px = self.px
        show_covers = self.cfg.get("show_covers", True) and HAVE_PIL
        avail = self._avail_text()
        tw, th = self._thumb_size()
        for it in items:
            row = tk.Frame(self.rows_frame, bg=BG, cursor="hand2")
            row.pack(fill="x", padx=px(6))
            bar = tk.Frame(row, bg=KIND_COLOR.get(it["kind"], C_PLAN), width=px(3))
            bar.pack(side="left", fill="y", pady=px(7), padx=(px(2), 0))
            widgets = [row]
            if show_covers:
                cv = tk.Canvas(row, width=tw, height=th, bg=BG, highlightthickness=0)
                ph = self._photo(it)
                if ph:
                    cv.create_image(0, 0, anchor="nw", image=ph)
                else:
                    cv.create_rectangle(0, 0, tw, th, fill=BG_HOVER, outline="")
                cv.pack(side="left", padx=(px(8), 0), pady=px(5))
                widgets.append(cv)
            right = tk.Frame(row, bg=BG)
            right.pack(side="right", padx=(px(4), px(8)))
            cd = tk.Label(right, font=self.f_cd, bg=BG, anchor="e")
            cd.pack(anchor="e")
            badge = tk.Label(right, font=self.f_badge, fg=C_NEW, bg=BG, anchor="e")
            badge.pack(anchor="e")
            mid = tk.Frame(row, bg=BG)
            mid.pack(side="left", fill="x", expand=True, padx=(px(8), 0), pady=px(5))
            t = tk.Label(mid, font=self.f_title, fg=FG, bg=BG, anchor="w")
            t.pack(fill="x")
            s = tk.Label(mid, font=self.f_sub, fg=FG_DIM, bg=BG, anchor="w")
            s.pack(fill="x")
            widgets += [right, cd, badge, mid, t, s]
            ref = {"row": row, "widgets": widgets, "cd": cd, "badge": badge, "title": t,
                   "sub": s, "url": it["url"]}
            for w in widgets:
                w.bind("<Enter>", lambda e, r=ref: self._hover(r, True))
                w.bind("<Leave>", lambda e, r=ref: self.root.after(15, self._hover_check, r))
                w.bind("<ButtonRelease-1>", lambda e, r=ref: webbrowser.open(r["url"]))
            self.rows.append(ref)
            self._update_row(ref, it, avail)
        if extra > 0:
            url = ((self.snapshot or {}).get("user") or {}).get("url")
            self._message_row(f"+ {extra} more", FG_FAINT,
                              (lambda: webbrowser.open(url)) if url else None)
        self._bind_row_menus()

    # ------------------------------------------------------------------ week calendar
    def _update_view_button(self):
        week = self.cfg.get("view") == "week"
        if self.has_icon_font:
            self.btn_view.configure(text=ICON_LIST if week else ICON_CALENDAR)
        else:
            self.btn_view.configure(text="≡" if week else "▦")

    def toggle_view(self):
        self.cfg["view"] = "list" if self.cfg.get("view") == "week" else "week"
        self._save_cfg()
        self._update_view_button()
        self.render(force=True)

    def _build_week(self, week, now):
        """Seven days, each with what airs that day: 'TODAY · TUE 8 / 16:00 Black Clover – Ep 11'."""
        px = self.px
        lang = self.cfg.get("title_language", "romaji")
        platform = self.cfg.get("platform")
        time_w = self.f_sub.measure("00:00")
        for d in range(7):
            ds, de = core.day_bounds(now, d)
            todays = [x for x in week if ds <= x["ts"] < de]
            dt = datetime.fromtimestamp(ds)
            wd = core.WEEKDAYS[dt.weekday()].upper()
            name = f"TODAY · {wd} {dt.day}" if d == 0 else \
                f"TOMORROW · {wd} {dt.day}" if d == 1 else f"{wd} {dt.day}"
            head = tk.Frame(self.rows_frame, bg=BG)
            head.pack(fill="x", padx=px(14), pady=(px(7) if d else px(3), px(1)))
            tk.Label(head, text=name, font=self.f_day, fg=C_WATCH if d == 0 else FG_DIM,
                     bg=BG).pack(side="left")
            if not todays:
                tk.Label(head, text="nothing airing", font=self.f_tiny, fg=FG_FAINT,
                         bg=BG).pack(side="right")
            for x in todays[:4]:
                self._week_row(x, now, lang, platform, time_w)
            if len(todays) > 4:
                tk.Label(self.rows_frame, text=f"+ {len(todays) - 4} more", font=self.f_tiny,
                         fg=FG_FAINT, bg=BG, anchor="w").pack(fill="x", padx=px(36))
        self._bind_row_menus()

    def _bind_row_menus(self):
        """Right-click: the general menu everywhere, plus an anime's own links on its row."""
        self._bind_context(self.rows_frame)
        for ref in self.rows:
            for w in ref["widgets"]:
                w.bind("<Button-3>", lambda e, r=ref: self.show_menu(e, r.get("item")))

    def _week_row(self, x, now, lang, platform, time_w):
        px = self.px
        m = x["media"]
        aired = x["ts"] <= now
        title = core.pick_title(m.get("title"), lang)
        ep_text = core.episode_label(x) + ("  ✓" if aired and x["exact"] else "")
        when = datetime.fromtimestamp(x["ts"]).strftime("%H:%M") if x["exact"] else "—"
        item = {"title": title, "url": core.media_url(m, platform), "streams": m.get("streams") or []}
        row = tk.Frame(self.rows_frame, bg=BG, cursor="hand2")
        row.pack(fill="x", padx=px(8))
        s = px(6)
        dot = tk.Canvas(row, width=s, height=s, bg=BG, highlightthickness=0)
        dot.create_oval(0, 0, s - 1, s - 1, fill=KIND_COLOR.get(x["kind"], C_PLAN), outline="")
        dot.pack(side="left", padx=(px(8), px(7)))
        tf = tk.Frame(row, width=time_w + px(2), height=self.f_sub.metrics("linespace"), bg=BG)
        tf.pack_propagate(False)
        tf.pack(side="left")
        t = tk.Label(tf, text=when, font=self.f_sub, fg=FG_FAINT if aired else FG_DIM, bg=BG,
                     anchor="w")
        t.pack(fill="both", expand=True)
        ep = tk.Label(row, text=ep_text, font=self.f_tiny, fg=FG_FAINT, bg=BG)
        ep.pack(side="right", padx=(px(6), px(8)))
        avail = (self._width() - px(2 + 8 + 8 + 7 + 8 + 8 + 6) - s - time_w
                 - self.f_tiny.measure(ep_text) - px(8))
        name = tk.Label(row, text=self._ellipsize(title, self.f_sub, avail), font=self.f_sub,
                        fg=FG_FAINT if aired else FG, bg=BG, anchor="w")
        name.pack(side="left", fill="x", expand=True, padx=(px(8), 0), pady=px(2))
        widgets = [row, dot, tf, t, ep, name]
        ref = {"row": row, "widgets": widgets, "item": item, "url": item["url"]}
        for w in widgets:
            w.bind("<Enter>", lambda e, r=ref: self._hover(r, True))
            w.bind("<Leave>", lambda e, r=ref: self.root.after(15, self._hover_check, r))
            w.bind("<ButtonRelease-1>", lambda e, r=ref: webbrowser.open(r["url"]))
        self.rows.append(ref)

    def _update_row(self, ref, it, avail):
        title, sub = self._row_texts(it, avail)
        ref["url"] = it["url"]
        ref["item"] = it
        ref["title"].configure(text=title)
        ref["sub"].configure(text=sub)
        ref["cd"].configure(text=it["countdown"], fg=URGENCY_COLOR.get(it["urgency"], FG))
        ref["badge"].configure(text=it["badge"] or "")

    def _hover(self, ref, on):
        color = BG_HOVER if on else BG
        for w in ref["widgets"]:
            try:
                w.configure(bg=color)
            except tk.TclError:
                pass

    def _hover_check(self, ref):
        try:
            x, y = self.root.winfo_pointerxy()
            w = self.root.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            w = None
        while w is not None and w is not ref["row"]:
            w = getattr(w, "master", None)
        if w is None:
            self._hover(ref, False)

    def render(self, force=False):
        now = time.time()
        username = (self.cfg.get("username") or "").strip()
        items = core.display_items(self.snapshot, self.cfg, now) if self.snapshot else []
        try:
            max_items = max(1, int(self.cfg.get("max_items", 6)))
        except (TypeError, ValueError):
            max_items = 6
        shown, extra = items[:max_items], max(0, len(items) - max_items)
        week = None
        if not username:
            mode = "setup"
        elif not self.snapshot:
            mode = "error" if self.last_error else "loading"
        elif self.cfg.get("view") == "week":
            mode = "week"
            t0, _ = core.day_bounds(now, 0)
            week = core.schedule(self.snapshot, self.cfg, t0, core.day_bounds(now, 6)[1])
            shown, extra = [], 0
        else:
            mode = "items" if shown else "empty"
        key = (mode, tuple((i["id"], i["kind"]) for i in shown), extra,
               str(self.last_error) if mode == "error" else None,
               (core.day_bounds(now)[0], tuple((x["media"]["id"], x["ep"], x["ts"], x["ts"] <= now)
                                              for x in week)) if week is not None else None)
        if force or key != self.row_key:
            self.row_key = key
            for w in self.rows_frame.winfo_children():
                w.destroy()
            self.rows = []
            if mode == "setup":
                self._message_row("Connect your MyAnimeList: click here.", C_WATCH,
                                  self.open_settings)
            elif mode == "loading":
                self._message_row("Loading your list…")
            elif mode == "error":
                self._message_row(str(self.last_error), C_ERR)
            elif mode == "empty":
                if all(self.cfg.get(k, True) for k, _, _ in FILTERS):
                    self._message_row("Nothing scheduled in Watching / Plan to Watch.")
                else:
                    self._message_row("Nothing to show with this filter. Click Watching / Plan / "
                                      "New season at the bottom to show them again.")
            elif mode == "week":
                self._build_week(week, now)
            else:
                self._build_rows(shown, extra)
            self._bind_row_menus()
        elif mode == "items":
            avail = self._avail_text()
            for ref, it in zip(self.rows, shown):
                self._update_row(ref, it, avail)

        user = ((self.snapshot or {}).get("user") or {}).get("name") or username
        site = "AniList" if self.cfg.get("platform") == "anilist" else "MAL"
        self.lbl_user.configure(text=f"· {user} ({site})" if user else "")
        self._update_status()
        self._place()

    def _update_status(self):
        self.btn_refresh.configure(fg=C_WATCH if self.fetching else FG_DIM)
        if self.fetching:
            text, color = "Updating…", FG_DIM
        elif self.last_error and self.snapshot:
            when = time.strftime("%H:%M", time.localtime(self.snapshot.get("fetched_at", 0)))
            text = (f"Offline · data from {when}" if getattr(self.last_error, "offline", False)
                    else f"{self.last_error}")
            color = C_ERR
        elif self.snapshot:
            text = "Updated " + time.strftime("%H:%M", time.localtime(self.snapshot.get("fetched_at", 0)))
            color = FG_FAINT
        else:
            text, color = "", FG_FAINT
        long_msg = color == C_ERR and len(text) > 28
        if long_msg:
            self.legend.pack_forget()
        elif not self.legend.winfo_ismapped():
            self.legend.pack(side="right")
        self.lbl_status.configure(text=text, fg=color,
                                  wraplength=self._width() - self.px(28) if long_msg else 0)

    def _place(self):
        try:
            self.root.update_idletasks()
            w = self._width()
            h = self.frame.winfo_reqheight()
            margin = self.px(12)
            pos = self.cfg.get("position")
            if isinstance(pos, (list, tuple)) and len(pos) == 2:
                x, bottom = int(pos[0]), int(pos[1])
                vl, vt, vr, vb = virtual_screen()
                x = min(max(x, vl), vr - w)
                bottom = min(max(bottom, vt + h), vb)
            else:
                left, _top, _right, wb = work_area()
                x, bottom = left + margin, wb - margin
            geo = f"{w}x{h}+{x}+{bottom - h}"
            if geo != self._geo and not self.dragging:
                self._geo = geo
                self.root.geometry(geo)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ drag
    def _drag_start(self, e):
        self.dragging = True
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        if self.dragging:
            self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _drag_end(self, e):
        if not self.dragging:
            return
        self.dragging = False
        self.cfg["position"] = [self.root.winfo_x(), self.root.winfo_y() + self.root.winfo_height()]
        self._save_cfg()
        self._geo = None

    # ------------------------------------------------------------------ menu
    def show_menu(self, e=None, item=None):
        m = tk.Menu(self.root, tearoff=0)
        url = ((self.snapshot or {}).get("user") or {}).get("url")
        if item:
            title = item["title"] if len(item["title"]) <= 38 else item["title"][:37] + "…"
            m.add_command(label=title, state="disabled")
            for s in item.get("streams") or []:
                m.add_command(label=f"▶  Watch on {s['site']}",
                              command=lambda u=s["url"]: webbrowser.open(u))
            if not item.get("streams"):
                m.add_command(label="▶  No official streaming link yet", state="disabled")
            site = "AniList" if self.cfg.get("platform") == "anilist" else "MAL"
            m.add_command(label=f"Open on {site}", command=lambda u=item["url"]: webbrowser.open(u))
            m.add_separator()
        if self.update_info:
            tag, link = self.update_info
            m.add_command(label=f"⬆  Update available: {tag}", command=lambda: webbrowser.open(link))
            m.add_separator()
        m.add_command(label="Refresh now", command=self.refresh_now)
        m.add_command(label="Open my list", command=lambda: url and webbrowser.open(url),
                      state="normal" if url else "disabled")
        m.add_separator()
        themes = tk.Menu(m, tearoff=0)
        self._var_theme = tk.StringVar(master=self.root, value=self.cfg.get("theme", "dark"))
        for key, label in THEME_CHOICES:
            themes.add_radiobutton(label=label, value=key, variable=self._var_theme,
                                   command=lambda: self.set_theme(self._var_theme.get()))
        m.add_cascade(label="Theme", menu=themes)
        self._var_week = tk.BooleanVar(master=self.root, value=self.cfg.get("view") == "week")
        m.add_checkbutton(label="Week calendar", variable=self._var_week, command=self.toggle_view)
        show = tk.Menu(m, tearoff=0)
        self._var_filters = {}
        for key, _, label in FILTERS:
            var = tk.BooleanVar(master=self.root, value=bool(self.cfg.get(key, True)))
            self._var_filters[key] = var
            show.add_checkbutton(label=label, variable=var, command=lambda k=key: self.toggle_filter(k))
        m.add_cascade(label="Show (filter)", menu=show)
        self._var_top = tk.BooleanVar(master=self.root, value=self._on_top())
        m.add_checkbutton(label="Always on top", variable=self._var_top,
                          command=lambda: self.set_always_on_top(self._var_top.get()))
        self._var_auto = tk.BooleanVar(master=self.root, value=core.is_autostart())
        m.add_checkbutton(label="Start with Windows", variable=self._var_auto,
                          command=lambda: self.set_autostart(self._var_auto.get()))
        self._var_notif = tk.BooleanVar(master=self.root, value=bool(self.cfg.get("notifications", True)))
        m.add_checkbutton(label="Notifications", variable=self._var_notif, command=self.toggle_notifications)
        rem = tk.Menu(m, tearoff=0)
        leads = core.remind_leads(self.cfg)
        self._var_leads = {}
        for hours, label in REMIND_CHOICES:
            var = tk.BooleanVar(master=self.root, value=any(abs(h - hours) < 1e-6 for h in leads))
            self._var_leads[hours] = var
            rem.add_checkbutton(label=label, variable=var, command=self.set_reminder_leads)
        rem.add_separator()
        self._var_rem_eps = tk.BooleanVar(master=self.root, value=bool(self.cfg.get("remind_episodes", True)))
        rem.add_checkbutton(label="Every episode of anime I'm watching", variable=self._var_rem_eps,
                            command=lambda: self.set_cfg_flag("remind_episodes", self._var_rem_eps.get()))
        self._var_rem_prem = tk.BooleanVar(master=self.root, value=bool(self.cfg.get("remind_premieres", True)))
        rem.add_checkbutton(label="Premieres and new seasons", variable=self._var_rem_prem,
                            command=lambda: self.set_cfg_flag("remind_premieres", self._var_rem_prem.get()))
        rem.add_separator()
        self._var_nudge = tk.BooleanVar(master=self.root, value=bool(self.cfg.get("nudge_unwatched", True)))
        site = "AniList" if self.cfg.get("platform") == "anilist" else "MAL"
        rem.add_checkbutton(label=f"Episodes not marked as watched (forgot to update {site}?)",
                            variable=self._var_nudge,
                            command=lambda: self.set_cfg_flag("nudge_unwatched", self._var_nudge.get()))
        self._var_digest = tk.BooleanVar(master=self.root, value=bool(self.cfg.get("daily_digest", True)))
        rem.add_checkbutton(label="Today's schedule every morning", variable=self._var_digest,
                            command=lambda: self.set_cfg_flag("daily_digest", self._var_digest.get()))
        m.add_cascade(label="Reminders", menu=rem)
        m.add_command(label="Add to Windows calendar…", command=self.open_calendar_dialog,
                      state="normal" if self.snapshot else "disabled")
        m.add_separator()
        m.add_command(label="Account settings…", command=self.open_settings)
        m.add_command(label="Advanced options (config.json)…", command=self.open_config_file)
        m.add_command(label="Send a test notification", command=self.test_notification)
        m.add_command(label="Reset position", command=self.reset_position)
        m.add_separator()
        m.add_command(label="Exit", command=self.quit)
        x = e.x_root if e else self.root.winfo_rootx()
        y = e.y_root if e else self.root.winfo_rooty()
        self.menu_open = True
        try:
            if self.hwnd:
                user32.SetForegroundWindow(self.hwnd)
            m.tk_popup(x, y)
        finally:
            m.grab_release()
            self.menu_open = False

    def refresh_now(self):
        self.next_fetch = 0
        self.start_fetch()

    def open_config_file(self):
        try:
            os.startfile(core.CONFIG_PATH)            # noqa: S606 - opens in Notepad
        except OSError:
            os.startfile(os.path.dirname(core.CONFIG_PATH))

    def set_always_on_top(self, enabled):
        self.cfg["always_on_top"] = bool(enabled)
        self._save_cfg()
        self._apply_topmost()

    def set_autostart(self, enabled):
        try:
            core.set_autostart(enabled)
        except OSError:
            log.exception("autostart")

    def toggle_notifications(self):
        self.cfg["notifications"] = bool(self._var_notif.get())
        self._save_cfg()

    def set_reminder_leads(self):
        chosen = {h for h, var in self._var_leads.items() if var.get()}
        # keep custom values typed into config.json that the menu doesn't offer
        custom = [h for h in core.remind_leads(self.cfg)
                  if not any(abs(h - c) < 1e-6 for c, _ in REMIND_CHOICES)]
        self.cfg["remind_before_hours"] = sorted(set(custom) | chosen, reverse=True)
        self._mark_due_reminders()
        self._save_cfg()

    def set_cfg_flag(self, key, value):
        self.cfg[key] = bool(value)
        if value:
            self._mark_due_reminders()
        self._save_cfg()

    def _mark_due_reminders(self):
        """A newly enabled reminder whose time has already passed (e.g. turning on "1 day
        before" 5 hours before an episode) shouldn't fire a burst of notifications."""
        if self.snapshot:
            st = dict(self.state, reminded=dict(self.state.get("reminded") or {}),
                      aired=dict(self.state.get("aired") or {}), initialized=False)
            core.compute_events(self.snapshot, st, self.cfg)
            self.state["reminded"] = st["reminded"]

    def test_notification(self):
        items = core.display_items(self.snapshot, self.cfg) if self.snapshot else []
        if items:
            it = items[0]
            ev = [{"kind": "test", "media_id": it["id"], "title": f"Test: {it['title']}",
                   "body": f"{it['sub']} · {it['countdown']}", "url": it["url"],
                   "cover": it["cover"], "banner": None}]
        else:
            ev = [{"kind": "test", "media_id": 0, "title": "Anime Widget",
                   "body": "Notifications are working!", "url": None, "cover": None, "banner": None}]
        self._notify(ev, force=True)

    def reset_position(self):
        self.cfg["position"] = None
        self._save_cfg()
        self._geo = None
        self._place()

    def quit(self):
        self.exit_requested = True
        self.root.destroy()

    def _save_cfg(self):
        core.save_config(self.cfg)
        self.cfg_mtime = file_mtime(core.CONFIG_PATH)

    # ------------------------------------------------------------------ settings
    def open_settings(self):
        if self.settings and self.settings.alive():
            self.settings.top.lift()
            self.settings.top.focus_force()
            return
        self.settings = SettingsDialog(self)

    def open_calendar_dialog(self):
        if not self.snapshot:
            return
        if self.calendar_dlg and self.calendar_dlg.alive():
            self.calendar_dlg.close()
        try:
            path, count = core.write_ics(self.snapshot, self.cfg)
        except Exception:  # noqa: BLE001
            log.exception("calendar file")
            return
        self.calendar_dlg = CalendarDialog(self, path, count)

    def apply_account(self, cfg, autostart=None):
        changed = core.profile_key(cfg) != core.profile_key(self.cfg)
        self.cfg = cfg
        self._save_cfg()
        self._apply_topmost()
        if autostart is not None:
            self.set_autostart(autostart)
        if changed:
            self.state = core.load_state(cfg)
            self.snapshot = None
            self.last_error = None
        self.fetching = False
        self.refresh_now()
        self.render(force=True)

    # ------------------------------------------------------------------ data
    def start_fetch(self):
        if self.fetching or not (self.cfg.get("username") or "").strip():
            return
        self.fetching = True
        self._update_status()
        cfg = dict(self.cfg)
        prof = core.profile_key(cfg)
        want_update = (cfg.get("check_updates", True)
                       and time.time() - (self.state.get("update_checked") or 0) > 20 * 3600)

        def work():
            if want_update:
                try:
                    self.q.put(("update", (core.check_latest_release(),)))
                except Exception as err:  # noqa: BLE001 - not important, try again tomorrow
                    log.warning("update check failed: %s", err)
            try:
                snap = core.fetch_snapshot(cfg)
                try:
                    core.download_covers(snap, cfg)
                except Exception:  # noqa: BLE001
                    log.exception("covers")
                self.q.put(("snapshot", (prof, snap)))
            except core.ApiError as err:
                self.q.put(("error", (prof, err)))
            except Exception as err:  # noqa: BLE001
                log.exception("fetch")
                self.q.put(("error", (prof, core.ApiError(f"Unexpected error: {err}"))))

        threading.Thread(target=work, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "snapshot":
                    self._on_snapshot(*payload)
                elif kind == "error":
                    self._on_error(*payload)
                elif kind == "update":
                    self._on_update(*payload)
                elif kind == "validated":
                    dlg, cfg, err, auto = payload
                    if dlg.alive():
                        dlg.on_validated(cfg, err, auto)
        except queue.Empty:
            pass
        self.root.after(250, self._poll_queue)

    def _on_snapshot(self, prof, snap):
        if prof != core.profile_key(self.cfg):
            return
        self.fetching = False
        self.events_hold_until = 0
        now = time.time()
        first = not self.state.get("initialized")
        events = core.compute_events(snap, self.state, self.cfg, now)
        core.prune_state(snap, self.state)
        self.state["initialized"] = True
        self.state["snapshot"] = snap
        try:
            core.save_state(self.state)
        except OSError:
            log.exception("save_state")
        self.snapshot = snap
        self.last_error = None
        try:
            core.write_ics(snap, self.cfg, now)
        except Exception:  # noqa: BLE001
            log.exception("calendar file")
        log.info("updated: %s entries, %s scheduled", snap.get("list_count"),
                 len(core.display_items(snap, self.cfg, now)))
        if first:
            n = len(core.display_items(snap, self.cfg, now))
            self._notify([{"kind": "welcome", "media_id": 0, "title": "Anime Widget is running",
                           "body": f"Tracking {snap.get('list_count', 0)} anime from your list "
                                   f"({n} scheduled). You'll be notified about new episodes and seasons.",
                           "url": (snap.get("user") or {}).get("url"), "cover": None, "banner": None}])
        elif events:
            self._notify(events)
        try:
            interval = max(15, int(self.cfg.get("refresh_minutes", 60))) * 60
        except (TypeError, ValueError):
            interval = 3600
        nxt = now + interval
        soon = core.soonest_airing(snap, now)
        if soon and soon + 300 < nxt:          # re-check right after the next episode airs
            nxt = max(soon + 300, now + 120)
        self.next_fetch = nxt
        self.photos.clear()
        self.render(force=True)

    def _on_update(self, result):
        self.state["update_checked"] = time.time()
        self.update_info = result
        self.state["update_available"] = list(result) if result else None
        if result:
            tag, url = result
            log.info("update available: %s", tag)
            if self.state.get("update_notified") != tag:
                self.state["update_notified"] = tag
                self._notify([{"kind": "update", "media_id": 0,
                               "title": f"Anime Widget {tag} is available",
                               "body": f"You have v{core.VERSION}. See what's new and download it.",
                               "url": url, "cover": None, "banner": None, "button": "Download"}])
        try:
            core.save_state(self.state)
        except OSError:
            log.exception("save_state")

    def _on_error(self, prof, err):
        if prof != core.profile_key(self.cfg):
            return
        self.fetching = False
        self.events_hold_until = 0          # offline: go on with the saved data
        self.last_error = err
        log.warning("update failed: %s", err)
        self.next_fetch = time.time() + (180 if err.offline else 1800 if err.fatal else 600)
        self.render(force=not self.snapshot)

    def _notify(self, events, force=False):
        if not events or not (force or self.cfg.get("notifications", True)):
            return
        wait = 60 - system_uptime()         # right after Windows starts: let the desktop settle
        if wait > 0 and not force:
            self.root.after(int(wait * 1000), lambda: self._notify(events))
            return
        url = ((self.snapshot or {}).get("user") or {}).get("url")
        button = "Open on AniList" if self.cfg.get("platform") == "anilist" else "Open on MAL"
        threading.Thread(target=core.send_events, args=(events, url, button), daemon=True).start()

    def _check_config_file(self):
        m = file_mtime(core.CONFIG_PATH)
        if not m or m == self.cfg_mtime:
            return
        old = self.cfg
        self.cfg = core.load_config()
        self.cfg_mtime = file_mtime(core.CONFIG_PATH)
        log.info("config.json changed - reloading")
        if core.profile_key(old) != core.profile_key(self.cfg):
            self.state = core.load_state(self.cfg)
            self.snapshot = None
            self.last_error = None
            self.next_fetch = 0
        elif (old.get("sequel_formats") != self.cfg.get("sequel_formats")
              or old.get("mal_client_id") != self.cfg.get("mal_client_id")):
            self.next_fetch = 0
        elif old.get("refresh_minutes") != self.cfg.get("refresh_minutes"):
            self.next_fetch = time.time() + 5
        self._apply_opacity()
        self._apply_topmost()
        self._update_view_button()
        self.photos.clear()
        if (old.get("theme") != self.cfg.get("theme") or old.get("width") != self.cfg.get("width")
                or any(old.get(k, True) != self.cfg.get(k, True) for k, _, _ in FILTERS)):
            self._theme = apply_palette(self.cfg.get("theme", "dark"))
            self._rebuild_ui()
        self._geo = None
        self.render(force=True)

    def _tick(self):
        now = time.time()
        try:
            if now - self.last_tick > 120:            # the PC woke up from sleep
                self.next_fetch = min(self.next_fetch, now + 20)
                self.events_hold_until = now + 90
            self.last_tick = now
            self._check_config_file()
            if self.cfg.get("theme") == "auto" and resolve_theme("auto") != self._theme:
                self._theme = apply_palette("auto")       # Windows switched light/dark
                self._rebuild_ui()
            if self.snapshot and self.state.get("initialized") and now >= self.events_hold_until:
                before = self._state_sig()
                events = core.compute_events(self.snapshot, self.state, self.cfg, now)
                if events or self._state_sig() != before:
                    core.save_state(self.state)
                if events:
                    self._notify(events)
            if now >= self.next_fetch and not self.fetching:
                self.start_fetch()
            self.render()
        except Exception:  # noqa: BLE001
            log.exception("tick")
        self.root.after(15000, self._tick)

    def _state_sig(self):
        """What compute_events may change between fetches (to know when to save state.json)."""
        st = self.state
        return (tuple(sorted(st.get("reminded") or {})), st.get("nudge_day"),
                repr(sorted((st.get("behind") or {}).items())))

    def run(self):
        self.root.mainloop()


# --------------------------------------------------------------------------- #
# settings window
# --------------------------------------------------------------------------- #

class SettingsDialog:
    def __init__(self, app: AnimeWidget):
        self.app = app
        cfg = app.cfg
        px = app.px
        first_run = not (cfg.get("username") or "").strip()
        top = self.top = tk.Toplevel(app.root)
        top.withdraw()
        top.title("Anime Widget – account")
        top.configure(bg=BG_DLG)
        top.resizable(False, False)
        if app.icon_ico:
            try:
                top.iconbitmap(app.icon_ico)
            except tk.TclError:
                pass
        body = tk.Frame(top, bg=BG_DLG)
        body.pack(padx=px(20), pady=px(18))

        def label(text, row, **kw):
            tk.Label(body, text=text, font=app.f_small, fg=FG_DIM, bg=BG_DLG, anchor="w", **kw).grid(
                row=row, column=0, sticky="w", pady=px(5), padx=(0, px(12)))

        tk.Label(body, text="Connect your anime list", font=app.f_head, fg=FG,
                 bg=BG_DLG).grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(body, text="Your list must be public. No password needed.",
                 font=app.f_sub, fg=FG_FAINT, bg=BG_DLG).grid(row=1, column=0, columnspan=2,
                                                             sticky="w", pady=(px(2), px(12)))
        label("Platform", 2)
        self.var_platform = tk.StringVar(master=top, value=cfg.get("platform", "mal"))
        plat = tk.Frame(body, bg=BG_DLG)
        plat.grid(row=2, column=1, sticky="w")
        for val, text in (("mal", "MyAnimeList"), ("anilist", "AniList")):
            tk.Radiobutton(plat, text=text, value=val, variable=self.var_platform,
                           command=self._toggle, font=app.f_small, bg=BG_DLG, fg=FG,
                           selectcolor=BG_FIELD, activebackground=BG_DLG, activeforeground=FG,
                           highlightthickness=0, bd=0).pack(side="left", padx=(0, px(14)))

        def entry(var, row):
            e = tk.Entry(body, textvariable=var, font=app.f_small, bg=BG_FIELD, fg=FG,
                         insertbackground=FG, relief="flat", width=30,
                         disabledbackground=BG_DLG, disabledforeground=FG_FAINT,
                         highlightthickness=1, highlightbackground=BORDER, highlightcolor=C_WATCH)
            e.grid(row=row, column=1, sticky="we", pady=px(5), ipady=px(4))
            return e

        label("Username", 3)
        self.var_user = tk.StringVar(master=top, value=cfg.get("username", ""))
        self.e_user = entry(self.var_user, 3)
        label("MAL Client ID", 4)
        self.var_cid = tk.StringVar(master=top, value=cfg.get("mal_client_id", ""))
        self.e_cid = entry(self.var_cid, 4)
        self.hint = tk.Label(body, text="Optional – only if your MAL list is private.\n"
                                        "Get one for free at myanimelist.net/apiconfig",
                             font=app.f_tiny, fg=FG_FAINT, bg=BG_DLG, justify="left", cursor="hand2")
        self.hint.grid(row=5, column=1, sticky="w")
        self.hint.bind("<ButtonRelease-1>",
                       lambda e: webbrowser.open("https://myanimelist.net/apiconfig"))

        def check(text, var, row, pady=0):
            tk.Checkbutton(body, text=text, variable=var, font=app.f_small, bg=BG_DLG, fg=FG,
                           selectcolor=BG_FIELD, activebackground=BG_DLG, activeforeground=FG,
                           highlightthickness=0, bd=0).grid(row=row, column=0, columnspan=2,
                                                            sticky="w", pady=(pady, 0))

        self.var_auto = tk.BooleanVar(master=top, value=True if first_run else core.is_autostart())
        check("Start automatically with Windows", self.var_auto, 6, px(12))
        self.var_top = tk.BooleanVar(master=top, value=bool(cfg.get("always_on_top", False)))
        check("Always on top (stay visible above other windows)", self.var_top, 7, px(4))

        self.status = tk.Label(body, text="", font=app.f_small, fg=FG_DIM, bg=BG_DLG,
                               justify="left", wraplength=px(380))
        self.status.grid(row=8, column=0, columnspan=2, sticky="w", pady=(px(10), 0))

        btns = tk.Frame(body, bg=BG_DLG)
        btns.grid(row=9, column=0, columnspan=2, sticky="e", pady=(px(12), 0))
        self.b_cancel = tk.Button(btns, text="Cancel", command=self.close, font=app.f_small,
                                  bg=BG_FIELD, fg=FG, activebackground=BG_HOVER, activeforeground=FG,
                                  relief="flat", bd=0, padx=px(14), pady=px(5), cursor="hand2")
        self.b_cancel.pack(side="right")
        self.b_save = tk.Button(btns, text="Save", command=self.save, font=app.f_small,
                                bg=C_WATCH, fg=BTN_FG, activebackground=BTN_ACTIVE,
                                activeforeground=BTN_FG, relief="flat", bd=0,
                                padx=px(16), pady=px(5), cursor="hand2")
        self.b_save.pack(side="right", padx=(0, px(8)))

        top.bind("<Return>", lambda e: self.save())
        top.bind("<Escape>", lambda e: self.close())
        top.protocol("WM_DELETE_WINDOW", self.close)
        self._toggle()
        top.update_idletasks()
        try:   # title bar matching the theme (Windows 11)
            hwnd = user32.GetParent(top.winfo_id()) or top.winfo_id()
            dark = ctypes.c_int(1 if IS_DARK else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 20, ctypes.byref(dark), 4)
        except Exception:  # noqa: BLE001
            pass
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        top.geometry(f"+{(top.winfo_screenwidth() - w) // 2}+{(top.winfo_screenheight() - h) // 3}")
        top.deiconify()
        top.attributes("-topmost", True)
        top.after(300, lambda: top.attributes("-topmost", False) if self.alive() else None)
        top.focus_force()
        self.e_user.focus_set()

    def alive(self):
        try:
            return bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def _toggle(self):
        mal = self.var_platform.get() == "mal"
        self.e_cid.configure(state="normal" if mal else "disabled")

    def save(self):
        user = self.var_user.get().strip()
        if not user:
            self.status.configure(text="Enter your username.", fg=C_ERR)
            return
        cfg = dict(self.app.cfg, platform=self.var_platform.get(), username=user,
                   mal_client_id=self.var_cid.get().strip(),
                   always_on_top=bool(self.var_top.get()))
        auto = bool(self.var_auto.get())
        self.status.configure(text="Checking account…", fg=FG_DIM)
        self.b_save.configure(state="disabled")

        def work():
            err = None
            try:
                core.validate_account(cfg)
            except Exception as e:  # noqa: BLE001
                err = e
            self.app.q.put(("validated", (self, cfg, err, auto)))

        threading.Thread(target=work, daemon=True).start()

    def on_validated(self, cfg, err, auto):
        self.b_save.configure(state="normal")
        if err is not None and not getattr(err, "offline", False):
            self.status.configure(text=str(err), fg=C_ERR)
            return
        self.app.apply_account(cfg, autostart=auto)
        self.close()

    def close(self):
        try:
            self.top.destroy()
        except tk.TclError:
            pass


# --------------------------------------------------------------------------- #
# "Add to Windows calendar" window
# --------------------------------------------------------------------------- #

class CalendarDialog:
    def __init__(self, app: AnimeWidget, path, count):
        self.app, self.path = app, path
        px = app.px
        top = self.top = tk.Toplevel(app.root)
        top.withdraw()
        top.title("Anime Widget – calendar")
        top.configure(bg=BG_DLG)
        top.resizable(False, False)
        if app.icon_ico:
            try:
                top.iconbitmap(app.icon_ico)
            except tk.TclError:
                pass
        body = tk.Frame(top, bg=BG_DLG)
        body.pack(padx=px(20), pady=px(18))
        wrap = px(400)

        def text(t, font=None, fg=None, pady=(0, 0)):
            tk.Label(body, text=t, font=font or app.f_small, fg=fg or FG_DIM, bg=BG_DLG,
                     justify="left", anchor="w", wraplength=wrap).pack(fill="x", pady=pady)

        def button(parent, label, cmd, primary=False, side="right"):
            b = tk.Button(parent, text=label, command=cmd, font=app.f_small,
                          bg=C_WATCH if primary else BG_FIELD, fg=BTN_FG if primary else FG,
                          activebackground=BTN_ACTIVE if primary else BG_HOVER,
                          activeforeground=BTN_FG if primary else FG, relief="flat", bd=0,
                          padx=px(14), pady=px(5), cursor="hand2")
            b.pack(side=side, padx=(px(10), 0))
            return b

        def step(n, title, detail, label=None, cmd=None):
            row = tk.Frame(body, bg=BG_DLG)
            row.pack(fill="x", pady=(0, px(12)))
            d = px(22)
            c = tk.Canvas(row, width=d, height=d, bg=BG_DLG, highlightthickness=0)
            c.create_oval(0, 0, d - 1, d - 1, fill=C_WATCH, outline="")
            c.create_text(d // 2, d // 2, text=str(n), fill=BTN_FG, font=app.f_badge)
            c.pack(side="left", anchor="n", padx=(0, px(10)))
            b = button(row, label, cmd, primary=(n == 1)) if label else None
            txt = tk.Frame(row, bg=BG_DLG)
            txt.pack(side="left", fill="x", expand=True)
            tk.Label(txt, text=title, font=app.f_badge, fg=FG, bg=BG_DLG, anchor="w",
                     justify="left", wraplength=px(260)).pack(fill="x")
            tk.Label(txt, text=detail, font=app.f_small, fg=FG_DIM, bg=BG_DLG, anchor="w",
                     justify="left", wraplength=px(260)).pack(fill="x")
            return b

        text("Add your anime to the Windows calendar", app.f_head, FG)
        text(f"{count} episodes for the next 4 months, each at its airing time. "
             "It takes 3 steps in Outlook:", pady=(px(4), px(14)))
        step(1, "Open Outlook", "Then click the Calendar icon in the bar on the left.",
             "Open Outlook", self.open_outlook)
        step(2, "Click “Add calendar”, then “Upload from file”",
             "“Add calendar” is on the left, under the small month.")
        self.b_copy = step(3, "Click “Browse”, paste the file and import",
                           "Paste with Ctrl+V into the “File name” box, press Enter, pick your "
                           "calendar and click “Import”.", "Copy file path", self.copy_path)
        text("Done: the episodes show up in Outlook on their days.", fg=C_NEW, pady=(0, px(10)))
        text(f"The file:  {self._friendly(path)}  (the widget keeps it up to date; upload it "
             "again later to add new episodes).", fg=FG_FAINT)
        text("Google Calendar instead: calendar.google.com → Settings → Import & export → "
             "Import → the same file.", fg=FG_FAINT, pady=(px(4), 0))

        btns = tk.Frame(body, bg=BG_DLG)
        btns.pack(fill="x", pady=(px(14), 0))
        button(btns, "Close", self.close)
        button(btns, "Show the file in its folder", self.show_in_folder)

        top.bind("<Escape>", lambda ev: self.close())
        top.protocol("WM_DELETE_WINDOW", self.close)
        top.update_idletasks()
        try:   # title bar matching the theme (Windows 11)
            hwnd = user32.GetParent(top.winfo_id()) or top.winfo_id()
            dark = ctypes.c_int(1 if IS_DARK else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(hwnd), 20, ctypes.byref(dark), 4)
        except Exception:  # noqa: BLE001
            pass
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        top.geometry(f"+{(top.winfo_screenwidth() - w) // 2}+{(top.winfo_screenheight() - h) // 3}")
        top.deiconify()
        top.attributes("-topmost", True)
        top.after(300, lambda: top.attributes("-topmost", False) if self.alive() else None)
        top.focus_force()

    @staticmethod
    def _friendly(path):
        """'Documents › Anime Widget › anime_calendar.ics' instead of the full path."""
        docs = core._documents_dir()
        if docs and os.path.normcase(path).startswith(os.path.normcase(docs) + os.sep):
            rest = os.path.relpath(path, docs).split(os.sep)
            return " › ".join(["Documents"] + rest)
        return path

    OUTLOOK_APP = r"shell:AppsFolder\Microsoft.OutlookForWindows_8wekyb3d8bbwe!Microsoft.OutlookforWindows"

    def open_outlook(self):
        """The new Outlook (Windows 11), else classic Outlook, else Outlook on the web."""
        import subprocess
        import winreg
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "ms-outlook"))
            subprocess.Popen(["explorer.exe", self.OUTLOOK_APP])
            return
        except OSError:
            pass
        try:
            os.startfile("outlook.exe")         # noqa: S606 - classic Outlook, if installed
        except OSError:
            webbrowser.open("https://outlook.live.com/calendar/")

    def copy_path(self):
        try:
            self.top.clipboard_clear()
            self.top.clipboard_append(os.path.normpath(self.path))
            self.top.update()
            self.b_copy.configure(text="Copied ✓")
            self.top.after(2500, lambda: self.alive() and self.b_copy.configure(text="Copy file path"))
        except tk.TclError:
            pass

    def show_in_folder(self):
        try:
            import subprocess
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.path)])
        except OSError:
            os.startfile(os.path.dirname(self.path))

    def alive(self):
        try:
            return bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def close(self):
        try:
            self.top.destroy()
        except tk.TclError:
            pass


# --------------------------------------------------------------------------- #

def setup_logging():
    os.makedirs(core.DATA_DIR, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(core.LOG_PATH, maxBytes=512_000,
                                                   backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)


def main():
    setup_logging()
    set_dpi_awareness()
    mutex = single_instance()
    if mutex is None:
        try:
            core.show_toast("Anime Widget is already running",
                            "Find it on your desktop (press Win+D).")
        except Exception:  # noqa: BLE001
            pass
        return
    _png, ico = ensure_icon_files()
    log.info("started (v%s, Pillow=%s)", core.VERSION, HAVE_PIL)
    core.set_process_app_id()
    try:
        if core.ensure_start_menu_shortcut():
            log.info("Start menu shortcut written (notifications show the app's name and icon)")
    except Exception:  # noqa: BLE001
        log.exception("Start menu shortcut")
    try:
        if core.repair_autostart():
            log.info("start with Windows: added the Task Manager entry (Enabled)")
    except Exception:  # noqa: BLE001
        log.exception("autostart repair")
    while True:
        app = AnimeWidget(ico)
        app.run()
        if app.exit_requested:
            break
        # the window was destroyed from outside (e.g. explorer.exe restarted) -> rebuild it
        log.warning("window closed from outside - restarting in 5 s")
        time.sleep(5)


if __name__ == "__main__":
    main()
