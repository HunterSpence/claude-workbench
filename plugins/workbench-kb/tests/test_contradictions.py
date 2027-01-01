"""The write-time warning, the add/add merge and the journal's age. Run:
    python -m unittest discover -s plugins/workbench-kb/tests -p test_contradictions.py
"""
import testenv  # noqa: F401  first: no test knows this session

import json
import unittest
from datetime import datetime, timedelta, timezone

from test_save_port import Base, needs_git, put


class Warn(Base):
    def setUp(self):
        super().setUp()
        put(self.root / "infra" / "db.md", "---\ntitle: db\n---\n# db\n- SUPERSEDED (2026-01-05): was port 5433, now 6543.\n"
                                           "- SUPERSEDED (2026-01-06): was release 4.1.7 → now 4.2.0\n")

    def post(self, *files):
        rc, out = self.drv("--post", "--domains", "ops", "--note", "x", "--files", *files)
        self.assertEqual(rc, 0, out)
        return out

    def test_a_retired_value_in_a_saved_file_is_named_and_blocks_nothing(self):
        bad = put(self.root / "ops" / "howto.md", "# howto\nconnect to port 5433\nrelease 4.1.7 is live\nrelease 4.2.0 too\n")
        out = self.post(bad)
        self.assertEqual([(w["file"], w["line"], w["value"], w["retired_in"]) for w in out["contradiction_warnings"]],
                         [("ops/howto.md", 2, "5433", "infra/db"), ("ops/howto.md", 3, "4.1.7", "infra/db")])
        self.assertIn("NOT blocked", out["action_required"])
        self.assertIn("recorded", out["metrics"])

    def test_the_note_that_retired_it_and_a_superseded_line_are_left_alone(self):
        ok = put(self.root / "ops" / "history-of-it.md", "# h\nSUPERSEDED: was port 5433, now 6543.\n\n\nthe current port is 6543\n")
        out = self.post(ok, self.root / "infra" / "db.md")
        self.assertEqual(out["contradiction_warnings"], [])


class Merge(Base):
    @needs_git
    def test_lines_two_sessions_only_added_in_one_place_are_both_kept(self):
        ac = self.root / "active-context.md"
        ac.write_text("# Active\n- one\n", encoding="utf-8")
        base = self.pre()["ac_base"]
        ac.write_text("# Active\n- one\n- theirs\n", encoding="utf-8")
        draft = put(self.tmp / "draft.md", "# Active\n- one\n- mine\n")
        rc, out = self.drv("--ac-write", draft, "--base", base)
        self.assertEqual((rc, out["status"]), (0, "written"), out)
        self.assertEqual(ac.read_text(encoding="utf-8").split("\n")[:4], ["# Active", "- one", "- mine", "- theirs"])

    @needs_git
    def test_one_line_changed_by_both_is_still_a_conflict(self):
        ac = self.root / "active-context.md"
        ac.write_text("# Active\n- one\n", encoding="utf-8")
        base = self.pre()["ac_base"]
        ac.write_text("# Active\n- one theirs\n", encoding="utf-8")
        rc, out = self.drv("--ac-write", put(self.tmp / "draft.md", "# Active\n- one mine\n"), "--base", base)
        self.assertEqual((rc, out["status"]), (1, "conflict"), out)


class Journal(Base):
    def test_an_entry_two_months_old_is_still_in_the_journal(self):
        old = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        put(self.root / "inbox.jsonl", json.dumps({"ts": old, "session": "x", "text": "keep me"}) + "\n")
        self.drv("--post", "--domains", "ops", "--note", "a save")
        self.pre()
        self.assertIn("keep me", (self.root / "inbox.jsonl").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
