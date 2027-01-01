#!/usr/bin/env python3
"""kb_index.py: the knowledge base's search index, one SQLite file (stdlib sqlite3, FTS5).

  note     path, mtime_ns, size, title, ftitle (staleness: kb_search rebuilds when the disk moved on; ftitle = front-matter title)
  chunk    FTS5 over heading-aware chunks with porter stemming (a long note competes paragraph by paragraph)
  notefts  FTS5 over one row per note: path words, title, every heading (the per-note ranking kb_search fuses with chunk)
  section  path, line, heading, rid per chunk, indexed by path (finds a note's sections without scanning the FTS table)
  link     every wikilink outside code and HTML comments, resolved against the KB root (kb_health reports the dead ones)
  meta     built_at, kb_root, fts (whether FTS5 was available), schema (a cache from an older kit is rebuilt), code (this
           file's hash) and chunks (the chunk count)

  kb_index.py build         bring the index up to date: only notes whose text changed are cut into chunks again
  kb_index.py build --full  re-read everything (also automatic: no index, other schema, this file changed, rows missing)
Either way the work happens in a temporary file that is then swapped in, so readers keep the old index meanwhile. A note
is reused only when the hash of its text matches; links are resolved again every time, because a new note can fix an old
dead link. tests/test_index_refresh.py compares a refreshed index with a full one. One difference is possible: two
chunks with exactly the same score may list in another order after a refresh (a full build numbers them by path).
"""
import contextlib
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_audit  # noqa: E402
import savelock  # noqa: E402

MAX_CHARS, OVERLAP = 1000, 150
READERS = 16             # files read at once
SCHEMA = "4"             # 4: note.sha and meta.code (incremental refresh); 3: links resolve ignoring case, by slug and by title (note.ftitle); 2: notefts table added
HEADINGS_MAX = 8000      # characters of headings kept per note in notefts
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_WIKI = re.compile(r"\[\[([^\[\]\n]{1,300})\]\]")
_HEAD = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_FRONT = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_PLACEHOLDER = re.compile(r"^(?:\.\.\.|…)$|/(?:\.\.\.|…)$|<[^<>]*>")   # a template stand-in, not a link: dots, "dir/...", "<name>"
_MOUNT_POINT = 0xA0000003        # IO_REPARSE_TAG_MOUNT_POINT: an NTFS junction


def fts5_ok():
    if os.environ.get("KB_INDEX_NO_FTS5"):   # test hook: exercise the plain-table fallback on a Python that has FTS5
        return False
    con = sqlite3.connect(":memory:")
    try:
        con.execute("create virtual table t using fts5(x)")
        return True
    except sqlite3.Error:
        return False
    finally:
        con.close()


def is_junction(e):
    """True for an NTFS junction (a mount-point reparse point) among os.scandir entries. A OneDrive placeholder is a
    reparse point too, under another tag, and still holds real notes: it is NOT one. Python 3.12+ answers this itself."""
    if hasattr(e, "is_junction"):
        return e.is_junction()
    st = e.stat(follow_symlinks=False)
    return bool(getattr(st, "st_file_attributes", 0) & 0x400) and getattr(st, "st_reparse_tag", _MOUNT_POINT) == _MOUNT_POINT


def _entries():
    """(KB-relative path, DirEntry) of every Markdown file the index covers: the whole KB root except hidden folders,
    daily/ and any junction or symlink to a folder, which would list its notes twice or read notes from outside the KB."""
    stack = [(str(kb_audit.ROOT), "")]
    while stack:
        d, pre = stack.pop()
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    if not (not pre and e.name == "daily") and not is_junction(e):
                        stack.append((e.path, f"{pre}{e.name}/"))
                elif e.name.lower().endswith(".md") and e.is_file():
                    yield pre + e.name, e
            except OSError:
                continue


def notes():
    """Every note the index covers (absolute paths, sorted)."""
    return sorted(Path(e.path) for _rel, e in _entries())


def read_all(paths):
    """{path: text, or None when it cannot be read}, READERS files at a time: on a managed Windows PC the first open of
    a file waits for the virus scanner, and the waits overlap."""
    def one(p):
        try:
            return savelock.read_text(p)
        except OSError:
            return None
    from concurrent.futures import ThreadPoolExecutor   # here: a search imports this file and must not pay for it
    with ThreadPoolExecutor(READERS) as ex:
        return dict(zip(paths, ex.map(one, paths)))


