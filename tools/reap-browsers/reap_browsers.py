#!/usr/bin/env python3
"""reap_browsers.py [--apply] [--log FILE]: close automation browsers whose script died without closing them.

Without --apply it only reports. A test run that crashes in a loop can leave a dozen headless browsers holding several GB.
A browser is closed only when ALL of these hold: it is headless, its profile folder lies directly in the temp folder, the process
that started it is gone, nothing is connected to its DevTools port, and it is older than 15 minutes. A browser a person opened is
never headless and never on a temp profile. Windows, Chrome and Edge; needs psutil. To run it regularly, make a scheduled task.
"""
import argparse
import os
import shutil
import sys
import tempfile
import time

import psutil

MIN_AGE = 15 * 60
TMP = os.path.normcase(os.path.realpath(tempfile.gettempdir()))


def flag(cmd, name):
    return next((c.split("=", 1)[1] for c in cmd if c.startswith(name + "=")), "")


def abandoned(cmd, parent_alive, connected, age, tmp=TMP):
    """-> its profile dir when this browser main process is safe to close, else None. connected(port) -> bool."""
    d = os.path.normcase(os.path.realpath(flag(cmd, "--user-data-dir"))) if flag(cmd, "--user-data-dir") else ""
    if any(c.startswith("--type=") for c in cmd) or not any(c.split("=")[0] == "--headless" for c in cmd):
        return None
    if os.path.dirname(d) != tmp or parent_alive or age < MIN_AGE:
        return None
    port = flag(cmd, "--remote-debugging-port")
    if port == "0":  # the browser picked one itself and wrote it into its profile
        try:
            with open(os.path.join(d, "DevToolsActivePort"), encoding="utf-8") as f:
                port = f.readline().strip()
        except OSError:
            pass
    return None if port.isdigit() and int(port) and connected(int(port)) else d


def main(apply, log=None):
    used = None
    for p in psutil.process_iter(["name", "create_time"]):
        if (p.info["name"] or "").lower() not in ("chrome.exe", "msedge.exe"):
            continue
        try:
            cmd = p.cmdline()
            if any(c.startswith("--type=") for c in cmd):
                continue
            if used is None:
                used = {c.laddr.port for c in psutil.net_connections("tcp") if c.status == "ESTABLISHED"}
            d = abandoned(cmd, p.parent() is not None, used.__contains__, time.time() - p.info["create_time"])  # parent(): None for a reused PID too
            if not d:
                continue
            tree = [p, *p.children(recursive=True)]
            mb = sum(x.memory_info().private for x in tree) >> 20
            if apply:
                for x in tree:
                    try:
                        x.kill()
                    except psutil.Error:
                        pass
                psutil.wait_procs(tree, timeout=5)
                shutil.rmtree(d, ignore_errors=True)
            line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {'closed' if apply else 'would close'} {p.info['name']} pid={p.pid} procs={len(tree)} {mb} MB {os.path.basename(d)}"
            if sys.stdout:  # None under pythonw
                print(line)
            if log:
                with open(log, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
        except psutil.Error:
            continue


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Close abandoned headless browsers; without --apply only report them.")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--log", metavar="FILE")
    args = ap.parse_args()
    main(args.apply, args.log)
