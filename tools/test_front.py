"""Tests for the tools behind the front of the repository: build_catalog, build_codex, take, pin_update and check.

Every checker is tested the same way: a small good tree passes, then one planted fault must fail.
Run: python -m unittest discover -s tools -p "test_front.py" -v"""
import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_catalog as bc  # noqa: E402
import build_codex as bx  # noqa: E402
import check as ck  # noqa: E402
import pin_update as pu  # noqa: E402
import take as tk  # noqa: E402

KIT = HERE.parent
LISTS = f"# T\n\n{bc.START}\n{bc.END}\n"
ARTICLE = """---
title: Search your notes
topic: search
summary: How the notes search works
when: You have many notes.
status: current
tested: 2026-12-23
evidence: docs/evidence/search-tests.md
applies_to: [claude-code, codex]
take:
  - plugins/p/skills/alpha
---
# Search your notes

## 4. When it fits, when it does not
Take it when you have many notes.
"""
TREE = {
    "bootstrap/install.py": 'VERSION = "9.9.9"\n',
    "instructions/CLAUDE.md": "# Core\n\n@rules/a.md\n", "instructions/rules/a.md": "# Rule A\n\n- Always test.\n",
    "docs/knowledge/README.md": LISTS, "docs/evidence/README.md": LISTS, "docs/howto/README.md": LISTS,
    "docs/knowledge/search.md": ARTICLE, "docs/evidence/search-tests.md": "# Search tests\n\nWe ran it. See data/s.json.\n",
    "docs/evidence/data/s.json": "{}\n",
    "docs/howto/27-find.md": "# Find it\n\nAutomates it: none\n\n## When to use\nYou lost a file.\n",
    "docs/limits.md": "# Limits\n\nWhat it does not do.\n",
    "plugins/p/.claude-plugin/plugin.json": '{"name": "p", "displayName": "P", "version": "9.9.9", "description": "d"}\n',
    "plugins/p/skills/alpha/SKILL.md": "---\nname: alpha\ndescription: Finds notes. Use when a note is lost.\n---\n"
                                       "Run ${CLAUDE_PLUGIN_ROOT}/scripts/lib.py\n> **In Codex** nothing fills in it.\n",
    "plugins/p/skills/alpha/run.py": "print(1)\n",
    "plugins/p/skills/beta/SKILL.md": "---\nname: beta\ndescription: Set up.\ndisable-model-invocation: true\n---\nx\n",
    "plugins/p/agents/reader.md": "---\nname: reader\ndescription: Reads. Use for \"text\".\nmodel: claude-haiku-5-5\neffort: high\n"
                                  "disallowedTools: [Agent, Write, Edit]\n---\n\n**Model switch:** a note.\nmore.\n\nRead \\d+ it.\n",
    "plugins/p/agents/maker.md": "---\nname: maker\ndescription: Builds. Use for code.\nmodel: claude-opus-5-6\n"
                                 "disallowedTools: [Agent]\n---\n\nBuild it.\n",
    "plugins/p/hooks/hooks.json": json.dumps({"hooks": {"Stop": [{"hooks": [
        {"type": "command", "command": "py", "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/stop.py"]}]}]}}),
    "plugins/p/scripts/stop.py": '"""Stop hook: checks the answer.\n\nmore"""\nimport lib\n', "plugins/p/scripts/lib.py": 'import os\nMAP = "map.js"\n',
    "plugins/p/scripts/vendor/map.js": "1;\n",
    "templates/t/README.md": "# T\n\nCopy it.\n", "tools/gadget/README.md": "# gadget\n\nMeasures things.\n",
}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c",
                           "core.autocrlf=false", *args], check=True, capture_output=True).stdout


def quiet(fn, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(*args)
    return rc, out.getvalue() + err.getvalue()


class Tree(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="wb-front-")) / "repo"
        self.addCleanup(shutil.rmtree, self.root.parent, ignore_errors=True)
        for rel, text in TREE.items():
            self.put(rel, text)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    def catalog(self, *args):
        return quiet(bc.main, [*args, "--root", str(self.root)])

    def pieces(self):
        return {p["id"]: p for p in json.loads((self.root / "catalog.json").read_text(encoding="utf-8"))["pieces"]}


