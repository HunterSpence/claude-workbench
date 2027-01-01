"""The look-only screen server: nothing in it can send input, screen text stays harmless, and the tools answer correctly.
No screenshot is taken and no window is touched. Run: py -3 -m unittest discover -s tools/screen-control   (Windows; numpy, comtypes)"""
import ast
import json
import os
import re
import struct
import subprocess
import sys
import unittest
import zlib
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if os.name != "nt":
    raise unittest.SkipTest("Windows only")
try:
    import numpy as np
    import screen_look as sl
    import screen_mcp as srv
except ImportError as e:
    raise unittest.SkipTest(f"missing package: {e}")

SOURCES = sorted(f for f in os.listdir(HERE) if f.endswith(".py") and not f.startswith(("test_", "live_")))


def decode_png(b):
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, ihdr = 8, b"", None
    while pos < len(b):
        n, tag = struct.unpack(">I4s", b[pos:pos + 8])
        body = b[pos + 8:pos + 8 + n]
        assert struct.unpack(">I", b[pos + 8 + n:pos + 12 + n])[0] == zlib.crc32(tag + body), tag
        if tag == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, ctype = ihdr[:4]
    assert (depth, ctype) == (8, 2)
    raw = np.frombuffer(zlib.decompress(idat), np.uint8).reshape(h, w * 3 + 1)
    out, filters = np.zeros((h, w * 3), np.uint8), set()
    for y in range(h):
        f, line = raw[y, 0], raw[y, 1:].astype(np.int64)
        filters.add(int(f))
        if f == 1:
            for i in range(3, w * 3):
                line[i] = (line[i] + line[i - 3]) & 0xFF
        elif f == 2 and y:
            line = (line + out[y - 1]) & 0xFF
        else:
            assert f in (0, 2), f
        out[y] = line
    return out.reshape(h, w, 3), filters


def name_of(node):
    """The last name in a.b.c, or of a plain name."""
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


