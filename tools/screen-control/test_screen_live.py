"""The real Windows calls against a window this test opens on a hidden desktop (see live_hidden.py). Nothing appears on the visible
screen, and the tools only read. Off unless WB_LIVE=1, because it creates a hidden desktop, which endpoint protection may flag."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WRAPPER = os.path.join(HERE, "..", "hidden-desktop")


@unittest.skipUnless(os.name == "nt" and os.environ.get("WB_LIVE") == "1", "WB_LIVE=1 on Windows only")
class Live(unittest.TestCase):
    def test_the_tools_on_a_real_window(self):
        sys.path.insert(0, WRAPPER)
        import hidden_desktop
        r = subprocess.run([sys.executable, os.path.join(WRAPPER, "hidden_desktop.py"), sys.executable, "-X", "utf8",
                            os.path.join(HERE, "live_hidden.py"), hidden_desktop.NAME], capture_output=True, text=True, encoding="utf-8", timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        print(r.stdout, file=sys.stderr)
        self.assertNotIn("error", got)
        self.assertEqual(got["desktop"], hidden_desktop.NAME)
        self.assertIn('button "Save draft" at screen', got["find"])
        self.assertIn('"Live test" (python', got["windows"])
        self.assertIn('edit "" = "hello"', got["value"])
        self.assertNotIn("topsecret", r.stdout)                 # the password field's text appears nowhere
        self.assertTrue("| hello" in got["text"] and "| Ticket saved" in got["text"], got["text"])
        self.assertIn("Ticket saved", got["there"])
        self.assertEqual((got["not_there"], got["closed"]), ("still not there after 0.3 s", "gone"))


if __name__ == "__main__":
    unittest.main()
