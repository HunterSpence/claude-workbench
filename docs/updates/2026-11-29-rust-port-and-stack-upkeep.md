# Rust porting and stack upkeep: two skills, two notes (2026-11-29)

> **Replaced** by [UPDATE.md](../../UPDATE.md): newer copies of both skills are in the [catalog](../../CATALOG.md). Kept word for word; its pinned files still download. The text says "the Rules at the top": those are the Rules in [0.3.6](0.3.6-knowledge-files-and-ponytail.md).

## Rust porting and stack upkeep: two skills, two notes (2026-11-29)
When the user says "do the 2026-11-29 section of UPDATE.md". The Rules at the top apply: no updater, change only what is
listed, and stop and report on a failure, a hash mismatch or a company-policy block. This adds two skills
(`rust-port` and `infrastructure`) and two knowledge-base notes (the rust-port test results and the stack-upkeep
findings). It changes no setting, rule, hook, plugin or MCP server, and it installs no program.
1. **Download these files** into a temporary folder outside the knowledge base, from
   `https://raw.githubusercontent.com/<owner>/claude-workbench/858646c9411a95eff994d4d7459942d56793f94a/<path in the repo>`,
   where `<owner>/claude-workbench` is the GitHub repository you read this file from. If that URL answers 404, use `main`
   in place of the long commit id; the SHA-256 still decides. Keep a file only if its SHA-256 matches, then copy it to
   its place (create a missing folder). If a file with that name is already there with different bytes, don't
   overwrite it; report it. `kb_root` is in `%USERPROFILE%\.claude\workbench\config.json`.

   | Path in the repo | Copy it to | SHA-256 |
   |---|---|---|
   | `extras/skills/rust-port/SKILL.md` | `%USERPROFILE%\.claude\skills\rust-port\SKILL.md` | `487c368974f4cb69fc7f8cfb6d04b0dbe0202c628c14e25939b310b14db92273` |
   | `extras/skills/rust-port/LOG.md` | `%USERPROFILE%\.claude\skills\rust-port\LOG.md` | `2dbb8fde8d1b904006176282507916e066faf22bfc588dbc2a1dddd6306348ff` |
   | `extras/skills/rust-port/requirements.txt` | `%USERPROFILE%\.claude\skills\rust-port\requirements.txt` | `b71ae32cae1c30836f28dbe1c5dd5a366177eb7eccbd89b58d0c1caab3b6f75f` |
   | `extras/skills/rust-port/tools/equiv.mjs` | `%USERPROFILE%\.claude\skills\rust-port\tools\equiv.mjs` | `e0f3232b3ecc034dc3b488e475d3f2c45da27d254a7630b2a2660da4b5cf7865` |
   | `extras/skills/rust-port/tools/equiv.py` | `%USERPROFILE%\.claude\skills\rust-port\tools\equiv.py` | `3bc540a04c7bf634cdb3ed485e90a9004fbd7a05a3ec61b2b7d03955f1574a6b` |
   | `extras/skills/rust-port/tools/jsval.mjs` | `%USERPROFILE%\.claude\skills\rust-port\tools\jsval.mjs` | `21680c9925b194099e2ba7c1c0c8539c4624a26a9763f45e051ee6f07aa69506` |
   | `extras/skills/rust-port/tools/mutation_gate.py` | `%USERPROFILE%\.claude\skills\rust-port\tools\mutation_gate.py` | `bcc916223ef63caf1952e106d748f4b83fb657aef1e12e56406b83c5fc97db1b` |
   | `extras/skills/rust-port/tools/pyval.py` | `%USERPROFILE%\.claude\skills\rust-port\tools\pyval.py` | `dc997a7ad36dbc4a49a04afc00dfb3c43c9f6c97db463d8efdb0d734fdc49f1f` |
   | `extras/skills/rust-port/tools/sample_calls.mjs` | `%USERPROFILE%\.claude\skills\rust-port\tools\sample_calls.mjs` | `1d111080ae5d7de7aacb9e44494cafe4577205039c621ff31116e756f5644d7f` |
   | `extras/skills/rust-port/tools/sample_calls.py` | `%USERPROFILE%\.claude\skills\rust-port\tools\sample_calls.py` | `beaf9a631b7aeb0fb6b2e7ea9aae7a412f146c2d835a5b0f5af35a9ae295c29d` |
   | `extras/skills/rust-port/tools/selftest.py` | `%USERPROFILE%\.claude\skills\rust-port\tools\selftest.py` | `0d6abf0d1d3f94284daa45cecfbac3e9595b9e5d26ed55661b9490ae8e2f5e4a` |
   | `extras/skills/infrastructure/SKILL.md` | `%USERPROFILE%\.claude\skills\infrastructure\SKILL.md` | `2a8a8fb2f9faaa139314c8b2723ff133c77801aedc206ce2cb3d4732d9263030` |
   | `extras/notes/rust-port-test-results.md` | `<kb_root>\_shared\digests\rust-port-test-results.md` | `51922c5b1b4e662a9f38a110a7249b3f46dab88846f6e5f7ba191e9ea36ce0ee` |
   | `kb-template/_shared/digests/claude-code-stack-upkeep.md` | `<kb_root>\_shared\digests\claude-code-stack-upkeep.md` | `0aff14ec34a2f6fce14787be5411fb27e86038d59673abe294784d0962df981a` |

