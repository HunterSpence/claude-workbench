"""Sample a Python function's real calls across a WHOLE workload run, for `rust-anything record --inputs`.

Why (tested): rust-anything `go` keeps the first 1000 distinct calls (src/from_tests.rs PER_FUNCTION), so a
workload that walks one data source after another records only the first one; on a translation-string validator its 1209
cases caught 0 of 12 planted bugs. This keeps a uniform reservoir per outcome class (empty result / non-empty result /
each exception type), so rare outcomes get a fair share, and can derive broken variants of every string argument.

  python -X utf8 sample_calls.py --module mod.py --fn validate --k 1000 --derive 2 --out inputs.jsonl -- python run2.py
Then: rust-anything record <crate> --inputs inputs.jsonl   (the original computes every expected output)
Arguments are written in rust-anything's marker format (pyval.py: tuples, sets, bytes, non-str keys, big ints, NaN);
objects JSON cannot carry are counted, not kept. --fn a,b samples several functions of the module in one run and prints
the time spent inside each (timed, not profiled)."""
import argparse, json, os, random, shutil, subprocess, sys, tempfile

HOOK = r'''
import importlib.abc, importlib.machinery, json, os, random, re as _re, sys, time as _time
from _rp_pyval import enc as _enc, has_surrogate as _hs
_T = os.path.normcase(os.path.abspath(os.environ["SAMPLE_CALLS_MODULE"])); _FS = os.environ["SAMPLE_CALLS_FN"].split(",")
_K = int(os.environ["SAMPLE_CALLS_K"]); _OUT = os.environ["SAMPLE_CALLS_OUT"]; _R = random.Random(20261128)
_SUR = os.environ.get("SAMPLE_CALLS_SURROGATES") == "1"; _T0 = _time.perf_counter()
_res, _seen, _n, _inside, _depth = {}, {}, {"calls": 0, "unjson": 0}, {}, {}
def _keep(cls, fn, a, kw):
    b = _res.setdefault(cls, []); _seen[cls] = _seen.get(cls, 0) + 1
    # a call carrying more than 256 KB (a whole 4 MB script, passed to a helper once per token) gets a reservoir of 20:
    # encoding 1000 of them made sampling take minutes (a Lua syntax checker); derived windows cover the rest
    k = 20 if sum(len(x) for x in a if isinstance(x, (str, bytes, bytearray))) > 262144 else _K
    j = len(b) if len(b) < k else _R.randrange(_seen[cls])
    if j >= k: return
    try:
        rec = [fn, _enc(list(a)), _enc(kw)]   # rust-anything's markers: tuples, sets, bytes, non-str keys survive
    except (ValueError, RecursionError):
        _n["unjson"] += 1; return
    if not _SUR and _hs(rec):                 # serde_json (rust-anything) refuses lone surrogates
        _n["unjson"] += 1; return
    if j == len(b): b.append(rec)
    else: b[j] = rec
def _cls(r, raised):
    if raised: return "raise " + type(r).__name__
    if isinstance(r, (str, int, bool)) and len(str(r)) <= 24:   # an enum-like result ('en', 'ru', 3, True): one class
        return "%s=%r" % (type(r).__name__, r)                  # per value, so rare outcomes get a fair share
    if isinstance(r, (list, tuple)) and r and all(isinstance(x, str) for x in r):
        # a list of messages: one class per SET of message kinds (quoted parts and numbers dropped), so a kind seen 58
        # times in 110k calls is sampled as often as the common ones (a validator)
        return type(r).__name__ + ":" + "|".join(sorted({_re.sub(r"'[^']*'|\"[^\"]*\"|\d+", "", x).strip()[:40] for x in r}))
    return type(r).__name__ + (":empty" if hasattr(r, "__len__") and len(r) == 0 else "")
def _wrap(f, name):
    def w(*a, **kw):
        _n["calls"] += 1; _depth[name] = _depth.get(name, 0) + 1; t = _time.perf_counter()
        try:
            r = f(*a, **kw); raised = False
        except BaseException as e:
            r = e; raised = True
        finally:
            _depth[name] -= 1
            if not _depth[name]:   # outermost call only: recursion is not counted twice
                _inside[name] = _inside.get(name, 0.0) + _time.perf_counter() - t
        cls = name + "\t" + _cls(r, raised)
        if cls not in _res and len(_res) >= 64:
            cls = name + "\t" + type(r).__name__ + ":other"   # bounded memory: at most ~64 x K kept calls
        _keep(cls, name, a, kw)
        if raised: raise r
        return r
    w.__wrapped__ = f; return w
class _Loader(importlib.abc.Loader):
    def __init__(s, inner): s.inner = inner
    def create_module(s, spec): return s.inner.create_module(spec)
    def exec_module(s, m):
        s.inner.exec_module(m)
        for fn in _FS:
            setattr(m, fn, _wrap(getattr(m, fn), fn))   # module globals: the module's own callers see the wrapper too
class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(s, name, path, target=None):
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        if spec and spec.origin and os.path.normcase(os.path.abspath(spec.origin)) == _T:
            spec.loader = _Loader(spec.loader)
        return spec
sys.meta_path.insert(0, _Finder())
import atexit
@atexit.register
def _dump():
    with open(_OUT, "w", encoding="utf-8") as f:   # ASCII: lone surrogates survive
        json.dump({"counts": _n, "seen": _seen, "classes": _res, "inside": _inside, "wall": _time.perf_counter() - _T0}, f)
'''