class Catalog(Tree):
    def test_build_then_check_passes_and_holds_every_kind(self):
        self.assertEqual(self.catalog()[0], 0, self.catalog()[1])
        self.assertEqual(self.catalog("--check")[0], 0, self.catalog("--check")[1])
        got = self.pieces()
        self.assertLessEqual({"article/search", "evidence/search-tests", "skill/alpha", "skill/beta", "agent/reader", "hook/stop",
                              "tool/gadget", "rule/a", "guide/27-find", "doc/limits", "template/t"}, set(got))
        alpha = got["skill/alpha"]
        self.assertEqual((alpha["topic"], alpha["evidence"], alpha["article"]),
                         ("search", "docs/evidence/search-tests.md", "docs/knowledge/search.md"), "a skill gets its article's topic")
        self.assertEqual(alpha["files"]["plugins/p/skills/alpha/run.py"], hashlib.sha256(b"print(1)\n").hexdigest())
        self.assertEqual(alpha["needs"], ["plugins/p/scripts/lib.py"], "a file outside the folder that it names is reported")
        self.assertEqual(alpha["when"], "Use when a note is lost.")
        self.assertGreater(alpha["always_loaded_tokens"], 0)
        self.assertEqual(got["skill/beta"]["always_loaded_tokens"], 0, "a skill the model cannot see costs nothing")
        self.assertEqual(sorted(got["hook/stop"]["files"]), ["plugins/p/scripts/lib.py", "plugins/p/scripts/stop.py", "plugins/p/scripts/vendor/map.js"],
                         "a helper file that an imported module names comes along")
        self.assertGreater(got["rule/a"]["always_loaded_tokens"], 0)
        self.assertIn("docs/evidence/data/s.json", got["evidence/search-tests"]["files"])
        self.assertIn("[Search your notes](search.md)", (self.root / "docs/knowledge/README.md").read_text(encoding="utf-8"))
        self.assertIn("[27 Find it](27-find.md)", (self.root / "docs/howto/README.md").read_text(encoding="utf-8"))

    def test_a_single_file_an_article_names_an_opt_in_hook_and_a_tool_without_a_readme(self):
        self.put("plugins/p/scripts/brake.py", '"""Stop hook, OPT-IN (not in hooks.json; see README): stops early."""\nimport lib\n')
        self.put("plugins/p/scripts/writer.py", '"""writer.py: writes the notes.\n\nmore"""\nimport lib\n')
        self.put("docs/knowledge/search.md", ARTICLE.replace("  - plugins/p/skills/alpha", "  - plugins/p/skills/alpha\n  - plugins/p/scripts/writer.py"))
        self.assertEqual(self.catalog()[0], 0, self.catalog()[1])
        got = self.pieces()
        one = got["file/plugins/p/scripts/writer.py"]
        self.assertEqual((one["what"], one["topic"], sorted(one["files"])),
                         ("writes the notes.", "search", ["plugins/p/scripts/lib.py", "plugins/p/scripts/vendor/map.js",
                                                        "plugins/p/scripts/writer.py"]))
        self.assertIn("Off until you add it", got["hook/brake"]["when"])
        self.put("tools/bare/x.py", "")
        rc, out = self.catalog("--check")
        self.assertEqual(rc, 1)
        self.assertIn("tools/bare: a tool folder needs a README.md", out)

    def test_a_changed_byte_a_new_file_and_a_removed_file_make_it_stale(self):
        self.catalog()
        for change in (lambda: self.put("plugins/p/skills/alpha/run.py", "print(2)\n"), lambda: self.put("plugins/p/skills/alpha/n.py", ""),
                       lambda: (self.root / "plugins/p/skills/alpha/run.py").unlink()):
            change()
            rc, out = self.catalog("--check")
            self.assertEqual(rc, 1)
            self.assertIn("catalog.json is stale", out)
            self.catalog()
            self.assertEqual(self.catalog("--check")[0], 0)

    def test_line_ends_do_not_change_a_hash(self):
        self.catalog()
        f = self.root / "plugins/p/skills/alpha/run.py"
        f.write_bytes(b"print(1)\r\n")
        self.assertEqual(self.catalog("--check")[0], 0)

    def test_zero_of_a_kind_fails(self):
        for rel, kind in (("plugins/p/agents", "agent"), ("docs/knowledge/search.md", "article"), ("tools/gadget", "tool")):
            with self.subTest(kind=kind):
                p = self.root / rel
                shutil.rmtree(p) if p.is_dir() else p.unlink()
                rc, out = self.catalog("--check")
                self.assertEqual(rc, 1)
                self.assertIn(f"no piece of kind {kind!r}", out)

    def test_wrong_article_headers_fail(self):
        for old, new, want in (("topic: search", "topic: cats", "topic 'cats'"), ("tested: 2026-12-23", "tested: soon", "tested must be"),
                               ("take:\n  - plugins/p/skills/alpha", "take: [plugins/p/skills/gone]", "does not exist: plugins/p/skills/gone"),
                               ("evidence: docs/evidence/search-tests.md\n", "", "no evidence"),
                               ("[claude-code, codex]", "[claude-code, cat]", "applies_to must be"), ("summary: How", "x: How", "no summary"), ("when: You", "x: You", "has no when")):
            with self.subTest(fault=new):
                self.assertIn(old, ARTICLE)
                self.put("docs/knowledge/search.md", ARTICLE.replace(old, new))
                rc, out = self.catalog("--check")
                self.assertEqual(rc, 1)
                self.assertIn(want, out)

    def test_a_stub_under_an_old_name_is_not_a_piece(self):
        self.put("extras/skills/gamma/SKILL.md", "---\nname: gamma\ndescription: Counts. Use to count.\n---\nx\n")
        self.put("plugins/p/skills/gamma/SKILL.md", "---\nname: gamma\ndescription: \"Moved to extras/skills. Old name, kept for one release.\"\n---\n")
        rc, out = self.catalog()
        self.assertEqual(rc, 0, out)
        self.assertEqual(list(self.pieces()["skill/gamma"]["files"]), ["extras/skills/gamma/SKILL.md"])
        self.assertIn("- `gamma`: moved to extras/skills", (self.root / "CATALOG.md").read_text(encoding="utf-8"))

    def test_a_folder_readme_without_the_markers_fails(self):
        self.put("docs/howto/README.md", "# no markers\n")
        self.assertIn("needs one", self.catalog()[1])

    def test_the_hash_is_of_what_git_stores(self):
        """catalog.json against the blobs of this checkout: only files changed since the last commit may differ."""
        if not (KIT / ".git").exists():
            self.skipTest("needs a git checkout of the kit")
        r = subprocess.run(["git", "-C", str(KIT), "ls-files", "--eol"], capture_output=True, check=True, text=True, encoding="utf-8")
        self.assertEqual([x for x in r.stdout.splitlines() if x.startswith(("i/crlf", "i/mixed"))], [],
                         "a text blob with CRLF: its raw download would not match the catalog")

    def test_an_agent_that_carries_ponytail_text_ships_its_licence(self):
        self.put("plugins/p/agents/maker.md", TREE["plugins/p/agents/maker.md"] + "<!-- ponytail:full · MIT -->\nrules\n")
        self.put("extras/codex/agents/maker.toml", 'name = "maker"\n')
        rc, out = self.catalog()
        self.assertEqual(rc, 1)
        self.assertIn("plugins/p/agents/ponytail-LICENSE.txt", out)
        for d in ("plugins/p/agents", "extras/codex/agents"):
            self.put(f"{d}/ponytail-LICENSE.txt", "MIT License\n")
        self.assertEqual(self.catalog()[0], 0, self.catalog()[1])
        got = self.pieces()
        self.assertEqual(sorted(got["agent/maker"]["files"]), ["extras/codex/agents/maker.toml", "extras/codex/agents/ponytail-LICENSE.txt",
                                                               "plugins/p/agents/maker.md", "plugins/p/agents/ponytail-LICENSE.txt"])
        self.assertEqual(list(got["agent/reader"]["files"]), ["plugins/p/agents/reader.md"], "no ponytail text, no licence")
        fake = lambda url, dest: shutil.copyfile(self.root / url.split("a" * 40 + "/")[1], dest)
        with mock.patch.object(tk, "download", fake):
            rc, out = quiet(tk.main, ["--repo", "o/r", "--commit", "a" * 40, "--catalog-sha", bc.sha256(self.root / "catalog.json"),
                                      "fetch", "agent/maker", "--to", str(self.root.parent / "one")])
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.root.parent / "one/plugins/p/agents/ponytail-LICENSE.txt").is_file())


