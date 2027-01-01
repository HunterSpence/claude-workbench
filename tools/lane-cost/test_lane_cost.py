import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lane_cost


def row(mid, model, usage, tool=None):
    content = [{"type": "tool_use", "id": tool}] if tool else [{"type": "text", "text": "PRIVATE"}]
    return json.dumps({"timestamp": f"2026-01-01T00:00:{len(mid):02d}Z", "message": {"role": "assistant", "id": mid, "model": model,
                                                                                      "usage": usage, "content": content}})


class LaneCost(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.sub = self.root / "projects" / "p" / "s" / "subagents"
        self.sub.mkdir(parents=True)

    def lane(self, name, *rows):
        f = self.sub / f"agent-{name}.jsonl"
        f.write_text("\n".join(rows) + "\nnot json\n", encoding="utf-8")
        return f

    def run_main(self, *argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root)}), contextlib.redirect_stdout(out):
            return lane_cost.main(list(argv)), out.getvalue()

    def test_last_usage_per_message_counts_once_and_both_cache_lifetimes_are_priced(self):
        first = {"input_tokens": 1, "output_tokens": 1}
        last = {"input_tokens": 1_000_000, "output_tokens": 100_000, "cache_read_input_tokens": 1_000_000,
                "cache_creation": {"ephemeral_5m_input_tokens": 100_000, "ephemeral_1h_input_tokens": 100_000}}
        r = lane_cost.cost(self.lane("a", row("m", "claude-opus-5-6", first, "t1"), row("m", "claude-opus-5-6", last, "t1")))
        self.assertAlmostEqual(r["usd"], 4 + 2 + .2 + .5 + .8)
        self.assertEqual((r["turns"], r["tools"], r["models"]), (1, 1, {"claude-opus-5-6": 1}))

    def test_a_long_haiku_prompt_costs_five_times_as_much(self):
        short, long = ({"input_tokens": n, "output_tokens": 0} for n in (100_000, 100_001))
        self.assertAlmostEqual(lane_cost.cost(self.lane("s", row("m", "claude-haiku-5-5", short)))["usd"], .01)
        self.assertAlmostEqual(lane_cost.cost(self.lane("l", row("m", "claude-haiku-5-5", long)))["usd"], .05)

    def test_an_unknown_model_is_named_and_not_priced(self):
        r = lane_cost.cost(self.lane("u", row("m", "other-9", {"input_tokens": 5_000_000})))
        self.assertEqual((r["usd"], r["models"]), (0, {"other-9": 1}))

    def test_last_prints_the_model_and_no_message_text(self):
        self.lane("abc", row("m", "claude-sonnet-5-6", {"input_tokens": 10, "output_tokens": 5}))
        code, out = self.run_main("--last", "1")
        self.assertEqual(code, 0)
        self.assertIn("claude-sonnet-5-6", out)
        self.assertNotIn("PRIVATE", out)

    def test_a_missing_lane_is_reported_and_fails(self):
        self.lane("abc", row("m", "claude-sonnet-5-6", {"input_tokens": 10}))
        (self.root / "lanes.json").write_text('{"one": "abc", "two": "zzz"}', encoding="utf-8")
        code, out = self.run_main(str(self.root / "lanes.json"), str(self.root / "costs.json"))
        self.assertEqual(code, 1)
        self.assertIn("two                  NO TRANSCRIPT", out)
        self.assertEqual(list(json.loads((self.root / "costs.json").read_text(encoding="utf-8"))), ["one"])


if __name__ == "__main__":
    unittest.main()
