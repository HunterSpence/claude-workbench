---
title: Audit a Windows laptop, disk and hardware, without changing it
topic: machine
summary: Read-only audit of a Windows laptop - what fills the disk, which caches are safe to clear, proof of a backup copy by checksum, RAM type, slots and channels, SSD, free M.2 slot, battery - with one script and the values Windows reports wrongly.
when: A Windows disk is full, or you want to know which RAM or SSD fits.
status: current
tested: 2026-12-23
evidence: docs/evidence/laptop-audit-tests.md
applies_to: [claude-code, codex, claude-web, chatgpt]
take: [docs/knowledge/assets/laptop_audit.ps1]
---
# Audit a Windows laptop, disk and hardware, without changing it

## In short
- Run [`laptop_audit.ps1`](assets/laptop_audit.ps1). It only reads, needs no administrator, and answers in about half a minute.
- **Look before you delete.** The biggest things are usually not the ones you think of: games, virtual disks, the page file, old worktrees, one program's logs.
- Caches of package managers are safe to clear with **their own command**. Your own files are safe to delete only when a copy is proven by checksum.
- Windows can be wrong about hardware. On one 2026 laptop four values were wrong or missing: the largest possible RAM, the free slots, the RAM type (0), and the battery's design capacity. The script says so where it matters.
- On a company laptop: read, report, and let IT decide about everything outside your own folder.

## What we do and why
### Disk: the order that worked
| Step | How | Why first |
|---|---|---|
| 1. Free space | `Volumes` in the script | under 10 percent free is the time to act |
| 2. Single big files | page file, hibernation file, virtual disks of WSL and Docker | one file can be tens of GB |
| 3. Biggest folders | your profile, then its `AppData` | most growth is there |
| 4. Caches | table below | free space without any loss |
| 5. Rebuildable folders | `-CodeRoot C:\src` | `node_modules`, `.venv`, `target` of old projects |
| 6. Your own files | only with a proven copy | cannot be made again |

Our own clean-ups by hand freed several hundred GB each. The largest groups were things nobody had used for months, forgotten git worktrees and downloaded AI models. None of them was on the list of guesses.

**What is safe to clear**
| Thing | Safe? | How |
|---|---|---|
| npm, pnpm, Yarn, pip, uv, NuGet, Gradle, Maven, Cargo caches | yes, they are loaded again | the command the script prints. The next install is slower and needs the network: ask yourself whether your company proxy still offers the old versions |
| `%TEMP%` | mostly | Settings, System, Storage, Temporary files. Close programs first |
| Crash dumps | yes, unless somebody is looking into a crash | delete the files |
| Playwright browsers, Hugging Face models | yes, if they can be downloaded again | one by one |
| `node_modules`, `.venv`, `target` | if the lock file is committed | delete, then build once |
| `C:\Windows\WinSxS`, `C:\Windows\Installer` | **never by hand** | Microsoft: deleting files there may stop the PC from starting. Windows cleans up by itself; an administrator can start `StartComponentCleanup` |
| Page file, hibernation file | setting, not a file to delete | a page file fixed by hand at several times the size of the memory was one of our finds; "managed by the system" is right for almost everyone |
| Virtual disk of WSL or Docker | look inside first | ours was almost all really used: compacting would have gained very little |
| Git worktrees | only when clean and pushed | `git worktree list`, `git status`, then `git worktree remove` |
| `.git` of a large repository | `git gc` | one had 160,811 loose objects because automatic cleaning was switched off |

**Checks before you delete anything of your own**
1. Is it in use? Look for a program that has it open, and for scripts or scheduled tasks that name the path. "Last opened" dates are useless: the search index and virus scans touch every file.
2. Is it a link? `Get-Item <path> | Select-Object LinkType, Target`. Deleting **through** a junction empties the folder behind it.
3. Is there a copy, and is it the **same** (next block)?
4. Is the copy lasting? A synced folder or a mirror deletes its copy, too, after some time. A mirror is not an archive.
5. Delete in one step and check in another. Never `check | tail && delete`: the pipe hides a failed check.

**Proof of a copy by checksum.** Size and date are not proof.
```powershell
$src = 'C:\data\photos'; $dst = 'E:\backup\photos'
function Sums($root) { Get-ChildItem -LiteralPath $root -Recurse -File -Force | ForEach-Object {
    '{0}  {1}' -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash, $_.FullName.Substring($root.Length) } | Sort-Object }
$a = @(Sums $src); $b = @(Sums $dst)
$diff = @(Compare-Object $a $b)
"$($a.Count) files in the source, $($b.Count) in the copy, $($diff.Count) differences"
```
The copy counts only if the number of files is not zero and the differences are 0. For a cloud copy use the copy tool's own check that compares hashes, not sizes, and restore one file by hand.