class Codex(Tree):
    def run_(self, *args):
        return quiet(bx.main, [*args, "--root", str(self.root)])

    def test_manifest_agents_and_user_only_skills(self):
        self.assertEqual(self.run_()[0], 0, self.run_()[1])
        self.assertEqual(self.run_("--check")[0], 0)
        doc = json.loads((self.root / "plugins/p/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual((doc["name"], doc["version"], doc["extensions"]["com.openai"]["hooks"]), ("p", "9.9.9", {}),
                         "Claude Code's hooks.json must not run in Codex")
        self.assertIn("allow_implicit_invocation: false", (self.root / "plugins/p/skills/beta/agents/openai.yaml").read_text())
        self.assertFalse((self.root / "plugins/p/skills/alpha/agents").exists())

    def test_agents_are_valid_toml_with_the_three_required_fields(self):
        if sys.version_info < (3, 11):
            self.skipTest("tomllib came with Python 3.11")
        import tomllib
        for root in (self.root, KIT):
            for rel, text in bx.outputs(root).items():
                if rel.endswith(".toml"):
                    doc = tomllib.loads(text)
                    self.assertTrue(all(doc[k].strip() for k in ("name", "description", "developer_instructions")), rel)
        doc = tomllib.loads(bx.outputs(self.root)["extras/codex/agents/reader.toml"])
        self.assertEqual((doc["description"], doc["model"]), ('Reads. Use for "text".', "gpt-6-luna"))
        self.assertIn("Read \\d+ it.", doc["developer_instructions"])
        self.assertNotIn("Model switch", doc["developer_instructions"])

    def test_read_only_is_a_sentence_and_never_a_key_that_codex_ignores(self):
        out = bx.outputs(self.root)
        self.assertIn(bx.READ_ONLY, out["extras/codex/agents/reader.toml"])
        self.assertNotIn(bx.READ_ONLY, out["extras/codex/agents/maker.toml"])
        self.assertFalse([r for r, t in {**out, **bx.outputs(KIT)}.items() if r.endswith(".toml") and re.search(r"(?m)^sandbox_mode", t)],
                         "a custom agent file cannot replace the parent's sandbox: the key would be a false promise")

    def test_no_claude_only_variable_or_command_reaches_a_codex_file(self):
        maker = TREE["plugins/p/agents/maker.md"]
        self.put("plugins/p/agents/maker.md", maker + "\n- The Skill tool is off here: long. When the caller names a skill,\n"
                 "  Read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md` and follow it.\n- Then run `/workbench-core:save`.\n")
        text = bx.outputs(self.root)["extras/codex/agents/maker.toml"]
        self.assertIn("Never read a\n  SKILL.md from the working directory", text)
        self.assertIn("run `$save`", text)
        self.assertNotIn("CLAUDE_", text)
        for bad in ("${CLAUDE_PLUGIN_ROOT}/x.md", "${CLAUDE_SKILL_DIR}/x.py", "${user_config.python}", "{{WORKBENCH_HOME}}/x", "CLAUDE_PROJECT_DIR"):
            self.put("plugins/p/agents/maker.md", maker + f"\nOpen `{bad}`.\n")
            rc, out = self.run_()
            self.assertEqual(rc, 1, bad)
            self.assertIn("means nothing in Codex", out)
        for rel, text in bx.outputs(KIT).items():
            self.assertIsNone(bx.CLAUDE_ONLY_TEXT.search(text), rel)

    def test_a_stale_and_a_left_over_file_fail(self):
        self.run_()
        self.put("extras/codex/agents/reader.toml", "name = 'x'\n")
        self.assertIn("reader.toml is stale", self.run_("--check")[1])
        self.run_()
        (self.root / "plugins/p/agents/maker.md").unlink()
        rc, out = self.run_("--check")
        self.assertEqual(rc, 1)
        self.assertIn("maker.toml has no source", out)


class Take(Tree):
    ARGS = ["--repo", "o/claude-workbench", "--commit", "a" * 40]

    def setUp(self):
        super().setUp()
        self.catalog()
        self.sha = bc.sha256(self.root / "catalog.json")
        self.to = self.root.parent / "out"

    def go(self, *args, sha=None):
        def fake(url, dest):
            prefix = f"{tk.RAW}/o/claude-workbench/{'a' * 40}/"
            self.assertTrue(url.startswith(prefix), url)
            shutil.copyfile(self.root / url[len(prefix):], dest)
        with mock.patch.object(tk, "download", fake):
            return quiet(tk.main, [*self.ARGS, "--catalog-sha", sha or self.sha, "--cache", str(self.root.parent), *args])

    def test_fetch_writes_only_the_one_piece_and_says_what_differs(self):
        mine = self.root.parent / "mine"
        shutil.copytree(self.root / "plugins/p/skills/alpha", mine)
        (mine / "run.py").write_text("print('my own')\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in mine.rglob("*") if p.is_file()}
        rc, out = self.go("fetch", "skill/alpha", "--to", str(self.to), "--against", str(mine))
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(p.relative_to(self.to).as_posix() for p in self.to.rglob("*") if p.is_file()),
                         ["catalog.json", "plugins/p/skills/alpha/SKILL.md", "plugins/p/skills/alpha/run.py"])
        self.assertRegex(out, r"same\s+SKILL.md")
        self.assertRegex(out, r"different\s+run.py")
        self.assertIn("-print('my own')", out)
        self.assertIn("needs also: plugins/p/scripts/lib.py", out)
        self.assertEqual({p: p.read_bytes() for p in mine.rglob("*") if p.is_file()}, before, "the user's copy is never changed")

    def test_a_wrong_hash_stops_with_4_and_deletes_the_file(self):
        self.assertEqual(self.go("list", sha="0" * 64)[0], 4)
        self.put("plugins/p/skills/alpha/run.py", "print('tampered')\n")
        rc, out = self.go("fetch", "skill/alpha", "--to", str(self.to))
        self.assertEqual(rc, 4)
        self.assertIn("mismatch", out)
        self.assertFalse((self.to / "plugins/p/skills/alpha/run.py").exists())

    def test_a_folder_in_use_an_unknown_piece_and_a_path_outside_are_refused(self):
        self.assertEqual(self.go("fetch", "skill/none", "--to", str(self.to))[0], 2)
        self.assertEqual(self.go("fetch", "skill/alpha", "--to", str(self.root))[0], 2)
        for rel in ("../x", "/etc/x", "a/../../x"):
            with self.assertRaises(tk.Stop):
                tk.inside(self.root, rel)

    def test_list_names_pieces_of_one_topic(self):
        rc, out = self.go("list", "--topic", "search")
        self.assertEqual(rc, 0)
        self.assertIn("skill/alpha", out)
        self.assertNotIn("tool/gadget", out)


class Utf8Output(unittest.TestCase):
    def test_every_script_that_prints_sets_its_output_to_utf8(self):
        """On Windows without UTF-8 mode print() writes cp1252: garbled for a reader that expects UTF-8, a crash for other letters."""
        kit, bad, seen = Path(__file__).resolve().parent.parent, [], 0
        for f in kit.rglob("*.py"):
            rel = f.relative_to(kit).as_posix()
            if re.search(r"(^|/)(tests|node_modules|\.git|venv)/|(^|/)test_", rel):
                continue
            text = f.read_text(encoding="utf-8")
            if "print(" in text and re.search(r"^if __name__ == .__main__.:", text, re.M):
                seen += 1
                if "reconfigure(" not in text:
                    bad.append(rel)
        self.assertGreater(seen, 50, "the search itself still finds the scripts")
        self.assertEqual(bad, [])


class Changed(unittest.TestCase):
    """take.py changed: a made-up installed kit, then one change of each kind."""
    def setUp(self):
        self.wb = Path(tempfile.mkdtemp(prefix="wb-changed-")) / ".claude" / "workbench"
        self.addCleanup(shutil.rmtree, self.wb.parents[1], ignore_errors=True)
        files = {"README.md": "a\n", "instructions/rules/a.md": "see {{WORKBENCH_HOME}}/kit (x)\n", "plugins/p/skills/s/SKILL.md": "s\n"}
        for rel, text in files.items():
            self.put("kit/" + rel, text)
        self.put("instructions/rules/a.md", "see C:/x/.claude/workbench/kit (x)\n")
        self.put("../plugins/cache/workbench/p/1.0/skills/s/SKILL.md", "s\r\n")
        self.put("state/kit-manifest.json", json.dumps({"files": {r: hashlib.sha256(t.encode()).hexdigest() for r, t in files.items()}}))

    def put(self, rel, text):
        p = self.wb / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())

    def test_an_untouched_install_shows_nothing_and_each_change_is_named(self):
        self.assertEqual(tk.changed(self.wb), [])
        self.put("kit/README.md", "mine\n")
        self.put("instructions/rules/a.md", "see C:/x/.claude/workbench/kit (x)\nmy own line\n")
        self.put("instructions/rules/mine.md", "new\n")
        self.put("../plugins/cache/workbench/p/1.0/skills/s/SKILL.md", "patched\n")
        self.assertEqual(tk.changed(self.wb), ["changed   kit/README.md", "changed   instructions/rules/a.md",
                                               "changed   plugin cache: p/skills/s/SKILL.md", "added     instructions/rules/mine.md"])
        (self.wb / "kit/README.md").unlink()
        self.assertIn("deleted   kit/README.md", quiet(tk.main, ["changed", str(self.wb)])[1])

    def test_without_the_record_it_says_so_and_a_download_command_needs_its_options(self):
        (self.wb / "state/kit-manifest.json").unlink()
        self.assertEqual(quiet(tk.main, ["changed", str(self.wb)])[0], 2)
        self.assertEqual(quiet(tk.main, ["list"])[0], 2)


