#!/usr/bin/env python3
"""edit.py - many exact text edits in one call, all or nothing. Use it instead of a hand-written open/replace/write script.

  py -3 tools/multi-edit/edit.py <<'EOF'
  === path/to/file.py
  <<<
  old text, exactly as in the file (part of a line or many lines)
  >>>
  new text
  <<< all
  every_occurrence
  >>>
  replaced
  <<< after
  the anchor stays; the new lines go below the line that holds it
  >>>
  new line
  === other/file.md
  <<<
  a line to delete
  >>>
  EOF

Modes after <<< : none (the old text must occur exactly once), all, after, before (anchor, exactly once), append (no old
text: the new lines go to the end of the file). Edits apply in order, each to the result of the one before.
Everything up to the next <<< or === line belongs to the new text, blank lines too.
Nothing is written unless every edit in every file fits; a miss names the closest line. A .py / .json / .toml file that
parsed before must still parse. Line endings, BOM and final newline are kept. A content line that is itself `<<<`, `>>>`
or starts with `=== ` is written with a leading backslash.
Only files under the current folder (or --root DIR) are edited, and never .git, .claude, editor settings, shell and PowerShell
start-up files, .github/workflows, .env files or keys: a shell command does not pass the Edit tool's permission rules, so those
files stay with the Edit tool. The home folder, anything above it and a drive root are refused as the folder to work in.
Options: --dry (check only), -v (print the diff), -f FILE (read the edits from a file), --root DIR. Exit 0 done, 1 refused, 2 bad input.
"""
import difflib
import json
import os
import re
import shutil
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:   # Python 3.10: a .toml file is edited without the parse check
    tomllib = None

MODES = ("", "all", "after", "before", "append")


class Bad(Exception):
    pass


def parse(src):
    """[(path, [(mode, old, new)])]. Raises Bad with the line number on anything it does not understand."""
    files, cur, mode, buf, old = [], None, None, None, None

    def close(n):
        nonlocal mode, buf, old
        if mode is None:
            return
        if old is None and mode != "append":
            raise Bad(f"line {n}: this <<< block has no >>> line")
        if mode != "append" and not old:
            raise Bad(f"line {n}: empty old text")
        cur[1].append((mode, old, "\n".join(buf)))
        mode = buf = old = None
    for n, ln in enumerate(src.replace("\r\n", "\n").removesuffix("\n").split("\n"), 1):
        if ln.startswith("=== "):
            close(n)
            cur = (ln[4:].strip(), [])
            files.append(cur)
        elif re.fullmatch(r"<<<( \w+)?\s*", ln):
            close(n)
            if cur is None:
                raise Bad(f"line {n}: <<< before any '=== path' line")
            mode, buf = ln[3:].strip(), []
            if mode not in MODES:
                raise Bad(f"line {n}: unknown mode {mode!r} (none, {', '.join(MODES[1:])})")
        elif ln.rstrip() == ">>>" and mode is not None:
            if old is not None or mode == "append" and buf:
                raise Bad(f"line {n}: a second >>> in one block (write a literal one as \\>>>)")
            old, buf = "\n".join(buf), []
        elif mode is not None:
            buf.append(ln[1:] if re.match(r"\\+(<<<|>>>|=== )", ln) else ln)
        elif ln.strip():
            raise Bad(f"line {n}: text outside a <<< block: {ln[:60]!r}")
    close("end")
    if not files or any(not e for _, e in files):
        raise Bad("no edits" if not files else f"no edits for {next(p for p, e in files if not e)}")
    return files


def resolve(p):
    m = re.match(r"/([a-zA-Z])/(.*)", p)
    return Path(os.path.abspath(os.path.expanduser(f"{m[1]}:/{m[2]}" if m and os.name == "nt" else p)))


