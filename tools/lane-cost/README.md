# lane-cost

Adds up what each subagent of a Claude Code session cost, from the usage fields of its transcript: model, tokens and list price per
agent. It reads no message text. Use it to check which model really ran, and what a fan-out cost.

```bash
py -3 tools/lane-cost/lane_cost.py --help
```
What we learned from it: `docs/knowledge/token-savings.md`, `docs/knowledge/models-and-effort.md`.
