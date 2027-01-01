#!/usr/bin/env python3
"""scrub_scan.py: find personal or sensitive identifiers before the kit is published.

  python tools/scrub_scan.py [PATH ...] [--denylist FILE] [--report SCRUB-REPORT.md] [--root DIR]

Scans text files under the given paths (default: the repository root): in a git work tree EVERY file `git ls-files`
names (tracked plus untracked-not-ignored: what would be published, build/ and dist/ included), elsewhere a walk that
skips .git, caches, virtualenvs and build output. Office files (.docx/.pptx/.xlsx and their macro and template
variants) are scanned through their metadata parts (docProps/core.xml, app.xml, custom.xml) and PNG files through
their tEXt/zTXt/iTXt chunks. Every skipped file is printed with its reason. The scan FAILS (exit 1) when it scanned
no file, when it skipped a binary or NUL-containing file (see below), or when walk mode skipped a directory
it was asked to scan (build output, dependencies, virtualenvs; only VCS metadata and tool caches are skipped quietly,
git mode skips nothing). A binary file this scan cannot read passes in one of two ways: its path and SHA-256 are under
"binaries" in tools/publish-allow.json, which records that a person read it (a changed file fails again), or the run has
--allow-binary, which accepts every binary unread: use that only for a quick look, never before publishing. Two rule sets:
  built-in (G*)  G1 e-mail addresses (example.com/.org/.net, *.example, *.test, *.invalid, localhost and the
                    git@ SSH user are fine)
                 G2 IPv4 addresses (the RFC 5737 documentation ranges, loopback, the unspecified and broadcast
                    addresses and the cloud metadata address are fine)
                 G3 absolute per-user paths: C:\\Users\\<name>, /c/Users/<name>, /mnt/c/Users/<name>, /home/<name>,
                    /Users/<name> (placeholders such as <user>, %USERNAME% and Public are fine)
                 G4 phone numbers
                 G5 double-bracket wiki links (a personal knowledge-base link). The one exception: a link in a file
                    under kb-template/ whose target is a note in kb-template/ (the template links its own notes;
                    kb_index.resolve is the rule). A link there to anything else, and every link elsewhere, is a hit.
                    In a file named Cargo.lock the table header `package` in double brackets is TOML, not a link.
                 G6 credential shapes (the workbench secret scanner's patterns)
                 G7 author metadata in an Office file or PNG (creator, last modified by, company, manager, Author):
                    any value except a generator's default (python-docx, openpyxl, ...)
  denylist (D*)  --denylist FILE or the WORKBENCH_DENYLIST environment variable. One term per line, matched
                 case-insensitively wherever it is not glued to another letter or digit: `_`, `-`, `.` and a camelCase
                 step are boundaries, so foo_term_bar and fooTerm match and footerm does not. A line starting with `re:`
                 is a case-sensitive Python regex (add `(?i)` for case-insensitive); `#` starts a comment. Rule numbers
                 are the line numbers in that file.
A built-in (G) hit is allowed only when the same line contains `scrub-ok:` followed by a reason; allowed hits are still
counted. `scrub-ok:` never silences a denylist (D) hit: a private term has to leave the file. An allowed kb-template link
is read by the denylist without its double brackets (the target text is still matched), so a denylist rule that only
describes the link syntax does not fire on the template's own links.
Output never prints a denylist term: console and report name the rule number instead. The Markdown report names no
matched text at all (only rule, file and line), so it can be published. Exit 1 on any unallowed hit.
"""
import argparse
import hashlib
import ipaddress
import json
import os
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache", ".pytest_cache", ".ruff_cache",
             ".tox", "dist", "build", ".state"}
QUIET_DIRS = {".git", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox"}   # never published content
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tgz", ".7z", ".exe", ".dll",
              ".so", ".dylib", ".pyc", ".db", ".sqlite", ".woff", ".woff2", ".ttf", ".otf", ".docx", ".xlsx", ".pptx"}
