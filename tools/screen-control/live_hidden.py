"""Live check of the reading half on a desktop nobody sees: opens its own small window there and asks the server's tools about it.
Run by test_screen_live.py through tools/hidden-desktop; prints one JSON line."""
import ctypes
import json
import os
import statistics
import sys
import threading
import time
from ctypes import wintypes

import screen_mcp as srv
import win32api
import win32con
import win32gui
import win32service

DESKTOP = win32service.GetUserObjectInformation(win32service.GetThreadDesktop(win32api.GetCurrentThreadId()), 2)  # 2 = UOI_NAME
if DESKTOP != sys.argv[1]:
    sys.exit(f"refusing to run on desktop {DESKTOP!r}")
wc = win32gui.WNDCLASS()
wc.lpszClassName, wc.lpfnWndProc, wc.hInstance = "WbLiveTest", {}, win32api.GetModuleHandle(None)
win32gui.RegisterClass(wc)
top = win32gui.CreateWindow("WbLiveTest", "Live test", win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE, 40, 40, 500, 300, 0, 0, wc.hInstance, None)
STYLE = win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_TABSTOP
win32gui.CreateWindow("BUTTON", "Save draft", STYLE, 20, 20, 120, 30, top, 1, wc.hInstance, None)
win32gui.CreateWindow("EDIT", "hello", STYLE | win32con.WS_BORDER, 20, 70, 200, 24, top, 2, wc.hInstance, None)
win32gui.CreateWindow("EDIT", "topsecret", STYLE | win32con.WS_BORDER | win32con.ES_PASSWORD, 20, 110, 200, 24, top, 3, wc.hInstance, None)
win32gui.CreateWindow("STATIC", "Ticket saved", win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 150, 200, 24, top, 4, wc.hInstance, None)
result = {"desktop": DESKTOP}
W = {"window": "Live test"}


def ask(name, **args):
    return srv.call(name, args)[0]["text"]


def work():
    try:
        import comtypes
        comtypes.CoInitializeEx(0)
        ms = []
        for _ in range(20):
            t = time.perf_counter()
            result["find"] = ask("find", text="save", **W)
            ms.append((time.perf_counter() - t) * 1000)
        result["find_ms_median"] = round(statistics.median(ms[1:]), 1)
        result["windows"] = ask("windows")
        result["value"] = ask("find", text="hello", **W)
        result["all"] = ask("find", text="e", **W)
        result["text"] = ask("read_text", **W)
        result["there"] = ask("wait_for", text="ticket saved", **W)
        result["not_there"] = ask("wait_for", text="nothing like it", seconds=0.3, **W)
        result["closed"] = ask("wait_for", text="x", window="No such window", gone=True)
    except Exception as e:
        result["error"] = repr(e)
    print(json.dumps(result), flush=True)
    os._exit(0)


threading.Thread(target=work, daemon=True).start()
msg = wintypes.MSG()
while ctypes.windll.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
    ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))