### Hardware: read it, and know where Windows is wrong
| Question | Command | Trap |
|---|---|---|
| RAM type | `Get-CimInstance Win32_PhysicalMemory`, field `SMBIOSMemoryType`: 26 DDR4, 34 DDR5, 30 LPDDR4, 35 LPDDR5 | the field `MemoryType` says 0 on new laptops |
| Can it be changed? | `FormFactor` 12 = SODIMM, a stick in a slot. LPDDR is soldered | some laptops have one soldered part and one slot |
| Speed | `ConfiguredClockSpeed` is what it runs at, `Speed` what the stick can do | different values: a slower partner stick or the processor sets the limit |
| Slots, used and all | count of sticks against `Win32_PhysicalMemoryArray.MemoryDevices` | |
| Largest possible RAM | the maker's specification sheet | `MaxCapacity` said less than the maker states, on one laptop |
| One or two channels | `DeviceLocator`, for example `ChannelA`, `ChannelB` | not every firmware names them. Two unequal sticks run partly in one channel |
| SSD model, health | `Get-PhysicalDisk` | wear needs an administrator: `Get-StorageReliabilityCounter` |
| Free M.2 slot | service manual, or a teardown of the **exact** model | `Win32_SystemSlot` called every slot of one laptop "available", the used one included |
| Speed of the SSD's connection | the SSD's data sheet and the slot in the manual | behind Intel's storage controller (VMD) Windows gives no link speed |
| Battery | `powercfg /batteryreport`: full charge against design capacity | the WMI value for the design capacity fails on some laptops. Under 80 percent is worn |

**Before you buy RAM or an SSD**
- Write down: exact model, slots used, type, speed, size of each stick, SSD length (2280 is usual) and which slot is faster.
- Newest laptops take a stick type with its own clock (CSODIMM). An ordinary stick of the same generation fits, but runs slower.
- Opening the case: shut down, unplug, have the BitLocker recovery key at hand. On a company laptop do none of this: it is IT's device.

## How it works inside
- `Win32_*` classes read the firmware's tables. They are as good as the maker filled them in; that is why the script prints "as the firmware names them".
- Folder sizes come from `robocopy <folder> <nothing> /L /E /XJ /BYTES`: `/L` only lists, `/XJ` skips junctions, 16 threads. It took 25 seconds for a large profile. A size measured this way agreed with a walk over all files.
- Files that exist only in OneDrive count with their full size. Compare with the free space before you believe a big OneDrive folder.
- The script also runs in PowerShell's restricted language mode, which some company laptops use.
- It prints no serial number, computer name or address. Folder names are printed: read before you share.

## When it fits, when it does not
| Need | Take |
|---|---|
| "My disk is full" | this page |
| "My laptop crashes or freezes" | the extra skill `extras/skills/pc-checkup` |
| "Which RAM can I buy?" | the hardware table and the maker's page |
| A company laptop with a full disk | run it, clear your own caches, send the rest to IT with the numbers |
| A server or a Mac | other commands; only the order of steps carries over |

## Take only this piece
1. **Read the script** first; it has about 135 lines. If your company blocks scripts, stop and ask IT. Do not change the execution policy.
2. **Copy** `docs/knowledge/assets/laptop_audit.ps1` to a folder of yours.
   With the kit's plugin installed, the skill `laptop-audit` does steps 3 to 5 with you.
3. **Run the fast part:** `powershell -NoProfile -File laptop_audit.ps1 -NoProfileSizes`. Expected: eleven sections in a few seconds.
4. **Run all of it**, with `-CodeRoot <your projects folder>`. Add `-Deep` for the rest of the drive.
5. **Give the output to Claude** and ask for a list: what, how big, safe or not, command. Clear one thing at a time and look at the free space after each. Windows shows freed space with a delay.
6. **Undo:** nothing was changed. Delete the script.

## With GPT / Codex
Same script, same steps. In the browser versions paste the output, without folder names you do not want to share.

## Tried and dropped
| Idea | Result |
|---|---|
| Finding unused programs by "last opened" | indexer and scans had touched everything. Ask, or look for the program's newest output file |
| Compacting the WSL disk | very little space for an hour of work |
| Deleting program folders by hand | the program's own uninstaller is cleaner, and Claude Code refuses to delete directly under the drive root or in `Program Files` |

## Known limits
- Tested on one laptop with Windows 11, in Windows PowerShell 5.1 and in restricted language mode, German or other languages not tested.
- Windows' own folders are left out: hard links would be counted twice.
- The script finds space. It cannot know what you still need.

## Sources
- Own audits, 2026-07-25, 2026-11-01 and 2026-12-23; [tests of the script](../evidence/laptop-audit-tests.md).
- Microsoft Learn, read 2026-12-23: [Win32_PhysicalMemory](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-physicalmemory), [Win32_PhysicalMemoryArray](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-physicalmemoryarray),
  [Win32_SystemSlot](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-systemslot), [powercfg](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options),
  [Clean up the WinSxS folder](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/clean-up-the-winsxs-folder).