ALLOW = re.compile(r"scrub-ok:\s*\S")
OOXML_EXT = {".docx", ".docm", ".dotx", ".dotm", ".pptx", ".pptm", ".potx", ".potm", ".xlsx", ".xlsm", ".xltx", ".xltm"}
OOXML_PARTS = ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml")
AUTHOR_FIELDS = {"creator", "lastmodifiedby", "company", "manager", "author"}
GENERATOR_DEFAULTS = {"", "python-docx", "python-pptx", "openpyxl", "microsoft office user", "un-named", "unknown"}

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w-])")  # alphabetic TLD, so npm pins like pkg@1.2.3 are not e-mail
_SAFE_MAIL = re.compile(r"(?i)(?:^|\.)(?:example\.(?:com|org|net)|example|test|invalid|localhost)$")
_IPV4 = re.compile(r"(?<![\w.])(\d{1,3}(?:\.\d{1,3}){3})(?![\w.]*\d)")
# Fine to publish: the RFC 5737 documentation ranges (TEST-NET-1/2/3, as integers so this file holds no address),
# loopback, unspecified, broadcast and link-local (the cloud metadata address).
_DOC_NETS = [ipaddress.ip_network((a << 8, 24)) for a in (0xC00002, 0xC63364, 0xCB0071)]


def _ip_ok(ip):
    return any(ip in n for n in _DOC_NETS) or ip.is_loopback or ip.is_unspecified or ip.is_link_local or \
        ip == ipaddress.IPv4Address(2 ** 32 - 1)
_PLACEHOLDER = (r"(?:<[^>\s]{1,20}>|%USERNAME%|%USERPROFILE%|\$USER|\$\{USER\}|\$env:USERNAME|\{\{[A-Z_]+\}\}|"
                r"Public|Default|All Users|user|username|you|me|runner|example|dev|name|USER|USERNAME|\*)")
_USERPATH = re.compile(r"(?i)(?:[A-Za-z]:[\\/]+Users|/mnt/[a-z]/Users|/[a-z]/Users|(?<![\w.~])/Users|(?<![\w.~])/home)"
                       r"[\\/]+(?!" + _PLACEHOLDER + r"(?:[\\/\s\"'`),;:]|$))([^\\/\s\"'`),;:<>]+)")
_PHONE = re.compile(r"(?<![\w.+-])(?:\+\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w.-]*\d)|"
                    r"(?<![\w+])\+\d{11,15}(?!\d)")
_WIKI = re.compile(r"\[\[(?!\s*(?:[\"'{(]|-?[\d.]+\s*,))[^\[\]\n]{1,300}\]\]")      # a list of lists in code is not a link
KB_TEMPLATE = "kb-template"
CARGO_HEADER = "[" + "[package]]"


def kb_template_notes(root):
    """The Markdown notes of kb-template/ as paths relative to it (what a template wikilink may name)."""
    base = Path(root) / KB_TEMPLATE
    return {p.relative_to(base).as_posix() for p in base.rglob("*.md")} if base.is_dir() else set()


def template_link_ok(target, src_rel, notes):
    """True when a wikilink target names a note in `notes`: <t>.md from the template root, beside the source,
    <t>/00-index.md, or a bare name that is the file name of exactly one note. Deliberately stricter than kb_index.resolve
    (no case-folded paths, spaces or titles), so the kit's own links stay canonical; a test holds that whatever this accepts,
    resolve accepts too."""
    t = target.split("|", 1)[0].split("#", 1)[0].strip().replace("\\", "/").strip("/")
    if not t:
        return False
    base = t if t.endswith(".md") else t + ".md"
    src_dir = src_rel.rsplit("/", 1)[0] if "/" in src_rel else "."
    if any(c in notes for c in (base, f"{src_dir}/{base}", f"{t}/00-index.md")):
        return True
    return "/" not in t and sum(1 for n in notes if n.rsplit("/", 1)[-1][:-3].lower() == base[:-3].lower()) == 1


def _secret_patterns(root):
    """The workbench secret scanner's combined pattern (one home), else a small built-in set."""
    sys.path.insert(0, str(root / "plugins" / "workbench-core" / "scripts"))
    sys.dont_write_bytecode = True           # no __pycache__ left in the tree being scanned
    try:
        import secretscan
        return secretscan.scan_text
    except ImportError:
        rx = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_[0-9a-zA-Z]{36}|github_pat_\w{40,}|xox[baprs]-[\w-]{20,}|"
                        r"glpat-[\w-]{20,}|AIza[\w-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
        return lambda text: [(m.start(), m.end()) for m in rx.finditer(text)]


