"""Run: python -m unittest discover -s docs/knowledge/assets"""
import json
import unittest
from pathlib import Path

import stack_status


class StackStatus(unittest.TestCase):
    def test_self_test_covers_good_bad_and_empty(self):
        stack_status.self_test()

    def test_the_example_file_has_the_fields_the_script_reads(self):
        d = json.loads(Path(__file__).with_name("stack.example.json").read_text(encoding="utf-8"))
        self.assertTrue(all({"id", "pin", "probe"} <= set(c) for c in d["components"]))
        self.assertTrue(all({"id", "run"} <= set(c) for c in d["checks"]))
        self.assertTrue(all({"id", "path", "max_hours"} <= set(c) for c in d["fresh"]))


if __name__ == "__main__":
    unittest.main()
