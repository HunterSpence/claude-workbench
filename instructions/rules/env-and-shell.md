# Environment and shell (managed Windows: Git Bash, PowerShell, WSL)

Shell mechanics; the environment itself is `rules/corporate-environment.md`.

## Paths and quoting
- Keep repos outside OneDrive-synced folders (Desktop and Documents are often redirected there).
- Python and the Edit/Write tools take `C:/...` paths, never Git Bash's `/c/...` form. In Git Bash,
  use forward slashes. Git Bash rewrites an argument that starts with `/`: put `MSYS_NO_PATHCONV=1` in front, write `cmd //c`.
- Remote or quote-heavy commands: send a heredoc, `ssh <host> bash -s <<'EOF'` ... `EOF`, never
  nested quotes inside `ssh <host> "..."`. The same applies to `python -c`, `awk` and `eval`.
- Command substitution: `$(...)` only, never backticks. End a diagnostic chain with `last-command || true` on one line; a line that
  holds only `|| true` or `; true` is a syntax error.
- Python that writes text files: `newline="\n"`, or every line end becomes CRLF.

## PowerShell
- **Windows PowerShell 5.1 has no `&&` or `||`** (a parser error); PowerShell 7 has both. In 5.1
  chain with `; if ($?) { ... }`.
- **5.1 writes UTF-16 by default** with `Out-File` and `>`. Pass `-Encoding utf8` (5.1 then adds a
  BOM) or use PowerShell 7, which writes UTF-8 without a BOM.
- The PowerShell tool's path check can misread `/s`, `/inheritance:r` and `*` as `Remove-Item`
  targets when `Remove-Item` shares the command. Run `Remove-Item` alone, with `-LiteralPath`.
- If script execution is blocked by policy, ask IT.
- If `$ExecutionContext.SessionState.LanguageMode` says `ConstrainedLanguage`, `Add-Type` and many
  .NET calls fail by design: use Git Bash, WSL or another tool, or ask IT.

## Processes and long jobs
- **Never fork a subagent:** spawn a fresh one and pass the context. Both settings profiles turn
  fork mode off (`CLAUDE_CODE_FORK_SUBAGENT=0`); forks fail inside workflow workers.
- A background shell command is killed at its timeout. Longer work needs a scheduled task or a
  detached process. **Never `sleep N; cmd`:** poll with a real check, or use the Monitor tool.
- Pass a script to an interpreter as a file (or with `-c`). Never run `python` or `python -` on empty input (an empty heredoc,
  `xargs`): Windows calls the empty device a terminal, and Python 3.13 then writes errors without end. `PYTHON_BASIC_REPL=1` in the
  settings `env` stops it.
- Stopping a background task on Windows can leave its children running: kill the tree (`taskkill -T -F -PID <pid>`), by exact number,
  never by a name pattern.
- Starting a program costs 20 to 180 ms here, PowerShell the most: join steps, and read many new files with a thread pool.

## Memory and parallelism on a laptop
- **Run heavy jobs a few at a time** (test suites, builds, evals), sized to the free memory,
  not the core count: give each a cap with `{{WORKBENCH_HOME}}/kit/tools/memcap/memcap.py --mb <MB> --
  <command>` and run the heaviest alone. Parallel subagents each starting a test suite add up fast.
- Run stress, fuzz or pathological-input tests under an OS memory cap (a Windows job object, or
  `ulimit -v` / a cgroup inside WSL), so a runaway input can't exhaust memory.
- **Parallel sessions isolate code, not shared state.** Two sessions writing one memory file clobber
  each other, which is why the KB is journalled (`rules/memory-protocol.md`).
- **Bulk transfers share the user's connection** (model downloads, large clones, package mirrors):
  cap the rate and the number of connections, and pause them when the user needs the bandwidth.
- The Microsoft Store `python.exe` alias (under `WindowsApps`) is a stub, not an interpreter: hooks
  and scripts that call it fail. Use `py -3` or the path the installer recorded.
