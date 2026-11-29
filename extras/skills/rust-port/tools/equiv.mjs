// Independent equivalence for a JS/TS (ESM) unit switched to Rust by rust-anything or fast-anything: the JS twin of
// equiv.py. Imports the SAME file twice (a ?query makes Node evaluate it again): once with both tools' kill switches
// set (the original runs), once without (the port runs; both enable blocks read the switch at load time). FAILS if the
// port did not load (both fall back to JS silently), then compares results (deep and in order) and thrown error types.
//   node equiv.mjs --module mod.mjs --fn score --inputs held-out.jsonl [--inputs more.jsonl]
//        [--messages] [--coverage] [--show 10]
// Inputs: JSONL {"fn", "args"} with rust-anything's markers ($map, $set, $undefined, $bigint, $date, $utf16): what
// sample_calls.mjs writes. --coverage: V8 block coverage of the ORIGINAL only, blocks no input reached, per function.
// Exit 0 = every input identical and the port loaded.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { isDeepStrictEqual, parseArgs } from 'node:util';
import { decode, toJson } from './jsval.mjs';

const { values: o } = parseArgs({ options: {
  module: { type: 'string' }, fn: { type: 'string' }, inputs: { type: 'string', multiple: true },
  messages: { type: 'boolean' }, coverage: { type: 'boolean' }, show: { type: 'string', default: '10' } } });
if (!o.module || !o.fn || !o.inputs) { console.error('usage: node equiv.mjs --module <file.mjs> --fn <name> --inputs <jsonl> [...]'); process.exit(2); }
const abs = path.resolve(o.module);
const KILL = { RUST_ANYTHING_MODE: 'old', FAST_ANYTHING_DISABLE: '1' };

let session;
if (o.coverage) {   // before the original is compiled, or V8 keeps no block counters for it
  const { Session } = await import('node:inspector/promises');
  session = new Session(); session.connect();
  await session.post('Profiler.enable');
  await session.post('Profiler.startPreciseCoverage', { callCount: true, detailed: true });
}

// CommonJS is cached by file name (a ?query does not make Node load it again), so it is required twice with the cache
// entry dropped in between. Which system a file uses: .cjs/.cts and .mjs/.mts say so, else the nearest package.json
// "type", else ESM syntax (Node's own detection, roughly). TypeScript runs as is (Node 22.18+/24 strips the types).
function isCommonJs(file) {
  if (/\.c[jt]s$/i.test(file)) return true;
  if (/\.m[jt]s$/i.test(file)) return false;
  for (let d = path.dirname(file); ; d = path.dirname(d)) {
    const pj = path.join(d, 'package.json');
    if (fs.existsSync(pj)) {
      try { const t = JSON.parse(fs.readFileSync(pj, 'utf8')).type; if (t === 'module') return false; if (t === 'commonjs') return true; } catch { /* unreadable: decide by syntax */ }
      break;
    }
    if (path.dirname(d) === d) break;
  }
  return !/^\s*(import|export)\b/m.test(fs.readFileSync(file, 'utf8'));
}
const CJS = isCommonJs(abs);

async function load(tag, kill) {
  const saved = Object.fromEntries(Object.keys(KILL).map((k) => [k, process.env[k]]));
  for (const [k, v] of Object.entries(KILL)) { if (kill) process.env[k] = v; else delete process.env[k]; }
  try {
    if (CJS) {
      const req = createRequire(abs); const key = req.resolve(abs);
      delete req.cache[key]; const m = req(abs); delete req.cache[key];
      const f = m?.[o.fn] ?? m?.default?.[o.fn];
      if (typeof f !== 'function') throw new Error(`${o.module} exports no function ${o.fn}`);
      return [f, pathToFileURL(abs).href];
    }
    const url = `${pathToFileURL(abs).href}?rust-port-equiv=${tag}`;
    const m = await import(url);
    const f = typeof m[o.fn] === 'function' ? m[o.fn] : m.default?.[o.fn];
    if (typeof f !== 'function') throw new Error(`${o.module} exports no function ${o.fn}`);
    return [f, url];
  } finally {
    for (const [k, v] of Object.entries(saved)) { if (v === undefined) delete process.env[k]; else process.env[k] = v; }
  }
}