def chunks_for(raw):
    """[(line, heading, body)]: split at headings, then into ~MAX_CHARS windows with OVERLAP, code fences kept whole
    inside a section."""
    out, sec, start, heading, fence = [], [], 1, "", False
    lines = raw.replace("\r\n", "\n").split("\n")

    def flush():
        text = "\n".join(sec).strip()
        i = 0
        while text and i < len(text):
            piece = text[i:i + MAX_CHARS]
            line = start + text[:i].count("\n")
            out.append((line, heading, piece))
            if i + MAX_CHARS >= len(text):
                break
            i += MAX_CHARS - OVERLAP
    for n, ln in enumerate(lines, 1):
        if _FENCE.match(ln):
            fence = not fence
        m = None if fence else _HEAD.match(ln)
        if m:
            flush()
            sec, start, heading = [ln], n, m.group(2)
        else:
            sec.append(ln)
    flush()
    return out


def title_of(raw, path):
    m = re.search(r"(?m)^title:\s*[\"']?([^\"'\n]+)", raw[:2000]) or re.search(r"(?m)^#\s+(.+)$", raw)
    return m.group(1).strip() if m else Path(path).stem


def fm_title(raw):
    """The `title:` line of a note's front matter, else None. A heading is not a title here: a link names a title on
    purpose."""
    m = _FRONT.match(raw[:4000])
    t = m and re.search(r"(?m)^title:[ \t]*[\"']?(.+?)[\"']?[ \t]*$", m.group(1))
    return t.group(1).strip() if t else None


def _uncomment(ln, inside):
    """(the line without HTML-comment text, whether a comment is still open at its end)."""
    out = []
    while ln:
        if inside:
            i = ln.find("-->")
            if i < 0:
                break
            ln, inside = ln[i + 3:], False
        else:
            i = ln.find("<!--")
            if i < 0:
                out.append(ln)
                break
            out.append(ln[:i])
            ln, inside = ln[i + 4:], True
    return "".join(out), inside


def links_for(raw):
    """[(line, raw target)] for every wikilink outside code fences, inline code and HTML comments (one comment may span
    lines). A template stand-in such as dots, 'folder/...' or '<name>' is not a link and is left out."""
    out, fence, comment = [], False, False
    for n, ln in enumerate(raw.split("\n"), 1):
        if not comment and _FENCE.match(ln):
            fence = not fence
            continue
        if fence:
            continue
        ln, comment = _uncomment(re.sub(r"`[^`]*`", "", ln), comment)   # inline code first: a backticked comment opener hides nothing
        for m in _WIKI.finditer(ln):
            if not _PLACEHOLDER.search(m.group(1).split("|", 1)[0].strip()):
                out.append((n, m.group(1)))
    return out


class Names:
    """Index tables over the note paths (and, when given, their front-matter titles), built once so that many links
    resolve against one KB cheaply: file stems and whole paths with case ignored, and titles."""

    def __init__(self, existing, titles=None):
        self.stems, self.lower, self.titles = {}, {}, {}
        for p in existing:
            self.stems.setdefault(Path(p).stem.lower(), []).append(p)
            self.lower.setdefault(p.lower(), []).append(p)
        for p, t in (titles or {}).items():
            if t:
                self.titles.setdefault(" ".join(t.lower().split()), []).append(p)


def stems_of(existing, titles=None):
    """The Names tables for `existing` (note paths), with {path: front-matter title} for the title rule of resolve."""
    return Names(existing, titles)