def near(text, old):
    """Where the old text almost matches: the usual cause is whitespace or a line that changed."""
    want = next((x for x in old.split("\n") if x.strip()), old)
    lines = text.split("\n")
    squash = lambda s: " ".join(s.split())
    same = [i for i, x in enumerate(lines, 1) if squash(want) and squash(want) in squash(x)]
    if same:
        i = same[0]
        why = "the first line matches there; a later line differs" if want in lines[i - 1] else "same words, different whitespace"
        return f"closest: line {i} ({why}): {lines[i - 1][:160]!r}"
    got = difflib.get_close_matches(want, lines, 1, 0.6)
    return f"closest: line {lines.index(got[0]) + 1}: {got[0][:160]!r}" if got else "nothing similar in the file"


def apply(text, edits):
    """(new text, [errors])."""
    errs = []
    for k, (mode, old, new) in enumerate(edits, 1):
        if mode == "append":
            text += ("" if not text or text.endswith("\n") else "\n") + new + ("\n" if not text or text.endswith("\n") else "")
            continue
        at = [m.start() for m in re.finditer(f"(?={re.escape(old)})", text)]       # overlapping matches count too
        # a blank first or last line in the old text must be blank in the file too, or "foo" + blank would match "foo" + any line
        blank = [i for i in at if (not old.startswith("\n") or i == 0 or text[i - 1] == "\n")
                 and (not old.endswith("\n") or text[i + len(old):i + len(old) + 1] == "\n")]
        if at and not blank:
            errs.append(f"edit {k}: the old text begins or ends with a blank line that the file does not have at line {text.count(chr(10), 0, at[0]) + 1}")
            continue
        if mode == "all" and len(blank) != len(at):
            errs.append(f"edit {k}: the old text begins or ends with a blank line that only some places have: leave the blank line out")
            continue
        at = blank
        n = len(at)
        if n == 0 or (n > 1 and mode != "all"):
            errs.append(f"edit {k}: old text " + (f"not found; {near(text, old)}" if n == 0 else
                        f"occurs {n} times (lines {', '.join(str(text.count(chr(10), 0, i) + 1) for i in at[:6])}): add context, or use <<< all"))
            continue
        if mode == "all":
            text = text.replace(old, new)
            continue
        a = at[0]
        b = a + len(old)
        if mode == "after":
            end = text.find("\n", b)
            text = f"{text}\n{new}" if end < 0 else f"{text[:end + 1]}{new}\n{text[end + 1:]}"
        elif mode == "before":
            start = text.rfind("\n", 0, a) + 1
            text = f"{text[:start]}{new}\n{text[start:]}"
        else:
            if not new and (a == 0 or text[a - 1] == "\n") and text[b:b + 1] == "\n":
                b += 1                                    # whole lines deleted: their line break goes too
            text = text[:a] + new + text[b:]
    return text, errs


def parses(path, text):
    """None when fine or not checked, else the error."""
    try:
        if path.suffix in (".py", ".pyw"):
            compile(text, str(path), "exec", dont_inherit=True)
        elif path.suffix == ".json":
            json.loads(text)
        elif path.suffix == ".toml" and tomllib:
            tomllib.loads(text)
    except (SyntaxError, ValueError) as e:
        return f"{type(e).__name__}: {e}"
    return None


# Left to the Edit tool, whose permission prompt names the file: settings that run code, keys, and the save skill's own file.
PROTECTED_DIRS = {".git", ".claude", ".codex", ".vscode", ".idea", ".husky", ".ssh", ".aws", ".gnupg", "secrets"}
PROTECTED_FILES = {".mcp.json", ".claude.json", ".gitconfig", ".gitmodules", ".npmrc", ".netrc", ".bashrc", ".bash_profile", ".profile",
                   ".zshrc", ".zprofile", "active-context.md"}


def refusal(path, root):
    """Why this file (a resolved path) may not be edited here, else None."""
    if not path.is_relative_to(root):
        return f"outside {root.as_posix()}: run it from the right folder, or name one with --root"
    parts, name = [p.lower() for p in path.parts[1:]], path.name.lower()
    if (PROTECTED_DIRS & set(parts) or name in PROTECTED_FILES or name.startswith(".env") or name.endswith((".env", ".pem", ".key"))
            or re.fullmatch(r"(microsoft\.\w+_)?profile\.ps1", name) or (".github", "workflows") in zip(parts, parts[1:])
            or any(":" in p for p in parts)):
        return "a protected file: use the Edit tool, so the person sees the prompt"
    return None


