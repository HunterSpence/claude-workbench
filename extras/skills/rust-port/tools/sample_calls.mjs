// Sample a JS function's real calls across a WHOLE workload run, plus derived variants: the JS twin of sample_calls.py.
//   node sample_calls.mjs --module mod.mjs --fn score --k 1000 --derive 4 --boundary 2000 --out sampled.jsonl -- node run3.mjs
// How: the workload runs with NODE_OPTIONS=--import <hook>; the hook (module.registerHooks, Node 22.15+/23.5+) appends
// `fn = wrap(fn)` to the target module's source, so importers AND the module's own callers go through the wrapper (the
// same binding swap both tools' enable blocks use). The wrapper keeps a uniform reservoir per outcome class.
// Derived: a random subset of a big Map/Set/array/object argument (a workload that repeats one call over many pages
// yields ONE real case: subsets give many), one string anywhere in the arguments edited (characters, the code's own
// literals, specials), 5% of arguments swapped for another type, and with --boundary the code points at both edges of
// every regex literal's character set and of toLowerCase/toUpperCase changes (V8's Unicode tables, which a Rust port
// must match). Output: JSONL in rust-anything's marker format (jsval.mjs), for equiv.mjs or `rust-anything record --inputs`.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { NO, toJson } from './jsval.mjs';

const argv = process.argv.slice(2);
const dash = argv.indexOf('--');
const { values: o } = parseArgs({ args: dash < 0 ? argv : argv.slice(0, dash), options: {
  module: { type: 'string' }, fn: { type: 'string' }, out: { type: 'string' }, k: { type: 'string', default: '1000' },
  derive: { type: 'string', default: '0' }, boundary: { type: 'string', default: '0' }, surrogates: { type: 'boolean' } } });
