# Windows 11 kernel token leak: what it is, how it was found, and the fix

Applies to Windows 11 24H2 and 25H2 (one code base: every 2026 cumulative update ships both builds, 26100.x and 26200.x).
Status 2026-12-01: Microsoft has acknowledged it (a Microsoft engineer on microsoft/terminal issue #20781, internal
MSFT-64668009) but no update, release note or Insider build lists a fix yet. Remove this fix once one ships.

## Symptom
- RAM fills up over days of normal use and only a reboot gives it back.
- Task Manager > Performance > Memory shows a large **Paged pool** (normally 1-2 GB; here it grew past half of RAM),
  while the processes in the Details tab add up to far less than "In use".
- The more programs start per minute, the faster it grows. Developer tooling starts a lot of them: every Claude Code
  hook, git call or shell loop is one or more new processes.

## How it was traced
1. **Which kernel memory.** Reading the pool-tag table (`NtQuerySystemInformation`, class 22,
   SystemPoolTagInformation) showed the paged pool dominated by the tag `Toke` (security tokens, millions of live
   allocations) plus its companions `SeAt`, `SeTd`, `SeDt`, `SeTl`.
2. **Who allocates them.** A Windows Performance Recorder trace (Pool keyword, PoolAllocation stacks, tag filter
   `Toke`) showed tokens allocated on the process-creation path in the kernel and never freed: most processes that
   started AND exited during the trace still had their token allocated at the end, though none of them was still
   running. No user process held handles to them.
3. **Rate.** The leak tracked the process-start rate: roughly 1 leaked token per process start, about 2.8 KB each.
4. **Mechanism.** Public reports describe a reference leak in `win32kfull!CForegroundLaunch::_CheckAllowForeground`:
   when a new process fails the foreground-lock check, Windows takes a reference on its token and never drops it.
   The check fails whenever the live **ForegroundLockTimeout** is non-zero, and at every sign-in Windows writes
   `0x7FFFFFFF` into the live value, whatever the registry says. Editing the registry value alone does not help.
5. **Proof.** Setting the live value to 0 with `SystemParametersInfo` cut leaked tokens from roughly 800-1,100 per
   minute to 100-200 per minute under the same load. After a reboot plus the fix, the paged pool stayed under 1 GB, and
   four weeks later the token pool was about 250 MB where it had been about 6 GB before.

## The fix
Set the live ForegroundLockTimeout to 0 after every sign-in:
`SystemParametersInfo(SPI_SETFOREGROUNDLOCKTIMEOUT = 0x2001, 0, 0, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE)`.
- Windows accepts the change only from a process allowed to take the foreground. A refused call returns error 87;
  one synthesized Alt key tap makes the process the last-input owner, and the retry then succeeds. (When the
  foreground window runs as administrator and the script does not, Windows drops that key tap.)
- Windows may write its value again late in sign-in, so the script retries for 5 minutes and checks once more at the end.
- Side effect: an app can take focus without flashing in the taskbar first.
- Already-leaked memory is freed only by a reboot.

`install.ps1` (beside this file) does all of this per user, without admin rights and without Python:
1. It stops without changing anything if PowerShell runs in a locked-down language mode, or if any execution-policy
   scope is set to Restricted or AllSigned. It never works around a company policy.
2. It prints the Windows version and the current paged pool.
3. It writes `%LOCALAPPDATA%\TokenLeakFix\fix.ps1` and a `TokenLeakFix` shortcut in the user's Startup folder that
   runs it hidden at every sign-in.
4. It runs that shortcut's command once as a self-test, and prints `INSTALLED and working now` when the live value is 0.

Every run appends one line to `%LOCALAPPDATA%\TokenLeakFix\log.txt`:
`<time> window=<s> before=<value> after=<value> via=<direct | alt-tap | already-0 | REFUSED>`. `after=0` means it worked.

## Less leak in the meantime
Fewer process starts mean less leak. On Windows, Claude Code runs each `type: command` hook through Git Bash (about four
processes per hook); the exec form (`"command": "<interpreter.exe>", "args": [...]`) starts one.

## Undo
Delete the `TokenLeakFix` shortcut from the Startup folder (`shell:startup`) and the `%LOCALAPPDATA%\TokenLeakFix`
folder, then sign out and back in: Windows restores its own value at sign-in.
