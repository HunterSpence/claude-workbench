"""Python values <-> JSON in rust-anything's marker format (its cases.jsonl and `record --inputs`), shared by
sample_calls.py and equiv.py: {"$tuple": [..]}, {"$set": [..]}, {"$bytes": [0-255 ..]}, {"$dict": [[k, v] ..]} (keys
that are not str), {"$int": "123..."} (outside i64), {"$num": "NaN" | "Infinity" | "-Infinity" | "-0"},
{"$undefined": true} (an argument left out; decodes to None). A str holding a lone surrogate passes through: JSON
carries it as a \\udXXX escape, but rust-anything's serde_json refuses it (sample_calls --surrogates is opt-in)."""
import sys
import json
import math


def enc(v, d=0):
    """The JSON form of v; ValueError when it cannot be carried (an object, a function, nesting past 40)."""
    if d > 40:
        raise ValueError("nested too deep")
    if v is None or type(v) in (bool, str):
        return v
    if isinstance(v, str):
        return str(v)   # a str subclass: its plain value
    if isinstance(v, int):
        return int(v) if -2 ** 63 <= v < 2 ** 63 else {"$int": str(int(v))}
    if isinstance(v, float):
        if math.isnan(v):
            return {"$num": "NaN"}
        if math.isinf(v):
            return {"$num": "Infinity" if v > 0 else "-Infinity"}
        return {"$num": "-0"} if v == 0 and math.copysign(1, v) < 0 else float(v)
    if isinstance(v, list):
        return [enc(x, d + 1) for x in v]
    if isinstance(v, tuple):
        return {"$tuple": [enc(x, d + 1) for x in v]}
    if isinstance(v, (set, frozenset)):
        return {"$set": sorted((enc(x, d + 1) for x in v), key=lambda x: json.dumps(x, sort_keys=True))}
    if isinstance(v, (bytes, bytearray)):   # shortcut: a bytearray comes back as bytes (no marker for it upstream)
        return {"$bytes": list(v)}
    if isinstance(v, dict):
        if all(isinstance(k, str) for k in v) and not (len(v) == 1 and next(iter(v)).startswith("$")):
            return {k: enc(x, d + 1) for k, x in v.items()}
        return {"$dict": [[enc(k, d + 1), enc(x, d + 1)] for k, x in v.items()]}   # also data shaped like a marker
    raise ValueError(type(v).__name__)


def dec(v):
    if isinstance(v, list):
        return [dec(x) for x in v]
    if not isinstance(v, dict):
        return v
    if len(v) == 1:
        (key, inner), = v.items()
        if key == "$undefined":
            return None
        if key == "$num":
            return {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf, "-0": -0.0}[inner]
        if key == "$int":
            return int(inner)
        if key == "$tuple":
            return tuple(dec(x) for x in inner)
        if key == "$set":
            return {dec(x) for x in inner}
        if key == "$bytes":
            return bytes(inner)
        if key == "$dict":
            return {dec(k): dec(x) for k, x in inner}
    return {k: dec(x) for k, x in v.items()}


def has_surrogate(v):
    if isinstance(v, str):
        return not v.isascii() and any(0xD800 <= ord(c) <= 0xDFFF for c in v)
    if isinstance(v, list):
        return any(has_surrogate(x) for x in v)
    if isinstance(v, dict):
        return any(has_surrogate(k) or has_surrogate(x) for k, x in v.items())
    return False


if __name__ == "__main__":   # self-check: every marker round-trips
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    for x in [None, True, 3, 2 ** 70, -0.0, 1.5, "a", "\udc80", [1, (2, 3)], {1, 2}, b"\x00\xff", {1: "a"},
              {"$map": 1}, {"k": [None]}]:
        y = dec(json.loads(json.dumps(enc(x))))
        assert repr(y) == repr(x), (x, y)
    assert math.isnan(dec(enc(math.nan))) and dec(enc(math.inf)) == math.inf
    print("pyval ok")
