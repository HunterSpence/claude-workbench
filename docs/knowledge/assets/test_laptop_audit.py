"""laptop_audit.ps1 only reads: static checks, plus one real run on Windows. Run: python -m unittest discover -s docs/knowledge/assets"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("laptop_audit.ps1")
WRITES = re.compile(r"\b(?:Remove|Set|New|Clear|Stop|Start|Move|Copy|Rename|Add|Disable|Enable|Invoke|Restart|Export|Register)-(?!Object\b)\w+"
                    r"|\b(?:Out|Tee)-(?:File|Object)\b|(?<![-\w$])>{1,2}(?!\$null)|\b(?:del|rm|rmdir|erase|reg|schtasks)\b", re.I)


def code(text):
    """The script without comments and without quoted text (advice such as a cache-clear command is only printed)."""
    text = re.sub(r"<#.*?#>", "", text, flags=re.S)
    text = re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", "''", text)
    return re.sub(r"#.*", "", text)


def ps(*args, **kw):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=600, **kw)


class LaptopAudit(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text(encoding="utf-8")

    def test_no_command_that_changes_anything(self):
        self.assertEqual(WRITES.findall(code(self.text)), [])
        for bad in ("Remove-Item $x", "'a' > out.txt", "Set-Content f", "del x", "New-Item d"):   # the check can fail
            self.assertTrue(WRITES.search(code(bad)), bad)

    def test_robocopy_only_lists(self):
        calls = [x for x in code(self.text).splitlines() if re.search(r"\brobocopy\b", x)]
        self.assertTrue(calls)
        self.assertTrue(all(" /L " in x for x in calls), calls)

    def test_plain_ascii_and_no_identifying_fields(self):
        self.assertTrue(self.text.isascii(), "Windows PowerShell 5.1 reads a file without a BOM in the ANSI code page")
        self.assertIsNone(re.search(r"SerialNumber|UUID|MACAddress|ComputerName|hostname", self.text, re.I))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_a_real_run_reports_every_section_and_leaves_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "proj" / "node_modules" / "a").mkdir(parents=True)
            (root / "proj" / "node_modules" / "a" / "x.bin").write_bytes(b"x" * 3_000_000)
            before = sorted(p.relative_to(root) for p in root.rglob("*"))
            r = ps("-File", str(SCRIPT), "-Json", "-NoProfileSizes", "-CodeRoot", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            j = json.loads(r.stdout)
            self.assertEqual(sorted(p.relative_to(root) for p in root.rglob("*")), before)
        self.assertEqual(set(j), {"machine", "memory", "sticks", "disks", "volumes", "slots", "battery", "bigFiles", "caches", "rebuildable",
                                  "folders", "processes", "notes"})
        self.assertGreater(j["memory"]["installedGB"], 0)
        self.assertEqual([(x["path"].replace("\\", "/").split("/")[-2:], x["MB"]) for x in j["rebuildable"]], [(["proj", "node_modules"], 3)])

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_it_runs_in_constrained_language_mode(self):
        lock = "$ExecutionContext.SessionState.LanguageMode='ConstrainedLanguage'; "
        r = ps("-Command", lock + "[IO.Path]::GetTempPath()")
        self.assertIn("language mode", r.stderr, "the lock itself must bite, or this test proves nothing")
        r = ps("-Command", lock + f". '{SCRIPT}' -Json -NoProfileSizes")
        self.assertGreater(json.loads(r.stdout)["memory"]["installedGB"], 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