def resolve(target, src_rel, existing, stems=None):
    """A wikilink target -> the KB-relative path it names, or None. In order: <target>.md from the KB root, beside the
    source and <target>/00-index.md, written exactly, then the same spellings with case ignored and with spaces turned
    into hyphens (My Note -> my-note.md); then a bare name (no folder) that is the file name of exactly ONE note, so a
    link such as bug-cards finds _shared/bug-cards.md; then a front-matter title that exactly ONE note has. A name two
    notes share stays dead at every step: guessing would link to the wrong one. '|alias' and '#heading' parts are
    dropped. Pass `stems` (stems_of(existing, titles)) when resolving many links against one `existing`."""
    t = target.split("|", 1)[0].split("#", 1)[0].strip().replace("\\", "/").strip("/")
    if not t:
        return None
    names = stems if isinstance(stems, Names) else Names(existing)
    src_dir = str(Path(src_rel).parent).replace("\\", "/")
    forms = list(dict.fromkeys((t, re.sub(r"\s+", "-", t))))
    cands = []
    for f in forms:
        base = f if f.lower().endswith(".md") else f + ".md"
        cands += [base, f"{src_dir}/{base}", f"{f}/00-index.md"]
    for cand in cands:
        if cand in existing:
            return cand
    for cand in cands:
        found = names.lower.get(cand.lower(), [])
        if found:
            return found[0] if len(found) == 1 else None
    if "/" not in t:
        for f in forms:
            found = names.stems.get((f[:-3] if f.lower().endswith(".md") else f).lower(), [])
            if found:
                return found[0] if len(found) == 1 else None
    found = names.titles.get(" ".join(t.lower().split()), [])
    return found[0] if len(found) == 1 else None


def disk_rels():
    """The KB-relative paths of every note on disk right now."""
    return {p.relative_to(kb_audit.ROOT).as_posix() for p in notes()}


def live_links(rel, existing, stems=None):
    """The notes that `rel` links to according to its CURRENT text (not the index), resolved against `existing`."""
    raw = savelock.read_text(kb_audit.ROOT / rel)
    stems = stems_of(existing) if stems is None else stems
    return {d for _n, t in links_for(raw) if (d := resolve(t, rel, existing, stems))}


def _code():
    """This file's hash: a changed chunker or link reader makes every stored row suspect."""
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _reusable(db, root, fts):
    """{path: text hash} of the index at `db` when its rows can be kept, else None."""
    if not db.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            meta = dict(con.execute("select k, v from meta"))
            want = (SCHEMA, _code(), root.as_posix(), "1" if fts else "0", str(con.execute("select count(*) from chunk").fetchone()[0]))
            if tuple(meta.get(k) for k in ("schema", "code", "kb_root", "fts", "chunks")) != want:
                return None
            return dict(con.execute("select path, sha from note"))
        finally:
            con.close()
    except sqlite3.Error:
        return None


def build(db=None, full=False):
    """Bring the index up to date (from scratch when `full` or when nothing can be kept). Returns a short status string;
    never leaves a half-built file in place."""
    db = Path(db or kb_audit.index_db())
    db.parent.mkdir(parents=True, exist_ok=True)
    fts = fts5_ok()
    old = None if full else _reusable(db, kb_audit.ROOT, fts)
    try:
        return _write(db, fts, old)
    except sqlite3.Error:
        if old is None:
            raise
        return _write(db, fts, None)   # the old file is damaged in a way the checks did not see


