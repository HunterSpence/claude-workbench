"""Self-test of the rust-port tools: run after ANY edit to a tool (and before trusting them on a new machine).

    python -X utf8 selftest.py            (all checks; the mutation gate part needs cargo, ~1 min)
    python -X utf8 selftest.py --no-cargo (Python and Node parts only, ~15 s)

It builds a toy original (a validator with a regex, a repr(), a set-order tie and bytes input), a toy "port" with one
planted bug switched on the way both engines do it, and a workload, then checks that:
  sample_calls.py  hooks the workload (even under -I), keeps one class per result kind, times the function, derives
                   edge/in-token/near-miss/paired cases, carries bytes and tuples, samples two functions at once;
  equiv.py         says FAIL when the port did not load, finds the planted bug, passes with the kill switch on both
                   sides, reports coverage, and accepts the original's hash-seed-dependent answers with --seeds;
  pyval.py         round-trips every marker;
  sample_calls.mjs / equiv.mjs (if node is on PATH) the same on a toy ESM module;
  mutation_gate.py (cargo) scores a toy crate: catches a killable mutant, times out a hang, refuses --fast without port.rs.
Exit 0 = every check passed; each failure prints what broke."""
import json, os, shutil, subprocess, sys, tempfile, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
PY = [sys.executable, "-X", "utf8"]
fails = []


def check(name, ok, detail=""):
    print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else ": " + detail[-600:]))
    if not ok:
        fails.append(name)


def run(cmd, cwd, env=None):
    p = subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


T = tempfile.mkdtemp(prefix="rust-port-selftest-")
open(os.path.join(T, "toy.py"), "w", encoding="utf-8").write(textwrap.dedent('''\
    import re
    TOK = re.compile(r"<[A-Z]{2},[^<>,]{1,8}>|%[0-9]?[sd]")
    WORDS = {"alpha", "beta", "gamma", "delta"}

    def check(src, dst):
        """-> list of problems: tokens in src missing from dst."""
        if not isinstance(dst, str):
            raise TypeError("dst must be str")
        bad = ["missing %r" % t for t in TOK.findall(src) if t not in TOK.findall(dst)]
        if dst != dst.strip():
            bad.append("whitespace changed")
        return bad

    def tie(words):
        """the first word of the set that is longest: a tie depends on PYTHONHASHSEED"""
        return max(set(words), key=len) if words else ""

    def size(blob):
        return len(blob) if isinstance(blob, (bytes, tuple)) else -1

    import os as _os
    if not _os.environ.get("FAST_ANYTHING_DISABLE") and _os.environ.get("RUST_ANYTHING_MODE") != "old":
        try:
            from toy_port import check   # the "port": the way both engines rebind the name
        except ImportError:
            pass
    '''))
open(os.path.join(T, "toy_port.py"), "w", encoding="utf-8").write(textwrap.dedent('''\
    import re
    TOK = re.compile(r"<[A-Z]{2},[^<>,]{1,8}>|%[0-9]?[sd]")
    def check(src, dst):
        if not isinstance(dst, str):
            raise TypeError("dst must be str")
        bad = ["missing %r" % t for t in TOK.findall(src) if t not in TOK.findall(dst)]
        if dst != dst.strip() and "\\t" not in dst:   # planted bug: a tab hides a whitespace change
            bad.append("whitespace changed")
        return bad
    '''))
open(os.path.join(T, "work.py"), "w", encoding="utf-8").write(textwrap.dedent('''\
    import toy
    for i in range(300):
        toy.check("<AB,x%d> hi %%s" % (i % 7), "<AB,x%d> hi" % (i % 5) + (" " if i % 11 == 0 else ""))
        toy.size(bytes([i % 256]) * (i % 4)); toy.size((i, "x"))
    toy.tie(["ab", "cd", "e"])
    '''))

# ---- sampler
out = os.path.join(T, "s.jsonl")
rc, log = run(PY + [os.path.join(HERE, "sample_calls.py"), "--module", os.path.join(T, "toy.py"), "--fn", "check,size",
                    "--k", "50", "--derive", "2", "--boundary", "200", "--out", out, "--", sys.executable, "-I", "work.py"], T)
check("sampler runs and drops -I so its hook loads", rc == 0 and "running without -I" in log, log)
rows = [json.loads(l) for l in open(out, encoding="utf-8")] if os.path.exists(out) else []
check("sampler: one class per message-kind set", "'check: list:missing'" in log and "check: list:missing|whitespace changed" in log, log)
check("sampler: timed share line", "time inside check:" in log, log)
check("sampler: two functions in one run", {r["fn"] for r in rows} == {"check", "size"}, str({r["fn"] for r in rows}))
check("sampler: bytes and tuples carried as markers", any("$bytes" in json.dumps(r) for r in rows) and
      any("$tuple" in json.dumps(r) for r in rows), "no $bytes/$tuple rows")
