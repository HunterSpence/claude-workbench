---
title: WSL and Windows
topic: machine
summary: Native Windows or WSL2 for Claude Code and Codex, with numbers; .wslconfig and wsl.conf; company proxy, TLS inspection and VPN; what needs IT; Windows shell traps (Git Bash paths, heredocs, quoting, the NUL input loop, process trees, hidden windows, virus-scan cost) and their fixes.
when: You decide between native Windows and WSL2, or one of them is slow.
status: current
tested: 2026-12-23
evidence: docs/evidence/browser-and-screen-tests.md
applies_to: [claude-code, codex]
take:
  - docs/howto/05-wsl-setup-and-resume.md
  - instructions/rules/env-and-shell.md
---

# WSL and Windows

## In short
- **We run native Windows**, so every WSL number here comes from other people's tests, with a link.
- Native fits when the code lives on `C:`, needs Windows programs, or you want no admin step. WSL2 fits Linux tools and Claude Code's command sandbox.
- With WSL, keep the repository inside Linux (`~/src`), never under `/mnt/c`: small files there were 100 times slower and more.
- Most of our Windows errors came from a few shell traps. They are listed below with their fixes.

## What we do and why

| | Native Windows | WSL2 |
|---|---|---|
| [Official advice](https://code.claude.com/docs/en/setup) | Windows projects and tools | Linux toolchains, sandboxed commands |
| Admin rights | not needed for Claude Code | needed for the first install, usually with a restart |
| Command sandbox | none | yes |
| Claude in Chrome | yes | [no](https://code.claude.com/docs/en/chrome) |
| Code on `C:` | fast enough | slow through `/mnt/c` |
| Starting one small program | [43 to 203 ms in Git Bash](https://abstractobjective.dev/ai/claude-code-hooks-on-windows-cost-per-program/), one PC, October 2026; 18 to 178 ms on ours | 1.4 ms on that same PC |

**Files, others' tests:**

| Test | Inside Linux (ext4) | Under `/mnt/c` | Source |
|---|---|---|---|
| Create 2,000 files | 0.47 s | 64.6 s | [WSL 3.0.3 in a virtual machine, November 2026](https://computingforgeeks.com/wsl-containers-wslc) |
| Read 2,000 files | 0.15 s | 84.0 s | same |
| `git status`, 1,487 files | 0.004 s | 1.05 s | [WSL 2.7.13, September 2026](https://www.thetributary.ai/blog/optimizing-wsl2-claude-code-performance-guide/) |

We found no end-to-end test of Claude Code on native Windows against WSL. Agent work is mostly many small programs and small files, so a Linux home should win
there; how much of a session that saves nobody has shown.

**Our own Windows costs** (23 December 2026, [details](../evidence/browser-and-screen-tests.md)): `cmd` 18 ms, Git Bash 21 ms, Python 27 ms, `git` 34 ms, PowerShell 5.1 146 ms,
PowerShell 7 178 ms. A hook that runs on every command should not start PowerShell. The first read of a new file costs about 3 ms, later ones almost nothing.

## How it works inside: a good WSL set-up
Versions on 23 December 2026: stable 3.0.5; 3.1.0 is a [pre-release](https://github.com/microsoft/WSL/releases). Ubuntu is the default distribution, now
[26.04 LTS](https://ubuntu.com/wsl/docs/latest/reference/distributions/); the kit's setup installs 24.04.

`%USERPROFILE%\.wslconfig` (for all distributions; apply with `wsl --shutdown`):
```ini
[wsl2]
memory=6GB                    # default is half of the RAM; 6 suits a 16 GB laptop
processors=4
networkingMode=mirrored       # only if your VPN works with it; else leave this line out

[experimental]
autoMemoryReclaim=gradual     # smallest footprint when idle; the default is dropCache
```
`/etc/wsl.conf` (inside the distribution):
```ini
[boot]
systemd=true

[interop]
appendWindowsPath=false       # optional: Windows tools no longer hide Linux ones, but you must type their full path
```
- [Already on by default](https://learn.microsoft.com/en-us/windows/wsl/wsl-config): DNS tunnelling, automatic proxy, firewall, graphics card. Do not copy old guides that set them.
- Leave sparse disks off: experimental again since autumn 2026, with a fresh [report of read errors](https://github.com/microsoft/WSL/issues/42581) after five weeks (not reproduced).
- A Dev Drive [does not make WSL faster](https://learn.microsoft.com/en-us/windows/dev-drive/), and creating one needs admin rights.
- WSL has its own home folder: Claude Code, its settings, its sign-in and the kit are installed a second time there.
- The two values from the settings page that we chose (`gradual`, mirrored networking) are our reading of the documentation, not a test.

**Company network.**

| Problem | What to do |
|---|---|
| VPN and names | keep DNS tunnelling on: many VPNs reach WSL [only through it](https://learn.microsoft.com/en-us/windows/wsl/troubleshooting). Exception: Microsoft's Global Secure Access client; there turn it off or use NAT |
| VPN and networking mode | AnyConnect breaks NAT mode; some VPNs break mirrored mode. Try the other one |
| Firewall with local rules switched off | IT has to add the rule |
| Proxy that re-signs traffic, native | Claude Code [trusts the Windows store](https://code.claude.com/docs/en/network-config); `NODE_EXTRA_CA_CERTS` is the fallback |
| The same, in WSL | copy the company's root certificate as `.crt` to `/usr/local/share/ca-certificates`, run [`sudo update-ca-certificates`](https://ubuntu.com/server/docs/how-to/security/install-a-root-ca-certificate-in-the-trust-store/), then `NODE_EXTRA_CA_CERTS` |
| Proxy with Windows sign-in (NTLM, Kerberos) | Claude Code needs a gateway in between; SOCKS is not supported |

Never switch certificate checks off to get past an error.

**What needs IT:** virtualization in the BIOS; the "Virtual Machine Platform" feature; the first `wsl --install`; WSL allowed in Intune; "custom networking configuration" allowed
if you want mirrored mode ([Microsoft's baseline turns it off](https://learn.microsoft.com/en-us/windows/wsl/intune)). The text to send is in `docs/admin-asks.md`. Look before you ask:
`reg query HKLM\Software\Policies\WSL` shows the policies, `wsl --status` the state. On a virtual desktop, WSL2 also needs nested virtualization
([guide 55](../howto/55-claude-code-on-a-virtual-desktop.md)).

## Windows shell traps
From our error records (over 5,000 failed calls in autumn 2026; about half were ordinary noise). The ones that came back:

| Trap | What you see | Fix |
|---|---|---|
| Git Bash rewrites arguments that start with `/` | `/api/x` becomes `C:/Program Files/Git/api/x`, `/T` becomes `T:/` | put `MSYS_NO_PATHCONV=1` in front of the command; for `cmd` write `//c`; for `taskkill` use dashes |
| `/c/...` paths | Python and the Edit tool do not find the file | always `C:/...` |
| Quotes inside quotes inside `ssh` or `python -c` | "unexpected EOF", or half a command runs | a heredoc with a quoted end mark (`<<'EOF'`), or a script file |
| Two `$( )` with `$'\r'` in one double-quoted string (Git Bash 5.3) | an error only when it runs | count line ends with `tr -cd '\r' < f \| wc -c` |
| **Python without a script on empty input** | the log grows without end; ours reached 39 GB | see below |
| A line that holds only `\|\| true` | exit code 2 after everything ran | write `command \|\| true` on one line |
| Windows PowerShell 5.1 | no `&&`; `>` writes UTF-16 | PowerShell 7, or `-Encoding utf8` |
| Each PowerShell call is a new process | types and variables from the last call are gone | keep them in a `.ps1` file |
| `Remove-Item` in one call with `/T`, `/c` or `*` | the PowerShell tool refuses the call | one call only for the deletion, with `-LiteralPath` |
| `python` from the Microsoft Store folder | hooks hang or fail | `py -3`, or the full path |
| Text files written by Python | line ends turn into CRLF, whole files show up as changed | `newline="\n"` |
| Stopping a task leaves its children running | memory fills up, files stay locked | `taskkill -T -F -PID <number>`; never stop programs by a name pattern |
| Console windows that flash and take the focus | while you type somewhere else | start helpers with `CREATE_NO_WINDOW` (or `pythonw`); for tool servers `tools/mcp-nowin` |
| Long paths (over 260 characters) | "path not found" for a file that is there | short folder names near the drive root; ask IT for long paths |
| An unsigned program is blocked | "Application Control policy has blocked this file" | a signed build, or ask IT; never look for a way round |

**The Python loop.** Claude Code gives a command the empty device `NUL` as input, and Windows calls `NUL` a terminal. So `python`, `python -` or an empty heredoc starts Python's new
interactive prompt, which fails on it again and again. We checked it on 23 December 2026 with Python 3.13.17: the output does not stop. Fixes, the first is enough for most people:
1. In `settings.json`: `"env": {"PYTHON_BASIC_REPL": "1"}`. The old prompt reads the end of the input and exits with code 0 (checked the same day).
2. Give scripts as a file or with `-c`; never feed an interpreter through `xargs`.
3. Give every background job a time limit.

**Many small files.** When a program reads many new files, read them in parallel: 1,500 files took 4.4 to 4.7 s with one thread and 0.40 to 0.41 s with 16. We blame the virus scanner,
which looks at each file on its first opening; we did not switch it off to prove it, and neither should you.
```python
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(16) as ex:
    texts = list(ex.map(lambda p: p.read_bytes(), paths))
```

**Fewer programs.** Each start costs 18 to 180 ms. Join steps in one call, let a hook call the program itself instead of a shell around it, and use
`Git/usr/bin/bash.exe` in your own scripts: `Git/bin/bash.exe` only starts the other one (31 against 21 ms).

## When it fits, when it does not
- **Stay native** when your tools are Windows tools, when you work through a VPN that dislikes WSL, or when IT says no. You lose the sandbox: read commands before you allow them.
- **Take WSL** when the project's own instructions are for Linux, when you run code you do not know, or when tests start thousands of small programs.
- **Do not mix:** one repository, one side. The same folder used from both sides gives slow Git and changed line ends.

## Take only this piece
1. Look: `wsl --status`, `Get-Content $HOME\.wslconfig`, and the traps your own rules already name.
2. Back up `.wslconfig`, `/etc/wsl.conf` and your rule file.
3. For WSL follow [guide 05](../howto/05-wsl-setup-and-resume.md). For the traps copy the lines you need from `instructions/rules/env-and-shell.md`.
4. Check WSL: `wsl -l -v` shows version 2, and `df -T ~` inside shows `ext4`. Check the Python fix: `python - < /dev/null` in a new session ends at once.
5. Undo: restore the backups, then `wsl --shutdown`.

## With GPT / Codex
The traps and the WSL settings are the same: they belong to Windows, not to the model. Put the lines into `AGENTS.md`. Codex has a sandbox of its own; read its current
documentation for what it does on native Windows, we did not test it.

## Tried and dropped

| Tried | Result |
|---|---|
| WSL on one of our PCs | used once, later removed; its disk file had grown large. We kept no note of why it was removed |
| Browser tests inside WSL | failed once: WSL could not reach the network (older WSL) |
| A 16-thread read for files read before | no gain: a second read takes 0.05 s anyway |

## Known limits
- No WSL measurement of our own. The tests linked above used other PCs, other versions, and one a virtual machine.
- Git Bash can get slower the longer Windows runs: [one user's report](https://github.com/anthropics/claude-code/issues/80670), not checked by us.
- The PowerShell tool of Claude Code is [a preview](https://code.claude.com/docs/en/tools-reference): no profiles, no sandbox.

**Sources:** our tests in [docs/evidence/browser-and-screen-tests.md](../evidence/browser-and-screen-tests.md); the pages linked above, read on 23 December 2026.
