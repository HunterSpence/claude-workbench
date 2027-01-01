# Windows kernel token leak: diagnose, Microsoft's fix, workaround (2026-12-02)

> **Old section, kept word for word. Still works** for a machine without Microsoft's fix: its files are pinned by commit. The text says "the Rules at the top": those are the Rules in [0.3.6](0.3.6-knowledge-files-and-ponytail.md).

## Windows kernel token leak: diagnose, Microsoft's fix, workaround (2026-12-02)
When the user says "do the 2026-12-02 section of UPDATE.md". The Rules at the top apply: no updater, change only what
is listed, and stop and report on a failure, a hash mismatch or a company-policy block. This section replaces the
2026-12-01 one.

It deals with a Windows 11 bug that leaks kernel memory on every process start. Microsoft fixed it in KB5132057
(25H2/26H2 build .10075 and later). Machines without that fix get a per-user workaround. This section adds one note
to the knowledge base. On a machine that needs the workaround, it also adds one script under
`%LOCALAPPDATA%\TokenLeakFix\` and one shortcut in the user's Startup folder. It needs no admin rights, and you do
not install any Windows update yourself. It changes no registry value, and no Claude Code setting, rule, hook, plugin
or MCP server. Run every command below in Windows PowerShell 5.1 (`powershell.exe`), not PowerShell 7 (`pwsh`): the
scripts run under its policy and proxy settings. From any other shell or a pwsh-based tool, wrap each command in
`powershell.exe -NoProfile -Command '...'` (use a here-doc for commands that contain `'`).

