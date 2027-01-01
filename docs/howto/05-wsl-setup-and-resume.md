# Set up WSL2 and resume after the reboot

Automates it: /workbench-core:setup

Why and when, with numbers: [WSL and Windows](../knowledge/wsl-and-windows.md).

## When to use
You want a Linux environment on the managed laptop to run unfamiliar code in a sandbox, or setup reached its WSL
step and is waiting for a restart. `<KIT>` is the kit folder (guide 01).

## Steps
1. Ask first when needed. If the report shows `wsl2` as NEEDS-IT or BLOCKED-BY-POLICY, send the "Developer features"
   text from `docs/admin-asks.md` and stop here until IT answers.
2. Run setup as in guide 01. For WSL it runs `wsl --install --no-distribution`, which shows one UAC prompt: you click it.
3. If a restart is needed, setup records a one-shot "resume" value, writes phase `reboot-wait` and exit code 5, and
   prints the command to run by hand. Restart Windows and sign in; setup resumes by itself. By hand:
   `py -3 <KIT>/bootstrap/setup.py resume`
4. Setup then installs the pinned Ubuntu 24.04 distribution. Open a terminal and run `wsl -d Ubuntu-24.04` once to create
   your Linux user. That step is yours.
5. If you have no `.wslconfig`, setup writes one that caps memory at 6 GB, swap at 4 GB and 4 processors, with mirrored
   networking when policy allows it. A file you already have is kept. Change it, then apply with `wsl --shutdown`. If your VPN
   stops working inside WSL, take the `networkingMode=mirrored` line out first. Do not copy old advice that turns on DNS
   tunnelling or the automatic proxy: both are on by default.
6. WSL has its own Claude Code configuration. Inside the distribution, install the kit again:
   `python3 bootstrap/install.py` (dry run), then `--apply`.
7. Keep repositories in the Linux filesystem (`~/src/...`), not under `/mnt/c`: crossing the two is much slower
   (in one test 0.47 against 64.6 seconds for 2,000 new files). Leave sparse disks off.

## Verify
- `wsl -l -v` lists `Ubuntu-24.04` with version 2.
- `py -3 <KIT>/bootstrap/setup.py status --json` shows `"reboot_pending": false` and, at the end, phase `done`.
- Inside WSL, `python3 --version` prints a version and the rule check from guide 01 stops to ask.

## Common failures
- **Nothing happens after the restart:** run the `resume` command above; the automatic value only fires at sign-in.
- **UAC declined or a policy denial:** setup stops and records an ask-IT item. It does not retry another way.
- **WSL is slow or eats memory:** lower `memory=` in `.wslconfig`, then `wsl --shutdown`.
- **Downloads fail inside WSL with certificate errors:** add the proxy certificate in the distribution (guide 04).
- **A VPN breaks DNS inside WSL:** first check that nobody turned `dnsTunneling` off in `.wslconfig`; it is on by default and many
  VPNs need it. The exception is Microsoft's Global Secure Access client, which needs it off or NAT networking. Then try the other
  networking mode. If neither helps, tell IT which VPN you use.
- **An error names "custom networking configuration" or mirrored mode is ignored:** a policy forbids it. Remove the line, or ask IT.
