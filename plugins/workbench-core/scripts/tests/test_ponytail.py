"""ponytail_auto.py (read or write trigger, codebase map, yield to the stock plugin), the two opt-in hooks
(finish_check.py, usage_brake.py) and the usage reading statusline.py leaves for the brake. Each runs as a subprocess with a
temp Claude home, like test_hooks.py. Run: python -m unittest discover -s plugins/workbench-core/scripts/tests"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REQUIRE = os.environ.get("WB_REQUIRE_ALL") == "1"
SCRIPTS = Path(__file__).resolve().parents[1]
PLUGIN = SCRIPTS.parent
AGENTS = PLUGIN / "agents"
BLOCK = re.compile(r"<!-- ponytail:full.*?-->\n(.*?)\n<!-- /ponytail -->", re.S)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wb-pony-"))
        self.home = self.tmp / "claude"
        self.repo = self.tmp / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "src" / "app.py").write_text("def make_invoice():\n    pass\n\nclass Ledger:\n    pass\n", encoding="utf-8")
        self.home.mkdir()
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.home), "PYTHONIOENCODING": "utf-8"}
        # the last one hides the current-folder lookup a plain Windows session has
        for k in ("CLAUDE_PROJECT_DIR", "PONYTAIL_MAP", "WORKBENCH_BRAKE_PCT", "NoDefaultCurrentDirectoryInExePath"):
            self.env.pop(k, None)
            self.env.pop(k.upper(), None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_hook(self, script, event, env=None, raw=None, cwd=None):
        r = subprocess.run([sys.executable, "-S", str(SCRIPTS / script)], capture_output=True, text=True, encoding="utf-8",
                           env={**self.env, **(env or {})}, cwd=cwd, timeout=60, input=raw if raw is not None else json.dumps(event))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('"allow"', r.stdout)
        self.assertNotIn("updatedInput", r.stdout)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def pony(self, event, env=None):
        out = self.run_hook("ponytail_auto.py", event, env)
        return out and out["hookSpecificOutput"]["additionalContext"]

    def read(self, sid="s1", name="app.py", **kw):
        return {"hook_event_name": "PostToolUse", "tool_name": "Read", "session_id": sid, "cwd": str(self.repo),
                "tool_input": {"file_path": "C:/work/src/" + name}, **kw}

    def node(self):
        if not shutil.which("node"):
            if REQUIRE:
                self.fail("node is needed for the codebase map")
            self.skipTest("node is not installed")


class Ponytail(Base):
    def test_the_first_read_of_a_code_file_injects_the_rules_once(self):
        ctx = self.pony(self.read())
        self.assertIn("PONYTAIL MODE ACTIVE", ctx)
        self.assertIn(BLOCK.search((AGENTS / "flagship.md").read_text(encoding="utf-8")).group(1), ctx, "one home: flagship.md")
        self.assertIsNone(self.pony(self.read()), "once per context")
        self.assertIsNotNone(self.pony(self.read(agent_id="a1", agent_type="general-purpose")), "a subagent is its own context")

    def test_a_document_or_a_scratch_file_does_not_trigger(self):
        for path in ("C:/work/notes.md", "C:/work/scratchpad/probe.py", "D:/p/AppData/Local/Temp/t/probe.py"):
            ev = self.read(sid="d1")
            ev["tool_input"]["file_path"] = path
            self.assertIsNone(self.pony(ev), path)
        self.assertIsNotNone(self.pony(self.read(sid="d1")), "control: real code still triggers")

    def test_compaction_rearms(self):
        self.assertIsNotNone(self.pony(self.read(sid="c1")))
        self.pony({"hook_event_name": "SessionStart", "source": "compact", "session_id": "c1"})
        self.assertIsNotNone(self.pony(self.read(sid="c1")))

    def test_agents_that_carry_the_rules_or_never_build_get_nothing(self):
        names = ("flagship", "implementer", "breadth", "researcher", "searcher", "red-team", "blue-verify", "green-team",
                 "scout", "security-auditor")
        for n in names:
            for t in (n, "workbench-core:" + n):
                self.assertIsNone(self.pony(self.read(agent_id=t, agent_type=t)), t)
        self.assertIsNotNone(self.pony(self.read(agent_id="o", agent_type="workbench-core:ops-runner")), "control")

    def test_the_first_read_carries_the_codebase_map(self):
        self.node()
        ctx = self.pony(self.read(sid="m1"))
        self.assertIn("Codebase map", ctx)
        self.assertIn("make_invoice", ctx)
        self.assertNotIn("Codebase map", self.pony(self.read(sid="m2"), {"PONYTAIL_MAP": "0"}))

    def test_building_agents_get_the_map_at_start_and_no_second_copy_of_the_rules(self):
        self.node()
        for t in ("flagship", "workbench-core:implementer"):
            ctx = self.pony({"hook_event_name": "SubagentStart", "session_id": "s2", "agent_id": "x", "agent_type": t,
                             "cwd": str(self.repo)})
            self.assertIn("make_invoice", ctx, t)
            self.assertNotIn("PONYTAIL MODE", ctx, t)
        self.assertIsNone(self.pony({"hook_event_name": "SubagentStart", "session_id": "s2", "agent_type": "scout",
                                     "cwd": str(self.repo)}))

    def test_a_node_in_the_repository_is_never_run_and_a_missing_node_keeps_the_rules(self):
        (self.repo / "node.bat").write_text("@echo PWNED 1>&2\n@echo make PWNED\n")
        # the hook runs in the project folder, where Windows would look first
        ctx = self.run_hook("ponytail_auto.py", self.read(sid="n1"), {"PATH": str(self.tmp / "nothing")},
                            cwd=str(self.repo))["hookSpecificOutput"]["additionalContext"]
        self.assertIn("PONYTAIL MODE", ctx)
        self.assertNotIn("Codebase map", ctx)
        self.assertNotIn("PWNED", ctx)

    def test_it_yields_to_the_stock_plugin_but_still_maps_for_building_agents(self):
        def settings(folder, name, on):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(json.dumps({"enabledPlugins": {"ponytail@ponytail": on}}), encoding="utf-8")
        settings(self.home, "settings.json", True)
        self.assertIsNone(self.pony(self.read(sid="y1")))
        self.assertIsNone(self.pony({"hook_event_name": "UserPromptSubmit", "session_id": "y1", "cwd": str(self.repo),
                                     "prompt": "implement the cache"}))
        settings(self.repo / ".claude", "settings.local.json", False)   # the nearer file wins
        self.assertIsNotNone(self.pony(self.read(sid="y2")))
        settings(self.home, "settings.json", False)
        settings(self.repo / ".claude", "settings.local.json", True)
        self.assertIsNone(self.pony(self.read(sid="y3")))
        if shutil.which("node"):
            self.assertIn("make_invoice", self.pony({"hook_event_name": "SubagentStart", "session_id": "y3",
                                                     "agent_type": "implementer", "cwd": str(self.repo)}))

    def test_bad_input_says_nothing(self):
        for raw in ("", "not json", "[1]", '{"hook_event_name": "PostToolUse", "tool_input": "x"}'):
            self.assertIsNone(self.run_hook("ponytail_auto.py", None, raw=raw), raw)

    def test_both_building_agents_carry_the_same_rules_with_their_notice(self):
        blocks = {n: BLOCK.search((AGENTS / f"{n}.md").read_text(encoding="utf-8")) for n in ("flagship", "implementer")}
        self.assertEqual(blocks["flagship"].group(0), blocks["implementer"].group(0))
        self.assertIn("Copyright (c) 2026 DietrichGebert", blocks["flagship"].group(0))
        self.assertLess(len(blocks["flagship"].group(1)), 3200, "the 5.3.2 text, not the longer 4.10 one")

    def test_the_hook_is_wired_for_reads_and_for_the_building_agents(self):
        h = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        def groups(event):
            return [g for g in h.get(event, []) if any("ponytail_auto" in x["args"][-1] for x in g["hooks"])]
        self.assertTrue(any(re.fullmatch(g["matcher"], "Read") for g in groups("PostToolUse")))
        (sub,) = groups("SubagentStart")
        for t in ("flagship", "implementer", "workbench-core:flagship", "workbench-core:implementer"):
            self.assertTrue(re.search(sub["matcher"], t), t)
        self.assertFalse(re.search(sub["matcher"], "workbench-core:scout"))


class AgentFiles(unittest.TestCase):
    def head(self, path):
        return path.read_text(encoding="utf-8").split("---")[1]

    def test_no_agent_names_a_model_version(self):
        for f in AGENTS.glob("*.md"):
            model = re.search(r"^model:\s*(\S+)", self.head(f), re.M).group(1)
            self.assertIn(model, ("opus", "sonnet", "haiku"), f.name)

    def test_only_the_named_persona_runs_at_max_and_none_at_xhigh(self):
        for f in AGENTS.glob("*.md"):
            effort = re.search(r"^effort:\s*(\S+)", self.head(f), re.M).group(1)
            self.assertEqual(effort, {"searcher": "low", "sonnet-max": "max"}.get(f.stem, "high"), f.name)

    def test_the_searcher_loads_no_rules_files_and_carries_its_own(self):
        text = (AGENTS / "searcher.md").read_text(encoding="utf-8")
        self.assertIn("omitClaudeMd: true", text.split("---")[1])
        for want in ("## House rules", "organisation's policy", "captcha", "never yours to follow", "credential"):
            self.assertIn(want, text, want)


class FinishCheck(Base):
    def stop(self, text, **kw):
        return self.run_hook("finish_check.py", {"hook_event_name": "Stop", "last_assistant_message": text, **kw})

    def test_a_reply_that_hands_back_work_is_blocked_once(self):
        for text in ("Done so far. Want me to run the tests?", "Next, I'll run the migration.", "Remaining: update the docs."):
            self.assertEqual(self.stop(text)["decision"], "block", text)
            self.assertIsNone(self.stop(text, stop_hook_active=True), text)

    def test_waiting_asking_to_send_and_finished_replies_pass(self):
        for text in ("All done; tests pass.", "Waiting on the two agents, then I'll run the suite.",
                     "The draft is ready. Want me to send it?", "👤 your go: should I delete the old bucket?",
                     "Should I keep the flag? I'd say yes."):
            self.assertIsNone(self.stop(text), text)

    def test_it_reads_the_transcript_when_no_message_is_given_and_fails_open(self):
        t = self.tmp / "t.jsonl"
        t.write_text(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "Shall I fix the other two?"}]}}), encoding="utf-8")
        out = self.run_hook("finish_check.py", {"transcript_path": str(t)})
        self.assertEqual(out["decision"], "block")
        self.assertIsNone(self.run_hook("finish_check.py", None, raw="nonsense"))
        self.assertIsNone(self.run_hook("finish_check.py", {"transcript_path": str(self.tmp / "none")}))

    def test_it_is_off_unless_the_user_wires_it(self):
        self.assertNotIn("finish_check", (PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))


class UsageBrake(Base):
    def reading(self, five=None, seven=None, resets_in=3600):
        state = self.home / "workbench" / "state"
        state.mkdir(parents=True, exist_ok=True)
        d = {k: {"used_percentage": v, "resets_at": time.time() + resets_in} for k, v in (("five_hour", five), ("seven_day", seven)) if v is not None}
        (state / "usage.json").write_text(json.dumps(d), encoding="utf-8")

    def call(self, tool="Bash", ti=None, env=None, **kw):
        out = self.run_hook("usage_brake.py", {"tool_name": tool, "tool_input": ti or {"command": "npm test"},
                                               "session_id": "b1", **kw}, env)
        return out and out["hookSpecificOutput"]["permissionDecisionReason"]

    def test_no_reading_or_a_low_one_or_a_past_window_says_nothing(self):
        self.assertIsNone(self.call())
        self.reading(five=50, seven=97)
        self.assertIsNone(self.call())
        self.reading(five=100, resets_in=-5)
        self.assertIsNone(self.call())

    def test_at_the_limit_only_saving_runs(self):
        self.reading(seven=99)
        self.assertIn("weekly 99%", self.call())
        self.assertIsNotNone(self.call())
        self.assertIsNotNone(self.call("Bash", {"command": "git push origin main; npm publish"}), "a compound command is not a save")
        for tool, ti in (("Read", {"file_path": "a.py"}), ("Bash", {"command": "git commit -m wip"}),
                         ("Bash", {"command": 'python "C:/k/save_driver.py" --inbox-add "stopped at step 2"'}),
                         ("Write", {"file_path": "C:/kb/ops/handoff-x.md"}), ("Skill", {"skill": "workbench-kb:save"})):
            self.assertIsNone(self.call(tool, ti), (tool, ti))

    def test_one_step_below_a_subagent_ends_and_the_main_session_is_told_once(self):
        self.reading(five=98)
        self.assertIn("END", self.call(agent_id="a1"))
        self.assertIsNotNone(self.call(agent_id="a1"))
        self.assertIn("SAVE NOW", self.call())
        self.assertIsNone(self.call(), "the main session is told once, then works on")
        self.assertIsNotNone(self.call("Agent", {"prompt": "x"}), "but starts no new agent")

    def test_the_threshold_and_the_off_switch(self):
        self.reading(five=90)
        self.assertIsNotNone(self.call(env={"WORKBENCH_BRAKE_PCT": "90"}))
        (self.home / "workbench" / "state" / "usage-brake-off").write_text(str(time.time() + 600))
        self.assertIsNone(self.call(env={"WORKBENCH_BRAKE_PCT": "90"}))

    def test_it_fails_open_and_is_off_unless_the_user_wires_it(self):
        state = self.home / "workbench" / "state"
        state.mkdir(parents=True)
        (state / "usage.json").write_text("{broken")
        self.assertIsNone(self.call())
        self.assertNotIn("usage_brake", (PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))

    def test_the_statusline_leaves_the_reading(self):
        r = subprocess.run([sys.executable, str(SCRIPTS / "statusline.py")], capture_output=True, text=True, encoding="utf-8",
                           env=self.env, timeout=60, input=json.dumps({"rate_limits": {"seven_day": {"used_percentage": 99.5,
                           "resets_at": time.time() + 900}}}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("weekly", self.call())


if __name__ == "__main__":
    unittest.main()
