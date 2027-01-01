"""edit.py: every mode, all or nothing, line endings, the working-folder limit.
Run: py -3 -m unittest discover -s tools/multi-edit"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit as E  # noqa: E402

TOOL = Path(E.__file__)
TMP = Path(tempfile.mkdtemp(prefix="edit-"))


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def run(src, *args, cwd=TMP):
    r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *args], input=src.encode(), capture_output=True, cwd=cwd)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def f(name, data):
    (TMP / name).write_bytes(data)
    return TMP / name


class Edit(unittest.TestCase):
    def test_modes(self):
        p = f("a.txt", "one\ntwo two\nthree\nfour\nπέντε\n".encode())
        rc, out, err = run("=== a.txt\n<<<\none\n>>>\n1\n<<< all\ntwo\n>>>\n2\n<<< after\nthr\n>>>\n3a\n3b\n<<< before\nfour\n>>>\n\n<<<\nπέντε\n>>>\nεπτά\n"
                           "<<< append\n>>>\nend\n")
        assert rc == 0 and p.read_bytes().decode() == "1\n2 2\nthree\n3a\n3b\n\nfour\nεπτά\nend\n", (out, err, p.read_bytes().decode())
        assert "changed, 6 edits" in out, out

    def test_delete_and_inline(self):
        p = f("d.txt", b"a\nb\nc\nkeep this word\n")
        assert run("=== d.txt\n<<<\nb\n>>>\n<<<\n this\n>>>\n")[0] == 0
        assert p.read_bytes() == b"a\nc\nkeep word\n"           # a whole line goes with its break; part of a line does not
        p = f("d.txt", b"x\ny")
        assert run("=== d.txt\n<<< after\ny\n>>>\nz\n")[0] == 0 and p.read_bytes() == b"x\ny\nz"

    def test_all_or_nothing(self):
        a, b = f("n1.txt", b"alpha\n"), f("n2.txt", b"beta  gamma\nx\nx\n")
        rc, _, err = run("=== n1.txt\n<<<\nalpha\n>>>\nA\n=== n2.txt\n<<<\nbeta gamma\n>>>\nB\n<<<\nx\n>>>\ny\n")
        assert rc == 1 and a.read_bytes() == b"alpha\n" and b.read_bytes().startswith(b"beta  gamma"), err
        assert "same words, different whitespace" in err and "occurs 2 times (lines 2, 3)" in err, err
        rc, _, err = run("=== n1.txt\n<<<\nalpha\n>>>\nA\n=== gone.txt\n<<<\nx\n>>>\ny\n")
        assert rc == 1 and a.read_bytes() == b"alpha\n" and "gone.txt" in err, err

    def test_line_endings(self):
        p = f("w.txt", b"\xef\xbb\xbfone\r\ntwo\r\nthree")
        assert run("=== w.txt\n<<<\none\ntwo\n>>>\n1\n2\n2b\n")[0] == 0 and p.read_bytes() == b"\xef\xbb\xbf1\r\n2\r\n2b\r\nthree"
        p = f("u.txt", b"one\ntwo\n")
        assert run("=== u.txt\r\n<<<\r\none\r\n>>>\r\n1\r\n")[0] == 0 and p.read_bytes() == b"1\ntwo\n"
        p = f("m.txt", b"one\r\ntwo\n")
        rc, _, err = run("=== m.txt\n<<<\none\n>>>\n1\n")
        assert rc == 1 and "mixed line endings" in err and p.read_bytes() == b"one\r\ntwo\n"

    def test_broken_code_is_refused(self):
        p = f("c.py", b"x = 1\n")
        rc, _, err = run("=== c.py\n<<<\nx = 1\n>>>\nx = (\n")
        assert rc == 1 and "no longer parses" in err and p.read_bytes() == b"x = 1\n", err
        q = f("bad.py", b"x = (\n")                              # it never parsed: an edit may be the repair
        assert run("=== bad.py\n<<<\nx = (\n>>>\nx = 2\n")[0] == 0 and q.read_bytes() == b"x = 2\n"
        f("j.json", b'{"a": 1}\n')
        assert run("=== j.json\n<<<\n1}\n>>>\n1,}\n")[0] == 1

    def test_format(self):
        p = f("e.txt", b"<<<\n=== x\n>>>\n")
        assert run("=== e.txt\n<<<\n\\<<<\n\\=== x\n>>>\n\\>>>\n\\\\<<<\n")[0] == 0 and p.read_bytes() == b">>>\n\\<<<\n>>>\n", p.read_bytes()
        for bad in ("", "x\n", "<<<\na\n>>>\nb\n", "=== e.txt\n", "=== e.txt\n<<<\na\n", "=== e.txt\n<<<\n>>>\nb\n", "=== e.txt\n<<< nope\na\n>>>\nb\n",
                    "=== e.txt\n<<<\na\n>>>\nb\n>>>\nc\n"):
            rc, _, err = run(bad)
            assert rc == 2 and "edit.py:" in err, (bad, rc, err)

    def test_dry_and_order(self):
        p = f("o.txt", b"a\n")
        rc, out, _ = run("=== o.txt\n<<<\na\n>>>\nb\n<<<\nb\n>>>\nc\n", "--dry", "-v")
        assert rc == 0 and "would change" in out and "+c" in out and p.read_bytes() == b"a\n", out
        assert run("=== o.txt\n<<<\na\n>>>\nb\n=== ./o.txt\n<<<\nb\n>>>\nc\n")[0] == 0 and p.read_bytes() == b"c\n"

    def test_blank_lines_in_old_text(self):
        """A stray blank line once put the edit in the wrong place and still reported success."""
        p = f("bl.txt", b"foo\nbar\nbaz\n")
        for src in ("<<<\nfoo\n\n>>>\nFOO\n", "<<< after\nfoo\n\n>>>\nX\n", "<<< before\n\nbar\n>>>\nX\n", "<<< all\nfoo\n\n>>>\nFOO\n"):
            rc, _, err = run("=== bl.txt\n" + src)
            assert rc == 1 and "blank line" in err and p.read_bytes() == b"foo\nbar\nbaz\n", (src, err)
        assert run("=== bl.txt\n<<<\nbaz\n\n>>>\nBAZ\n")[0] == 1                 # the last line too
        p = f("bl.txt", b"foo\nx\nfoo\n\ny\n")                                  # only the second place has the blank line
        assert run("=== bl.txt\n<<<\nfoo\n\n>>>\nFOO\n")[0] == 0 and p.read_bytes() == b"foo\nx\nFOO\ny\n", p.read_bytes()
        p = f("bl.txt", b"foo\n\nbar\n")
        assert run("=== bl.txt\n<<<\nfoo\n\n>>>\nFOO\n")[0] == 0 and p.read_bytes() == b"FOO\nbar\n", p.read_bytes()

    def test_no_leftovers_and_no_wrong_place(self):
        a, b = f("r1.txt", b"a\n"), f("r2.txt", b"b\n")
        os.chmod(b, 0o400)
        rc, _, err = run("=== r1.txt\n<<<\na\n>>>\nA\n=== r2.txt\n<<<\nb\n>>>\nB\n")
        os.chmod(b, 0o600)
        assert rc == 1 and "read-only" in err and a.read_bytes() == b"a\n" and not list(TMP.glob("*.tmp")), err
        real = os.replace                                     # the second write fails: the first is put back, no temp file stays
        def flaky(x, y):
            if str(y).endswith("r2.txt"):
                raise PermissionError("locked")
            real(x, y)
        E.os.replace, stdin = flaky, sys.stdin
        try:
            cwd = os.getcwd()
            os.chdir(TMP)
            sys.stdin = io.TextIOWrapper(io.BytesIO(b"=== r1.txt\n<<<\na\n>>>\nA\n=== r2.txt\n<<<\nb\n>>>\nB\n"))
            assert E.main([]) == 1
        finally:
            E.os.replace, sys.stdin = real, stdin
            os.chdir(cwd)
        assert (a.read_bytes(), b.read_bytes()) == (b"a\n", b"b\n") and not list(TMP.glob("*.tmp"))
        p = f("bom.txt", b"\xef\xbb\xbftitle\n")
        assert run("=== bom.txt\n<<< before\ntitle\n>>>\nnew\n")[0] == 0 and p.read_bytes() == b"\xef\xbb\xbfnew\ntitle\n"
        p = f("ov.txt", b"x\nx\nx\n")
        rc, _, err = run("=== ov.txt\n<<<\nx\nx\n>>>\ny\n")
        assert rc == 1 and "occurs 2 times (lines 1, 2)" in err and p.read_bytes() == b"x\nx\nx\n", err
        q = TMP / "hard.txt"
        os.link(p, q)
        assert run("=== hard.txt\n<<< append\n>>>\nz\n")[0] == 1 and p.read_bytes() == b"x\nx\nx\n"

    def test_only_the_working_folder_and_no_protected_files(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "o.txt"
            out.write_bytes(b"a\n")
            src = f"=== {out.as_posix()}\n<<<\na\n>>>\nb\n"
            rc, _, err = run(src)
            assert rc == 1 and "outside" in err and out.read_bytes() == b"a\n", err
            assert run(src, "--root", d)[0] == 0 and out.read_bytes() == b"b\n"     # the person can name another folder
            assert run(src, "--root")[0] == 2 and run(src, "--root", d + "/none")[0] == 2
        for name in (".env", ".env.local", "prod.env", "a.pem", "id.key", ".git/config", ".claude/settings.json", ".Claude/hooks/x.py",
                     "sub/.vscode/tasks.json", ".mcp.json", ".bashrc", "active-context.md"):
            p = TMP / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"a\n")
            rc, _, err = run(f"=== {name}\n<<<\na\n>>>\nb\n")
            assert rc == 1 and "protected" in err and p.read_bytes() == b"a\n", (name, err)
        ok = f("environment.md", b"a\n")                      # a near miss is an ordinary file
        assert run("=== environment.md\n<<<\na\n>>>\nb\n")[0] == 0 and ok.read_bytes() == b"b\n"
        assert E.refusal(TMP.resolve() / "a.txt::$DATA", TMP.resolve())

    def test_powershell_profiles_and_workflows_are_protected(self):
        for name in ("Microsoft.PowerShell_profile.ps1", "PowerShell/profile.ps1", "x/Microsoft.VSCode_profile.ps1",
                     ".github/workflows/ci.yml", "sub/.GitHub/Workflows/x.yaml"):
            p = TMP / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"a\n")
            rc, _, err = run(f"=== {name}\n<<<\na\n>>>\nb\n")
            assert rc == 1 and "protected" in err and p.read_bytes() == b"a\n", (name, err)
        for name in ("user_profile.ps1", ".github/CONTRIBUTING.md", "docs/workflows/a.md"):     # near misses
            p = TMP / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"a\n")
            assert run(f"=== {name}\n<<<\na\n>>>\nb\n")[0] == 0 and p.read_bytes() == b"b\n", name

    def test_the_home_folder_and_a_drive_root_are_never_the_root(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d).resolve() / "home"
            (home / "proj").mkdir(parents=True)
            p = home / "proj" / "a.txt"
            p.write_bytes(b"a\n")
            src = f"=== {p.as_posix()}\n<<<\na\n>>>\nb\n"
            with mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)}):
                for wide in (home, home.parent, Path(home.anchor)):
                    rc, _, err = run(src, "--root", str(wide))
                    assert rc == 1 and "too wide" in err and p.read_bytes() == b"a\n", (wide, rc, err)
                assert run(src, cwd=home)[0] == 1 and p.read_bytes() == b"a\n"          # the default root too
                assert run(src, "--root", str(home / "proj"))[0] == 0 and p.read_bytes() == b"b\n"

    def test_a_link_out_of_the_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.txt").write_bytes(b"a\n")
            link = TMP / "link"
            if os.name == "nt":                                 # a junction needs no rights
                subprocess.run(["cmd", "/c", "mklink", "/J", str(link), d], capture_output=True, check=True)
            else:
                link.symlink_to(d)
            try:
                rc, _, err = run("=== link/x.txt\n<<<\na\n>>>\nb\n")
                assert rc == 1 and "outside" in err and (Path(d) / "x.txt").read_bytes() == b"a\n", err
            finally:
                os.rmdir(link) if os.name == "nt" else link.unlink()


if __name__ == "__main__":
    unittest.main()
