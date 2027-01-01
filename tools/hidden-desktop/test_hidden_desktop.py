"""The program lands on the hidden desktop, its output and exit code come back, hide_me() re-runs a script there once, and
killing the wrapper kills the program (a browser must not outlive a timeout). No window is opened.
Run: py -3 -m unittest discover -s tools/hidden-desktop"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hidden_desktop as H  # noqa: E402

WRAP = [sys.executable, os.path.join(HERE, "hidden_desktop.py")]
DESK = ("import win32service as s, win32api as a; "
        "print(s.GetUserObjectInformation(s.GetThreadDesktop(a.GetCurrentThreadId()), 2), flush=True)")  # 2 = UOI_NAME
ENV = {k: v for k, v in os.environ.items() if k != H.FLAG}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=60)


def alive(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x100000, False, pid)      # SYNCHRONIZE
    if not h:
        return False
    try:
        return ctypes.windll.kernel32.WaitForSingleObject(h, 0) == 258   # WAIT_TIMEOUT: still running
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


try:
    import win32job  # noqa: F401
    HAVE = os.name == "nt"
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, "needs Windows and pywin32")
class Hidden(unittest.TestCase):
    def test_desktop_output_and_exit_code(self):
        r = run([*WRAP, sys.executable, "-c", DESK + "; raise SystemExit(7)"])
        self.assertEqual((r.stdout.strip(), r.returncode), (H.NAME, 7), r)
        here = run([sys.executable, "-c", DESK]).stdout.strip()          # control: without the wrapper it is another desktop
        self.assertTrue(here and here != H.NAME, here)

    def test_unknown_program(self):
        r = run([*WRAP, "no-such-program.exe"])
        self.assertTrue(r.returncode == 1 and "no-such-program" in r.stderr, r)

    def test_hide_me_reruns_once_with_the_same_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "s cript.py")
            with open(f, "w", encoding="utf-8") as h:
                h.write(f"import sys; sys.path.insert(1, {HERE!r}); import hidden_desktop; hidden_desktop.hide_me(); {DESK}; print(sys.argv[1:])")
            r = run([sys.executable, "-X", "utf8", f, "a b", "é"])
            self.assertEqual(r.stdout.split("\n")[:2], [H.NAME, "['a b', 'é']"], r)

    def test_a_killed_wrapper_takes_the_program_with_it(self):
        p = subprocess.Popen([*WRAP, sys.executable, "-c", "import os,time; print(os.getpid(), flush=True); time.sleep(60)"],
                             stdout=subprocess.PIPE, text=True, env=ENV)
        pid = int(p.stdout.readline())
        self.assertTrue(alive(pid))
        p.kill()
        p.wait()
        p.stdout.close()
        end = time.monotonic() + 5
        while alive(pid) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertFalse(alive(pid), "the program outlived its killed wrapper")


if __name__ == "__main__":
    unittest.main()
