"""Independent equivalence for a Python unit switched to Rust by rust-anything or fast-anything.

Loads the SAME file twice: once with both tools' kill switches set (the original Python runs) and once without (the
Rust port runs), FAILS if the port did not load (both tools fall back to Python silently on ImportError), then compares
return values and exception types on every input. No pristine copy needed.
  python -X utf8 equiv.py --module mod.py --fn validate --inputs held-out.jsonl [--inputs more.jsonl] [--show 10]
         [--messages] [--coverage] [--seeds 8]
Inputs: JSONL {"fn": name, "args": [...], "kwargs": {...}} in rust-anything's marker format ($tuple, $set, $bytes,
$dict, $int, $num, $undefined: pyval.py), the shape sample_calls.py and rust-anything --inputs use.
--seeds N: run the original under N PYTHONHASHSEED values first; an input whose original result changes with the seed
(iteration over a set of str: a language detector's ties) passes when the port gives ANY of those results.
Exit 0 = every input identical and the port loaded."""
import argparse, importlib.util, json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyval import dec  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--module", required=True)
ap.add_argument("--fn", required=True)
ap.add_argument("--inputs", action="append", required=True)
ap.add_argument("--show", type=int, default=10)
ap.add_argument("--messages", action="store_true", help="also compare exception messages (both tools compare the TYPE only)")
ap.add_argument("--coverage", action="store_true", help="report the original's lines and branches no input reached, per "
                "function (coverage.py; the other half of the mutation gate: cases that never reach a path cannot test it)")
ap.add_argument("--seeds", type=int, default=0, help="find inputs whose ORIGINAL result depends on PYTHONHASHSEED (N seeds)")
ap.add_argument("--dump-original", help=argparse.SUPPRESS)   # internal: one seed's original results, for --seeds
a = ap.parse_args()
KILL = {"RUST_ANYTHING_MODE": "old", "FAST_ANYTHING_DISABLE": "1"}


def load(name, kill):
    saved = {k: os.environ.get(k) for k in KILL}
    for k, v in KILL.items():
        if kill:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)
    d = os.path.dirname(os.path.abspath(a.module)); sys.path.insert(0, d)
    try:
        spec = importlib.util.spec_from_file_location(name, a.module)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return getattr(m, a.fn)
    finally:
        sys.path.remove(d)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def cases():
    """(raw json args for display, decoded args, kwargs) for every input line naming --fn, in file order."""
    for path in a.inputs:
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            c = json.loads(line)
            if c.get("fn", a.fn) != a.fn:
                continue
            args = list(c.get("args", []))
            while args and args[-1] == {"$undefined": True}:   # rust-anything's "argument left out"
                args.pop()
            yield args, dec(args), dec(c.get("kwargs", {}))


def call(f, args, kw):
    try:
        return ("ok", f(*args, **kw))
    except Exception as e:
        return ("raise", type(e).__name__) + ((str(e),) if a.messages else ())


orig = load("_equiv_orig", True)
if a.dump_original:   # child of --seeds: the original's results under this process's hash seed
    with open(a.dump_original, "w", encoding="utf-8") as f:
        json.dump([repr(call(orig, args, kw)) for _, args, kw in cases()], f)
    sys.exit(0)

seed_results = None
if a.seeds:
    tmp = tempfile.mkdtemp(prefix="equiv-seeds-"); seed_results = []
    for s in range(a.seeds):
        out = os.path.join(tmp, "s%d.json" % s)
        argv = [sys.executable, "-X", "utf8", os.path.abspath(__file__), "--module", a.module, "--fn", a.fn,
                "--dump-original", out] + sum((["--inputs", p] for p in a.inputs), []) + (["--messages"] if a.messages else [])
        subprocess.run(argv, env={**os.environ, **KILL, "PYTHONHASHSEED": str(s)}, check=True)
        seed_results.append(json.load(open(out, encoding="utf-8")))
    seed_results = [set(r) for r in zip(*seed_results)]
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    print("hash seeds: %d inputs give a seed-dependent original result (of %d, %d seeds)" % (
        sum(len(r) > 1 for r in seed_results), len(seed_results), a.seeds))