const cmd = dash < 0 ? [] : argv.slice(dash + 1);
if (!o.module || !o.fn || !o.out || !cmd.length) {
  console.error('usage: node sample_calls.mjs --module <file.mjs> --fn <name> --out <jsonl> [--k N --derive N --boundary N] -- <workload>');
  process.exit(2);
}
const abs = path.resolve(o.module);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sample-calls-js-'));
const raw = path.join(tmp, 'raw.json');
const hook = path.join(tmp, 'hook.mjs');
fs.writeFileSync(hook, `
import fs from 'node:fs';
import { registerHooks } from 'node:module';
import { fileURLToPath } from 'node:url';
import { NO, toJson } from ${JSON.stringify(pathToFileURL(path.join(import.meta.dirname, 'jsval.mjs')).href)};
const T = process.env.SAMPLE_CALLS_MODULE.toLowerCase(), F = process.env.SAMPLE_CALLS_FN, K = +process.env.SAMPLE_CALLS_K;
let seed = 20261128; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
const res = {}, seen = {}, n = { calls: 0, unjson: 0 };
function cls(r, threw) {
  if (threw) return 'raise ' + (r?.constructor?.name ?? typeof r);
  if (['string', 'number', 'boolean'].includes(typeof r) && String(r).length <= 24) return typeof r + '=' + JSON.stringify(r);
  if (Array.isArray(r) && r.length && r.every((x) => typeof x === 'string'))
    return 'Array:' + [...new Set(r.map((x) => x.replace(/'[^']*'|"[^"]*"|\\d+/g, '').trim().slice(0, 40)))].sort().join('|');
  const t = r === null ? 'null' : Array.isArray(r) ? 'Array' : (r?.constructor?.name ?? typeof r);
  const len = r instanceof Map || r instanceof Set ? r.size : Array.isArray(r) || typeof r === 'string' ? r.length : -1;
  return t + (len === 0 ? ':empty' : '');
}
function keep(c, args) {
  if (!(c in res) && Object.keys(res).length >= 64) c = c.split(':')[0] + ':other';   // bounded memory
  const b = (res[c] ??= []); seen[c] = (seen[c] ?? 0) + 1;
  const j = b.length < K ? b.length : Math.floor(rnd() * seen[c]);
  if (j >= K) return;
  // shortcut: arguments are encoded AFTER the call, so a function that mutates its arguments records the mutated
  // value; encoding every call first would cost more than most hot functions (upgrade if a port mutates arguments)
  const a = toJson(args);
  if (a === NO) { n.unjson += 1; return; }
  b[j] = a;
}
globalThis.__rpWrap = (f) => {
  if (typeof f !== 'function' || f.__rpWrapped) return f;
  const w = function (...args) {
    n.calls += 1; let r, threw = false;
    try { r = f.apply(this, args); } catch (e) { r = e; threw = true; }
    if (r && typeof r.then === 'function' && !threw) {
      return r.then((v) => (keep(cls(v, false), args), v), (e) => { keep(cls(e, true), args); throw e; });
    }
    keep(cls(r, threw), args);
    if (threw) throw r;
    return r;
  };
  w.__rpWrapped = true; return w;
};
registerHooks({ load(url, context, nextLoad) {
  const r = nextLoad(url, context);
  if (url.startsWith('file:') && fileURLToPath(url).toLowerCase() === T && r.source != null) {
    let s = String(r.source).replace(new RegExp('\\\\bexport\\\\s+const\\\\s+' + F + '\\\\b'), 'export let ' + F);   // assignable
    s += '\\n;' + F + ' = globalThis.__rpWrap(' + F + ');\\n';
    if (r.format === 'commonjs') s += ';if (module.exports && module.exports.' + F + ') module.exports.' + F + ' = globalThis.__rpWrap(module.exports.' + F + ');\\n';
    globalThis.__rpHooked = true;
    return { ...r, source: s };
  }
  return r;
} });
process.on('exit', () => fs.writeFileSync(process.env.SAMPLE_CALLS_OUT, JSON.stringify({ hooked: !!globalThis.__rpHooked, counts: n, seen, classes: res })));
`);
const env = { ...process.env, SAMPLE_CALLS_MODULE: abs, SAMPLE_CALLS_FN: o.fn, SAMPLE_CALLS_K: o.k, SAMPLE_CALLS_OUT: raw,
  RUST_ANYTHING_MODE: 'old', FAST_ANYTHING_DISABLE: '1',   // sample the ORIGINAL even when a port is switched on
  NODE_OPTIONS: `${process.env.NODE_OPTIONS ?? ''} --import ${pathToFileURL(hook).href}`.trim() };
