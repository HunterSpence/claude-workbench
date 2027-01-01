---
name: laptop-audit
description: "Audit a Windows laptop's disk and hardware (disk full, what takes the space, SSD health, RAM and upgrade options, battery): read-only script, then a ranked list. Changes nothing."
license: MIT
compatibility: Windows 10 or 11 with Windows PowerShell 5.1 or newer. No administrator rights.
disable-model-invocation: true
---

# laptop-audit: what fills the disk and what is in the machine

The script lives once, in the kit repository: `docs/knowledge/assets/laptop_audit.ps1` (`<KIT>` = the kit folder,
`<Claude config dir>/workbench/kit`, or a clone). It only reads. If it is not on this machine, say where to get it; do not
rewrite it from memory.

```powershell
powershell -NoProfile -File <KIT>/docs/knowledge/assets/laptop_audit.ps1                  # all sections, one to a few minutes
powershell -NoProfile -File <KIT>/docs/knowledge/assets/laptop_audit.ps1 -NoProfileSizes  # seconds, no folder sizes
```
Also `-CodeRoot <folder>` (rebuildable folders in your projects), `-Deep` (the rest of the system drive), `-Json`.

- **A blocked script is a stop.** Do not change the execution policy or work round it: quote the message and draft the
  request to IT.
- Folder names can be private. Keep the output on this machine and show it only to the user.

## Then
1. Read the whole output, the notes too: some firmware values (maximum RAM, expansion slots) are often wrong, and the
   script says which.
2. Report, worst first: free space, the biggest things that rebuild themselves with the command that clears each, other big
   folders (the user decides), disk health and wear, memory, battery. Mark values that needed administrator rights as
   unknown.
3. **Delete nothing.** Offer the exact commands; run one only when the user names it, one at a time, and measure the free
   space again after.