def generic_hits(line, scan_secrets):
    """[(rule, start, end)] for the built-in rules on one line."""
    out = []
    for m in _EMAIL.finditer(line):
        if not _SAFE_MAIL.search(m.group(1)) and not m.group(0).startswith("git@"):   # git@host: the SSH git user
            out.append(("G1", m.start(), m.end()))
    for m in _IPV4.finditer(line):
        try:
            ip = ipaddress.ip_address(m.group(1))
        except ValueError:
            continue
        if not _ip_ok(ip):
            out.append(("G2", m.start(1), m.end(1)))
    out += [("G3", m.start(), m.end()) for m in _USERPATH.finditer(line)]
    out += [("G4", m.start(), m.end()) for m in _PHONE.finditer(line)]
    out += [("G5", m.start(), m.end()) for m in _WIKI.finditer(line)]
    out += [("G6", a, b) for a, b in scan_secrets(line)]
    return out


def load_denylist(path):
    """[(rule id, compiled regex)]. Rule id = D<line number>. Never returns or prints the terms themselves."""
    rules = []
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        try:
            rx = re.compile(s[3:].strip()) if s.startswith("re:") else re.compile(   # boundaries case-sensitive
                r"(?:(?<![A-Za-z0-9])|(?<=[a-z])(?=[A-Z]))(?i:" + re.escape(s) + r")(?:(?![A-Za-z0-9])|(?<=[a-z])(?=[A-Z]))")
        except re.error as e:
            raise SystemExit(f"denylist line {n} is not a valid regex: {e}")
        rules.append((f"D{n}", rx))
    return rules


