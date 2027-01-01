"""Run: python -m unittest discover -s <this folder>"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import handoff_lint as hl  # noqa: E402

GOOD = """# HANDOFF: move the service
## STATE AT HANDOFF (as of 2030-01-02 10:00 UTC)
- Repos: /home/dev/app, PRs: none
## START HERE
1. git -C /home/dev/app status
## Read these FIRST, in order
1. `/home/dev/app/README.md`: the layout
"""


class Lint(unittest.TestCase):
    def test_a_complete_handoff_passes(self):
        self.assertEqual(hl.lint(GOOD), [])
        self.assertEqual(hl.lint(GOOD.replace("/home/dev", "C:/work")), [], "Windows paths are absolute too")

    def test_each_missing_part_is_named(self):
        for broken, word in ((GOOD.replace("as of 2030-01-02", "now"), "dated"),
                             (GOOD.replace("1. git -C /home/dev/app status", "see above"), "next step"),
                             (GOOD.replace("/home/dev", "app"), "absolute path"),
                             (GOOD.replace("`/home/dev/app/README.md`", "`docs/README.md`"), "relative path"),
                             (GOOD.replace("PRs: none", "all clean"), "pull request")):
            found = hl.lint(broken)
            self.assertTrue(any(word in m for _, m in found), (word, found))

    def test_a_command_in_a_fence_or_under_a_subheading_is_a_next_step(self):
        step = "1. git -C /home/dev/app status"
        for body in ("```bash\n# look first\ngit -C /home/dev/app status\n```", "### Step 1\n" + step,
                     "```bash\ngit -C /home/dev/app status\n```", "Run this:\n\n### Then\n```\nmake test\n```"):
            self.assertEqual(hl.lint(GOOD.replace(step, body)), [], body)
        self.assertTrue(any("next step" in m for _, m in hl.lint(GOOD.replace(step, "```\n\n```"))), "an empty fence")

    def test_a_relative_path_is_found_without_backticks_too(self):
        line = "1. `/home/dev/app/README.md`: the layout"
        for bad in ("1. docs/plan.md: the plan", "1. [plan](docs/plan.md)", "1. `README.md`: read it", "1. plan.md first"):
            self.assertTrue(any("relative path" in m for _, m in hl.lint(GOOD.replace(line, bad))), bad)
        for fine in ("1. C:/work/app/plan.md and/or ~/notes/a.md", "1. [site](https://example.com/a.md), e.g. the v1.2 notes",
                     "1. `<file>`: <what it gives you>", "1. `/home/dev/app`: see `make test`"):
            self.assertEqual(hl.lint(GOOD.replace(line, fine)), [], fine)

    def test_a_url_is_not_a_local_path(self):
        self.assertTrue(any("absolute" in m for _, m in hl.lint("see https://example.com/home/dev/x")))

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            good, bad = Path(d, "good.md"), Path(d, "bad.md")
            good.write_text(GOOD, encoding="utf-8")
            bad.write_text("nothing", encoding="utf-8")
            self.assertEqual(hl.main([str(good)]), 0)
            self.assertEqual(hl.main([str(good), str(bad)]), 1)
            self.assertEqual(hl.main([str(good), str(Path(d, "absent.md")), str(bad)]), 2)
            self.assertEqual(hl.main([]), 2)

    def test_the_skill_template_has_the_parts_the_check_asks_for(self):
        skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
        for part in ("## STATE AT HANDOFF (as of", "## START HERE", "## Read these FIRST", "handoff_lint.py"):
            self.assertTrue(re.search(re.escape(part), skill), part)


if __name__ == "__main__":
    unittest.main()