class Audit(unittest.TestCase):
    """take.py audit: this machine beside the catalog. It must call a local change a difference and never leave out an own skill."""
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="wb-audit-")) / ".claude"
        self.addCleanup(shutil.rmtree, self.home.parent, ignore_errors=True)
        sha = lambda t: hashlib.sha256(t.encode()).hexdigest()      # noqa: E731
        skill = lambda n: {"id": f"skill/{n}", "topic": "search", "always_loaded_tokens": 9, "main": f"x/skills/{n}/SKILL.md",   # noqa: E731
                           "files": {f"x/skills/{n}/SKILL.md": sha("s\n"), f"x/skills/{n}/scripts/a.py": sha("a\n")}}
        self.pieces = [skill("alpha"), skill("beta"), skill("gamma"),
                       {"id": "agent/red", "topic": "quality", "always_loaded_tokens": 3, "main": "x/agents/red.md", "files": {"x/agents/red.md": sha("r\n")}},
                       {"id": "article/a", "topic": "search", "always_loaded_tokens": 0, "main": "a.md", "files": {"a.md": "0"}}]

    def put(self, rel, text):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())

    def test_every_state_has_its_line(self):
        for n, text in (("alpha", "a\r\n"), ("beta", "my own way\n")):
            self.put(f"skills/{n}/SKILL.md", "s\n")
            self.put(f"skills/{n}/scripts/a.py", text)
        self.put("skills/team-thing/SKILL.md", "t\n")
        self.put("agents/red.md", "mine\n")
        self.put("plugins/cache/shop/kit/1.0/skills/alpha/SKILL.md", "s\n")
        rows = {(s[2:], w): note for s, _, w, note in tk.audit(self.pieces, [self.home])}
        self.assertEqual(rows, {("same", "skill/alpha"): ".claude", ("different", "skill/alpha"): "plugin kit 1.0: 1 of 2 file(s) differ",
                                ("different", "skill/beta"): ".claude: 1 of 2 file(s) differ", ("different", "agent/red"): ".claude: 1 of 1 file(s) differ",
                                ("only in the kit", "skill/gamma"): "9 tokens always on", ("only here", "skill/team-thing"): ".claude",
                                ("here more than once", "skill/alpha"): ".claude, plugin kit 1.0"})

    def test_an_empty_machine_has_only_kit_lines(self):
        self.home.mkdir()
        self.assertEqual({s for s, *_ in tk.audit(self.pieces, [self.home])}, {"3 only in the kit"})


