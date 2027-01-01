"""Reading a Windows screen: screenshot, picture encoding, the controls and the text of a window, and cleaning of everything that comes from
the screen. It only reads: nothing here moves the mouse, presses a key or changes a control, and test_screen_mcp.py checks that."""
import sys

sys.coinit_flags = 0  # COM multithreaded: the UIA walk runs on a worker thread. Must precede any comtypes import.

import ctypes
import os
import struct
import threading
import time
import unicodedata
import zlib
from ctypes import wintypes
from typing import NamedTuple

import numpy as np

LOG_PATH = os.environ.get("SCREEN_CONTROL_LOG")
MAX_ELEMENTS, SHOT_W, MAX_PNG = 120, 1280, 400_000
UIA_BUDGET_S = 1.5

# ---------------------------------------------------------------- log

_log_lock = threading.Lock()


def log(msg):
    if not LOG_PATH:
        return
    try:
        with _log_lock, open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass

# ---------------------------------------------------------------- text from the screen (pure)


def unsafe(ch):
    """Control characters, line ends, lone surrogates and the marks that reorder text."""
    return unicodedata.category(ch) in ("Cc", "Zl", "Zp", "Cs") or ch in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"


def one_line(text, cap):
    """Text that comes from the screen, made safe for the model's input: one line, no control characters, at most `cap` long."""
    text = "".join(" " if unsafe(c) or not c.isprintable() else c for c in str(text)[:cap + 1])
    return text if len(text) <= cap else text[:cap] + "..."


def quoted(name, cap=60):
    """A name from the screen in quotes that it cannot close itself."""
    return '"' + one_line(name, cap).replace('"', "'") + '"'

# ---------------------------------------------------------------- screenshot <-> screen mapping (pure)


class Shot(NamedTuple):
    left: int     # captured rect in physical screen pixels
    top: int
    width: int
    height: int
    out_w: int    # screenshot size sent to the model
    out_h: int


def to_shot(shot, sx, sy):
    return (int((sx - shot.left) * shot.out_w / shot.width), int((sy - shot.top) * shot.out_h / shot.height))

# ---------------------------------------------------------------- image (pure)