const [orig, origUrl] = await load('orig', true);
const [port] = await load('port', false);
console.log('original:', orig.toString().slice(0, 60).replace(/\s+/g, ' '));
console.log('port:    ', port.toString().slice(0, 60).replace(/\s+/g, ' '));
if (port.toString() === orig.toString()) {
  console.error('FAIL: the port did not load: the switched-on module still runs JS (check the build, or set '
    + 'RUST_ANYTHING_MODE=new to make rust-anything throw instead of falling back)');
  process.exit(1);
}

async function call(f, args) {
  try { return ['ok', await f(...args)]; } catch (e) {
    return ['raise', e?.constructor?.name ?? typeof e, ...(o.messages ? [String(e?.message ?? e)] : [])];
  }
}
// deep (Map/Set unordered) AND in order (the JSON form keeps Map, Set, key and array order)
const same = (x, y) => isDeepStrictEqual(x, y) && JSON.stringify(toJson(x)) === JSON.stringify(toJson(y));
const brief = (v) => { const s = JSON.stringify(toJson(v)); return s === undefined ? String(v) : s.slice(0, 200); };

// split on \n only: node:readline also breaks at U+2028/U+2029, which JSON keeps raw inside strings (a real web page had one)
async function* lines(p) {
  let rest = '';
  for await (const chunk of fs.createReadStream(p, { encoding: 'utf8', highWaterMark: 1 << 20 })) {
    const parts = (rest + chunk).split('\n'); rest = parts.pop(); yield* parts;
  }
  if (rest) yield rest;
}

let n = 0, ok = 0, shown = 0, to = 0, tp = 0;
const show = Number(o.show);
for (const p of o.inputs) {
  for await (const line of lines(p)) {
    if (!line.trim()) continue;
    const c = JSON.parse(line);
    if ((c.fn ?? o.fn) !== o.fn) continue;
    const raw = [...(c.args ?? [])];
    while (raw.length && isDeepStrictEqual(raw.at(-1), { $undefined: true })) raw.pop();   // "argument left out"
    // each side gets its own decoded copy: a function that mutates its arguments must not feed the other side
    let t0 = performance.now(); const x = await call(orig, decode(raw));
    let t1 = performance.now(); const y = await call(port, decode(raw));
    let t2 = performance.now();
    to += t1 - t0; tp += t2 - t1; n += 1;
    if (same(x, y)) ok += 1;
    else if (shown++ < show) console.log(`MISMATCH args=${JSON.stringify(raw).slice(0, 160)}\n  original=${brief(x)}\n  port    =${brief(y)}`);
  }
}
console.log(`${ok}/${n} identical; original ${(to / 1000).toFixed(3)} s, port ${(tp / 1000).toFixed(3)} s (${(to / tp || 0).toFixed(1)}x)`);

if (session) {
  const { result } = await session.post('Profiler.takePreciseCoverage');
  // CommonJS: both loads share one URL; the original was compiled first, so it has the lower scriptId
  const script = result.filter((s) => s.url === origUrl).sort((a, b) => Number(a.scriptId) - Number(b.scriptId))[0];
  const src = fs.readFileSync(abs, 'utf8');
  const lineAt = (off) => src.slice(0, off).split('\n').length;
  let entered = 0, blocks = 0, missed = 0;
  for (const f of script?.functions ?? []) {
    const [whole, ...inner] = f.ranges;
    if (!f.functionName || !whole || whole.count === 0) continue;   // top-level code, or a function no input entered
    entered += 1; blocks += inner.length;
    const never = inner.filter((r) => r.count === 0);
    missed += never.length;
    if (never.length) {
      const spans = never.map((r) => { const a = lineAt(r.startOffset), b = lineAt(r.endOffset); return a === b ? `${a}` : `${a}-${b}`; });
      console.log(`  ${f.functionName.padEnd(28)} ${never.length}/${inner.length} blocks never run: lines ${spans.slice(0, 16).join(', ')}${spans.length > 16 ? ' ...' : ''}`);
    }
  }
  console.log(`coverage of the original: ${entered} functions entered, ${blocks - missed}/${blocks} inner blocks reached`
    + ' (a block = a branch arm, loop body or the code after a return)');
}
process.exit(n && ok === n ? 0 : 1);
