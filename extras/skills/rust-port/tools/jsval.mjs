// JSON <-> JS values for the rust-port JS tools, in rust-anything's marker format (cases.jsonl / --inputs):
// {"$map": [[k, v], ...]}, {"$set": [...]}, {"$undefined": true}, {"$bigint": "123"}, {"$date": "ISO"}, and
// {"$utf16": [code units]} for a string JSON cannot carry (a lone surrogate).
const LONE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;
export const NO = Symbol('not JSON-able');

export function decode(v) {
  if (Array.isArray(v)) return v.map(decode);
  if (!v || typeof v !== 'object') return v;
  const k = Object.keys(v);
  if (k.length === 1) {
    if (k[0] === '$map') return new Map(v.$map.map(([a, b]) => [decode(a), decode(b)]));
    if (k[0] === '$set') return new Set(v.$set.map(decode));
    if (k[0] === '$undefined') return undefined;
    if (k[0] === '$bigint') return BigInt(v.$bigint);
    if (k[0] === '$date') return new Date(v.$date);
    if (k[0] === '$utf16') return String.fromCharCode(...v.$utf16);
  }
  return Object.fromEntries(Object.entries(v).map(([a, b]) => [a, decode(b)]));
}

// NO when the value cannot be carried (a function, a class instance, NaN, a cycle deeper than 40)
export function toJson(v, d = 0) {
  if (d > 40) return NO;
  if (v === undefined) return { $undefined: true };
  if (v === null || typeof v === 'boolean') return v;
  if (typeof v === 'string') return LONE.test(v) ? { $utf16: Array.from({ length: v.length }, (_, i) => v.charCodeAt(i)) } : v;
  if (typeof v === 'number') return Number.isFinite(v) ? v : NO;
  if (typeof v === 'bigint') return { $bigint: String(v) };
  const list = (xs) => { const out = []; for (const x of xs) { const r = toJson(x, d + 1); if (r === NO) return NO; out.push(r); } return out; };
  const wrap = (key, xs) => { const r = list(xs); return r === NO ? NO : { [key]: r }; };
  if (Array.isArray(v)) return list(v);
  if (v instanceof Map) return wrap('$map', v);   // each entry is a [k, v] array
  if (v instanceof Set) return wrap('$set', v);
  if (v instanceof Date) return { $date: v.toISOString() };
  if (Object.getPrototypeOf(v) !== Object.prototype && Object.getPrototypeOf(v) !== null) return NO;
  const out = {};
  for (const [k, x] of Object.entries(v)) { const r = toJson(x, d + 1); if (r === NO) return NO; out[k] = r; }
  return out;
}
