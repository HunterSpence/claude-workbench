#!/usr/bin/env python3
"""pin_update.py: write the commit and the SHA-256 values a reader needs into the marked block of UPDATE.md.

  py -3 tools/pin_update.py [--commit REF]   after the release content is committed: pin UPDATE.md to it (default HEAD)
  py -3 tools/pin_update.py --check          exit 1 when the block is damaged, or a value differs from what git holds
  py -3 tools/pin_update.py --check --release    also exit 1 when the block is not filled in yet

Order at a release: commit everything, run this, commit UPDATE.md, tag. UPDATE.md is not in the catalog, so pinning it does
not change what it pins. Before writing, every SHA-256 in that commit's catalog.json is compared with the commit itself.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
FILES = ("catalog.json", "CATALOG.md", "tools/take.py")
EMPTY = "not pinned yet"
START, END = "<!-- pin:start (written by tools/pin_update.py) -->", "<!-- pin:end -->"
BLOCK = re.compile(re.escape(START) + r"\n(.*?)\n" + re.escape(END), re.S)


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if r.returncode:
        raise ValueError(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()[:200]}")
    return r.stdout


def at(root, commit, rel):
    return hashlib.sha256(git(root, "show", f"{commit}:{rel}")).hexdigest()


def block(values):
    rows = [f"| {k if k == 'Commit' else f'`{k}`'} | {v if v == EMPTY else f'`{v}`'} |" for k, v in values.items()]
    return "\n".join([START, "| What | Value (commit id, or SHA-256 of the file) |", "|---|---|", *rows, END])


def read(root):
    """{'Commit': ..., file: ...} from UPDATE.md; raises when the block is missing, doubled or has other rows."""
    text = (Path(root) / "UPDATE.md").read_text(encoding="utf-8")
    found = BLOCK.findall(text)
    if len(found) != 1:
        raise ValueError(f"UPDATE.md must hold exactly one pin block, found {len(found)}")
    values = {k.strip("`"): v.strip("`") for k, v in re.findall(r"^\| (\S+) \| (.+?) \|$", found[0], re.M) if k != "What"}
    if tuple(values) != ("Commit", *FILES):
        raise ValueError(f"the pin block must list Commit, {', '.join(FILES)}; it lists {', '.join(values)}")
    return values


def wrong_catalog(root, commit):
    """Files whose SHA-256 in that commit's catalog.json is not the SHA-256 of the file in that commit."""
    pieces = json.loads(git(root, "show", f"{commit}:catalog.json"))["pieces"]
    files = {f: s for p in pieces for f, s in p["files"].items()}
    feed = "".join(f"{commit}:{f}\n" for f in files).encode()
    out = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"], input=feed, capture_output=True, check=True).stdout
    bad, i = [], 0
    for f, want in files.items():
        head, i = out[i:out.index(b"\n", i)].decode(), out.index(b"\n", i) + 1
        if head.endswith(" missing"):
            bad.append(f)
            continue
        n = int(head.split()[-1])
        if hashlib.sha256(out[i:i + n]).hexdigest() != want:
            bad.append(f)
        i += n + 1
    return bad


def check(root, release=False):
    try:
        v = read(root)
    except (OSError, ValueError) as e:
        return [str(e)]
    if set(v.values()) == {EMPTY}:
        return ["UPDATE.md is not pinned yet: run py -3 tools/pin_update.py"] if release else []
    bad = [f"{k}: {x!r} is not a value" for k, x in v.items() if not re.fullmatch(r"[0-9a-f]{40}" if k == "Commit" else r"[0-9a-f]{64}", x)]
    if bad or not (Path(root) / ".git").exists():        # an unpacked zip has no history to compare with
        return bad
    try:
        git(root, "merge-base", "--is-ancestor", v["Commit"], "HEAD")
        bad = [f"{f}: the SHA-256 in UPDATE.md is not the one at the pinned commit" for f in FILES if at(root, v["Commit"], f) != v[f]]
        return bad + [f"catalog.json at the pinned commit has a wrong SHA-256 for {f}" for f in wrong_catalog(root, v["Commit"])]
    except ValueError as e:
        return [f"the pinned commit is not in this branch's history (a shallow clone also gives this): {e}"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--root", default=str(KIT))
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if a.check:
        bad = check(root, a.release)
        print("\n".join("PROBLEM " + b for b in bad) or "pin: ok")
        return 1 if bad else 0
    try:
        read(root)
        commit = git(root, "rev-parse", "--verify", a.commit + "^{commit}").decode().strip()
        bad = wrong_catalog(root, commit)
        if bad:
            raise ValueError(f"catalog.json at {commit[:12]} is stale for {', '.join(bad[:5])}: rebuild it, commit, then pin")
        values = {"Commit": commit, **{f: at(root, commit, f) for f in FILES}}
    except ValueError as e:
        print("PROBLEM", e)
        return 1
    f = root / "UPDATE.md"
    f.write_text(BLOCK.sub(lambda _: block(values), f.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"UPDATE.md is pinned to {commit}. Commit it, then run: py -3 tools/pin_update.py --check --release")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
