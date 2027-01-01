# multi-edit

Many exact text edits in one shell call, in one file or several, all or nothing. It replaces the small open, replace, write
scripts an agent otherwise writes by hand. Python 3.10+, standard library only.

```bash
py -3 tools/multi-edit/edit.py <<'EOF'
=== src/app.py
<<<
timeout = 10
>>>
timeout = 30
<<< after
import os
>>>
import sys
=== docs/app.md
<<< all
10 seconds
>>>
30 seconds
EOF
```
- `<<<` starts the old text and `>>>` the new text. Modes: none (must occur exactly once), `all`, `after`, `before`, `append`.
- Nothing is written unless every edit in every file fits. A miss names the closest line and exits 1; bad input exits 2.
- A `.py`, `.json` or `.toml` file that parsed before must still parse (`.toml` needs Python 3.11). Line endings, byte-order
  mark and final newline are kept.
- `--dry` checks only, `-v` prints the diff, `-f FILE` reads the edits from a file, `--root DIR` names the folder to work in.

**Limits.** It edits only files under the current folder (or `--root`), and refuses `.git`, `.claude`, editor settings, shell and
PowerShell start-up files, `.github/workflows`, `.env` files and keys. It also refuses to work in a drive root, the home folder
or a folder above it. The reason: a shell command does not pass the Edit tool's permission rules or hooks.
If you have your own deny rules or hooks for Edit, this script does not run them; add the same paths to its `PROTECTED_DIRS`
and `PROTECTED_FILES`.

Codex does not need it: its `apply_patch` tool already changes several files in one call.

Test: `py -3 -m unittest discover -s tools/multi-edit`. Background: `docs/knowledge/reading-pages-and-editing-files.md`.
