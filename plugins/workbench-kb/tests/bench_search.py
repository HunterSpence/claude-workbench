#!/usr/bin/env python3
"""bench_search.py: does a change to the search keep its results, and what does it do to the time? Not a unit test.

  python bench_search.py --old DIR [--new DIR] [--notes 1500] [--queries 320] [--cli 120] [--out FILE]

DIR is a folder of scripts (kb_search.py and its imports). --old is usually an export of the previous release:
  git archive <ref> plugins/workbench-kb/scripts | tar -x -C <tmp>
Two stores are built in a temporary folder: a copy of kb-template, and the same plus --notes synthetic notes (seeded,
so a rerun gives the same text). Each side indexes its own copy of the index, answers the same generated queries in one
process (the results are compared as JSON), then --cli of them as separate command-line calls, old and new alternating
(p50 and p95, the number a user feels). Exit 1 when any answer differs; the differences are listed in --out with the
stopwords of the query, the one ranking change this kit has made on purpose.
"""
import argparse
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parents[2] / "kb-template"
GLUE = ["how", "do", "i", "what", "is", "the", "why", "does", "my", "after", "before", "about", "can", "we", "with", "one"]
GREEK = ["αναζήτηση", "σημείωση", "διακομιστής", "σφάλμα"]


def words(rng, n=2500):
    syl = [c + v for c in "bcdfglmnprstvz" for v in "aeiou"]
    base = list(dict.fromkeys("".join(rng.choice(syl) for _ in range(rng.choice((2, 3, 3, 4)))) for _ in range(n * 2)))[:n]
    return base, [1.0 / (i + 3) for i in range(len(base))]   # a Zipf shape: a few words are everywhere, most are rare


def synth(root, notes, seed=23):
    rng = random.Random(seed)
    vocab, weight = words(rng)
    doms = [d.name for d in root.iterdir() if (d / "HOT.md").is_file() and d.name != "_shared"]
    names = [f"{rng.choice(doms)}/{rng.choice(vocab)}-{rng.choice(vocab)}-{i:04d}" for i in range(notes)]

    def para(k):
        out = rng.choices(vocab, weight, k=k)
        if rng.random() < 0.3:
            out.insert(rng.randrange(len(out)), str(rng.randrange(10, 9000)))
        if rng.random() < 0.05:
            out.insert(rng.randrange(len(out)), rng.choice(GREEK))
        return " ".join(out) + "."

    for i, name in enumerate(names):
        big = i % 100 == 0                       # a long history-like note now and then
        head = f"---\ntitle: {' '.join(rng.choices(vocab, weight, k=3))}\nstatus: active\n---\n# {' '.join(rng.choices(vocab, weight, k=3))}\n"
        body = [head]
        for s in range(60 if big else rng.randrange(1, 6)):
            body.append(f"\n## {' '.join(rng.choices(vocab, weight, k=2))}\n")
            for _ in range(rng.randrange(1, 5)):
                mark = "- SUPERSEDED (2026-01-05): " if rng.random() < 0.02 else "- " if rng.random() < 0.6 else ""
                body.append(mark + para(rng.randrange(8, 40)) + "\n")
        body.append(f"\nSee {'[' * 2}{rng.choice(names)}{']' * 2}.\n")
        text = "".join(body)
        if i % 97 == 5:                          # exact twins: the tie order has to hold too
            (root / (name + "-twin.md")).write_text(text, encoding="utf-8")
        dom, base = name.split("/")
        p = root / dom / ("history" if big and i % 200 == 0 else "") / (base + ".md")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def queries(root, n, seed=5):
    """[{q, domain, limit, all_chunks}]: words from one note (what a user half remembers), some with glue words, some
    from two notes (no note holds them all), some that match nothing."""
    rng = random.Random(seed)
    notes = sorted(p for p in root.rglob("*.md"))
    doms = sorted(d.name for d in root.iterdir() if (d / "HOT.md").is_file())
    out = []
    while len(out) < n:
        text = rng.choice(notes).read_text(encoding="utf-8", errors="replace")
        toks = [t for t in "".join(c if c.isalnum() else " " for c in text.lower()).split() if len(t) > 2]
        if len(toks) < 8:
            continue
        kind = len(out) % 8
        at = rng.randrange(len(toks) - 6)
        q = rng.sample(toks[at:at + 6], rng.choice((1, 2, 3, 4))) if kind != 3 else rng.sample(toks, 5)
        if kind == 1:
            q = rng.sample(GLUE, 3) + q
        if kind == 5:
            other = rng.choice(notes).read_text(encoding="utf-8", errors="replace").lower().split()
            q += rng.sample(other, min(2, len(other)))
        if kind == 7 and len(out) % 3 == 0:
            q = ["zzqx" + str(len(out)), "nothinglikethis"]
        out.append({"q": " ".join(q), "domain": rng.choice(doms) if kind == 2 else None,
                    "limit": rng.choice((3, 10, 10, 25)), "all_chunks": kind == 6})
    return out


