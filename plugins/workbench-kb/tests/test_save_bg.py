"""--post --bg: the detached half, and what it may never do quietly. A throwaway KB with a local bare remote. Run:
    python -m unittest discover -s plugins/workbench-kb/tests -p test_save_bg.py
"""
import testenv  # noqa: F401  first: no test knows this session

import json
import os
import sys
import time
import unittest
from pathlib import Path

from test_save_port import Base, SCRIPTS, needs_git, put

sys.path.insert(0, str(SCRIPTS))
import savelock  # noqa: E402


class Bg(Base):
    def setUp(self):
        super().setUp()
        self.origin = self.tmp / "origin.git"
        self.git("init", "-q", "--bare", str(self.origin), cwd=self.tmp)
        for a in (("init", "-q"), ("config", "user.name", "t"), ("config", "user.email", "t@example.invalid"),
                  ("add", "-A"), ("commit", "-qm", "start"), ("remote", "add", "origin", str(self.origin)),
                  ("push", "-q", "-u", "origin", "HEAD")):
            self.git(*a)

    def git(self, *a, cwd=None):
        import subprocess
        return subprocess.run(["git", *a], cwd=cwd or self.root, env=self.env, capture_output=True, text=True, check=True).stdout

    def drv(self, *a, **env):
        rc, out = super().drv(*a, env=env)
        self.assertEqual(rc, 0, out)
        return out

    def save(self, note, *a, **env):
        put(self.root / "ops" / f"{note.replace(' ', '-')}.md", f"---\ntitle: {note}\n---\n# {note}\n")
        return self.drv("--post", "--bg", "--domains", "ops", "--note", note, *a, **env)

    def bg_dir(self):
        return next((self.claude / "workbench" / "kb-state").glob("*")) / "bg"

    def idle(self, seconds=60):
        """Every detached half has ended: no record says running and no lock is held."""
        end = time.time() + seconds
        while time.time() < end:
            recs = list(self.bg_dir().glob("*.json"))
            try:
                busy = any(json.loads(p.read_text("utf-8"))["state"] == "running" for p in recs) \
                    or any(savelock.is_locked(p) for p in self.bg_dir().glob("*.lock"))
            except (OSError, ValueError):
                busy = True
            if not busy:
                return
            time.sleep(0.1)
        self.fail("a detached half never ended")

    def told(self):
        return " ".join(x for x in self.drv("--pre")["next"] if "not safely done" in x)

    def hook(self, body):
        h = put(self.root / ".git" / "hooks" / "pre-push", "#!/bin/sh\n" + body + "\n")
        h.chmod(0o755)

    def remote_log(self):
        return self.git("log", "--all", "--format=%s", cwd=self.origin)

    @needs_git
    def test_bg_answers_first_then_reindexes_and_pushes(self):
        self.hook("sleep 4")
        t = time.time()
        rep = self.save("slow push", "--push")
        self.assertEqual((rep["reindex"], rep["git_push"], rep["git_commit"]), ("background", "background", "ok"), rep)
        self.assertIn("background", rep)
        self.assertLess(time.time() - t, 4, "--post --bg waited for the push")
        self.assertIn("recorded", rep["metrics"])
        self.idle()
        self.assertIn("kb save: slow push", self.remote_log())
        self.assertEqual(self.told(), "")
        self.assertEqual(list(self.bg_dir().glob("*")), [], "a clean run leaves nothing behind")

    @needs_git
    def test_a_push_that_exits_0_without_arriving_is_told_until_a_later_one_is_verified(self):
        other = self.tmp / "other.git"
        self.git("init", "-q", "--bare", str(other), cwd=self.tmp)
        self.git("remote", "set-url", "--push", "origin", str(other))   # push succeeds, the tracked branch never moves
        self.save("lost push", "--push")
        self.idle()
        for _ in range(2):   # reading never uses the notice up
            self.assertIn("not verified on the remote", self.told())
        nxt = self.drv("--pre")["next"]
        self.assertFalse(any("--skip" in x for x in nxt), "a skip never pushes, so it is not offered while a push is owed")
        self.git("remote", "set-url", "--push", "origin", str(self.origin))
        self.save("good push", "--push")
        self.idle()
        self.assertEqual(self.told(), "")
        self.assertEqual(list(self.bg_dir().glob("*.json")), [])

    @needs_git
    def test_without_bg_a_push_that_did_not_arrive_is_told_and_stays_told(self):
        self.git("remote", "set-url", "origin", str(self.tmp / "nowhere.git"))
        put(self.root / "ops" / "x.md", "x\n")
        rep = self.drv("--post", "--push", "--domains", "ops", "--note", "front")
        self.assertIn("did not arrive", rep["action_required"])
        self.assertIn("not verified", self.told())

    @needs_git
    def test_files_that_never_became_a_commit_are_not_reported_as_pushed(self):
        put(self.root / ".git" / "index.lock", "")   # left by a killed git: add and commit fail, push still exits 0
        rep = self.drv("--post", "--push", "--domains", "ops", "--note", "locked")
        self.assertTrue(rep["git_commit"].startswith("failed"), rep)
        self.assertIn("did not arrive", rep["action_required"])
        self.assertIn("but the git commit failed", self.told())

    @needs_git
    def test_a_hung_push_is_ended_with_its_process_tree(self):
        marker = self.tmp / "still-alive"
        self.hook(f"sleep 25\necho x > '{marker.as_posix()}'")
        t = time.time()
        self.save("hung push", "--push", SAVE_PUSH_TIMEOUT="3")
        self.idle()
        self.assertIn("timed out", self.told())
        time.sleep(max(0, 28 - (time.time() - t)))
        self.assertFalse(marker.exists(), "the hook outlived the timeout")

    @needs_git
    def test_a_stuck_run_gives_up_and_frees_its_lock(self):
        self.hook("sleep 25")
        self.save("stuck", "--push", SAVE_BG_DEADLINE="3", SAVE_PUSH_TIMEOUT="100")
        self.idle(40)
        self.assertIn("gave up after 3 s", self.told())

    def test_a_child_that_dies_is_told_with_its_last_words(self):
        site = self.tmp / "site"
        put(site / "sitecustomize.py", "import os, sys\nif '--background' in sys.orig_argv:\n"
                                       "    os.write(2, b'ZeroDivisionError: planted\\n'); os._exit(9)\n")
        self.save("crash", PYTHONPATH=str(site))
        time.sleep(3)
        for p in self.bg_dir().glob("*.json"):
            os.utime(p, (time.time() - 100,) * 2)
        self.assertIn("ZeroDivisionError: planted", self.told())
        self.save("next one")
        self.idle()
        self.assertEqual(self.told(), "", "a later complete run repairs what the dead one left")


class NoGit(Base):
    def test_bg_on_a_kb_without_git_only_reindexes(self):
        rc, rep = self.drv("--post", "--bg", "--domains", "ops", "--note", "no git")
        self.assertEqual((rc, rep["reindex"], rep["git_push"]), (0, "background", "skipped (no --push)"), rep)
        bg = Path(self.pre()["state_dir"]) / "bg"
        end = time.time() + 60
        while list(bg.glob("*.json")) and time.time() < end:   # a clean run deletes its record
            time.sleep(0.1)
        self.assertEqual(list(bg.glob("*.json")), [])
        self.assertFalse(any("not safely done" in x for x in self.pre()["next"]))


if __name__ == "__main__":
    unittest.main()