ap = argparse.ArgumentParser()
ap.add_argument("--module", required=True, help="the original .py file")
ap.add_argument("--fn", required=True, help="function name; a,b,c samples several (helpers too: their own cases kill mutants the outer unit never reaches, a language detector)")
ap.add_argument("--k", type=int, default=1000, help="calls kept per outcome class")
ap.add_argument("--derive", type=int, default=0, help="broken variants per kept call, one string argument changed")
ap.add_argument("--boundary", type=int, default=0, help="add up to N code points at the edges of every Unicode table the "
                "original consults (isprintable, isdigit, \\d, \\s ...), each placed in a real argument and next to the code's own "
                "literals: the sampler alone left table off-by-ones unkilled (a validator). Try 3000")
ap.add_argument("--surrogates", action="store_true", help="keep and derive lone-surrogate strings (surrogateescape data). "
                "fast-anything ports only: rust-anything's serde_json bridge refuses them")
ap.add_argument("--out", required=True)
ap.add_argument("cmd", nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
if cmd and os.path.basename(cmd[0]).lower().startswith("python"):
    dropped = [x for x in cmd[1:] if x in ("-I", "-S", "-E", "-s")]
    if dropped:   # each stops Python from loading the sitecustomize hook below (some projects document `python -I`)
        print("note: running without %s so the sampling hook loads (same code, PYTHONPATH only adds the hook)" % " ".join(dropped))
        cmd = [cmd[0]] + [x for x in cmd[1:] if x not in dropped]
tmp = tempfile.mkdtemp(prefix="sample-calls-")
open(os.path.join(tmp, "sitecustomize.py"), "w", encoding="utf-8").write(HOOK)
shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pyval.py"), os.path.join(tmp, "_rp_pyval.py"))
raw = os.path.join(tmp, "raw.json")
env = {**os.environ, "PYTHONPATH": tmp + os.pathsep + os.environ.get("PYTHONPATH", ""), "SAMPLE_CALLS_MODULE": a.module,
       "SAMPLE_CALLS_FN": a.fn, "SAMPLE_CALLS_K": str(a.k), "SAMPLE_CALLS_OUT": raw,
       "RUST_ANYTHING_MODE": "old", "FAST_ANYTHING_DISABLE": "1", "SAMPLE_CALLS_SURROGATES": "1" if a.surrogates else "0"}   # sample the ORIGINAL even when a port is switched on
rc = subprocess.run(cmd, env=env).returncode
if not os.path.exists(raw):
    sys.exit("the sampling hook never ran: the workload did not start Python with site enabled, or it never imported %s "
             "(--module must be the exact file the workload imports)" % a.module)
d = json.load(open(raw, encoding="utf-8"))
rnd = random.Random(7)
recs_all = [r for recs in d["classes"].values() for r in recs]   # [fn, args, kwargs], args in pyval markers
alphabet = sorted({c for fn, args, kw in recs_all for x in args if isinstance(x, str) for c in x})
# control and non-printable characters too: cargo-mutants showed a repr() escape path no sampled call reached
specials = list("\n\r\t \u00a0\u3000\u200b\ufeff\\\"'{}[]()<>|%$#&;:,.\x00\x01\x1f\x7f\x85\u0378\u2028") + [
    "é", "中", "\U0001F600", "\U000E0001", "٣", "१", "１", "²"]   # non-ASCII Nd digits + a No digit
if a.surrogates:
    specials += ["\ud800", "\udc80", "\udcff", "\udfff"]   # surrogateescape maps bytes 0x80-0xFF to U+DC80-U+DCFF


def mined_literals(path):
    """Short string constants of the original, plus the literal runs inside its regexes (|c, TRIGSTR_, %%): the
    sampled calls rarely put these where the code branches on them (cargo-mutants survivors)."""
    import ast, re
    out = set()
    for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) <= 200:
            v = node.value
            if len(v) <= 16:
                out.add(v)
            for run in re.split(r"(?<!\\)[\[\](){}*+?^$.]|\\[dswbDSWBAZ]", v):   # literal runs between regex syntax
                run = re.sub(r"\\(.)", r"\1", run)
                if 1 <= len(run) <= 16:
                    out.add(run)
    return sorted(x for x in out if x)