def worker(scripts, qfile):
    """Runs inside a child: import the search from `scripts`, answer every query, print results and milliseconds."""
    sys.path.insert(0, scripts)
    import kb_index
    import kb_search
    t = time.perf_counter()
    kb_index.build()
    build_ms = (time.perf_counter() - t) * 1000
    res, ms = [], []
    for c in json.loads(Path(qfile).read_text(encoding="utf-8")):
        t = time.perf_counter()
        hits = kb_search.search(c["q"], c["domain"], c["limit"], c["all_chunks"])
        ms.append((time.perf_counter() - t) * 1000)
        res.append(hits)
    print(json.dumps({"results": res, "ms": ms, "build_ms": build_ms, "stop": sorted(kb_search.STOP)}))


def pct(ms):
    ms = sorted(ms)
    return {"p50": round(statistics.median(ms), 1), "p95": round(ms[int(len(ms) * 0.95) - 1], 1), "n": len(ms)}


def refresh_ms(sides, envs, root, rounds=5):
    """Milliseconds of `kb_index.py build` as a command after five notes changed: the refresh a search or a save pays."""
    ms = {s: [] for s in sides}
    notes = sorted(root.rglob("*.md"))
    for i in range(rounds):
        for p in notes[i::len(notes) // 5][:5]:
            with p.open("a", encoding="utf-8") as f:
                f.write(f"\n- changed in round {i}\n")
        for side, d in sides.items():
            t = time.perf_counter()
            subprocess.run([sys.executable, "-X", "utf8", str(Path(d) / "kb_index.py"), "build"], capture_output=True,
                           env=envs[side], check=True)
            ms[side].append((time.perf_counter() - t) * 1000)
    return {s: round(statistics.median(v)) for s, v in ms.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old")
    ap.add_argument("--new", default=str(HERE.parent / "scripts"))
    ap.add_argument("--notes", type=int, default=1500)
    ap.add_argument("--queries", type=int, default=320)
    ap.add_argument("--cli", type=int, default=120)
    ap.add_argument("--out")
    ap.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.worker:
        return worker(*a.worker)
    if not a.old:
        ap.error("--old DIR is required")
    tmp = Path(tempfile.mkdtemp(prefix="wb-bench-"))
    report, bad = {}, 0
    try:
        for store, extra in (("kb-template", 0), ("synthetic", a.notes)):
            root = tmp / store
            shutil.copytree(TEMPLATE, root)
            if extra:
                synth(root, extra)
            for p in root.rglob("*.md"):   # every file opened once: neither side pays for the virus scanner's first look
                p.read_bytes()
            qfile = tmp / f"{store}.json"
            qs = queries(root, a.queries)
            qfile.write_text(json.dumps(qs), encoding="utf-8")
            envs, got = {}, {}
            for side, d in (("old", a.old), ("new", a.new)):
                envs[side] = {**os.environ, "WORKBENCH_KB_ROOT": str(root), "CLAUDE_CONFIG_DIR": str(tmp / f"{store}-{side}"),
                              "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
                p = subprocess.run([sys.executable, "-X", "utf8", __file__, "--worker", str(Path(d).resolve()), str(qfile)],
                                   capture_output=True, text=True, encoding="utf-8", env=envs[side], check=True)
                got[side] = json.loads(p.stdout)
            stop = set(got["new"]["stop"]) - set(got["old"]["stop"])
            diffs = [{"query": c, "new_stopwords_in_query": sorted(stop & set(c["q"].split())),
                      "old": [(h["path"], h["line"]) for h in o], "new": [(h["path"], h["line"]) for h in n]}
                     for c, o, n in zip(qs, got["old"]["results"], got["new"]["results"]) if o != n]
            cli = {"old": [], "new": []}
            for i, c in enumerate(qs[:a.cli]):
                for side in (("old", "new") if i % 2 else ("new", "old")):
                    d = a.old if side == "old" else a.new
                    cmd = [sys.executable, "-X", "utf8", str(Path(d) / "kb_search.py"), c["q"], "--limit", str(c["limit"]), "--json"]
                    t = time.perf_counter()
                    subprocess.run(cmd, capture_output=True, env=envs[side], check=True)
                    cli[side].append((time.perf_counter() - t) * 1000)
            bad += len(diffs)
            report[store] = {"notes": len(list(root.rglob("*.md"))), "queries": len(qs), "different": len(diffs),
                             "different_without_a_new_stopword": sum(not d["new_stopwords_in_query"] for d in diffs),
                             "search_ms": {s: pct(got[s]["ms"]) for s in got}, "cli_ms": {s: pct(v) for s, v in cli.items() if v},
                             "full_build_ms": {s: round(got[s]["build_ms"]) for s in got},
                             "refresh_after_5_changes_cli_ms": refresh_ms({"old": a.old, "new": a.new}, envs, root), "diffs": diffs}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({s: {k: v for k, v in r.items() if k != "diffs"} for s, r in report.items()}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
