#!/usr/bin/env python3
"""take.py: download ONE piece of this repository into a folder you name, by commit, and check every file.

  py -3 take.py --repo OWNER/claude-workbench --commit <40 hex> --catalog-sha <64 hex> list [--topic NAME]
  py -3 take.py ... show  skill/find
  py -3 take.py ... fetch skill/find --to DIR [--against PATH]
  py -3 take.py ... audit [FOLDER ...]                          this machine beside the whole catalog (reads only, names and hashes)
  py -3 take.py changed %USERPROFILE%\\.claude\\workbench        what this machine changed in an installed kit (reads only, no network)

It installs nothing: `fetch` writes only under DIR, which must be empty or new. `--against` then compares the download with
what you already have (a folder, or a file for a one-file piece) and prints the difference; it changes neither side.
Downloads go through curl (curl.exe on Windows, which uses the Windows certificate store), HTTPS only, no credentials.
Exit codes: 0 done, 2 wrong use, 3 a download failed, 4 a SHA-256 did not match (the file is deleted).
Standalone: Python 3.10+ standard library, no other file of the repository. Commit and SHA values are in UPDATE.md.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

RAW = "https://raw.githubusercontent.com"


class Stop(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def curl():
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    found = str(system) if os.name == "nt" and system.is_file() else shutil.which("curl")
    if not found:
        raise Stop(3, "curl was not found")
    return found


def download(url, dest):
    """Fetch one URL to a file. A separate function so the tests can replace it."""
    r = subprocess.run([curl(), "--fail", "--silent", "--show-error", "--location", "--proto", "=https", "--proto-redir", "=https",
                        "--max-time", "120", "-o", str(dest), url], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Stop(3, f"download failed ({url}): {r.stderr.strip()[:300]}")


def get(a, rel, want, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    download(f"{RAW}/{a.repo}/{a.commit}/{quote(rel)}", dest)
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if got != want.lower():
        dest.unlink()
        raise Stop(4, f"SHA-256 mismatch for {rel}: wanted {want}, got {got}. The file was deleted. Stop and report this.")


def inside(base, rel):
    """base/rel, refusing a path that would leave base (the catalog is data from the network)."""
    p = (base / rel).resolve()
    if base.resolve() not in p.parents:
        raise Stop(2, f"unsafe path in the catalog: {rel}")
    return p


def compare(piece, folder, against):
    """Print new / same / different per file, with a diff for text. against = the local folder, or file for a one-file piece."""
    base = Path(piece["main"]).parent.as_posix()
    for rel in piece["files"]:
        name = rel[len(base) + 1:] if base != "." and rel.startswith(base + "/") else rel
        local = against if against.is_file() and len(piece["files"]) == 1 else against / name
        if not local.is_file():
            print(f"new        {name}")
            continue
        new, old = ((x.read_bytes().replace(b"\r\n", b"\n")) for x in (folder / rel, local))
        print(f"{'same     ' if new == old else 'different'}  {name}")
        if new != old and b"\0" not in new + old:
            diff = difflib.unified_diff(old.decode("utf-8", "replace").splitlines(), new.decode("utf-8", "replace").splitlines(),
                                        "yours/" + name, "kit/" + name, lineterm="", n=1)
            print("\n".join("    " + x for x in diff))


def lf_sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def changed(wb):
    """Files of an installed kit that differ from what its installer put there: the kit copy, the instructions, the plugin cache."""
    try:
        files = json.loads((wb / "state" / "kit-manifest.json").read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError) as e:
        raise Stop(2, f"no record of the installed files in {wb} ({type(e).__name__}): compare by hand") from None
    out = []
    for rel, want in sorted(files.items()):
        kit = wb / "kit" / rel
        if not kit.is_file():
            out.append(f"deleted   kit/{rel}")
        elif lf_sha(kit) != want:
            out.append(f"changed   kit/{rel}")
        mine = wb / rel
        if rel.startswith("instructions/") and mine.is_file() and kit.is_file():       # the installer fills in {{NAMES}}
            parts = re.split(r"\{\{[A-Z_]+\}\}", kit.read_text(encoding="utf-8"))
            if not re.fullmatch(".*?".join(map(re.escape, parts)), mine.read_text(encoding="utf-8"), re.S):
                out.append(f"changed   {rel}")
        if rel.startswith("plugins/"):
            plugin, rest = rel.split("/", 2)[1:]
            for cached in (wb.parent / "plugins" / "cache" / "workbench" / plugin).glob(f"*/{rest}"):
                if lf_sha(cached) != want:
                    out.append(f"changed   plugin cache: {plugin}/{rest}")
    known = {p.replace("\\", "/") for p in files}
    for p in sorted((wb / "instructions").rglob("*")):
        if p.is_file() and p.relative_to(wb).as_posix() not in known:
            out.append(f"added     {p.relative_to(wb).as_posix()}")
    return out


def local_copies(homes):
    """Every skill, agent, rule, output style and hook script under the configuration folders: (kind, name) -> [(where, path)]."""
    out = {}
    for home in homes:
        roots = [(home, home.name)] + [(p, f"plugin {p.parent.name} {p.name}") for p in sorted((home / "plugins" / "cache").glob("*/*/*")) if p.is_dir()]
        for root, where in roots:
            found = [("skill", p.parent.name, p.parent) for p in root.glob("skills/*/SKILL.md")]
            for kind, pattern in (("agent", "agents/*.md"), ("agent", "agents/*.toml"), ("rule", "rules/*.md"), ("style", "output-styles/*.md")):
                found += [(kind, p.stem, p) for p in root.glob(pattern)]
            for kind, name, p in found:
                out.setdefault((kind, name), []).append((where, p))
    return out


def audit(pieces, homes):
    """One line per name: the same here, different here, only in the kit, only here. Nothing is rated: that is for whoever reads it."""
    mine, rows, seen = local_copies(homes), [], set()
    for p in pieces:
        kind, _, name = p["id"].partition("/")
        if kind not in ("skill", "agent", "rule", "style"):
            continue
        seen.add((kind, name))
        size = f"{p['always_loaded_tokens']} tokens always on"
        for where, path in mine.get((kind, name), []):
            base = Path(p["main"]).parent.as_posix() + "/"
            files = {rel[len(base):]: want for rel, want in p["files"].items() if rel.startswith(base)} if path.is_dir() else {path.name: p["files"][p["main"]]}
            there = {r: (path / r if path.is_dir() else path) for r in files}
            off = sum(not f.is_file() or lf_sha(f) != files[r] for r, f in there.items()) if path.suffix != ".toml" else len(files)
            rows.append((("2 different" if off else "1 same"), p["topic"], p["id"], f"{where}: {off} of {len(files)} file(s) differ" if off else where))
        if (kind, name) not in mine:
            rows.append(("3 only in the kit", p["topic"], p["id"], size))
    rows += [("4 only here", "", f"{k}/{n}", ", ".join(w for w, _ in v)) for (k, n), v in mine.items() if (k, n) not in seen]
    twice = [("5 here more than once", "", f"{k}/{n}", ", ".join(w for w, _ in v)) for (k, n), v in mine.items() if len(v) > 1]
    return sorted(rows) + sorted(twice)


def run(a):
    if a.do == "changed":
        found = changed(Path(a.folder))
        print("\n".join(found) or "nothing was changed in the installed kit")
        return
    if not a.repo or not a.commit or not a.catalog_sha:
        raise Stop(2, "--repo, --commit and --catalog-sha are needed for this (see UPDATE.md)")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", a.repo) or not re.fullmatch(r"[0-9a-f]{40}", a.commit) or \
            not re.fullmatch(r"[0-9a-fA-F]{64}", a.catalog_sha):
        raise Stop(2, "--repo is OWNER/NAME, --commit 40 hex characters, --catalog-sha 64 hex characters (see UPDATE.md)")
    work = Path(a.to) if a.do == "fetch" else Path(a.cache)
    if a.do == "fetch" and work.exists() and any(work.iterdir()):
        raise Stop(2, f"{work} is not empty: name a new folder")
    cat = work / "catalog.json"
    get(a, "catalog.json", a.catalog_sha, cat)
    pieces = json.loads(cat.read_text(encoding="utf-8"))["pieces"]
    if a.do == "audit":
        homes = [Path(h) for h in a.folder] or [Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")]
        if missing := [str(h) for h in homes if not h.is_dir()]:
            raise Stop(2, f"no such folder: {', '.join(missing)}")
        last = None
        for state, topic, what, note in audit(pieces, homes):
            if state != last:
                print(f"\n== {state[2:]}")
                last = state
            print(f"{what}  [{topic}]  {note}" if topic else f"{what}  {note}")
        print("\nDifferent is not worse: a difference may be a choice made here. Articles, tests, tools and hooks: see `list`.")
        return
    if a.do == "list":
        for p in pieces:
            if a.topic in (None, p["topic"]) and p["kind"] not in ("guide", "doc"):
                print(f"{p['id']}  [{p['topic']}, {len(p['files'])} file(s), {p['always_loaded_tokens']} tokens always on]  {p['what']}")
        return
    piece = next((p for p in pieces if p["id"] == a.id), None)
    if piece is None:
        raise Stop(2, f"no piece {a.id!r}: use `list`")
    if a.do == "show":
        print(json.dumps(piece, indent=1, ensure_ascii=False))
        return
    for rel, want in piece["files"].items():
        get(a, rel, want, inside(work, rel))
    print(f"{len(piece['files'])} file(s) of {a.id} are in {work}, every SHA-256 matches. Nothing was installed.")
    for need in piece.get("needs", []):
        print(f"needs also: {need} (a kit file this piece names; not downloaded)")
    if a.against:
        compare(piece, work, Path(a.against))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo")
    ap.add_argument("--commit")
    ap.add_argument("--catalog-sha")
    ap.add_argument("--cache", default=".", help="where `list` and `show` keep catalog.json (default: this folder)")
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("list").add_argument("--topic")
    sub.add_parser("show").add_argument("id")
    sub.add_parser("changed").add_argument("folder")
    sub.add_parser("audit").add_argument("folder", nargs="*", help="configuration folders (default: the one of Claude Code)")
    f = sub.add_parser("fetch")
    f.add_argument("id")
    f.add_argument("--to", required=True)
    f.add_argument("--against")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        run(ap.parse_args(argv))
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return e.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