def _write(db, fts, old):
    t0 = time.monotonic()
    root = kb_audit.ROOT
    rels = {p.relative_to(root).as_posix(): p for p in notes()}
    tmp = db.with_name(f"{db.name}.{os.getpid()}.tmp")
    tmp.unlink(missing_ok=True)
    stats = {}
    for rel, p in rels.items():
        with contextlib.suppress(OSError):
            stats[rel] = p.stat()                    # before the read: a later edit then shows as stale
    read = read_all([rels[r] for r in stats])
    texts = {rel: read[rels[rel]] for rel in stats if read[rels[rel]] is not None}
    shas = {rel: hashlib.sha1(raw.encode("utf-8", "surrogatepass")).hexdigest() for rel, raw in texts.items()}
    keep = {rel for rel in texts if (old or {}).get(rel) == shas[rel]}
    if old is not None:
        import shutil
        shutil.copyfile(db, tmp)
    con = sqlite3.connect(tmp)
    try:
        kept_links = {}
        if old is None:
            con.executescript("""
                create table note(path text primary key, mtime_ns int, size int, title text, ftitle text, sha text);
                create table link(src text, line int, raw text, dst text);
                create table section(path text, line int, heading text, rid int);
                create index section_path on section(path);
                create table meta(k text primary key, v text);
            """ + ("create virtual table chunk using fts5(path unindexed, line unindexed, heading, body, "
                   "tokenize='porter unicode61 remove_diacritics 2');"
                   "create virtual table notefts using fts5(path unindexed, pathwords, title, headings, "
                   "tokenize='porter unicode61 remove_diacritics 2');" if fts else
                   "create table chunk(path text, line int, heading text, body text);"
                   "create table notefts(path text, pathwords text, title text, headings text);"))
        else:
            for src, line, raw in con.execute("select src, line, raw from link order by rowid"):
                kept_links.setdefault(src, []).append((line, raw))
            gone = [(rid,) for path, rid in con.execute("select path, rid from section") if path not in keep]
            con.executemany("delete from chunk where rowid = ?", gone)
            con.executemany("delete from section where rid = ?", gone)
            con.executemany("delete from notefts where rowid = ?",
                            [(i,) for i, path in con.execute("select rowid, path from notefts") if path not in keep])
            for table in ("note", "link", "meta"):
                con.execute(f"delete from {table}")
        titles, found = {}, []   # links are resolved once every note (and so every title) is known
        nchunks = con.execute("select coalesce(max(rid), 0) from section").fetchone()[0]   # ids are explicit so `section` can point at them
        for rel, raw in texts.items():
            title, st = title_of(raw, rel), stats[rel]
            titles[rel] = fm_title(raw)
            con.execute("insert into note values (?,?,?,?,?,?)", (rel, st.st_mtime_ns, st.st_size, title, titles[rel], shas[rel]))
            if rel in keep:
                found.append((rel, kept_links.get(rel, [])))
                continue
            chs = chunks_for(raw)
            rows = [(nchunks + i, rel, line, h, body) for i, (line, h, body) in enumerate(chs, 1)]
            con.executemany("insert into chunk(rowid, path, line, heading, body) values (?,?,?,?,?)", rows)
            con.executemany("insert into section values (?,?,?,?)", [(rel, r[2], r[3], r[0]) for r in rows])
            nchunks += len(rows)
            heads = " | ".join(dict.fromkeys(h for _l, h, _b in chs if h))[:HEADINGS_MAX]
            con.execute("insert into notefts(path, pathwords, title, headings) values (?,?,?,?)",
                        (rel, re.sub(r"[\W_]+", " ", rel.rsplit(".", 1)[0]).strip(), title, heads))
            found.append((rel, links_for(raw)))
        names = stems_of(rels, titles)
        for rel, links in found:
            con.executemany("insert into link values (?,?,?,?)", [(rel, n, t, resolve(t, rel, rels, names)) for n, t in links])
        total = con.execute("select count(*) from chunk").fetchone()[0]
        con.executemany("insert into meta values (?,?)", [("built_at", str(time.time())), ("kb_root", root.as_posix()),
                                                         ("fts", "1" if fts else "0"), ("schema", SCHEMA),
                                                         ("code", _code()), ("chunks", str(total))])
        con.commit()
    except BaseException:
        con.close()
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise
    con.close()
    try:
        savelock.retry_sharing(lambda: os.replace(tmp, db))
    except BaseException:    # a held or scanned index file: keep the old one, leave no half-built copy behind
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise
    return f"ok ({len(rels)} notes, {total} chunks, {'fts5' if fts else 'plain table: no FTS5 in this Python'}, " \
           f"{len(texts) - len(keep)} re-read, {time.monotonic() - t0:.1f}s)"


def stale(db=None):
    """None when the index matches the disk, else the reason it does not."""
    db = Path(db or kb_audit.index_db())
    if not db.exists():
        return "no index"
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            known = dict(con.execute("select path, mtime_ns from note"))
            if dict(con.execute("select k, v from meta")).get("schema") != SCHEMA:
                return "index format is older than this kit"
        finally:
            con.close()
    except sqlite3.Error as e:
        return f"unreadable index ({e})"
    disk = {}
    for rel, e in _entries():   # on Windows the folder listing already holds each time: no extra call per note
        with contextlib.suppress(OSError):
            disk[rel] = e.stat().st_mtime_ns
    for rel in [r for r, m in disk.items() if known.get(r) != m]:   # a listing can lag behind its file: ask again
        try:
            disk[rel] = os.stat(kb_audit.ROOT / rel).st_mtime_ns
        except OSError:
            del disk[rel]
    if disk != known:
        changed = len(set(disk.items()) ^ set(known.items()))
        return f"{changed} note change(s) since the last build"
    return None


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        print(json.dumps({"index": kb_audit.index_db().as_posix(), "result": build(full="--full" in sys.argv[2:])}))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