def branches(p):
    """The top-level alternatives of a regex (a|b|c -> a, b, c): from_regex favours the short branches of one big
    alternation, so the <ID,field> branch of the validator's markup regex got almost no examples."""
    out, depth, cls, esc, cur = [], 0, False, False, ""
    for ch in p:
        if esc:
            esc = False
        elif ch == "\\":
            esc = True
        elif cls:
            cls = ch != "]"
        elif ch == "[":
            cls = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "|" and depth == 0:
            out.append(cur); cur = ""; continue
        cur += ch
    return out + [cur] if out else [p]


def regex_examples(path, per=25):
    """(pattern, example) for strings that fully MATCH each regex the original compiles, per top-level branch
    (hypothesis from_regex, derandomized): whole tokens such as a markup tag, which character edits almost never
    build. Optional."""
    import ast, re, warnings
    try:
        from hypothesis import HealthCheck, given, settings, strategies as st
    except ImportError:
        print("note: pip install hypothesis to derive regex-shaped inputs too"); return []
    pats = {n.value for n in ast.walk(ast.parse(open(path, encoding="utf-8").read()))
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(r"[\\\[\](){}|*+?]", n.value)}
    out = []
    for p in sorted({b for q in pats for b in branches(q)}):
        try:
            re.compile(p)
        except re.error:
            continue
        got = []

        @settings(max_examples=per, derandomize=True, database=None, suppress_health_check=list(HealthCheck), deadline=None)
        @given(st.from_regex(p, fullmatch=True))
        def collect(x):
            if len(x) <= 40:
                got.append(x)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                collect()
            except Exception:
                pass
        out += [(p, x) for x in got]
    return out


rx_examples = regex_examples(a.module)
literals = mined_literals(a.module) + [x for _, x in rx_examples]


def mutate(s):
    if not s:
        return rnd.choice(specials + literals)
    if len(s) > 4096:   # a big input (a 4 MB script) becomes a random 256 B-4 KB window: many small, varied cases
        w = rnd.randint(256, 4096); i = rnd.randrange(len(s) - w + 1); s = s[i:i + w]
    i = rnd.randrange(len(s) + 1)
    c = rnd.choice(alphabet + specials) if alphabet else rnd.choice(specials)
    lit = rnd.choice(literals) if literals else c
    ops = [s[:i], s[:i] + s[i + 1:], s[:i] + c + s[i:], s[:i] + s[i:i + 8] * 2 + s[i + 8:], s.swapcase(),
           " " + s, s + " ", s[:i] + "\n" + s[i:], s[:i] + lit + s[i:], s[:i] + lit + c + lit + s[i:],
           # class strips: an ASCII-only port ([a-z] where the original says \w, \p{L}, isalpha) differs only on
           # text whose letters are all non-ASCII, or none at all (selftest planted bug)
           "".join(ch for ch in s if not ch.isascii() or not ch.isalpha()), "".join(ch for ch in s if ch.isascii()),
           "".join(ch for ch in s if not ch.isalpha()), ""]
    return ops[rnd.randrange(len(ops))]


PREDS = ("isprintable", "isdigit", "isdecimal", "isnumeric", "isspace", "isalpha", "isalnum", "isupper", "islower",
         "istitle", "isidentifier")


