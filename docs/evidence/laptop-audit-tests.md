---
title: Tests of the laptop audit script
topic: machine
summary: What was checked on the read-only laptop audit script - no writing command, sizes against a second method, language modes - and which hardware values Windows got wrong on one laptop.
status: current
tested: 2026-12-23
applies_to: [claude-code, codex]
---
# Tests of the laptop audit script

The page to use is [laptop audit](../knowledge/laptop-audit.md). One laptop from 2026, Windows 11, Windows PowerShell 5.1.

| Question | How | Result |
|---|---|---|
| Does it change anything? | a test searches the code (without comments and texts) for commands that write, delete, move, start or stop; it also proves that it would find five planted ones | none found |
| Does it leave files? | a folder listed before and after a real run | same |
| Are the sizes right? | one folder also measured by walking every file | 3.3 GB and 3.26 GB |
| Does it work without full language mode? | run in `ConstrainedLanguage`; the test first proves that this mode really blocks a .NET call | yes |
| How long? | whole run with a large profile | 25 s; without folder sizes under 5 s |
| Does it print something that names the machine? | test for serial number, computer name, network address in the code | none |

**Values that Windows had wrong or did not have**
| Value | Windows said | True | Checked against |
|---|---|---|---|
| Largest possible RAM | less than the machine takes | the maker's figure | the maker's specification sheet |
| Expansion slots | every slot "available" | the SSD in use sits in one of them | the maker's opening guide and a teardown of the same model |
| `MemoryType` | 0 | the type that `SMBIOSMemoryType` names | the stick's part number |
| Battery design capacity by WMI | error | a value | `powercfg /batteryreport` |
| Link speed of the SSD | empty | not measured | the drive sits behind Intel's storage controller |

**Disk audits done by hand before the script existed.** Two of them, each freed several hundred GB. The largest groups were things nobody had used for
months, forgotten git worktrees, downloaded AI models, build output and package caches.

**What was wrong with the test.** One machine, one language, one run each. The script has not met a laptop with soldered memory, with two disks, or with WSL installed.