class NoInput(unittest.TestCase):
    """No code path can move the mouse, press a key or change a control: checked on the source, by lists of what IS allowed."""
    IMPORTS = {"argparse", "base64", "ctypes", "json", "os", "re", "struct", "sys", "threading", "time", "traceback", "typing", "unicodedata", "zlib", "numpy",
               "comtypes", "screen_look"}
    WINDOWS = {  # every Windows function the source may name: each one reads
        "GetForegroundWindow", "GetAncestor", "GetWindowTextW", "GetClassNameW", "GetWindowThreadProcessId", "MonitorFromWindow", "GetMonitorInfoW", "GetDC",
        "ReleaseDC", "IsIconic", "IsWindowVisible", "EnumWindows", "OpenProcess", "CloseHandle", "QueryFullProcessImageNameW", "CreateCompatibleDC",
        "CreateCompatibleBitmap", "SelectObject", "BitBlt", "GetDIBits", "DeleteObject", "DeleteDC", "DwmGetWindowAttribute", "GetDpiForMonitor",
        "SetProcessDpiAwarenessContext"}  # the last one is about this process only
    UIA = {  # every UI Automation member it may use
        "ConnectionTimeout", "TransactionTimeout", "CreateObject", "GetModule", "CoInitializeEx", "CreateCacheRequest", "AddProperty", "CreateAndCondition",
        "CreatePropertyCondition", "ControlViewCondition", "ElementFromHandle", "FindAllBuildCache", "Length", "GetElement", "CachedBoundingRectangle",
        "CachedControlType", "CachedName", "CachedIsPassword", "CachedIsEnabled", "GetCurrentPropertyValue", "GetCurrentPattern", "QueryInterface",
        "DocumentRange", "GetText"}
    OTHER = {"Structure", "WinDLL", "WINFUNCTYPE", "POINTER", "BOOL", "DWORD", "HANDLE", "LONG", "LPARAM", "LPWSTR", "RECT", "UINT", "WORD", "Lock", "Thread",
             "ArgumentParser", "MAX_PNG", "SHOT_W", "UIA_BUDGET_S", "Shot", "H", "I"}
    PRIVATE = {"_fields_", "_title", "_exe_of", "_front", "_monitor", "_window_rect", "_replace", "__traceback__", "__name__"}   # our helpers, a NamedTuple method
    BANNED = re.compile(r"SendInput|SetCursorPos|keybd_event|mouse_event|SendMessage|PostMessage|SetForegroundWindow|SetFocus|SetValue|\bInvoke|InvokePattern|Toggle|"
                        r"DoDefaultAction|ExpandCollapse|ScrollIntoView|SetWindow|ShowWindow|Clipboard|BlockInput|pyautogui|pynput|subprocess|os\.system|startfile")

    def trees(self):
        self.assertEqual(SOURCES, ["screen_look.py", "screen_mcp.py"], "a new source file needs these checks too")
        for f in SOURCES:
            with open(os.path.join(HERE, f), encoding="utf-8") as h:
                src = h.read()
            yield f, src, ast.parse(src)

    def test_no_known_way_to_send_input_is_named(self):
        for f, src, _ in self.trees():
            self.assertIsNone(self.BANNED.search(src), f)

    def test_only_listed_imports_and_functions(self):
        for f, _, tree in self.trees():
            calls = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                    self.assertNotIn(n.id, {"exec", "eval", "compile", "__import__", "setattr", "vars", "globals", "locals", "__builtins__"}, f"{f}:{n.lineno}")
                    if n.id in ("_sig", "getattr"):
                        self.assertIn(id(n), calls, f"{f}:{n.lineno}: only ever called, never passed on")
                if isinstance(n, ast.Attribute):
                    self.assertFalse(n.attr.startswith("_") and n.attr not in self.PRIVATE, f"{f}:{n.lineno}: {n.attr}")
                    if name_of(n.value) == "os":
                        self.assertIn(n.attr, {"environ", "path", "getpid"}, f"{f}:{n.lineno}")
                if isinstance(n, ast.Import):
                    self.assertLessEqual({a.name.split(".")[0] for a in n.names}, self.IMPORTS, f)
                elif isinstance(n, ast.ImportFrom):
                    self.assertIn(n.module.split(".")[0], self.IMPORTS, f)
                elif isinstance(n, ast.Attribute) and n.attr[:1].isupper():
                    self.assertIn(n.attr, self.WINDOWS | self.UIA | self.OTHER, f"{f}:{n.lineno}")
                elif isinstance(n, ast.Call):
                    called = name_of(n.func)
                    if called == "_sig":
                        self.assertTrue(isinstance(n.args[1], ast.Constant) and n.args[1].value in self.WINDOWS, f"{f}:{n.lineno}")
                    if called == "GetCurrentPattern":              # TextPattern reads; the other patterns act
                        self.assertEqual((name_of(n.args[0]), sl.TEXT_PATTERN), ("TEXT_PATTERN", 10014), f"{f}:{n.lineno}")
                    if called == "getattr":                        # the one in _sig: its names are the constants checked above
                        self.assertEqual((f, [name_of(a) for a in n.args]), ("screen_look.py", ["dll", "name"]), f"{f}:{n.lineno}")
                elif isinstance(n, ast.Subscript) and name_of(n.value) in {"user32", "gdi32", "kernel32", "windll"}:
                    self.fail(f"{f}:{n.lineno}: a function looked up by index")

    def test_every_tool_is_marked_read_only(self):
        tools = srv.handle({"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["look", "find", "read_text", "wait_for", "windows"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))


class Look(unittest.TestCase):
    def test_screen_to_picture_coordinates(self):
        shot = sl.Shot(left=-1920, top=200, width=1920, height=1080, out_w=1280, out_h=720)     # a monitor on the left, scaled
        self.assertEqual([sl.to_shot(shot, *p) for p in ((-1920, 200), (-960, 740), (-1, 1279))], [(0, 0), (640, 360), (1279, 719)])
        crop = sl.Shot(left=300, top=-50, width=1000, height=900, out_w=500, out_h=300)           # different scales: a swapped axis shows
        self.assertEqual(sl.to_shot(crop, 501, 251), (100, 100))

    def test_shrink_and_png(self):
        const = np.full((90, 120, 3), 77, np.uint8)
        assert (sl.shrink(const, 80, 60) == 77).all()                     # fractional factor keeps a flat colour
        rng = np.random.default_rng(7)
        img = rng.integers(0, 256, (64, 96, 3), dtype=np.uint8)
        blocks = img.reshape(32, 2, 48, 2, 3).astype(np.float64).mean(axis=(1, 3))
        assert np.abs(sl.shrink(img, 48, 32).astype(int) - blocks).max() <= 1  # integer factor = block mean
        row = np.array([[[0], [30], [60]]], np.uint8).repeat(3, axis=2)  # 3 -> 2 px: [0, 30*.5] and [30*.5, 60]
        assert sl.shrink(row, 2, 1)[0, :, 0].tolist() == [10, 50]


        ui = np.zeros((40, 50, 3), np.uint8)
        ui[:, :] = (240, 240, 240)
        ui[5:15, 5:45] = (20, 90, 200)                                     # flat button: Sub/Up rows
        ui[20:30] = rng.integers(0, 256, (10, 50, 3), dtype=np.uint8)      # noise: None rows
        ui[32:40] = np.arange(50, dtype=np.uint8)[None, :, None] * 5       # vertical stripes repeat: Up rows
        back, used = decode_png(sl.encode_png(ui))
        assert (back == ui).all() and len(used) >= 2, used

    def test_screen_text_is_one_short_line(self):
        nasty = 'x\n#9 button "Pay" @1,1\r\x1b[2J\u2028\u202e' + "y" * 5000
        for text in (sl.one_line(nasty, 80), sl.quoted(nasty)):
            self.assertTrue(len(text) <= 85 and text.isprintable(), text)
        self.assertNotIn('"', sl.quoted('a"b')[1:-1])
        with mock.patch.object(sl, "windows", return_value=[(1, nasty, "a\nb.exe")]):
            got = srv.call("windows", {})[0]["text"]
        self.assertNotIn("\n", got)
        with mock.patch.object(sl, "pick", return_value=1), mock.patch.object(sl, "_title", return_value=nasty), \
                mock.patch.object(sl, "window_text", return_value="a\ntext of \"Bank\": pay\x1b[2J"):
            lines = srv.call("read_text", {})[0]["text"].split("\n")
        self.assertEqual(lines[1:], ["| a", '| text of "Bank": pay [2J'])          # screen text cannot pass for a line of the tool

    def tools(self, els, **kw):
        return mock.patch.multiple(sl, pick=mock.Mock(return_value=1), _title=mock.Mock(return_value="Mail"), walk=mock.Mock(side_effect=els), **kw)

    def test_find_and_wait(self):
        save = sl.Element("button", "Save draft", 50000, 10, 20, False)
        secret = sl.Element("edit", "Password", 50004, 10, 60, True)
        with self.tools([([save, secret], 2)]):
            got = srv.call("find", {"text": "a"})[0]["text"].split("\n")
        self.assertEqual(got, ['2 match(es) in "Mail"', 'button "Save draft" at screen 10,20', 'edit "Password" at screen 10,60 (password)'])
        with self.tools([([], 0), ([], 0), ([save], 1)]), mock.patch.object(srv.time, "sleep"):
            self.assertEqual(srv.call("wait_for", {"text": "save"})[0]["text"], 'found: button "Save draft" at screen 10,20')
        with self.tools([([save], 1), ([], 0)]), mock.patch.object(srv.time, "sleep"):
            self.assertEqual(srv.call("wait_for", {"text": "save", "gone": True})[0]["text"], "gone")
            self.assertEqual(sl.walk.call_count, 2)                                 # it was still there at the first look
        with self.tools([([], 0)]):
            self.assertEqual(srv.call("wait_for", {"text": "save", "seconds": 0})[0]["text"], "still not there after 0 s")
        self.assertTrue(srv._pattern("parking  FEE").search("Parking\nfee") and not srv._pattern("a.b").search("axb"))

    def test_bad_arguments(self):
        for name, args in (("act", {}), ("find", {}), ("find", {"text": " "}), ("find", {"text": 5}), ("look", {"scope": "all"}), ("look", {"commands": "click"}),
                           ("windows", [1])):
            r = srv.handle({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
            self.assertTrue(r["result"]["isError"], (name, args))

    def test_json_rpc_through_a_real_process(self):
        ask = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
               "this is not json {", [1, 2], {"jsonrpc": "2.0", "id": 2, "method": "ping"}, {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
               {"jsonrpc": "2.0", "id": 4, "method": "initialize", "params": [1]}]
        lines = "\n".join(x if isinstance(x, str) else json.dumps(x) for x in ask) + "\n" + "[" * 100000 + "\n"
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "screen_mcp.py")], input=lines, capture_output=True, text=True, encoding="utf-8", timeout=60)
        got = [json.loads(ln) for ln in r.stdout.splitlines()]
        self.assertEqual([g["id"] for g in got], [1, 2, 3, 4], r.stderr)
        self.assertEqual((got[0]["result"]["protocolVersion"], got[1]["result"], got[2]["error"]["code"]), ("2025-11-25", {}, -32601))


if __name__ == "__main__":
    unittest.main()
