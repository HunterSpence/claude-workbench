"""kb_search: what a search reads, the stopword list and the weak-match line. The same-results proof over 2,000 generated
queries and the timings are in bench_search.py (not a unit test). Run:
    python -m unittest discover -s plugins/workbench-kb/tests -p test_search_speed.py
WEAK_SHARE was set on kb-template with 12 answerable questions (kb_canned.json) and 24 off-topic ones: at 0.5 it flagged
0 of 12 and 21 of the 22 off-topic ones that had hits and three words. One small set, not held out.
"""
import testenv  # noqa: F401  first: no test knows this session

import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parents[2] / "kb-template"
TMP = Path(tempfile.mkdtemp(prefix="wb-speed-"))
sys.path.insert(0, str(HERE.parent / "scripts"))
import kb_audit  # noqa: E402
import kb_index  # noqa: E402
import kb_search  # noqa: E402

OFF_TOPIC = ["best recipe for sourdough bread starter", "how to train for a marathon in winter", "tune a guitar by ear without a tuner",
             "rules of cricket explained simply", "history of the roman aqueducts", "best running shoes for flat feet"]


def setUpModule():
    root = TMP / "kb"
    shutil.copytree(TEMPLATE, root)
    for i in range(60):   # 60 notes that all hold the same words: a search has far more rows than hits
        (root / "ops" / f"filler-{i:02d}.md").write_text(f"---\ntitle: filler {i}\n---\n# filler {i}\n" + "rotate the proxy certificate today. " * 30,
                                                          encoding="utf-8")
    patches = [mock.patch.object(kb_audit, "ROOT", root), mock.patch.object(kb_audit, "KB", root),
               mock.patch.object(kb_audit, "INBOX", root / "inbox.jsonl"),
               mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(TMP / "claude"), "WORKBENCH_KB_ROOT": str(root)})]
    for p in patches:
        p.start()
        unittest.addModuleCleanup(p.stop)
    unittest.addModuleCleanup(shutil.rmtree, TMP, True)
    kb_index.build()


def cli(*argv):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["kb_search.py", *argv]), contextlib.redirect_stdout(out):
        rc = kb_search.main()
    assert rc == 0, out.getvalue()
    return out.getvalue()


class Speed(unittest.TestCase):
    def test_snippets_are_cut_for_the_listed_hits_only(self):
        with mock.patch.object(kb_search, "_snippet", wraps=kb_search._snippet) as cut:
            hits = kb_search.search("rotate proxy certificate", None, 5)
        self.assertEqual((len(hits), cut.call_count), (5, 5))

    def test_no_ranked_select_reads_the_text_of_every_match(self):
        seen, real = [], sqlite3.connect

        def connect(*a, **k):
            con = real(*a, **k)
            con.set_trace_callback(seen.append)
            return con
        with mock.patch.object(kb_search.sqlite3, "connect", connect):
            kb_search.search("rotate proxy certificate", None, 5)
            kb_search.search("rotate proxy certificate", None, 5, all_chunks=True)
        self.assertTrue(any("bm25(chunk" in q for q in seen), seen)
        self.assertEqual([q for q in seen if "bm25(" in q and "body" in q], [])

    def test_a_tie_and_a_domain_filter_read_past_the_first_batch(self):
        hits = kb_search.search("rotate proxy certificate", "ops", 40, all_chunks=False)
        self.assertEqual([h["path"] for h in hits], [f"ops/filler-{i:02d}.md" for i in range(40)])
        self.assertEqual(kb_search.search("rotate proxy certificate", "data", 5), [])


class Words(unittest.TestCase):
    def test_question_glue_is_not_searched(self):
        self.assertEqual(kb_search.terms_of("what can we do about the proxy certificate after it"), ["proxy", "certificate"])
        self.assertEqual(kb_search.terms_of("about one"), ["about", "one"], "a query of glue words only keeps them")


class Weak(unittest.TestCase):
    def test_off_topic_questions_are_marked_and_known_answers_are_not(self):
        for q in OFF_TOPIC:
            self.assertIn(kb_search.WEAK_ADVICE, cli(q), q)
        cases = json.loads((HERE / "kb_canned.json").read_text(encoding="utf-8"))["cases"]
        for c in (c for c in cases if c.get("expect")):
            self.assertNotIn(kb_search.WEAK_ADVICE, cli(c["q"]), c["q"])

    def test_json_says_weak_and_the_hits_stay(self):
        out = json.loads(cli(OFF_TOPIC[0], "--json"))
        self.assertTrue(out["weak"] and out["hits"])
        self.assertFalse(json.loads(cli("rotate proxy certificate", "--json"))["weak"])

    def test_one_or_two_words_are_never_marked(self):
        self.assertNotIn(kb_search.WEAK_ADVICE, cli("sourdough certificate"))


if __name__ == "__main__":
    unittest.main()