check("sampler: special inside a regex token", any("\t" in a and "<AB," in a for r in rows for a in r["args"] if isinstance(a, str)),
      "no tab inside a <AB,...> token")
check("sampler: same literal in both strings", any(len(r["args"]) == 2 and all(isinstance(a, str) for a in r["args"]) and
      any(lit in r["args"][0] and lit in r["args"][1] for lit in ("%s", "%d")) for r in rows if r["fn"] == "check"),
      "no paired literal")
check("sampler: other-type argument", any(r["fn"] == "check" and not isinstance(r["args"][1], str) for r in rows), "no type flip")

# ---- equivalence
eq = PY + [os.path.join(HERE, "equiv.py"), "--module", os.path.join(T, "toy.py"), "--fn", "check", "--inputs", out]
rc, log = run(eq + ["--messages", "--coverage"], T)
check("equiv finds the planted bug", rc == 1 and "MISMATCH" in log and "whitespace changed" in log, log)
check("equiv reports coverage", "coverage of the original" in log, log)
os.rename(os.path.join(T, "toy_port.py"), os.path.join(T, "toy_port.off"))
rc, log = run(eq, T)
check("equiv FAILS when the port did not load", rc != 0 and "the port did not load" in log, log)
os.rename(os.path.join(T, "toy_port.off"), os.path.join(T, "toy_port.py"))
ties = os.path.join(T, "ties.jsonl")
open(ties, "w").write("".join(json.dumps({"fn": "tie", "args": [ ["ab", "cd", "ef", "gh"] ]}) + "\n" for _ in range(3)))
open(os.path.join(T, "toy_port.py"), "a", encoding="utf-8").write("\ndef tie(words):\n    return sorted(set(words))[0] if words else ''\n")
src = open(os.path.join(T, "toy.py"), encoding="utf-8").read().replace("from toy_port import check", "from toy_port import check, tie")
open(os.path.join(T, "toy.py"), "w", encoding="utf-8").write(src)
rc, log = run(PY + [os.path.join(HERE, "equiv.py"), "--module", os.path.join(T, "toy.py"), "--fn", "tie", "--inputs", ties,
                    "--seeds", "8"], T)
check("equiv --seeds accepts a hash-seed-dependent original", rc == 0 and "seed-dependent original result" in log, log)

# ---- markers
rc, log = run(PY + [os.path.join(HERE, "pyval.py")], T)
check("pyval round-trips every marker", rc == 0 and "pyval ok" in log, log)

# ---- JS twins
node = shutil.which("node")
if node:
    open(os.path.join(T, "toy.mjs"), "w", encoding="utf-8").write(textwrap.dedent('''\
        export function score(pages) {
          let n = 0;
          for (const [k, v] of pages) n += /[\\p{L}]+/u.test(v) ? v.toLowerCase().length : k.length;
          return n;
        }
        if (!process.env.FAST_ANYTHING_DISABLE && process.env.RUST_ANYTHING_MODE !== 'old') {
          score = (pages) => { let n = 0; for (const [k, v] of pages) n += /[a-z]+/i.test(v) ? v.length : k.length; return n; };  // planted: ASCII only
        }
        '''))
    open(os.path.join(T, "work.mjs"), "w", encoding="utf-8").write(
        "import { score } from './toy.mjs';\nconst m = new Map(Array.from({ length: 12 }, (_, i) => ['/p' + i + '/', 'Page ' + i + ' text \\u00e9t\\u00e9']));\n"
        "for (let i = 0; i < 5; i += 1) score(m);\n")
    jo = os.path.join(T, "s-js.jsonl")
    rc, log = run([node, os.path.join(HERE, "sample_calls.mjs"), "--module", os.path.join(T, "toy.mjs"), "--fn", "score",
                   "--derive", "60", "--boundary", "100", "--out", jo, "--", node, "work.mjs"], T)
    check("sample_calls.mjs hooks an ESM module and derives sub-maps", rc == 0 and "derived" in log and os.path.exists(jo), log)
    rc, log = run([node, os.path.join(HERE, "equiv.mjs"), "--module", os.path.join(T, "toy.mjs"), "--fn", "score", "--inputs", jo,
                   "--coverage"], T)
    check("equiv.mjs finds the planted bug", rc == 1 and "MISMATCH" in log, log)
    # the same toy as CommonJS (cached by file name: equiv must require it twice) and as TypeScript (Node strips types)
    esm = open(os.path.join(T, "toy.mjs"), encoding="utf-8").read()
    cjs = esm.replace("export function score", "function score").replace(
        "score = (pages) =>", "impl = (pages) =>").replace("if (!process.env", "let impl = score;\nif (!process.env") + "module.exports = { score: impl };\n"
    open(os.path.join(T, "toy.cjs"), "w", encoding="utf-8").write(cjs)
    open(os.path.join(T, "work.cjs"), "w", encoding="utf-8").write(open(os.path.join(T, "work.mjs"), encoding="utf-8").read().replace(
        "import { score } from './toy.mjs';", "const { score } = require('./toy.cjs');"))
    open(os.path.join(T, "toy.ts"), "w", encoding="utf-8").write(esm.replace("score(pages)", "score(pages: Map<string, string>): number"))
    open(os.path.join(T, "work-ts.mjs"), "w", encoding="utf-8").write(open(os.path.join(T, "work.mjs"), encoding="utf-8").read().replace(
        "./toy.mjs", "./toy.ts"))
    for kind, mod, wl in (("CommonJS", "toy.cjs", "work.cjs"), ("TypeScript", "toy.ts", "work-ts.mjs")):
        jo = os.path.join(T, "s-%s.jsonl" % kind)
        rc, log = run([node, os.path.join(HERE, "sample_calls.mjs"), "--module", os.path.join(T, mod), "--fn", "score",
                       "--derive", "60", "--boundary", "100", "--out", jo, "--", node, wl], T)
        check("sample_calls.mjs hooks a %s module" % kind, rc == 0 and "5 calls" in log, log)
        rc, log = run([node, os.path.join(HERE, "equiv.mjs"), "--module", os.path.join(T, mod), "--fn", "score", "--inputs", jo], T)
        check("equiv.mjs loads both sides of a %s module and finds the planted bug" % kind, rc == 1 and "MISMATCH" in log, log)