def git_files(d):
    """The files git would publish from directory d (tracked plus untracked-not-ignored), or None outside a work tree."""
    try:
        r = subprocess.run(["git", "-C", str(d), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sorted({Path(d) / f for f in r.stdout.decode("utf-8", "replace").split("\0") if f})


def iter_files(paths, skip, skipped=None):
    """Files to scan. skipped (a list) receives (path, reason) for each file left out on purpose."""
    skipped = [] if skipped is None else skipped
    for p in paths:
        p = Path(p)
        if p.is_file():
            yield p
            continue
        listed = git_files(p)
        if listed is not None:   # what git would publish: no directory is skipped
            for fp in listed:
                if not fp.is_file():
                    continue
                if fp.resolve() in skip:
                    skipped.append((fp, "excluded (the report or the denylist)"))
                else:
                    yield fp
            continue
        for dirpath, dirs, files in os.walk(p):
            for d in sorted(x for x in dirs if x in SKIP_DIRS):
                skipped.append((Path(dirpath) / d, "directory skipped outside git (.git, caches, build output)"))
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for f in sorted(files):
                fp = Path(dirpath) / f
                if fp.resolve() in skip:
                    skipped.append((fp, "excluded (the report or the denylist)"))
                else:
                    yield fp


def _xml_lines(data):
    """[(field, value)] for every element with text in an XML part."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return [("unparseable", data.decode("utf-8", "replace")[:2000])]
    return [(el.tag.rsplit("}", 1)[-1], el.text.strip()) for el in root.iter() if el.text and el.text.strip()]


def ooxml_fields(fp):
    """[(part, field, value)] from an Office file's metadata parts; raises on a broken zip."""
    out = []
    with zipfile.ZipFile(fp) as z:
        names = set(z.namelist())
        for part in OOXML_PARTS:
            if part in names:
                out += [(part, f, v) for f, v in _xml_lines(z.read(part))]
    return out


def png_fields(fp):
    """[(chunk, keyword, text)] from a PNG's tEXt / zTXt / iTXt chunks; raises when it is not a PNG."""
    b = Path(fp).read_bytes()
    if not b.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG")
    out, i = [], 8
    while i + 8 <= len(b):
        n, kind = struct.unpack(">I4s", b[i:i + 8])
        data = b[i + 8:i + 8 + n]
        i += 12 + n
        if kind == b"tEXt":
            k, _, t = data.partition(b"\0")
            out.append(("tEXt", k.decode("latin-1"), t.decode("latin-1")))
        elif kind == b"zTXt":
            k, _, rest = data.partition(b"\0")
            out.append(("zTXt", k.decode("latin-1"), zlib.decompress(rest[1:]).decode("latin-1", "replace")))
        elif kind == b"iTXt":
            k, _, rest = data.partition(b"\0")
            comp, rest = rest[0], rest[2:]
            _lang, _, rest = rest.partition(b"\0")
            _tk, _, t = rest.partition(b"\0")
            out.append(("iTXt", k.decode("latin-1"), (zlib.decompress(t) if comp else t).decode("utf-8", "replace")))
        elif kind == b"IEND":
            break
    return out


def read_text(fp):
    try:
        b = fp.read_bytes()
    except OSError:
        return None
    if b"\0" in b[:8192]:
        return None
    return b.decode("utf-8", errors="replace")


def _meta_hits(rel, fields, scan_secrets, deny_rules):
    """Hits in (where, field, value) metadata: every value through every rule, plus G7 for author fields."""
    hits = []
    for n, (where, field, value) in enumerate(fields, 1):
        loc = f"{rel}!{where}"
        if field.lower() in AUTHOR_FIELDS and value.strip().lower() not in GENERATOR_DEFAULTS:
            hits.append((loc, n, "G7", False, f"{field} is set"))
        if where.startswith("iTXt") and re.search(r"<dc:creator>\s*<rdf:Seq>\s*<rdf:li[^>]*>\s*[^<\s]", value):
            hits.append((loc, n, "G7", False, "XMP dc:creator is set"))
        line = f"{field}: {value}"
        hits += [(loc, n, rule, False, line[a:b]) for rule, a, b in generic_hits(line, scan_secrets)]
        hits += [(loc, n, rule, False, None) for rule, rx in deny_rules if rx.search(line)]
    return hits


def scan(paths, root, deny_rules, skip=(), skipped=None):
    """-> (files scanned, hits). A hit is (path, line, rule, allowed, shown text) where shown text is the match for a
    built-in rule and None for a denylist rule. skipped (a list) receives (path, reason) for every file not scanned."""
    scan_secrets = _secret_patterns(root)
    hits, nfiles, template_notes = [], 0, None
    skipped = [] if skipped is None else skipped
    skip = {Path(s).resolve() for s in skip}
    for fp in iter_files(paths, skip, skipped):
        try:
            rel = fp.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = fp.as_posix()
        ext = fp.suffix.lower()
        if ext in OOXML_EXT or ext == ".png":
            try:
                fields = ooxml_fields(fp) if ext in OOXML_EXT else [(f"{c}:{k}", k, t) for c, k, t in png_fields(fp)]
            except (OSError, ValueError, zipfile.BadZipFile, zlib.error, struct.error) as e:
                skipped.append((fp, f"binary: unreadable {ext} ({type(e).__name__})"))
                continue
            nfiles += 1
            hits += _meta_hits(rel, fields, scan_secrets, deny_rules)
            continue
        if ext in BINARY_EXT:
            skipped.append((fp, f"binary: {ext} is not scanned"))
            continue
        text = read_text(fp)
        if text is None:
            skipped.append((fp, "binary: NUL bytes or unreadable"))
            continue
        nfiles += 1
        in_template = rel.startswith(KB_TEMPLATE + "/")
        for n, line in enumerate(text.splitlines(), 1):
            ok = bool(ALLOW.search(line))
            seen = line
            for rule, a, b in generic_hits(line, scan_secrets):
                if rule == "G5" and fp.name == "Cargo.lock" and line.strip() == CARGO_HEADER:
                    seen = ""                     # the denylist may hold a rule for the link syntax; this line has no other text
                    continue
                if rule == "G5" and in_template:
                    if template_notes is None:
                        template_notes = kb_template_notes(root)
                    if template_link_ok(line[a + 2:b - 2], rel[len(KB_TEMPLATE) + 1:], template_notes):
                        seen = seen[:a] + "  " + seen[a + 2:b - 2] + "  " + seen[b:]   # not a hit; the denylist still reads the target
                        continue
                hits.append((rel, n, rule, ok, line[a:b]))
            for rule, rx in deny_rules:
                if rx.search(seen):
                    hits.append((rel, n, rule, False, None))      # scrub-ok never covers a denylist term
    return nfiles, hits


def checked_binaries(root):
    """{path: sha256} of the binary files a person has read, from tools/publish-allow.json."""
    f = Path(root) / "tools" / "publish-allow.json"
    return {p: b["sha256"] for p, b in json.loads(f.read_text(encoding="utf-8")).get("binaries", {}).items()} if f.is_file() else {}


def write_report(path, nfiles, hits, deny_count):
    bad = [h for h in hits if not h[3]]
    allowed = [h for h in hits if h[3]]
    by_rule = Counter(h[2] for h in bad)
    lines = ["# Scrub report", "", f"- Files scanned: {nfiles}",
             f"- Denylist rules loaded: {deny_count}" + ("" if deny_count else " (no denylist given)"),
             f"- Unallowed hits: {len(bad)}", f"- Allowed hits (`scrub-ok:` with a reason): {len(allowed)}", "",
             "Rules G1-G6 are built in (see `tools/scrub_scan.py`); D<n> is line n of the private denylist, which is "
             "not published. This report names no matched text.", ""]
    if by_rule:
        lines += ["## Unallowed hits by rule", "", "| Rule | Hits |", "|---|---|"]
        lines += [f"| {r} | {c} |" for r, c in sorted(by_rule.items())]
        lines += ["", "## Locations", ""] + [f"- `{h[0]}:{h[1]}` {h[2]}" for h in bad]
    if allowed:
        lines += ["", "## Allowed hits", ""] + [f"- `{h[0]}:{h[1]}` {h[2]}" for h in allowed]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Scan for personal or sensitive identifiers (see the module docstring).")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--denylist", default=os.environ.get("WORKBENCH_DENYLIST"))
    ap.add_argument("--report")
    ap.add_argument("--allow-binary", action="store_true",
                    help="do not fail on skipped binary or NUL-containing files (they are still listed)")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    root = Path(a.root)
    deny = load_denylist(a.denylist) if a.denylist else []
    skip = [x for x in (a.report, a.denylist) if x]
    skipped = []
    nfiles, hits = scan(a.paths or [root], root, deny, skip, skipped)
    bad = [h for h in hits if not h[3]]
    for rel, n, rule, ok, shown in hits:
        if not ok:
            print(f"{rel}:{n}  {rule}" + (f"  {shown[:80]}" if shown is not None else "  (denylist term)"))
    by_reason = {}
    for fp, why in skipped:
        by_reason.setdefault(why, []).append(fp)
    for why, fps in sorted(by_reason.items()):
        print(f"skipped ({why}): {len(fps)}")
        for fp in fps:
            print(f"  {fp.as_posix()}")
    print(f"scanned {nfiles} files, {len(deny)} denylist rules: {len(bad)} unallowed hit(s), "
          f"{len(hits) - len(bad)} allowed by scrub-ok, {len(skipped)} skipped")
    known = {(root / p).resolve(): sha for p, sha in checked_binaries(root).items()}
    binaries = [fp for fp, why in skipped if why.startswith("binary")
                and hashlib.sha256(fp.read_bytes()).hexdigest() != known.get(fp.resolve())]
    skipped_dirs = [fp for fp, why in skipped if why.startswith("directory skipped") and fp.name not in QUIET_DIRS]
    fail = bool(bad)
    if nfiles == 0:
        print("FAIL: no file was scanned (wrong path, or everything was skipped)")
        fail = True
    if binaries and not a.allow_binary:
        print(f"FAIL: {len(binaries)} binary or NUL-containing file(s) could not be scanned: "
              + ", ".join(fp.name for fp in binaries) + ". Remove them, or read each one and record its SHA-256 under "
              "\"binaries\" in tools/publish-allow.json")
        fail = True
    if skipped_dirs:
        print(f"FAIL: walk mode skipped {len(skipped_dirs)} director(ies) it was asked to scan; scan them through git "
              "or pass the paths that matter")
        fail = True
    if a.report:
        write_report(a.report, nfiles, hits, len(deny))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