def write(path, data):
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():                                 # never leave the new text lying beside a file that kept the old one
            os.chmod(tmp, 0o600)
            tmp.unlink()


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    dry, verbose = "--dry" in argv, "-v" in argv
    try:
        root = Path(argv[argv.index("--root") + 1] if "--root" in argv else ".").resolve(strict=True)
        if "-f" in argv:
            src = Path(argv[argv.index("-f") + 1]).read_text(encoding="utf-8")
        else:
            src = sys.stdin.buffer.read().decode("utf-8")
        blocks = {}
        for p, e in parse(src):                          # one file named twice: one result, edits in order
            blocks.setdefault(resolve(p), []).extend(e)
    except (Bad, OSError, IndexError, UnicodeDecodeError) as e:
        print(f"edit.py: {e} (--help shows the format)", file=sys.stderr)
        return 2
    if root.parent == root or Path.home().resolve().is_relative_to(root):
        print(f"NOTHING WRITTEN\n{root.as_posix()} is too wide (a drive root, the home folder or above it): run it from the "
              "project folder, or name that with --root", file=sys.stderr)
        return 1
    plan, errs = [], []
    for path, edits in blocks.items():
        try:
            path = path.resolve(strict=True)             # judge the real file, not a link to it
            why = refusal(path, root)
            if why:
                raise OSError(why)
            raw = path.read_bytes()
            bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
            text = raw[len(bom):].decode("utf-8")
            if not os.access(path, os.W_OK):
                raise OSError("read-only")
            if path.stat().st_nlink > 1:
                raise OSError("has several names (hard links): edit it with the Edit tool")
        except (OSError, UnicodeDecodeError) as e:
            errs.append(f"{path}: {type(e).__name__}: {e}")
            continue
        crlf, breaks = raw.count(b"\r\n"), raw.count(b"\n")
        eol = "\r\n" if crlf * 2 > breaks else "\n"
        if crlf and crlf != breaks:
            errs.append(f"{path}: mixed line endings ({crlf} CRLF of {breaks}): normalise the file first")
            continue
        flat = text.replace("\r\n", "\n")
        new, bad = apply(flat, edits)
        errs += [f"{path}: {b}" for b in bad]
        if bad:
            continue
        broke = parses(path, new)
        if broke and not parses(path, flat):
            errs.append(f"{path}: the result no longer parses: {broke}")
            continue
        plan.append((path, raw, flat, new, bom + new.replace("\n", eol).encode("utf-8"), len(edits)))
    if errs:
        print("NOTHING WRITTEN\n" + "\n".join(errs), file=sys.stderr)
        return 1
    done = []
    try:
        for path, raw, flat, new, data, n in plan:
            if not dry and data != raw:
                if path.read_bytes() != raw:
                    raise OSError(f"{path} changed while the edits were being checked")
                write(path, data)
                done.append((path, raw))
    except BaseException as e:                           # Ctrl-C included: put back what was already written
        left = []
        for path, raw in reversed(done):
            try:
                write(path, raw)
            except OSError:
                left.append(str(path))
        print(f"NOTHING WRITTEN: {type(e).__name__}: {e}" + (f"; STILL CHANGED: {', '.join(left)}" if left else ""), file=sys.stderr)
        return 1
    for path, raw, flat, new, data, n in plan:
        d = list(difflib.unified_diff(flat.split("\n"), new.split("\n"), lineterm="", n=2 if verbose else 0))[2:]
        plus, minus = (sum(x[0] == c for x in d if x) for c in "+-")
        at = [re.match(r"@@ -\S+ \+(\d+)", x)[1] for x in d if x.startswith("@@ ")]
        state = "unchanged" if data == raw else "would change" if dry else "changed"
        print(f"{path.as_posix()}: {state}, {n} edits, +{plus} -{minus}" + (f", at line {', '.join(at[:12])}" if at else ""))
        if verbose:
            print("\n".join(d))
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