// direct first (a path with spaces, "C:\\Program Files\\nodejs\\node.exe", breaks an unquoted shell line); a shell only
// when Windows cannot start it directly (npm, npx and other .cmd shims), with every argument quoted
let run = spawnSync(cmd[0], cmd.slice(1), { env, stdio: 'inherit' });
if (run.error && process.platform === 'win32') {
  const q = (x) => (/[\s"&|<>^]/.test(x) ? `"${x.replace(/"/g, '\\"')}"` : x);
  run = spawnSync(cmd.map(q).join(' '), { env, stdio: 'inherit', shell: true });
}
if (!fs.existsSync(raw)) { console.error('the sampling hook never ran: the workload did not start node with NODE_OPTIONS, or it never ran to exit'); process.exit(1); }
const d = JSON.parse(fs.readFileSync(raw, 'utf8'));
if (!d.hooked) { console.error(`the workload never loaded ${abs} (--module must be the exact file it imports; .ts needs a JS build)`); process.exit(1); }

let seed = 7; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
const pick = (xs) => xs[Math.floor(rnd() * xs.length)];
const src = fs.readFileSync(abs, 'utf8');
const literals = [...new Set([...src.matchAll(/(['"`])((?:\\.|(?!\1)[^\\\n]){1,16})\1/g)].map((m) => m[2]))];
const specials = [...'\n\r\t \u00a0\u3000\u200b\ufeff\\"\'{}[]()<>|%$#&;:,.\u0000\u0001\u001f\u007f\u0085\u2028İßΣ',
  'é', '中', '\u{1F600}', '\u{E0001}', '\uffff', '\u{10000}', 'Ǆ', 'ﬃ', '́'];
if (o.surrogates) specials.push('\ud800', '\udc80', '\udfff');
const alphabet = [...new Set([...JSON.stringify(d.classes).slice(0, 2e6)])].filter((c) => c.trim());

function editString(s) {
  if (!s) return pick([...specials, ...literals]);
  const i = Math.floor(rnd() * (s.length + 1)); const c = pick([...alphabet, ...specials]); const lit = literals.length ? pick(literals) : c;
  const ops = [s.slice(0, i), s.slice(0, i) + s.slice(i + 1), s.slice(0, i) + c + s.slice(i), s.toUpperCase(), s.toLowerCase(),
    ` ${s}`, `${s} `, s.slice(0, i) + '\n' + s.slice(i), s.slice(0, i) + lit + s.slice(i), s.slice(0, i) + lit + c + lit + s.slice(i),
    // class strips: an ASCII-only port ([a-z] where the original says \p{L}) differs only on text whose letters are all
    // non-ASCII, or none at all (selftest planted bug)
    s.replace(/[A-Za-z]/g, ''), s.replace(/[^\x00-\x7f]/g, ''), s.replace(/\p{L}/gu, ''), ''];
  return ops[Math.floor(rnd() * ops.length)];
}
// paths to the string leaves and the containers of an encoded value (marker keys are structure, not data)
function walk(v, at, leaves, boxes) {
  if (typeof v === 'string') { leaves.push(at); return; }
  if (!v || typeof v !== 'object') return;
  if (Array.isArray(v)) { if (v.length >= 3 && at.length) boxes.push(at);   // never the argument list itself
    v.forEach((x, i) => walk(x, [...at, i], leaves, boxes)); return; }
  const k = Object.keys(v);
  if (k.length === 1 && ['$map', '$set'].includes(k[0])) { walk(v[k[0]], [...at, k[0]], leaves, boxes); return; }
  if (k.length === 1 && k[0].startsWith('$')) return;
  if (k.length >= 3 && at.length) boxes.push(at);
  k.forEach((x) => walk(v[x], [...at, x], leaves, boxes));
}
const get = (v, at) => at.reduce((x, k) => x[k], v);
function set(v, at, x) { if (!at.length) return x; get(v, at.slice(0, -1))[at.at(-1)] = x; return v; }
function subset(box) {   // keep 2..6 random members, in their original order
  const keys = Array.isArray(box) ? [...box.keys()] : Object.keys(box);
  const want = 2 + Math.floor(rnd() * Math.min(5, keys.length - 2));
  const keep = new Set(); while (keep.size < want) keep.add(pick(keys));
  return Array.isArray(box) ? box.filter((_, i) => keep.has(i)) : Object.fromEntries(keys.filter((k) => keep.has(k)).map((k) => [k, box[k]]));
}
const OTHER = [null, 0, -1, 1.5, '', [], {}, true, ['x'], { $undefined: true }];

const rows = []; const seenRows = new Set();
const add = (args) => { const line = JSON.stringify({ fn: o.fn, args }); if (!seenRows.has(line)) { seenRows.add(line); rows.push(line); } };
// identical calls (a workload repeating one call 20 times) are ONE case: derive from the distinct ones
const kept = [...new Map(Object.values(d.classes).flat().map((a) => [JSON.stringify(a), a])).values()];
kept.forEach(add);
const nReal = rows.length;
for (const args of kept) {
  for (let i = 0; i < +o.derive; i += 1) {
    let v = structuredClone(args);
    const leaves = [], boxes = []; walk(v, [], leaves, boxes);
    const big = JSON.stringify(args).length > 262144;   // a 7 MB page map: always cut it down, or the file reaches GBs
    if (boxes.length && (big || rnd() < 0.7)) {
      const at = pick(boxes); v = set(v, at, subset(get(v, at)));
      leaves.length = 0; walk(v, [], leaves, []);
    }
    if (leaves.length) { const at = pick(leaves); v = set(v, at, editString(get(v, at))); }
    if (v.length && rnd() < 0.05) { const j = Math.floor(rnd() * v.length); v[j] = pick(OTHER.filter((x) => typeof x !== typeof v[j])); }
    add(v);
  }
}
if (+o.boundary && kept.length) {
  const preds = [];
  for (const m of src.matchAll(/\/((?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n[])+)\/([dgimsuvy]*)/g)) {
    if (!/\\[pPsSwWdDbB]|\[/.test(m[1])) continue;   // a literal string pattern has no table to match
    try { const re = new RegExp(m[1], m[2].replace(/[gy]/g, '')); preds.push([`/${m[1].slice(0, 30)}/${m[2]}`, (s) => re.test(s)]); } catch { /* division, not a regex */ }
  }
  if (/\.toLowerCase\(|\.toLocaleLowerCase\(/.test(src)) preds.push(['toLowerCase', (s) => s.toLowerCase() !== s]);
  if (/\.toUpperCase\(|\.toLocaleUpperCase\(/.test(src)) preds.push(['toUpperCase', (s) => s.toUpperCase() !== s]);
  const pts = new Set();
  for (const [, f] of preds) {
    let start = -1;
    for (let c = 0; c <= 0x110000; c += 1) {
      const on = c < 0x110000 && !(c >= 0xd800 && c <= 0xdfff && !o.surrogates) && f(String.fromCodePoint(c));
      if (on && start < 0) start = c; else if (!on && start >= 0) { [start - 1, start, c - 1, c].forEach((p) => pts.add(p)); start = -1; }
    }
  }
  let all = [...pts].filter((p) => p >= 0 && p < 0x110000 && (o.surrogates || p < 0xd800 || p > 0xdfff)).sort((a, b) => a - b);
  const low = all.filter((p) => p < 0x100), high = all.filter((p) => p >= 0x100), room = Math.max(0, +o.boundary - low.length);
  const keptHigh = high.length > room ? Array.from({ length: room }, (_, i) => high[Math.floor(i * high.length / room)]) : high;
  console.log(`boundary: ${all.length} edge code points from ${preds.map((p) => p[0]).join(', ') || 'no tables'} (${low.length + keptHigh.length} kept)`);
  // table edges plus the specials (one case-changing letter like U+0130 changes toLowerCase's LENGTH: no table edge
  // guarantees it lands)
  for (const ch of [...[...low, ...keptHigh].map((p) => String.fromCodePoint(p)), ...specials]) {
    for (const ctx of [0, 1]) {
      let v = structuredClone(pick(kept)); const leaves = [], boxes = []; walk(v, [], leaves, boxes);
      if (boxes.length) { const at = pick(boxes); v = set(v, at, subset(get(v, at))); leaves.length = 0; walk(v, [], leaves, []); }
      if (!leaves.length) continue;
      const at = pick(leaves); const s = get(v, at).slice(0, 4096); const i = Math.floor(rnd() * (s.length + 1));
      const lit = literals.length ? pick(literals) : '';
      v = set(v, at, ctx === 0 || !lit ? s.slice(0, i) + ch + s.slice(i) : pick([lit + ch, ch + lit, lit + ch + lit]));
      add(v);
    }
  }
}
// a lone surrogate cannot be written as UTF-8: JSON.stringify escapes it (\udXXX), so every line stays valid
const fd = fs.openSync(o.out, 'w'); let bytes = 0;
for (const r of rows) { fs.writeSync(fd, r + '\n'); bytes += r.length + 1; }
fs.closeSync(fd);
console.log(`workload rc ${run.status}: ${d.counts.calls} calls, ${d.counts.unjson} not JSON-able; classes ${JSON.stringify(d.seen)}; `
  + `wrote ${rows.length} inputs (${rows.length - nReal} derived, ${(bytes / 1e6).toFixed(1)} MB) to ${o.out}`);
fs.rmSync(tmp, { recursive: true, force: true });
process.exit(run.status ?? 1);
