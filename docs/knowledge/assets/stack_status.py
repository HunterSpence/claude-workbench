#!/usr/bin/env python3
"""stack_status.py - one read-only answer to "is my setup in order?". Standard library only.

  py -3 stack_status.py stack.json          every probe at once, then RED lines first. Exit 0 = nothing red, 1 = red, 2 = bad file
  py -3 stack_status.py --self-test

stack.json (see stack.example.json) holds what you WANT: `components` (id, pin, probe = the command that prints the version), `checks`
(id, run, timeout: exit 0 = good) and `fresh` (id, path, max_hours: the file must be younger). A pin matches a version that starts with
it at a dot: "3.13" accepts 3.13.9, not 3.130. A probe that is missing, fails, hangs or prints no version is RED, never silence.
"""
import concurrent.futures
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run(cmd, timeout):
    """(ok, output or reason). Never raises: a dead probe is a finding."""
    exe = shutil.which(cmd[0])      # on Windows this also finds claude.cmd, which subprocess alone does not
    if not exe:
        return False, f"{cmd[0]} not found"
    try:
        p = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, f"no answer in {timeout} s"
    except OSError as e:
        return False, str(e)
    out = (p.stdout + p.stderr).strip()
    return p.returncode == 0, out if p.returncode == 0 else f"exit {p.returncode}: {out[-120:]}"


def component(c):
    ok, out = run(c["probe"], c.get("timeout", 20))
    if not ok:
        return f"{c['id']}: probe failed, {out}"
    m = re.search(r"\d+(?:\.\w+)+", out)
    if not m:
        return f"{c['id']}: no version in {out[:60]!r}"
    if not (m[0] + ".").startswith(c["pin"] + "."):
        return f"{c['id']}: installed {m[0]}, wanted {c['pin']} (owner: {c.get('owner', 'not named')})"


def check(c):
    ok, out = run(c["run"], c.get("timeout", 60))
    if not ok:
        return f"{c['id']}: {out} ({c.get('why', '')})"


def fresh(c):
    try:
        hours = (time.time() - Path(c["path"]).stat().st_mtime) / 3600
    except OSError:
        return f"{c['id']}: {c['path']} is missing"
    if hours > c["max_hours"]:
        return f"{c['id']}: {hours:.0f} h old, limit {c['max_hours']} ({c.get('why', '')})"


def red(stack):
    jobs = [(f, c) for key, f in (("components", component), ("checks", check), ("fresh", fresh)) for c in stack.get(key, [])]
    if not jobs:
        raise ValueError("nothing to check: an empty list must not read as healthy")
    with concurrent.futures.ThreadPoolExecutor(len(jobs)) as ex:
        return len(jobs), [r for r in ex.map(lambda j: j[0](j[1]), jobs) if r]


def self_test():
    py = [sys.executable, "-c"]
    with tempfile.TemporaryDirectory() as d:
        new = Path(d, "new.log")
        new.write_text("x")
        good = {"components": [{"id": "ok", "pin": "3.13", "probe": [*py, "print('v3.13.9')"]}],
                "checks": [{"id": "ok", "run": [*py, "pass"]}], "fresh": [{"id": "ok", "path": str(new), "max_hours": 1}]}
        bad = {"components": [{"id": "drift", "pin": "3.13", "probe": [*py, "print('3.130.1')"]}, {"id": "gone", "pin": "1", "probe": ["no-such-tool"]},
                              {"id": "mute", "pin": "1", "probe": [*py, "print('hello')"]}],
               "checks": [{"id": "fails", "run": [*py, "raise SystemExit(3)"]}, {"id": "hangs", "run": [*py, "import time;time.sleep(30)"], "timeout": 1}],
               "fresh": [{"id": "old", "path": str(new), "max_hours": -1}, {"id": "absent", "path": d + "/none", "max_hours": 1}]}
        assert red(good) == (3, []), red(good)
        names = [r.split(":")[0] for r in red(bad)[1]]
        assert names == ["drift", "gone", "mute", "fails", "hangs", "old", "absent"], names
    try:
        red({})
        raise AssertionError("an empty stack passed")
    except ValueError:
        pass
    print("self-test ok")


def main(argv):
    if argv == ["--self-test"]:
        return self_test() or 0
    try:
        n, lines = red(json.loads(Path(argv[0]).read_text(encoding="utf-8-sig")))
    except (IndexError, OSError, ValueError, KeyError) as e:
        print(f"stack_status: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"{'RED' if lines else 'OK'}: {len(lines)} of {n} checks red")
    for x in lines:
        print(f"- {x}")
    return 1 if lines else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