def boundary_points(path, cap):
    """Code points at both edges of every range of each Unicode predicate the original uses (str methods by name, and
    \\d \\s \\w in its regex constants); inside digit runs every block of ten too (digit-value tables). Capped at `cap`,
    keeping everything below U+0100 and an even spread of the rest."""
    import ast, re
    tree = ast.parse(open(path, encoding="utf-8").read())
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in PREDS}
    consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    if any(isinstance(n, ast.Name) and n.id in ("repr", "ascii") for n in ast.walk(tree)) or \
            any(re.search(r"%[-#0 +\d.]*r|!r\}", v) for v in consts):
        names.add("isprintable")   # repr() escapes exactly the non-printable code points: a table the port must match
    preds = {m: (lambda m: lambda c: getattr(chr(c), m)())(m) for m in names}
    for cls in ("d", "s", "w"):
        if any("\\" + cls in v for v in consts):
            rx = re.compile("\\" + cls)
            preds["\\" + cls] = lambda c, rx=rx: rx.match(chr(c)) is not None
    top = 0x110000
    pts = set()
    for name, f in sorted(preds.items()):
        start = None
        for c in range(top + 1):
            on = c < top and not (0xD800 <= c <= 0xDFFF and not a.surrogates) and f(c)
            if on and start is None:
                start = c
            elif not on and start is not None:
                pts |= {start - 1, start, c - 1, c}
                if name in ("isdigit", "isdecimal", "\\d"):
                    pts |= {x for s in range(start, c, 10) for x in (s, s + 9)}
                start = None
    pts = sorted(p for p in pts if 0 <= p < top and (a.surrogates or not 0xD800 <= p <= 0xDFFF))
    low, high = [p for p in pts if p < 0x100], [p for p in pts if p >= 0x100]
    room = max(0, cap - len(low))
    if len(high) > room:
        high = [high[i * len(high) // room] for i in range(room)] if room else []
    print("boundary: %d edge code points from %s (%d kept)" % (len(pts), ", ".join(sorted(preds)) or "no predicates", len(low) + len(high)))
    return low + high


rows, seen = [], set()


def add(fn, args, kw):
    k = json.dumps([fn, args, kw], ensure_ascii=False, sort_keys=True)
    if k not in seen:
        seen.add(k); rows.append({"fn": fn, "args": args, **({"kwargs": kw} if kw else {})})


# values each argument position took across the kept calls: swapping them reaches branch combinations the workload
# never paired (a field name with a script literal, ...); booleans flip. Marker values ($tuple, $bytes) stay as they are.
seen_at = {}
for fn, args, kw in recs_all:
    for i, x in enumerate(args):
        if not isinstance(x, (list, dict)):
            seen_at.setdefault((fn, i), set()).add(json.dumps(x, ensure_ascii=False))
for fn, args, kw in recs_all:
    add(fn, args, kw)
n_real = len(rows)
for fn, args, kw in recs_all:
    for _ in range(a.derive):
        v = list(args)
        pos = [i for i, x in enumerate(args) if isinstance(x, str)]
        if pos:
            j = rnd.choice(pos); v[j] = mutate(v[j])
        vocab = lambda i: seen_at.get((fn, i), ())
        other = [i for i in range(len(v)) if not isinstance(v[i], str) and len(vocab(i)) > 1
                 or isinstance(v[i], str) and 1 < len(vocab(i)) <= 20]   # small-vocabulary args
        if other and rnd.random() < 0.5:
            k = rnd.choice(other)
            v[k] = (not v[k]) if isinstance(v[k], bool) else json.loads(rnd.choice(sorted(vocab(k))))
        pos = [i for i, x in enumerate(v) if isinstance(x, str)]   # again: the swap above can change a type
        if len(pos) > 1 and rnd.random() < 0.15:
            # the SAME literal or token into every string argument: a check comparing two strings (src vs dst) has
            # branches only an equal pair on both sides reaches (validator: one escape in both, script=True)
            t = rnd.choice(literals) if literals else rnd.choice(specials)
            for j in pos:
                i = rnd.randrange(len(v[j]) + 1); v[j] = v[j][:i] + t + v[j][i:]
        if v and rnd.random() < 0.05:   # another JSON type in one argument: reaches the TypeError paths no real call takes
            k = rnd.randrange(len(v))
            v[k] = rnd.choice([x for x in (None, 0, -1, 1.5, "", [], {}, True, ["x"]) if type(x) is not type(v[k])])
        add(fn, v, kw)
if a.boundary:
    kept = [r for r in recs_all if any(isinstance(x, str) for x in r[1])]
    short = [x for x in literals if 1 <= len(x) <= 16]
    toks = [x for x in literals if 2 <= len(x) <= 40]
    # table edges, plus the specials: repr() has one arm each for \t \r \n \\ and the quotes, which no table edge hits
    # (a validator: those arms stayed unkilled until a special sat INSIDE a markup token)
    for ch in [chr(p) for p in boundary_points(a.module, a.boundary)] + specials if kept else []:
        for ctx in range(3):   # inside a real argument / beside a literal / inside a token the code's regexes match
            fn, args, kw = rnd.choice(kept); v = list(args)
            j = rnd.choice([i for i, x in enumerate(v) if isinstance(x, str)])
            s0 = v[j][:4096]
            i = rnd.randrange(len(s0) + 1)
            if ctx == 0 or not short:
                v[j] = s0[:i] + ch + s0[i:]
            elif ctx == 1 or not toks:
                lit = rnd.choice(short); v[j] = rnd.choice([lit + ch, ch + lit, lit[:-1] + ch + lit[-1:], lit + ch + lit])
            else:
                t = rnd.choice(toks); k = rnd.randrange(1, len(t)); v[j] = s0[:i] + t[:k] + ch + t[k + 1:] + s0[i:]
            add(fn, v, kw)
    # each special at every interior position of every regex example, kept only where the ORIGINAL's regex still
    # matches: a token the code recognises that carries a tab, a quote or a backslash. Random placement built none in
    # 27,335 cases, so repr()'s escape arms stayed unkilled (a validator)
    made = 0
    by_pat = {}
    for pat, ex in rx_examples:
        by_pat.setdefault(pat, []).append(ex)
    # each pattern in its own child process, killed after 20 s: a nested quantifier can make re.fullmatch backtrack for
    # minutes (a Lua checker's token regex hung this loop 414 s); such a pattern is skipped, said so
    CHILD = ("import json, re, sys\nd = json.load(sys.stdin); p = re.compile(d['pat']); short = set(d['short'])\n"
             "out = {'found': [], 'near': []}\nfor ch in d['chars']:\n    for ex in d['examples']:\n"
             "        for k in range(1, len(ex)):\n            for t in (ex[:k] + ch + ex[k:], ex[:k] + ch + ex[k + 1:]):\n"
             "                if p.fullmatch(t): out['found'].append([ch, t])\n"
             "                elif ex in short: out['near'].append([ch, t])\njson.dump(out, sys.stdout)\n")
    per = {}
    for pat, exs in by_pat.items():
        job = {"pat": pat, "examples": exs, "chars": specials, "short": sorted(exs, key=len)[:3]}   # near misses: 3 shortest
        try:
            r = subprocess.run([sys.executable, "-c", CHILD], input=json.dumps(job), capture_output=True, text=True,
                               encoding="utf-8", timeout=20)
            res = json.loads(r.stdout) if r.returncode == 0 else {"found": [], "near": []}
        except subprocess.TimeoutExpired:
            print("boundary: skipped the in-token cases of %r (it backtracks for over 20 s)" % pat[:60]); continue
        d2 = per.setdefault(pat, {"found": {}, "near": {}})
        for kind in ("found", "near"):
            for ch, t in res[kind]:
                d2[kind].setdefault(ch, []).append(t)
    for ch in specials:
        # near misses: a token the original REJECTS ("%$s" for %(?:\d+\$)?s) is where a lax port accepts it (the
        # validator port's markup_at had a k > i+1 condition only "%$X" reaches; random near misses never built one)
        for pat, ts, keep in [(p, sorted(set(d2["found"].get(ch, []))), 3) for p, d2 in per.items()] + \
                             [(p, sorted(set(d2["near"].get(ch, []))), 99) for p, d2 in per.items()]:
            for t in rnd.sample(ts, min(keep, len(ts))):
                fn, args, kw = rnd.choice(kept); v = list(args)
                j = rnd.choice([i for i, x in enumerate(v) if isinstance(x, str)])
                s0 = v[j][:4096]; i = rnd.randrange(len(s0) + 1); v[j] = s0[:i] + t + s0[i:]
                add(fn, v, kw); made += 1
    print("boundary: %d cases with a special character inside a token the original's regexes match" % made)

def line(r):
    t = json.dumps(r, ensure_ascii=False)
    try:
        t.encode("utf-8")
    except UnicodeEncodeError:   # a lone surrogate: only the \\u escape form is valid UTF-8
        t = json.dumps(r)
    return t


with open(a.out, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(line(r) + "\n")
print("workload rc %d: %d calls, %d not JSON-able; classes %s; wrote %d inputs (%d derived) to %s" % (
    rc, d["counts"]["calls"], d["counts"]["unjson"], {c.replace("\t", ": "): d["seen"][c] for c in d["seen"]}, len(rows),
    len(rows) - n_real, a.out))
for fn, t in sorted(d.get("inside", {}).items(), key=lambda x: -x[1]):
    # timed, not profiled: cProfile inflates tiny frequent functions (a language detector: 63% profiled, 44% timed).
    # The wrapper's own bookkeeping is outside these numbers, so the real share is slightly higher.
    print("time inside %s: %.2f s of %.2f s (%.0f%% of the run; the 20%% rule in step 2)" % (fn, t, d["wall"], 100 * t / max(d["wall"], 1e-9)))
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(rc)
