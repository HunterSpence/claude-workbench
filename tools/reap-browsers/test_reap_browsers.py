"""What may be closed and, above all, what may not. No real browser is touched.
Run: py -3 -m unittest discover -s tools/reap-browsers"""
import io
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from unittest import mock

try:
    import psutil  # noqa: F401
except ImportError:
    raise unittest.SkipTest("psutil not installed")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reap_browsers as R  # noqa: E402

T, NO, YES = R.TMP, (lambda p: False), (lambda p: True)
OLD = ["chrome.exe", "--headless=new", f"--user-data-dir={os.path.join(T, 'uc_ab12cd')}", "--remote-debugging-port=5001"]


class FakeProc:
    pid = 4242

    def __init__(self, cmd, age=9999, parent=None):
        self.info = {"name": cmd[0], "create_time": time.time() - age}
        self.cmd, self.up, self.killed = cmd, parent, False

    def cmdline(self): return self.cmd
    def parent(self): return self.up
    def children(self, recursive): return []
    def memory_info(self): return mock.Mock(private=300 << 20)
    def kill(self): self.killed = True


class Reap(unittest.TestCase):
    def test_which_browser_counts_as_abandoned(self):
        self.assertEqual(R.abandoned(OLD, False, NO, 1000), os.path.normcase(os.path.join(T, "uc_ab12cd")))
        for why, args in {
            "its script still runs": (OLD, True, NO, 1000),
            "something drives it": (OLD, False, YES, 1000),
            "too young": (OLD, False, NO, 60),
            "a real window": ([c for c in OLD if "headless" not in c], False, NO, 9999),
            "the default profile": ([c for c in OLD if "user-data" not in c], False, NO, 9999),
            "a child process": ([*OLD, "--type=renderer"], False, NO, 9999),
            "a profile elsewhere": (["chrome.exe", "--headless=new", "--user-data-dir=C:/profiles/mine"], False, NO, 9999),
            "a profile deeper in temp": (["chrome.exe", "--headless=new", "--user-data-dir=" + os.path.join(T, "a", "b")], False, NO, 9999),
            "temp itself": (["chrome.exe", "--headless=new", "--user-data-dir=" + T], False, NO, 9999),
        }.items():
            with self.subTest(why):
                self.assertIsNone(R.abandoned(*args))

    def test_a_port_the_browser_chose_itself_is_read_from_the_profile(self):
        with tempfile.TemporaryDirectory(prefix="uc_") as d:
            with open(os.path.join(d, "DevToolsActivePort"), "w", encoding="utf-8") as f:
                f.write("5123\n/devtools/browser/x\n")
            cmd = ["chrome.exe", "--headless", "--user-data-dir=" + d, "--remote-debugging-port=0"]
            self.assertIsNone(R.abandoned(cmd, False, {5123}.__contains__, 9999))
            self.assertTrue(R.abandoned(cmd, False, NO, 9999))

    def sweep(self, apply, procs, log=None):
        out = io.StringIO()
        with mock.patch.object(R.psutil, "process_iter", return_value=procs), mock.patch.object(R.psutil, "net_connections", return_value=[]), \
             mock.patch.object(R.psutil, "wait_procs"), mock.patch.object(R.shutil, "rmtree") as rm, redirect_stdout(out):
            R.main(apply, log)
        return out.getvalue(), rm.call_count

    def test_reports_only_unless_told_to_apply(self):
        p, mine = FakeProc(OLD), FakeProc(["chrome.exe"])
        out, removed = self.sweep(False, [p, mine])
        self.assertTrue("would close" in out and not p.killed and removed == 0, out)
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "reap.log")
            out, removed = self.sweep(True, [p, mine], log)
            self.assertTrue(" closed " in out and p.killed and removed == 1 and not mine.killed, out)
            with open(log, encoding="utf-8") as f:
                self.assertEqual(f.read(), out)


if __name__ == "__main__":
    unittest.main()