def _shrink_axis(a, n_out, axis):
    n = a.shape[axis]
    if n == n_out:
        return a
    if n % n_out == 0 and n // n_out <= 16:  # integer factor: block sum fits uint16
        k = n // n_out
        shape = a.shape[:axis] + (n_out, k) + a.shape[axis + 1:]
        s = a.reshape(shape).sum(axis=axis + 1, dtype=np.uint16)
        return ((s + k // 2) // k).astype(np.uint8)
    # fractional factor: exact box filter via the cumulative sum sampled at fractional edges
    c = np.cumsum(a, axis=axis, dtype=np.float32)
    c = np.concatenate([np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)  # n + 1 entries
    edges = np.arange(n_out + 1, dtype=np.float64) * (n / n_out)
    i = np.minimum(np.floor(edges).astype(np.int64), n - 1)
    f = (edges - i).astype(np.float32)
    shape = [1] * a.ndim
    shape[axis] = n_out + 1
    f = f.reshape(shape)
    lo, hi = np.take(c, i, axis=axis), np.take(c, i + 1, axis=axis)
    val = lo + f * (hi - lo)
    return np.clip(np.round(np.diff(val, axis=axis) / (n / n_out)), 0, 255).astype(np.uint8)


def shrink(img, out_w, out_h):
    """Area-average downscale of an HxWxC uint8 image."""
    return _shrink_axis(_shrink_axis(img, out_h, 0), out_w, 1)


_ABS8 = np.minimum(np.arange(256), 256 - np.arange(256)).astype(np.uint8)  # |byte as int8|


def encode_png(rgb, level=2):
    """HxWx3 uint8 -> PNG bytes. Per row, the cheapest of the None/Sub/Up filters (sum of |signed byte|)."""
    h, w, _ = rgb.shape
    raw = np.ascontiguousarray(rgb).reshape(h, w * 3)
    sub = raw.copy()
    sub[:, 3:] = raw[:, 3:] - raw[:, :-3]
    up = raw.copy()
    up[1:] = raw[1:] - raw[:-1]
    cost = [_ABS8[x].sum(axis=1, dtype=np.int64) for x in (raw, sub, up)]
    choice = np.argmin(np.stack(cost), axis=0).astype(np.uint8)  # 0 None, 1 Sub, 2 Up = PNG filter types
    pick = choice[:, None]
    data = np.empty((h, w * 3 + 1), np.uint8)
    data[:, 0] = choice
    data[:, 1:] = np.where(pick == 0, raw, np.where(pick == 1, sub, up))

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(data.tobytes(), level)) + chunk(b"IEND", b""))

# ---------------------------------------------------------------- Win32


class Element(NamedTuple):
    role: str
    name: str
    ctype: int
    sx: int          # centre, in screen pixels
    sy: int
    password: bool
    value: str = None


user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
H = ctypes.c_void_p


def _sig(dll, name, res, *args):
    f = getattr(dll, name)
    f.restype, f.argtypes = res, list(args)
    return f


GetForegroundWindow = _sig(user32, "GetForegroundWindow", H)
GetAncestor = _sig(user32, "GetAncestor", H, H, wintypes.UINT)
GetWindowTextW = _sig(user32, "GetWindowTextW", ctypes.c_int, H, wintypes.LPWSTR, ctypes.c_int)
GetClassNameW = _sig(user32, "GetClassNameW", ctypes.c_int, H, wintypes.LPWSTR, ctypes.c_int)
GetWindowThreadProcessId = _sig(user32, "GetWindowThreadProcessId", wintypes.DWORD, H, ctypes.POINTER(wintypes.DWORD))
MonitorFromWindow = _sig(user32, "MonitorFromWindow", H, H, wintypes.DWORD)
GetDC = _sig(user32, "GetDC", H, H)
ReleaseDC = _sig(user32, "ReleaseDC", ctypes.c_int, H, H)
IsIconic = _sig(user32, "IsIconic", wintypes.BOOL, H)
IsWindowVisible = _sig(user32, "IsWindowVisible", wintypes.BOOL, H)
OpenProcess = _sig(kernel32, "OpenProcess", H, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
CloseHandle = _sig(kernel32, "CloseHandle", wintypes.BOOL, H)
QueryFullProcessImageNameW = _sig(kernel32, "QueryFullProcessImageNameW", wintypes.BOOL, H, wintypes.DWORD,
                                  wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, H, wintypes.LPARAM)
EnumWindows = _sig(user32, "EnumWindows", wintypes.BOOL, WNDENUMPROC, wintypes.LPARAM)


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


GetMonitorInfoW = _sig(user32, "GetMonitorInfoW", wintypes.BOOL, H, ctypes.POINTER(MONITORINFO))
CreateCompatibleDC = _sig(gdi32, "CreateCompatibleDC", H, H)
CreateCompatibleBitmap = _sig(gdi32, "CreateCompatibleBitmap", H, H, ctypes.c_int, ctypes.c_int)
SelectObject = _sig(gdi32, "SelectObject", H, H, H)
BitBlt = _sig(gdi32, "BitBlt", wintypes.BOOL, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, H,
              ctypes.c_int, ctypes.c_int, wintypes.DWORD)
GetDIBits = _sig(gdi32, "GetDIBits", ctypes.c_int, H, H, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                 ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT)
DeleteObject = _sig(gdi32, "DeleteObject", wintypes.BOOL, H)
DeleteDC = _sig(gdi32, "DeleteDC", wintypes.BOOL, H)


def _exe_of(hwnd):
    pid = wintypes.DWORD()
    GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return os.path.basename(buf.value) if QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        CloseHandle(h)


def _title(hwnd):
    buf = ctypes.create_unicode_buffer(512)
    GetWindowTextW(hwnd, buf, 512)
    return buf.value


def _front():
    fg = GetForegroundWindow()
    return GetAncestor(fg, 2) if fg else None  # GA_ROOT


def _monitor(hwnd):
    mon = MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    GetMonitorInfoW(mon, ctypes.byref(mi))
    r = mi.rcMonitor
    dpi_x, dpi_y = wintypes.UINT(96), wintypes.UINT(96)
    try:
        ctypes.windll.shcore.GetDpiForMonitor(H(mon), 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y))
    except OSError:
        pass
    return (r.left, r.top, r.right, r.bottom), dpi_x.value / 96


def _window_rect(hwnd):
    r = wintypes.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(H(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        return None  # DWMWA_EXTENDED_FRAME_BOUNDS: the visible frame, without the invisible resize borders
    return r.left, r.top, r.right, r.bottom


def grab(left, top, w, h):
    """GDI BitBlt of a screen rect -> HxWx4 BGRA uint8."""
    sdc = GetDC(None)
    mdc = CreateCompatibleDC(sdc)
    bmp = CreateCompatibleBitmap(sdc, w, h)
    try:
        old = SelectObject(mdc, bmp)
        ok = BitBlt(mdc, 0, 0, w, h, sdc, left, top, 0x00CC0020 | 0x40000000)  # SRCCOPY | CAPTUREBLT
        SelectObject(mdc, old)  # GetDIBits wants the bitmap deselected
        if not ok:
            raise OSError("screen capture failed (BitBlt)")
        bi = BITMAPINFOHEADER(biSize=40, biWidth=w, biHeight=-h, biPlanes=1, biBitCount=32)
        buf = np.empty((h, w, 4), np.uint8)
        if GetDIBits(mdc, bmp, 0, h, buf.ctypes.data, ctypes.byref(bi), 0) != h:
            raise OSError("screen capture failed (GetDIBits)")
        return buf
    finally:
        DeleteObject(bmp)
        DeleteDC(mdc)
        ReleaseDC(None, sdc)

# ---------------------------------------------------------------- UI Automation

UIA_PROPS = {"name": 30005, "ctype": 30003, "rect": 30001, "enabled": 30010, "offscreen": 30022,
             "password": 30019, "value": 30045}
# Interactive control types kept in the list. Text is left out: the screenshot already shows it and it would
# crowd clickable controls out of the 120 slots.
ROLES = {50000: "button", 50002: "checkbox", 50003: "combo", 50004: "edit", 50005: "link", 50007: "item",
         50011: "menu", 50013: "radio", 50015: "slider", 50016: "spinner", 50019: "tab", 50024: "treeitem",
         50029: "cell", 50030: "document", 50031: "splitbutton", 50035: "header"}
OTHER = {50020: "text", 50006: "image", 50026: "group", 50033: "pane", 50037: "title bar", 50012: "progress bar"}
TEXT_PATTERN = 10014  # the only UI Automation pattern used here; it reads
_uia_obj, _uia_lock = None, threading.Lock()


def uia():
    global _uia_obj
    with _uia_lock:
        if _uia_obj is None:
            import comtypes.client
            comtypes.client.GetModule("UIAutomationCore.dll")
            from comtypes.gen.UIAutomationClient import CUIAutomation8, IUIAutomation2
            u = comtypes.client.CreateObject(CUIAutomation8, interface=IUIAutomation2)
            u.ConnectionTimeout, u.TransactionTimeout = 1000, 1500  # a hung app cannot hold a call for 20 s
            _uia_obj = u
        return _uia_obj


def _popups_over(fg):
    """Visible top-level windows above the front window that belong to it: its menus, dropdowns, dialogs."""
    pid = wintypes.DWORD()
    GetWindowThreadProcessId(fg, ctypes.byref(pid))
    found = []

    def cb(h, _):
        if h == fg:
            return False
        if IsWindowVisible(h) and len(found) < 4:
            p = wintypes.DWORD()
            GetWindowThreadProcessId(h, ctypes.byref(p))
            cls = ctypes.create_unicode_buffer(64)
            GetClassNameW(h, cls, 64)
            if p.value == pid.value or cls.value == "#32768":
                found.append(h)
        return True
    EnumWindows(WNDENUMPROC(cb), 0)
    return found


def controls(root):
    """[(UIA element, control type, name, rect, password)] of a window and its popups: visible, enabled or not, in one request each."""
    import comtypes
    comtypes.CoInitializeEx(0)
    u = uia()
    cr = u.CreateCacheRequest()
    for pid in UIA_PROPS.values():
        if pid != 30045:
            cr.AddProperty(pid)
    cond = u.CreateAndCondition(u.ControlViewCondition, u.CreatePropertyCondition(UIA_PROPS["offscreen"], False))
    out = []
    for h in _popups_over(root) + [root]:
        arr = u.ElementFromHandle(H(h)).FindAllBuildCache(4, cond, cr)  # TreeScope_Descendants
        for i in range(arr.Length):
            e = arr.GetElement(i)
            rc = e.CachedBoundingRectangle
            if rc.right > rc.left and rc.bottom > rc.top:
                out.append((e, e.CachedControlType, e.CachedName or "", (rc.left, rc.top, rc.right, rc.bottom), bool(e.CachedIsPassword),
                            bool(e.CachedIsEnabled)))
    return out


def walk(root, bounds=None, wanted=None):
    """Controls in reading order, at most MAX_ELEMENTS, and how many there were. Without `wanted`: the usable ones whose centre is inside
    `bounds`. With `wanted` (a pattern): every control whose name or value matches, texts included."""
    found = []
    for e, ctype, name, (l, t, r, b), password, enabled in controls(root):
        x, y = (l + r) // 2, (t + b) // 2
        if wanted is None and (ctype not in ROLES or not enabled):
            continue
        if bounds and not (bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]):
            continue
        found.append((e, Element(ROLES.get(ctype) or OTHER.get(ctype, "control"), name, ctype, x, y, password)))
    found.sort(key=lambda p: (p[1].sy // 12, p[1].sx))
    if wanted is None:
        total, found = len(found), found[:MAX_ELEMENTS]
    out = []
    for e, el in found:
        if el.role == "edit" and not el.password:  # values of plain edits only, never a password field
            try:
                v = e.GetCurrentPropertyValue(UIA_PROPS["value"])
                el = el._replace(value=v if isinstance(v, str) else None)
            except Exception:
                pass
        if wanted is None or wanted.search(el.name) or (el.value and wanted.search(el.value)):
            out.append(el)
    return (out, total) if wanted is None else (out[:MAX_ELEMENTS], len(out))


def window_text(root, limit):
    """The text of a window: its documents when they offer it, else the names of its controls and the values of its edit fields from top
    to bottom. Password fields are left out."""
    from comtypes.gen.UIAutomationClient import IUIAutomationTextPattern
    all_, docs, left = controls(root), [], limit
    for e, ctype, _, _, password, _ in all_:
        if ctype == 50030 and not password and left > 0:
            try:
                got = e.GetCurrentPattern(TEXT_PATTERN).QueryInterface(IUIAutomationTextPattern).DocumentRange.GetText(left)
            except Exception:
                continue  # this control has no text to give
            if got and got.strip():
                docs.append(got)
                left -= len(got)
    if docs:
        return "\n".join(docs)[:limit]
    out = []
    for e, ctype, name, _, password, _ in sorted(all_, key=lambda c: (c[3][1] // 12, c[3][0])):
        value = e.GetCurrentPropertyValue(UIA_PROPS["value"]) if ctype == 50004 and not password else None
        out += [t for t in (name, value) if isinstance(t, str) and t.strip() and not password]
    return "\n".join(dict.fromkeys(out))[:limit]


def windows():
    """[(hwnd, title, exe)] of the visible windows with a title, front to back."""
    out = []

    def cb(h, _):
        cloaked = wintypes.DWORD()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(H(h), 14, ctypes.byref(cloaked), 4)  # DWMWA_CLOAKED: on another desktop or hidden
        if IsWindowVisible(h) and not cloaked.value and _title(h):
            out.append((h, _title(h), _exe_of(h)))
        return True
    EnumWindows(WNDENUMPROC(cb), 0)
    return out


def pick(part=None):
    """The window whose title holds `part`, or the front one."""
    if not part:
        h = _front()
        if not h:
            raise ValueError("no window is in front")
        return h
    for h, title, _ in windows():
        if part.lower() in title.lower():
            return h
    raise ValueError(f"no window with {quoted(part)} in its title")
