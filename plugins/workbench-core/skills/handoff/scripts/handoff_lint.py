#!/usr/bin/env python3
"""handoff_lint.py FILE...: can a fresh session act on this handoff? Exit 0 = yes, 1 = problems, 2 = a file was not read.

Checks: a dated state (`as of YYYY-MM-DD`); a START HERE (or NEXT STEP) section with a numbered or bulleted first command;
an absolute path, and no relative path under `Read these FIRST`; an open-PR or commit reference, or `PRs: none`.
Credentials are not its job: scan the file with secretscan.py.
"""
import re
import sys

STAMP = re.compile(r"\bas of \d{4}-\d{2}-\d{2}(?!\d)", re.I)
ABS = re.compile(r"(?<!\w)[A-Za-z]:[\\/](?![\\/])[^\s`'\")]+|~/[\w.-]+|(?<![\w./:-])/(?:home|Users|srv|opt|mnt|var)/[\w.-]+")
ABS_START = re.compile(r"^(?:[A-Za-z]:[\\/]|~[\\/]|/|https?://)")
STEP = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+\S")
FILE_END = r"\.(?:md|txt|json|ya?ml|toml|py|js|mjs|ts|tsx|sh|ps1|sql|go|rs|java|cs|html|css)"
BARE_FILE = re.compile(rf"(?<![\w./\\~:-])\w[\w./\\-]*{FILE_END}\b")
PR_SHA = re.compile(r"(?<![\w#])#\d{2,6}\b|/pull/\d+|\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b"
                    r"|\b(?:prs?|shas?)\b\W{0,5}(?:none|n/a)\b|\bno (?:open )?prs?\b", re.I)


def under(lines, title):
    """(line number, text, inside a code fence) of everything under a heading matching `title`, its subheadings included."""
    level, fenced = 0, False
    for n, line in enumerate(lines, 1):
        fence = line.lstrip().startswith("```")
        head = None if fenced or fence else re.match(r"(#{1,6})\s+(.*)", line)
        if head:
            depth = len(head[1])
            if level and depth <= level:
                level = 0
            if not level and re.search(title, head[2], re.I):
                level = depth
        elif level and not fence:
            yield n, line, fenced
        fenced ^= fence


def relative(line):
    """The relative file paths a line names: in backticks, as a link target, or bare with a known file ending."""
    quoted = re.findall(r"`([^`\s]+)`", line) + re.findall(r"\]\(([^)\s]+)\)", line)
    rest = re.sub(r"`[^`]*`|\]\([^)]*\)|<[^>]*>", " ", line)
    named = [t for t in quoted if re.search(r"[\\/]", t) or re.search(FILE_END + "$", t)] + BARE_FILE.findall(rest)
    return [t for t in named if "<" not in t and not ABS_START.match(t)]


def lint(text):
    """[(line number, message)]; line 0 = the whole file."""
    lines, found = text.splitlines(), []
    if not STAMP.search(text):
        found.append((0, "no dated state: add `as of YYYY-MM-DD HH:MM TZ` to STATE AT HANDOFF"))
    if not any((fenced and line.strip()) or STEP.match(line) for _, line, fenced in under(lines, r"start here|next step")):
        found.append((0, "no next step: add a START HERE section with a numbered first command"))
    if not ABS.search(text):
        found.append((0, "no absolute path anywhere"))
    found += [(n, f"relative path in Read these FIRST (make it absolute): {path[:60]}")
              for n, line, fenced in under(lines, r"read these first") if not fenced for path in relative(line)]
    if not PR_SHA.search(text):
        found.append((0, "no pull request or commit: name each repository's open PRs (#N) and HEAD SHA, or write `PRs: none`"))
    return found


def main(files):
    if not files or any(f.startswith("-") for f in files):
        print(__doc__.strip())
        return 2
    rc = 0
    for f in files:
        try:
            with open(f, encoding="utf-8-sig", errors="replace") as fh:
                problems = lint(fh.read())
        except OSError as e:
            print(f"{f}: cannot read ({type(e).__name__})")
            rc = 2
            continue
        for n, message in problems:
            print(f"{f}:{n}: {message}" if n else f"{f}: {message}")
        if problems:
            rc = max(rc, 1)
        else:
            print(f"ok {f}")
    return rc


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