2. **Install nothing else now.** The `rust-port` skill needs a Rust toolchain and two command-line tools; its own
   "Setup on a managed laptop" section installs them the first time the user asks for a port, and stops at any
   company-policy or proxy block.
3. Run the find skill's `refresh --all`, so the two new notes are searchable.
4. **Report** what you copied and what you skipped (and why), then tell the user to restart every Claude Code window.

To undo: delete the files your step 4 report lists as copied (never a file step 1 skipped because it was already
there), then either skill folder under `%USERPROFILE%\.claude\skills\` that is left empty (its `__pycache__` may go
with it), then run `refresh --all`.

A later kit release may ship these skills inside the workbench-core plugin. When this machine gets that release, delete
the two copies under `%USERPROFILE%\.claude\skills\`, so each exists once.

### Check after the restart
When the user says "check the 2026-11-29 section of UPDATE.md":
1. Confirm that skills named `rust-port` and `infrastructure` are in your skill list, and that
   `rust-port-test-results.md` and `claude-code-stack-upkeep.md` are in `<kb_root>\_shared\digests\`.
2. Run the rust-port self-test without Rust (its Python and Node parts; a few seconds, allow up to a minute):
   `py -3 -X utf8 "%USERPROFILE%\.claude\skills\rust-port\tools\selftest.py" --no-cargo` in cmd (use `python` if
   `py` is missing; in Git Bash the path is `"$USERPROFILE/.claude/skills/rust-port/tools/selftest.py"`, in PowerShell
   `"$env:USERPROFILE\.claude\skills\rust-port\tools\selftest.py"`). Its last line is `PASS: every check passed`.
   A failing `equiv reports coverage` check means the `coverage` package is missing; failing `same literal in both
   strings` or `equiv finds the planted bug` checks mean `hypothesis` is missing (both are in `requirements.txt` beside
   the skill). If those are the only failures, report `selftest=needs <package>`; installing a package follows company
   policy, so do not install one unless the user says so.
3. Run find for "would rebuilding Postgres in Rust make it faster" and for "what must pass before a plugin upgrade",
   and show the citations; `rust-port-test-results.md` and `claude-code-stack-upkeep.md` should each be in the top
   three of their search.
4. End with exactly one line, short enough for the user to retype elsewhere:
   `RUSTPORT skills=<ok or the missing name> selftest=<pass or the error in a few words> notes=<ok or missing> find=<rank,rank or miss>`