class Pin(Tree):
    def setUp(self):
        super().setUp()
        self.put("CATALOG.md", "x\n")
        self.put("tools/take.py", "x\n")
        self.put("UPDATE.md", "top\n" + pu.block(dict.fromkeys(("Commit", *pu.FILES), pu.EMPTY)) + "\nend\n")
        self.catalog()
        git(self.root, "init", "-q")
        self.commit()

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "x")

    def pin(self, *args):
        return quiet(pu.main, [*args, "--root", str(self.root)])

    def test_unpinned_is_fine_until_a_release(self):
        self.assertEqual(self.pin("--check")[0], 0)
        self.assertEqual(self.pin("--check", "--release")[0], 1)

    def test_pin_writes_values_that_check_against_git(self):
        head = git(self.root, "rev-parse", "HEAD").decode().strip()
        self.assertEqual(self.pin()[0], 0)
        self.commit()
        self.assertEqual(self.pin("--check", "--release")[0], 0, self.pin("--check", "--release")[1])
        values = pu.read(self.root)
        self.assertEqual((values["Commit"], values["CATALOG.md"]), (head, hashlib.sha256((self.root / "CATALOG.md").read_bytes()).hexdigest()))
        text = (self.root / "UPDATE.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("top\n") and text.endswith("\nend\n"), "nothing outside the block changes")
        self.put("UPDATE.md", text.replace(values["catalog.json"], "0" * 64))
        self.assertIn("catalog.json: the SHA-256 in UPDATE.md is not the one", self.pin("--check")[1])

    def test_a_stale_catalog_is_not_pinned(self):
        self.put("plugins/p/skills/alpha/run.py", "print(3)\n")
        self.commit()
        rc, out = self.pin()
        self.assertEqual(rc, 1)
        self.assertIn("stale", out)

    def test_a_damaged_block_fails(self):
        self.put("UPDATE.md", "no block\n")
        self.assertEqual(self.pin("--check")[0], 1)


class Checks(Tree):
    def files(self):
        return bc.files_of(self.root)

    def test_links(self):
        self.put("docs/a.md", "# One two\n\n[ok](limits.md) [ok](#one-two) [ok](../tools/gadget) [ok](https://example.com/x)\n`[code](no.md)`\n"
                              "```\n[fenced](no.md)\n```\n  [memory]: nothing changes here\n")
        seen, bad = ck.check_links(self.root, self.files())
        self.assertEqual(bad, [])
        self.assertGreaterEqual(seen, 3)
        self.put("docs/b.md", "[x](gone.md)\n[y](a.md#no-such-heading)\n[z]: missing.md\n")
        self.assertEqual(len(ck.check_links(self.root, self.files())[1]), 3)

    def test_headers(self):
        self.assertEqual(ck.check_headers(self.root, self.files())[1], [])
        good = TREE["plugins/p/skills/alpha/SKILL.md"]
        for text, want in ((good.replace("name: alpha", "name: Alpha"), "is not the name"),
                           (good.replace("**In Codex**", ""), "only Claude Code fills in"), (good.replace("---\nRun", "zap: 1\n---\nRun"), "unknown"),
                           (good.replace("Finds", "F" * 1100), "standard allows"), (good + "x\n" * 500, "over 500 lines")):
            self.put("plugins/p/skills/alpha/SKILL.md", text)
            self.assertIn(want, "\n".join(ck.check_headers(self.root, self.files())[1]))

    def test_json(self):
        self.assertEqual(ck.check_json(self.root, self.files())[1], [])
        self.put("x.json", "{")
        self.assertEqual(len(ck.check_json(self.root, self.files())[1]), 1)


if __name__ == "__main__":
    unittest.main()