1. **Download these files** into `$env:TEMP\tokenleak-1d5cc0e` (create it), never through a browser, from
   `https://raw.githubusercontent.com/<owner>/claude-workbench/1d5cc0e44d2ab1d62f0d5af2954e34002851c0f0/<path in the repo>`,
   where `<owner>/claude-workbench` is the GitHub repository you read this file from. If that URL answers 404, use `main`
   in place of the long commit id; the SHA-256 still decides.
   - Use `[Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials; Invoke-WebRequest -UseBasicParsing -OutFile <file> <url>`.
     The first part lets a company proxy that asks for the user's Windows sign-in accept the request; that is how the
     proxy is meant to be used. If that fails, try Windows' own curl, `C:\Windows\System32\curl.exe -fsSLo <file> <url>`
     (not Git Bash's curl).
   - A proxy page saying the site is blocked is a company-policy block: stop.
   - Check each file with `(Get-FileHash -Algorithm SHA256 <file>).Hash` and keep it only if it matches.

   | Path in the repo | SHA-256 |
   |---|---|
   | `extras/fixes/windows-token-leak/README.md` | `deac3c872db265e7df4e812bb9c24c3ec3ab68de239cffb07f1297d44cfc30bb` |
   | `extras/fixes/windows-token-leak/diagnose.ps1` | `fcbb475da919e2ba3cb92d7059f519d1ce8ce1b0d49f25e0e32501b501db6809` |
   | `extras/fixes/windows-token-leak/install.ps1` | `8fd6aefe9cefd7bbc5e6d622a4c6e76ca93e3d2bca9275edec278e3eeaf5c084` |

2. **Copy the note** `README.md` to `<kb_root>\_shared\digests\windows-token-leak.md`. `kb_root` is in
   `%USERPROFILE%\.claude\workbench\config.json`; create `_shared\digests\` if it is missing.
   - No file there yet: copy it. A file there with SHA-256
     `f5d52c22afbac8529afb2f0776988181fb1cb0acc248446c59f795e9e071f344` (the 2026-12-01 copy): replace it.
   - Any other bytes: don't overwrite it; report it.
   - Then run the find skill's `refresh --all`.
   - If config.json or `kb_root` is missing, or the refresh fails, skip this step, note why for the report, and go on.
     The workaround does not depend on the knowledge base.
3. **Check the company's script policy, then diagnose (read-only).**
   - Run `powershell.exe -NoProfile -Command "Get-ExecutionPolicy -List"`. If MachinePolicy, UserPolicy, LocalMachine or CurrentUser says Restricted or
     AllSigned, stop and report it; run neither script.
   - Otherwise run `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "$env:TEMP\tokenleak-1d5cc0e\diagnose.ps1"`
     and show the user its whole output.
   - Stop and report on a `TOKENDIAG STOP` line, or on an error mentioning disabled scripts, "not digitally signed",
     "language mode", "Cannot add type", "blocked by group policy" or "contains malicious content". Those are
     company-policy blocks; a `32-bit` STOP only means the 64-bit `powershell.exe` must be used.
   - No line starting with `TOKENDIAG` at all: stop and report the output.
   - A `TOKENDIAG` line with other errors above it: go on; the `msfix=` value comes from the Windows build alone.
4. **Decide from the `TOKENDIAG` line:**
   - `msfix=yes`: Windows already has Microsoft's fix. Install nothing.
     - If `workaround=yes`, offer the undo below.
     - If `pool` is above 3 GB, tell the user one reboot frees it.
     - Go to step 6.
   - `msfix=no` (25H2/26H2 before build .10075): tell the user the real fix is the KB5132057 update. They can take it
     from the Optional updates page under Settings > Windows Update, if their company allows it; otherwise the
     2026-12-08 security update carries it. The user installs it, not you. Then do step 5: the workaround covers the
     time until then.
   - `msfix=none-announced` (24H2): do step 5.
   - `msfix=unknown` (another Windows version, for example 23H2 or Windows 10, where this bug may not exist): do step 5
     only if `toke` is 1 GB or more. Otherwise go to step 6.
5. **Install the workaround.** Run
   `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "$env:TEMP\tokenleak-1d5cc0e\install.ps1"`, not as
   administrator.
   - It prints one of: `INSTALLED and working now: ...` (green), `NOT NEEDED: ...` (green), or a `STOP: ...` line.
   - A STOP line, or any of the step 3 policy errors, is a company-policy block: stop and report it. Do not unblock,
     sign, re-encode or paste the script to get around it.
   - If it prints `Installed, but the test run did not set the value`, report that line as it is.
   - After `STOP: could not create the Startup shortcut`, delete `$env:LOCALAPPDATA\TokenLeakFix` (the installer had
     already written fix.ps1 there), then report.
6. **Report** in one line, with the fields separated by single spaces:
   `TOKENLEAK diag=<win>/<msfix>/<pool>/<toke>/<top> note=<copied | replaced | kept-different | skipped:<hyphenated-reason>> install=<ok | not-needed | skipped | stop:<few-hyphenated-words>> log=<last line of %LOCALAPPDATA%\TokenLeakFix\log.txt, or none>`
   For example: `TOKENLEAK diag=26100.NNNN/none-announced/5.2GB/3.10GB/Toke note=copied install=ok log=... after=0 ...`
   If the workaround was installed, tell the user to **restart the PC**: only a reboot frees memory that already leaked.

To undo the workaround:
- Delete `TokenLeakFix.lnk` from the Startup folder (`[Environment]::GetFolderPath('Startup')`) and the
  `%LOCALAPPDATA%\TokenLeakFix` folder, then sign out and back in. Windows restores its own value at sign-in.
- If the 2026-12-01 version had run here, it also wrote the registry copy. To put Windows' default back:
  `Set-ItemProperty 'HKCU:\Control Panel\Desktop' ForegroundLockTimeout 200000`.
- Undo it once the machine has Microsoft's fix: `diagnose.ps1` then shows `msfix=yes`, and new log lines say `msfix=yes`.
- Keep the knowledge-base note.

### Check after the restart
When the user says "check the 2026-12-02 section of UPDATE.md" (after a reboot):
1. Run `diagnose.ps1` again (from `$env:TEMP\tokenleak-1d5cc0e`, or download it again by step 1) and show its output.
2. If the workaround is installed, show the last 3 lines of `%LOCALAPPDATA%\TokenLeakFix\log.txt`. The newest should be
   from this boot, with `window=300s` and `after=0` in it, written about 5 minutes after sign-in.
   - `via=REFUSED` in it: something running as administrator held the foreground at sign-in. Tell the user to
     double-click the `TokenLeakFix` shortcut in the Startup folder (`shell:startup`) once per session, and report it.
   - `msfix=yes` in it: Windows now has Microsoft's fix. Offer the undo above.
   - No line from this boot more than 10 minutes after sign-in: the Startup item did not run (company policy can block
     Startup items). Report it; don't work around it.
3. Run find for "why does paged pool memory keep growing" and show the citation; `windows-token-leak.md` should be in
   the top three.
4. End with exactly one line, short enough for the user to retype elsewhere:
   `TOKENLEAK boot=<ok | REFUSED | not-installed | none-yet> live=<value> toke=<GB> msfix=<value> find=<rank | miss>`
   If `toke` keeps growing by about 1 GB a day or more with `live=0` (run `diagnose.ps1` again hours later), the
   workaround is not enough on this machine: say so.