else:
    print("skip JS twins: node not on PATH")

# ---- mutation gate
if "--no-cargo" not in sys.argv and (shutil.which("cargo") or os.path.exists(os.path.expanduser("~/.cargo/bin/cargo.exe"))):
    C = os.path.join(T, "core")
    os.makedirs(os.path.join(C, "src")); os.makedirs(os.path.join(C, "tests"))
    open(os.path.join(C, "Cargo.toml"), "w").write('[package]\nname = "toycore"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n')
    open(os.path.join(C, "src", "core.rs"), "w").write(
        "pub fn clamp(x: i64, lo: i64, hi: i64) -> i64 {\n    if x < lo {\n        lo\n    } else if x > hi {\n        hi\n    } else {\n        x\n    }\n}\n"
        "pub fn count_up(n: u64) -> u64 {\n    let mut i = 0;\n    let mut k = 0;\n    while i < n {\n        i += 1;\n        k += 2;\n    }\n    k\n}\n")
    open(os.path.join(C, "src", "lib.rs"), "w").write("mod core;\npub use crate::core::*;\n")
    open(os.path.join(C, "tests", "replay.rs"), "w").write(
        "#[test]\nfn replay() {\n    assert_eq!(toycore::clamp(-5, 0, 10), 0);\n    assert_eq!(toycore::clamp(50, 0, 10), 10);\n"
        "    assert_eq!(toycore::clamp(3, 0, 10), 3);\n    assert_eq!(toycore::count_up(3), 6);\n}\n")
    gate = PY + [os.path.join(HERE, "mutation_gate.py"), "--crate", C, "--file", "src/core.rs", "--check",
                 "cargo test -q --test replay", "--timeout", "20", "--min", "0", "-v"]
    rc, log = run(gate, T)
    check("mutation gate scores a toy crate", rc == 0 and "caught" in log and "score" in log, log)
    check("mutation gate times out a hang", "timeout " in log, log)
    missed = [l for l in log.splitlines() if l.startswith("MISSED")]
    open(os.path.join(T, "gate.log"), "w", encoding="utf-8").write(log)
    rc, log2 = run(gate + ["--rerun", os.path.join(T, "gate.log")], T)
    check("mutation gate --rerun tests only the MISSED ones", ("--rerun: %d of the %d MISSED" % (len(missed), len(missed))) in log2
          and log2.count("\nMISSED") + log2.startswith("MISSED") == len(missed), log2)
    rc, log3 = run(PY + [os.path.join(HERE, "mutation_gate.py"), "--crate", C, "--file", "src/core.rs", "--fast", "--check", "x"], T)
    check("mutation gate refuses --fast with --check", rc != 0 and "not both" in log3, log3)
    rc, log = run(PY + [os.path.join(HERE, "mutation_gate.py"), "--crate", C, "--file", "src/core.rs", "--fast"], T)
    check("mutation gate refuses --fast without src/port.rs", rc != 0 and "--fast replays a rust-anything crate" in log, log)
else:
    print("skip mutation gate: --no-cargo or no cargo")

shutil.rmtree(T, ignore_errors=True)
print("%s: %d check(s) failed" % ("FAIL" if fails else "PASS", len(fails)) if fails else "PASS: every check passed")
sys.exit(1 if fails else 0)
