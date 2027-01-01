"""kb_index: the refresh re-reads only what changed and ends where a full build ends; kb_health: coverage and preload. Run:
    python -m unittest discover -s plugins/workbench-kb/tests -p test_index_refresh.py
"""
import testenv  # noqa: F401  first: no test knows this session

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import kb_audit  # noqa: E402
import kb_health  # noqa: E402
import kb_index  # noqa: E402
import savelock  # noqa: E402


class Kb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wb-index-"))
        self.root = self.tmp / "kb"
        shutil.copytree(HERE.parents[2] / "kb-template", self.root)
        for p in (mock.patch.object(kb_audit, "ROOT", self.root), mock.patch.object(kb_audit, "KB", self.root),
                  mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.tmp / "claude")})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def rows(self, db):
        """Everything a search reads, without the row numbers."""
        con = sqlite3.connect(db)
        try:
            return {name: sorted(map(repr, con.execute(sql))) for name, sql in (
                ("note", "select path, size, title, ftitle, sha from note"),
                ("chunk", "select path, line, heading, body from chunk"),
                ("section", "select s.path, s.line, s.heading, c.body from section s join chunk c on c.rowid = s.rid"),
                ("notefts", "select path, pathwords, title, headings from notefts"),
                ("link", "select src, line, raw, dst from link"),
                ("scores", "select path, line, round(bm25(chunk), 9) from chunk where chunk match 'proxy OR secret OR build'"))}
        finally:
            con.close()


class Refresh(Kb):
    def test_only_changed_notes_are_read_again_and_the_result_equals_a_full_build(self):
        self.put("ops/old.md", "# old\nabout the proxy\n")
        self.put("ops/edit.md", "# edit\nbefore\n")
        self.put("ops/linker.md", "# linker\nsee " + "[" * 2 + "later" + "]" * 2 + "\n")
        kb_index.build()
        self.put("ops/edit.md", "# edit\nafter: the build secret moved\n")
        self.put("infra/later.md", "# later\nthe note that fixes a dead link\n")
        (self.root / "ops" / "old.md").unlink()
        with mock.patch.object(kb_index, "chunks_for", wraps=kb_index.chunks_for) as cut:
            status = kb_index.build()
        self.assertEqual(cut.call_count, 2, "the edited note and the new one")
        self.assertIn("2 re-read", status)
        full = self.tmp / "full.db"
        kb_index.build(full)
        a, b = self.rows(kb_audit.index_db()), self.rows(full)
        for name in a:
            self.assertEqual(a[name], b[name], name)
        self.assertTrue(any("'infra/later.md'" in r and "linker" in r for r in a["link"]), "the dead link resolves now")
        self.assertIsNone(kb_index.stale())

    def test_a_damaged_or_foreign_index_is_built_from_scratch(self):
        kb_index.build()
        con = sqlite3.connect(kb_audit.index_db())
        con.execute("delete from chunk where rowid in (select rowid from chunk limit 1)")
        con.commit()
        con.close()
        n = len(kb_index.notes())
        self.assertIn(f"{n} re-read", kb_index.build(), "chunk rows are missing: nothing is kept")
        kb_audit.index_db().write_bytes(b"not a database")
        self.assertIn(f"{n} re-read", kb_index.build())
        with mock.patch.object(kb_index, "_code", return_value="another version of the chunker"):
            self.assertIn(f"{n} re-read", kb_index.build())
        self.assertIn(f"{n} re-read", kb_index.build(full=True))

    def test_stale_asks_no_note_for_its_time_twice(self):
        kb_index.build()
        real, asked = Path.stat, []

        def stat(self_, *a, **k):
            if self_.suffix == ".md":
                asked.append(self_)
            return real(self_, *a, **k)
        with mock.patch.object(Path, "stat", stat):
            self.assertIsNone(kb_index.stale())
        self.assertEqual(asked, [], "the folder listing holds the times")
        self.put("ops/new.md", "# new\n")
        self.assertIn("1 note change", kb_index.stale())


class Health(Kb):
    def run_check(self, fn):
        kb_health.RESULTS.clear()
        fn()
        return {n: (s, d) for n, s, d in kb_health.RESULTS}

    def test_a_note_search_cannot_find_fails_the_index_check(self):
        lost = self.put("ops/lost.md", "# lost\nwords nobody can search for\n")
        self.put("ops/empty.md", "")   # no text, so no rows: not a finding
        self.assertEqual(self.run_check(kb_health.check_index_and_links)["index"][0], "PASS")
        real = savelock.read_text

        def held(p):
            if Path(p) == lost and not hasattr(held, "done"):
                held.done = True   # the build cannot read it, the check after it can
                raise PermissionError("held open")
            return real(p)
        kb_audit.index_db().unlink()
        with mock.patch.object(savelock, "read_text", held):
            status, detail = self.run_check(kb_health.check_index_and_links)["index"]
        self.assertEqual(status, "FAIL", detail)
        self.assertIn("ops/lost.md", detail)

    def test_preload_opens_every_note_and_the_journal(self):
        self.put("inbox.jsonl", '{"text": "x"}\n')
        with mock.patch.object(savelock, "read_text", wraps=savelock.read_text) as read:
            kb_health.preload()
        opened = {Path(c.args[0]).relative_to(self.root).as_posix() for c in read.call_args_list}
        self.assertEqual(opened, {p.relative_to(self.root).as_posix() for p in kb_index.notes()} | {"inbox.jsonl"})


if __name__ == "__main__":
    unittest.main()
