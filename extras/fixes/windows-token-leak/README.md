# Windows 11 kernel token leak: what it is, how it was found, how to fix it

## Status (checked 2026-12-02)
- **Microsoft fixed it** in **KB5132057**, the optional preview update of 2026-11-19 (OS builds **26200.10075** for
  25H2 and **26300.10075** for 26H2). The source is Microsoft engineers on GitHub issue microsoft/terminal #20781:
  "We fixed this in Windows" (2026-11-23), then confirmed on 2026-11-30 that KB5132057 contains the fix. The update's own release notes do not mention it.
- Every later cumulative update for 25H2/26H2 carries it too. Microsoft skips the December 2026 preview, so the next
  one is the December 2026 security update (Patch Tuesday, 2026-12-08).
- **24H2 (build 26100):** no fix announced. The November preview was for 25H2/26H2 only.
- Until a machine has Microsoft's fix, the workaround below stops most of the leak.

| This machine | Do this |
|---|---|
| 25H2/26H2 at build .10075 or later | Nothing. If paged pool is still high, reboot once. Remove the workaround if it was installed. |
| 25H2/26H2 below .10075 | Install KB5132057 (the Optional updates page under Settings > Windows Update), or wait for the 2026-12-08 security update. Run the workaround until then. |
| 24H2 | Run the workaround. Check again when a 24H2 update mentions it. |
| Company-managed | IT decides updates. Optional previews often don't appear: Windows Update for Business does not offer them. Run the workaround until IT ships the December update. |

`diagnose.ps1` prints the build part of this (`msfix=`); whether a machine is company-managed is for you to say.

## Symptom
- RAM fills up over days of normal use and only a reboot gives it back.
- Task Manager > Performance > Memory shows a large **Paged pool** (normally 1-2 GB; here it grew past half of RAM),
  while the processes in the Details tab add up to far less than "In use".
- The more programs start per minute, the faster it grows. Developer tooling starts a lot of them: every Claude Code
  hook, git call or shell loop is one or more new processes.

## Diagnose first: `diagnose.ps1` (read-only, no admin)
`powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File diagnose.ps1` prints:
- the Windows build and whether Microsoft's fix is in it (`msfix=yes | no | none-announced | unknown`);
- paged pool size and uptime;
- the live ForegroundLockTimeout, and whether the workaround is installed;
- the 8 biggest paged-pool tags, with live allocation counts;
- one summary line: `TOKENDIAG win=<build> msfix=<..> pool=<GB> up=<days> toke=<GB> top=<tag> live=<value> workaround=<yes|no>`.

How to read the tags:
| Tag | What it is |
|---|---|
| `Toke` (+ `SeAt`, `SeTd`, `SeDt`) | Security tokens. **This leak** when it is gigabytes and keeps growing. A healthy machine shows tens to a few hundred MB. |
| A third-party driver's tag (for example a VPN or security product) | A separate leak, not this one. Update or disable that driver's app. |
| `Ntff`/`NtfF`, `MmSt`, `FMfn` | File-system and memory-manager caches. Normal; they shrink under memory pressure. |

Something else on top and growing means a different leak: search the tag name with "pool tag".
Run the script twice, hours apart, to see growth.

## How it was traced
1. **Which kernel memory.** The pool-tag table (`NtQuerySystemInformation`, class 22, SystemPoolTagInformation; what
   `diagnose.ps1` reads) showed the paged pool dominated by `Toke`: millions of live allocations, about 6 GB after a
   few days, plus its companions `SeAt`, `SeTd`, `SeDt`, `SeTl`.
2. **Who allocates them.** A Windows Performance Recorder trace (Pool keyword, PoolAllocation stacks, tag filter
   `Toke`) showed tokens allocated on the process-creation path in the kernel and never freed: most processes that
   started AND exited during the trace still had their token allocated at the end, though none of them was still
   running. No user process held handles to them.
3. **Rate.** The leak tracked the process-start rate: roughly 1 leaked token per process start, about 2.8 KB each.
4. **Mechanism.** It is a reference leak in the foreground-permission logic of `win32kfull.sys` (Microsoft, on the
   issue; community traces name `CForegroundLaunch::_CheckAllowForeground`). When a new process fails the
   foreground-lock check, a reference on its token is taken and never dropped. Switching focus to another app while
   processes start is part of the trigger. The check fails whenever the live **ForegroundLockTimeout** is non-zero,
   and at every sign-in Windows writes `0x7FFFFFFF` into the live value, whatever the registry says. Editing the
   registry value alone does not help.
