"""Which model did each subagent really run on, and what did it cost? Read from its transcript, usage fields only.

  py -3 tools/lane-cost/lane_cost.py --last 5                       the five newest subagents of this machine
  py -3 tools/lane-cost/lane_cost.py lanes.json [costs.json]        lanes.json maps a name to a subagent id: {"q1-opus-low": "a1b2c3"}

One line per lane: dollars at list prices, output tokens, turns, tool calls, seconds, models. Never prints message text.
A transcript repeats a message's usage on every content block, so the last usage per message id counts.
"""
import datetime
import json
import os
import sys
from pathlib import Path

# dollars per million tokens: input, output, cache read, cache write 5 min, cache write 1 h
# shortcut: priced by family (current generation), read 2026-12-23; update when a price changes
PRICES = {"fable": (8, 40, .20, 10, 16), "opus": (4, 20, .20, 5, 8), "sonnet": (2, 10, .10, 2.5, 4), "haiku": (.1, .5, .01, .125, .2)}
HAIKU_LONG = 100_000   # a Haiku prompt over this many tokens costs five times as much


def rate(model, prompt_tokens):
    p = next((v for k, v in PRICES.items() if k in (model or "")), None)
    return tuple(5 * x for x in p) if p and "haiku" in model and prompt_tokens > HAIKU_LONG else p


def cost(path):
    use, tools, stamps, models = {}, set(), [], {}
    for line in open(path, encoding="utf-8"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("timestamp"):
            stamps.append(datetime.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")))
        m = d.get("message") or {}
        if m.get("role") != "assistant":
            continue
        if m.get("usage") and m.get("model") != "<synthetic>":   # Claude Code's own notices
            use[m.get("id")] = (m.get("model"), m["usage"])
        tools |= {c.get("id") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"}
    usd = out = read = write = 0
    for model, u in use.values():
        inp, r, o = (u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "output_tokens"))
        split = u.get("cache_creation") or {}
        w5, w1 = (split.get(f"ephemeral_{t}_input_tokens") or 0 for t in ("5m", "1h"))
        w5 = w5 if w5 + w1 else u.get("cache_creation_input_tokens") or 0
        models[model] = models.get(model, 0) + 1      # an unknown model is named, but not priced
        p = rate(model, inp + r + w5 + w1)
        if p:
            usd += (inp * p[0] + o * p[1] + r * p[2] + w5 * p[3] + w1 * p[4]) / 1e6
        out, read, write = out + o, read + r, write + w5 + w1
    return {"usd": round(usd, 3), "out": out, "cache_read": read, "cache_write": write, "turns": len(use), "tools": len(tools),
            "sec": round((max(stamps) - min(stamps)).total_seconds()) if stamps else 0, "models": models}


def main(argv):
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    if len(argv) == 2 and argv[0] == "--last" and argv[1].isdigit():
        files = sorted(root.glob("*/*/subagents/agent-*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)[:int(argv[1])]
        lanes = {f.stem[6:]: f for f in files}
    elif argv and not argv[0].startswith("-"):
        lanes = {name: next(root.glob(f"*/*/subagents/agent-{i}.jsonl"), None)
                 for name, i in json.loads(Path(argv[0]).read_text(encoding="utf-8")).items()}
    else:
        print(__doc__)
        return 2
    result = {}
    for name, f in lanes.items():
        if not f:
            print(f"{name:20} NO TRANSCRIPT")
            continue
        r = result[name] = cost(f)
        print(f"{name:20} ${r['usd']:<7} out {r['out']:>6}  turns {r['turns']:>3}  tools {r['tools']:>3}  {r['sec']:>5}s  {r['models']}")
    if len(argv) == 2 and argv[0] != "--last":
        Path(argv[1]).write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0 if result and len(result) == len(lanes) else 1


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
