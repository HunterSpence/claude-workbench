#!/usr/bin/env python3
"""test_no_leftovers.py: the blocking hook that 0.3.5 removed leaves no trace in the kit.

Walks `git ls-files` of a kit root (default: this repository; `--root DIR` names another) and fails on any of the names
that hook had: its files, options, logs and settings. The bare word "guard" is fine: articles about hooks use it, and so do
lock files (the crate `scopeguard`). Release history and this file may name them.

Run: py -3 tools/test_no_leftovers.py -v
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REQUIRE = os.environ.get("WB_REQUIRE_ALL") == "1"   # acceptance runs: a missing dependency (git) fails, never skips
ROOT = Path(__file__).resolve().parents[1]

NAMES = ["scripts/guards", "guards/engine", "guards/pretooluse", "guards/rulepacks", "rulepacks", "guard-replay", "guard_replay",
         "guard-heartbeat", "guards.log", "guards_log_dir", "guard_level", "--guard", "guard-config-write", "guard-live",
         "guard-lowered", "guard-control", "guard-activity", "read_flood_guard", "read-flood-guard",
         "gh_write_verbs", "workbench_guard_packs", "write-and-test-a-guard-rule"]
NAME = re.compile("|".join(r"(?<![\w-])" + re.escape(n) + r"(?![a-z])" for n in NAMES), re.I)
MAY_NAME = {"CHANGELOG.md": "release history", "tools/test_no_leftovers.py": "this list"}


def tracked(root):
    r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"git ls-files failed in {root}: {r.stderr.decode(errors='replace').strip()}")
    return [p for p in r.stdout.decode("utf-8").split("\0") if p]


def scan(root, files=None):
    """['path:line: text' or 'path: name', ...] for every occurrence outside MAY_NAME."""
    root, bad = Path(root), []
    for rel in tracked(root) if files is None else files:
        if NAME.search(rel):
            bad.append(f"{rel}: the file name is one of the removed hook's")
        if rel in MAY_NAME:
            continue
        try:
            data = (root / rel).read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8192]:                        # binary: the 61 MB model zip as text would pass the memory cap
            continue
        text = data.decode("utf-8", "replace")
        low = text.lower()
        if not any(n in low for n in NAMES):              # the regex per line is slow on large files
            continue
        bad += [f"{rel}:{n}: {line.strip()[:110]}" for n, line in enumerate(text.splitlines(), 1) if NAME.search(line)]
    return bad


class SelfTest(unittest.TestCase):
    def scan(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in files.items():
                p = Path(tmp) / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8")
            return scan(tmp, list(files))

    def test_the_word_alone_is_fine(self):
        self.assertEqual(self.scan({"docs/knowledge/hooks-and-guards.md": "A guard is a hook that blocks. Guards fail open.\n",
                                    "docs/evidence/hook-and-guard-tests.md": "the guard caught 3; see hooks-and-guards.md\n",
                                    "tools/page-reader/Cargo.lock": 'name = "scopeguard"\n', "a.py": "x = 1  # guard clause\n",
                                    "b.md": "safeguards flagged this message; Guardar; Win32_DeviceGuard\n"}), [])

    def test_every_removed_name_is_found_in_text_in_any_case(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.assertEqual(len(self.scan({"docs/a.md": f"fine\nuse `{name}` here\n"})), 1)
                self.assertEqual(len(self.scan({"docs/a.md": f"{name.upper()}\n"})), 1)

    def test_a_file_name_fails(self):
        self.assertEqual(len(self.scan({"tools/guard-replay/readme.md": "clean text\n"})), 1)

    def test_history_is_allowed_only_in_its_own_file(self):
        self.assertEqual(self.scan({"CHANGELOG.md": "- removed `set --guard` and guard-replay\n"}), [])
        self.assertEqual(len(self.scan({"docs/CHANGELOG.md": "- removed `set --guard`\n"})), 1)


class RealKit(unittest.TestCase):
    def test_the_kit_has_no_leftover_of_the_removed_hook(self):
        try:
            bad = scan(ROOT)
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            if REQUIRE:
                self.fail(f"git is needed under WB_REQUIRE_ALL=1: {e}")
            self.skipTest(f"git is not usable here: {e}")
        self.assertEqual(bad, [], f"{len(bad)} leftover(s):\n" + "\n".join(bad))


def main():
    global ROOT
    argv = sys.argv[:]
    if "--root" in argv:
        i = argv.index("--root")
        ROOT = Path(argv[i + 1]).resolve()
        del argv[i:i + 2]
    unittest.main(module=sys.modules[__name__], argv=argv)


if __name__ == "__main__":
    main()
