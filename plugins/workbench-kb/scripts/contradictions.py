#!/usr/bin/env python3
"""contradictions.py: the write-time warning of a save. WARN ONLY: it never blocks a save and never edits a file.

A list of retired values is derived from the KB's own `SUPERSEDED (date): was X, now Y` lines (`→ now` and `-> now` read
the same): the distinctive tokens of X that Y does not repeat and that occur in at most RARE_DF notes, meaning a token with
a digit (version, port, address, price, ID) or a domain name, but never a bare date or a file name. check() looks only at
the Markdown files the save names, for such a value on a line outside a SUPERSEDED line (that line and its two neighbours
are where the old statement is meant to live) and outside the note that retired it. It needs no registry: kb_facts.py and
_shared/facts.json cover the facts you register by hand.

Cache (one JSON file in the save state folder): per note its mtime, size, a crc32 of every distinctive token and its parsed
pairs; only changed notes are read again. Token text is kept only for pairs, and a credential-shaped pair is dropped whole.
shortcut: plain words, host names without a digit or a dot, bare dates and "v1.7" against "1.7" are not tokens; widen when a
missed value shows up in practice.
"""
import json
import os
import re
import zlib
from collections import Counter
from itertools import chain
from pathlib import Path

import savelock
import secretscan

TOKEN = re.compile(r"[a-z0-9](?:[a-z0-9_.-]*[a-z0-9])?")          # run over LOWERCASED text
PAIR = re.compile(r"SUPERSEDED\W[^\n]*?\bwas\b(?P<x>.+?)(?:→|->|[,;])\s*now\b(?P<y>.*)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
DATE_ONLY = re.compile(r"(?:\d{4}-)?\d{2}-\d{2}$")                   # a day recurs with unrelated meanings
DOMAIN = re.compile(r"\.(?!(?:md|py|jsonl?|ya?ml|sh|ps1|js|ts|txt|log|cmd|exe|html)$)[a-z]{2,6}$")
RARE_DF = 5          # a value in more notes than this is common, so not a retired one
MIN_LEN = 4
MAX_WARN = 20
MAX_BYTES = 1_000_000
VERSION = 1


def _distinct(w):
    return len(w) >= MIN_LEN and not DATE_ONLY.match(w) and (any(c.isdigit() for c in w) or DOMAIN.search(w) is not None)


def _blob(w):
    """An opaque run of letters and digits (not a hex hash: commit ids are real retired values)."""
    return (len(w) >= 24 and w.isalnum() and not all(c in "0123456789abcdef" for c in w)
            and any(c.isdigit() for c in w) and any(c.isalpha() for c in w))


def _tokens(text):
    return {w for w in TOKEN.findall(text.lower()) if _distinct(w)}


def _h(w):
    return zlib.crc32(w.encode())


def parse_pair(line):
    """A was/now line -> (date, was-only distinctive tokens, now-side tokens), else None. A credential-shaped line still
    counts as a pair but yields no tokens."""
    m = PAIR.search(line)
    if not m:
        return None
    d = DATE.search(line[:m.start("x")])
    date = d.group() if d else ""
    if secretscan.scan_text(line):
        return date, [], []
    xt, yt = _tokens(m["x"]), _tokens(m["y"])
    return date, sorted(w for w in xt - yt if not _blob(w)), sorted(yt)


def _index_file(text):
    pairs = []
    if "SUPERSEDED" in text:
        for i, line in enumerate(text.splitlines(), 1):
            p = parse_pair(line) if "SUPERSEDED" in line else None
            if p:
                pairs.append([i, *p])
    return sorted({_h(w) for w in _tokens(text)}), pairs


def _load(cache):
    try:
        j = json.loads(Path(cache).read_text(encoding="utf-8"))
        return j["files"] if j.get("v") == VERSION else {}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def build(kb, cache):
    kb, files, reread, old = Path(kb), {}, 0, _load(cache)
    for root, dirs, names in os.walk(kb):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in names:
            if not n.endswith(".md"):
                continue
            p = Path(root, n)
            try:
                st = p.stat()
                rel = p.relative_to(kb).as_posix()
                o = old.get(rel)
                if o and o[0] == st.st_mtime_ns and o[1] == st.st_size:
                    files[rel] = o
                else:
                    files[rel] = [st.st_mtime_ns, st.st_size, *_index_file(savelock.read_text(p))]
                    reread += 1
            except OSError:
                continue          # vanished mid-walk
    if reread or files.keys() != old.keys():
        try:
            savelock.atomic_write(cache, json.dumps({"v": VERSION, "files": files}, separators=(",", ":")))
        except OSError:
            pass                  # the cache is a shortcut, never a dependency
    df = Counter(chain.from_iterable(f[2] for f in files.values()))
    affirmed = {w for f in files.values() for pr in f[3] for w in pr[3]}   # on a now-side anywhere = current somewhere
    pairs = [(date, rel[:-3], line, [w for w in was if df[_h(w)] <= RARE_DF and w not in affirmed])
             for rel, f in files.items() for line, date, was, _ in f[3]]
    tokens = {}
    for _date, note, line, ws in sorted(pairs):   # the newest retirement owns a value
        for w in ws:
            tokens[w] = (note, line)
    return {"tokens": tokens, "pairs": len(pairs), "reread": reread}


def scan(paths, tokens, root):
    out = []
    for raw in paths:
        p = Path(raw)
        if (p.suffix != ".md" or p.stem == "history" or p.parent.name == "history"
                or not p.is_file() or p.stat().st_size > MAX_BYTES):
            continue
        text = savelock.read_text(p)
        hit = set(TOKEN.findall(text.lower())).intersection(tokens)
        hit = {w for w in hit if not p.as_posix().lower().endswith(f"/{tokens[w][0]}.md".lower())}   # its own note
        if not hit:
            continue
        lines = text.splitlines()
        skip = {j for i, ln in enumerate(lines) if "SUPERSEDED" in ln for j in (i - 1, i, i + 1)}
        try:
            name = p.resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            name = str(p)
        for i, ln in enumerate(lines):
            if i not in skip:
                for w in sorted(hit.intersection(TOKEN.findall(ln.lower()))):
                    out.append({"file": name, "line": i + 1, "value": w, "retired_in": tokens[w][0]})
    return out


def check(paths, kb, cache, root=None):
    reg = build(kb, cache)
    w = scan(list(dict.fromkeys(paths)), reg["tokens"], root or kb)
    return {"warnings": w[:MAX_WARN], "total": len(w), "values": len(reg["tokens"]), "pairs": reg["pairs"]}