5. **Proof.** Setting the live value to 0 with `SystemParametersInfo` cut leaked tokens from roughly 800-1,100 per
   minute to 100-200 per minute under the same load. With the workaround running at every sign-in, `Toke` stays at
   tens to a few hundred MB, where it used to reach several GB.

Reports date the regression to the 2026-04-30 preview update (KB5083631). That date comes from user reports, not
from Microsoft.

## The workaround: `install.ps1` (per user, no admin, no Python)
Set the live ForegroundLockTimeout to 0 after every sign-in:
`SystemParametersInfo(SPI_SETFOREGROUNDLOCKTIMEOUT = 0x2001, 0, 0, SPIF_SENDCHANGE = 2)`. That changes only the
live value; the registry copy (`HKCU\Control Panel\Desktop\ForegroundLockTimeout`) is left alone, since Windows
ignores it at sign-in anyway.
- Windows accepts the change only from a process allowed to take the foreground. A refused call returns error 87;
  one synthesized Alt key tap makes the process the last-input owner, and the retry then succeeds. When the
  foreground window runs as administrator and the script does not, Windows drops that key tap, and the call stays
  refused.
- Windows may write its value again late in sign-in, so the script retries for 5 minutes and checks once more at the
  end. A simulated sign-in (value reset, then overwritten again mid-run) confirmed the final check catches it.
- Side effect: an app can take focus without flashing in the taskbar first.
- Already-leaked memory is freed only by a reboot.

What `install.ps1` does:
1. It stops without changing anything when:
   - PowerShell runs in a locked-down language mode;
   - any execution-policy scope (Group Policy, machine or user) is set to Restricted or AllSigned;
   - the build already has Microsoft's fix (it prints `NOT NEEDED`);
   - the account has no Startup folder.
   It never works around a company policy. If the shortcut itself cannot be created (a redirected or locked Startup
   folder), it stops after writing `fix.ps1`: delete `%LOCALAPPDATA%\TokenLeakFix` then.
2. It prints the Windows version and the current paged pool.
3. It writes `%LOCALAPPDATA%\TokenLeakFix\fix.ps1` and a `TokenLeakFix` shortcut in the user's Startup folder that
   runs it hidden at every sign-in.
4. It runs that shortcut's command once with a one-pass window as a self-test, reads the log line that run wrote, and
   prints `INSTALLED and working now` when the live value is 0.

Every run of `fix.ps1` appends one line to `%LOCALAPPDATA%\TokenLeakFix\log.txt`:
`<time> window=<s> before=<value> after=<value> via=<direct | alt-tap | already-0 | REFUSED, +late-... if re-set at the end> build=<build> msfix=<yes|no>`.
`after=0` means it worked. `msfix=yes` means Windows now has Microsoft's fix, so the workaround can be removed.
`via=REFUSED` at sign-in means something elevated held the foreground. Double-click the `TokenLeakFix` shortcut in
the Startup folder (`shell:startup`) to apply it for the current session.

## Lessons from measuring it
- Judge by the live value and by `Toke` growth over hours. Short measurement windows (seconds) are noise: processes
  still running look like leaked ones.
- Fewer process starts mean less leak. On Windows, Claude Code runs each `type: command` hook through Git Bash (about
  four processes per hook). The exec form (`"command": "<interpreter.exe>", "args": [...]`) starts one.
- After installing Microsoft's fix, confirm it: remove the workaround, reboot, and run `diagnose.ps1` after a day of
  normal work. `Toke` should stay in the tens of MB.

## Undo the workaround
Delete the `TokenLeakFix` shortcut from the Startup folder (`shell:startup`) and the `%LOCALAPPDATA%\TokenLeakFix`
folder, then sign out and back in. Windows restores its own value at sign-in.
The 2026-12-01 version of `install.ps1` also wrote the registry copy (to 0). To put Windows' default back there:
`Set-ItemProperty 'HKCU:\Control Panel\Desktop' ForegroundLockTimeout 200000`.