port = load("_equiv_port", False)
kind = lambda f: "%s from %s" % (type(f).__name__, getattr(f, "__module__", "?"))
print("original:", kind(orig)); print("port:    ", kind(port))
if type(port).__name__ == "function" and getattr(port, "__module__", "") == "_equiv_port":
    sys.exit("FAIL: the port did not load: the switched-on module still runs Python (check the build, or set "
             "RUST_ANYTHING_MODE=new to make rust-anything raise instead of falling back)")

n = same = shown = flaky_ok = 0; to = tp = 0.0
for i, (raw, args, kw) in enumerate(cases()):
    t0 = time.perf_counter(); x = call(orig, args, kw); t1 = time.perf_counter(); y = call(port, args, kw); t2 = time.perf_counter()
    to += t1 - t0; tp += t2 - t1; n += 1
    if x == y:
        same += 1
    elif seed_results and len(seed_results[i]) > 1 and repr(y) in seed_results[i]:
        same += 1; flaky_ok += 1
    elif shown < a.show:
        shown += 1
        print("MISMATCH args=%s\n  original=%r\n  port    =%r" % (json.dumps(raw, ensure_ascii=False)[:160], x, y))
print("%d/%d identical%s; original %.3f s, port %.3f s (%.1fx)" % (
    same, n, " (%d matched a seed-dependent original result)" % flaky_ok if flaky_ok else "", to, tp, to / tp if tp else 0))

if a.coverage:
    import ast, coverage
    path = os.path.abspath(a.module)
    cov = coverage.Coverage(include=[path], data_file=None, branch=True)
    todo = list(cases())
    cov.start()
    for _, args, kw in todo:
        call(orig, args, kw)
    cov.stop()
    missing = set(cov.analysis2(path)[3])
    executed = set(cov.get_data().lines(path) or [])
    jf = os.path.join(tempfile.mkdtemp(prefix="equiv-cov-"), "cov.json")
    cov.json_report(outfile=jf)
    with open(jf, encoding="utf-8") as fh:
        files = json.load(fh)["files"]
    import shutil
    shutil.rmtree(os.path.dirname(jf), ignore_errors=True)
    rec = next((v for k, v in files.items() if os.path.normcase(os.path.abspath(k)) == os.path.normcase(path)), {})
    arcs = [tuple(x) for x in rec.get("missing_branches", [])]   # (from, to): an if/loop/except direction never taken
    total_arcs = rec.get("summary", {}).get("num_branches", 0)
    tree = ast.parse(open(path, encoding="utf-8").read())
    total_body = total_miss = missed_arcs = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            body = set(range(node.body[0].lineno, (node.end_lineno or node.body[0].lineno) + 1))
            stmts = body & (missing | executed)
            if not (body & executed):
                continue   # never entered: not part of what these inputs exercise
            miss = sorted(body & missing)
            total_body += len(stmts); total_miss += len(miss)
            if miss:
                print("  %-28s %3d/%-3d lines reached; never: %s" % (node.name, len(stmts) - len(miss), len(stmts),
                                                                    ",".join(map(str, miss[:24])) + (" ..." if len(miss) > 24 else "")))
            br = sorted(x for x in arcs if x[0] in body)
            missed_arcs += len(br)
            if br:
                print("  %-28s branch never taken: %s" % (node.name, ", ".join(
                    "%d->%s" % (f, t if t > 0 else "exit") for f, t in br[:16]) + (" ..." if len(br) > 16 else "")))
    print("coverage of the original's entered functions: %d/%d lines (%.0f%%), %d branch directions never taken (of %d "
          "in the file)" % (total_body - total_miss, total_body, 100.0 * (total_body - total_miss) / max(1, total_body),
                            missed_arcs, total_arcs))
sys.exit(0 if n and same == n else 1)
