---
title: Browser, screen and Windows tests
topic: machine
summary: Our tests of playwright-cli snapshot, find, screenshot and click cost, page waits, agent-browser upgrades, the hidden desktop, fast screen clicks, remote desktops, process start and first file reads on Windows.
status: current
tested: 2026-12-23
applies_to: [claude-code, codex]
---

# Browser, screen and Windows tests

Read with [browser automation](../knowledge/browser-automation.md), [fast screen control](../knowledge/fast-screen-control.md) and
[WSL and Windows](../knowledge/wsl-and-windows.md). All runs were on one Windows 11 laptop. Tokens are estimated as characters
divided by 4, and for pictures as width times height divided by 750; no tokenizer was used.

| # | Question | Answer | Strength |
|---|---|---|---|
| 1 | Is searching a page cheaper than printing it? | yes: 107 against 15,176 tokens on a long table | 10 rounds, 3 made-up pages |
| 2 | Can a wait end when the page looks quiet? | no: two of eight pages lost half their text or more | 2 loads a page |
| 3 | Is a shorter fixed wait safe? | not proven: one load in three lost 75% on one page | 3 loads a page |
| 4 | Did two browser tools change with an upgrade? | one did not; the other now refuses stale references | replayed commands |
| 5 | Does a hidden desktop keep a browser window away from the person? | yes in our check | one check, raw log not kept |
| 6 | How fast is a look and a click? | about 170 ms and about 110 ms | our tool's log |
| 7 | Are the safety rules of a clicking tool good enough to ship? | no: three review rounds each found a hole; only the reading half ships | reviews and offline tests |
| 8 | Does fast typing into a remote desktop lose characters? | not up to more than 1,000 a second | one kind of remote desktop |
| 9 | What does starting a program cost on Windows? | 18 ms (cmd) to 178 ms (PowerShell 7) | 20 rounds |
| 10 | Do parallel reads help with new files? | yes: 4.6 s down to 0.40 s for 1,500 files | 3 runs each, order mixed |

## 1. Print, search or photograph a page
**Set-up.** `@playwright/cli` 0.1.27, headless, three pages served from the same PC: a form with 5 fields, a table with 200 rows and 400
things to click, a text of 60 sections. Each command 10 times. Data: [browser-cli-commands.json](data/browser-cli-commands.json).

| Page | `snapshot` | `find "text"` | Screenshot 1280x720 |
|---|---|---|---|
| Form | 666 characters, about 167 tokens, 238 ms | 224 characters, 56 tokens, 228 ms | about 1,229 tokens, 262 ms |
| Table | 60,704 characters, about 15,176 tokens, 265 ms | 429 characters, 107 tokens, 260 ms | about 1,229 tokens, 273 ms |
| Long text | 53,662 characters, about 13,416 tokens, 244 ms | 1,874 characters, 469 tokens, 243 ms | about 1,229 tokens, 265 ms |

- `playwright-cli --version` alone takes 217 ms: nearly all of each command is Node.js starting, not the browser.
- `click` with a reference: 793 ms (774 to 827). It waits for the page after the click.
- **Verdict:** kept. Search first; print a whole snapshot only for a small page.
- **Weak points:** made-up pages, one tool. A screenshot shows one screen, a snapshot the whole page, so they do not answer the same
  question. We did not test which one leads to more correct clicks.

## 2 and 3. When is a page ready
**Set-up.** Our browser reader opened public pages, scrolled three times and saved the text. Arms: the fixed waits we use (about 4.5 s in
all), and shorter ones. Order mixed. Text lost = lines that every good fixed-wait load had and the other load did not.
Data: [page-waits.json](data/page-waits.json).

| Arm | Pages, good loads | Median time | Loads that lost more than 5% | Worst load |
|---|---|---|---|---|
| Fixed waits | 8 pages, 16 of 16 | 14.6 s | 0 | 0% |
| Stop when the text stops growing | 8 pages, 15 of 16 | 14.7 s | 4 (two pages, both loads each) | 62% |
| The same, half a second longer | 8 pages, 16 of 16 | 14.9 s | 3 | 20% |
| Fixed waits (second run) | 9 pages, 26 of 27 | 13.8 s | 0 | 0% |
| Shorter pauses between scrolls | 9 pages, 25 of 27 | 12.0 s | 2 | 75% |

- **Verdict:** both dropped. Late sections start loading after the page has gone quiet, and the quiet test was not even faster.
- **What was wrong with the test:** the reference comes from the fixed waits, so that arm loses 0% by construction; a page that also loses text with
  fixed waits would not show. The second run stopped after 9 of 14 pages. Two or three loads show that a loss can happen, not how often.
  Four pages of the first run were left out here because a fixed-wait load did not return them.

## 4. Replaying commands before an upgrade
We replayed the commands our sessions had really used on the old and the new version and compared exit codes and output.

| Tool | Commands | Difference |
|---|---|---|
| `@playwright/cli` 0.1.23 to 0.1.27 | 53 | none in the exit codes; 35 s and 31 s in total |
| `agent-browser` 0.43.0 to 0.45.1 | 47 | 3: a stale reference and an unknown option are now errors instead of silent successes |

**Verdict:** both upgrades taken (December 2026). A first replay of the second tool was void: both runs had used the same version. Check the version
inside the test, not before it. Windows only.

## 5. The hidden desktop
- A visible browser parked outside the screen still showed its "Translate this page?" and notification bubbles on the visible screen and took
  the focus. We reproduced it with a window logger. Headless showed neither.
- On a separate Windows desktop: 0 windows on the visible screen, 0 focus changes, the page still counted itself visible, 241 frames a second
  on the real graphics card. From our notes; the raw log was not kept.
- The shipped copy has 4 tests: the program lands on the hidden desktop, its output and exit code come back, arguments survive, and killing the
  wrapper kills the program.

## 6. Speed of the screen tool
Data: [screen-tool-timings.json](data/screen-tool-timings.json). Rows one to five: the clicking tool we use ourselves, which is not in the kit.

| What | n | Median | Range |
|---|---|---|---|
| `look`, all | 54 | 168.5 ms | 123 to 3,023 |
| `look`, whole screen | 35 | 156 ms (39 capture, 119 picture encoding) | 132 to 3,023 |
| `look`, one window | 19 | 194 ms (20 capture, 173 encoding) | 123 to 340 |
| One `click` line | 10 | 110.5 ms | 108 to 111 |
| of which the visible ring, a deliberate pause | | 100 ms | |
| Read the controls of a small window (8 controls) | 3 runs of 20 | 9.7 to 11.0 ms | |
| Re-read the control under the mouse and everything above it | 3 runs of 20 | 4.2 to 5.4 ms | |
| `find` in the shipped look-only tool, same window | 3 runs of 20 | 9.9 to 11.2 ms | |

- The last three rows were timed on a small window that the test opened on a hidden desktop. No input was sent.
- **Typing.** Sent in one burst, Windows 11 Notepad turned "abc def ghi jkl" into "abc lllllllllll". One character every 5 ms dropped a letter; every
  8 ms was clean on 8 of 8 strings. Small sample, one program.
- **Not measured:** what a whole task gains from fewer model turns; clicks on a busy program.

## 7. Can the rules of a clicking tool be trusted
**Question.** We had a public version of the clicking tool with safety rules. Is it good enough for a stranger's work PC? **Set-up.** Automatic code review, a rebuild, tests that
were written first, planted faults, and a review again. 23 December 2026.

| Round | Own tests before the review | What the review found |
|---|---|---|
| 1 | 15 tests green, 19 of 19 planted faults caught | six holes: key presses skipped the password check; the terminal check differed between actions; the focus could change while typing; final buttons judged by the listed name only; key combinations that leave the program; titles reached the model unfiltered |
| 2, rebuilt around one gate | 24 tests green, 34 of 35 caught | one hole: a click into the terminal pane of an editor passed, because mouse and keyboard used different checks |
| 3, one check for both | 25 tests green, 34 of 34 caught | one hole: a final button more than five levels above the point was missed |

- **Verdict:** not shipped. The kit has only the reading half: `look`, `find`, `read_text`, `wait_for`, `windows`.
- **What was wrong with our tests:** they, and the planted faults, covered the rules we had thought of. All of them green says nothing about a rule that is missing.
- **The shipped part:** 9 offline tests and one on a real window on a hidden desktop. The tests allow only listed imports, Windows functions and UI Automation members. We
  planted 23 ways to send input into the source (such as `SendInput`, `keybd_event`, names built from pieces, a new import); all 23 were caught. Such a check stops accidents and
  careless changes; it is not a proof against someone who sets out to fool it.

## 8. Remote desktops shown as a picture
A distant test desktop (noVNC in a browser), and again with added jitter and 1% packet loss. Rounded numbers.

| Question | Result |
|---|---|
| Characters lost while typing, up to more than 1,000 a second | 0 |
| Characters outside ASCII | all lost, without an error: refuse to send them |
| Capture time of a screenshot, five methods | 33 to 50 ms |
| Tokens against the full picture | half scale: a quarter; cropped form at half scale: about a tenth |
| Pixel comparison before and after an action | 0.0000 when nothing changed, 1.0000 after one character, 32 ms |

Measured on VNC. That Citrix or RDP behave the same is our expectation, not a result.

## 9. Starting a program on Windows
Median of 20, hidden window, warm. Data: [windows-costs.json](data/windows-costs.json).

| Program | Median | Range |
|---|---|---|
| `cmd /c exit` | 18.1 ms | 16 to 23 |
| Git Bash, `usr/bin/bash.exe` | 21.4 ms | 20 to 27 |
| Git Bash, `bin/bash.exe` (a launcher that starts the first) | 30.8 ms | 28 to 37 |
| Python with `-S` / plain | 21.8 / 27.1 ms | 20 to 40 |
| `git --version` | 34.1 ms | 31 to 53 |
| Windows PowerShell 5.1, no profile | 146.4 ms | 138 to 159 |
| PowerShell 7, no profile | 178.2 ms | 169 to 196 |

There is no WSL on this PC, so we have no WSL column.

## 10. First reads of new files
1,500 new files of about 800 bytes, read once. Order mixed, three runs each.

| Threads | First read | Second read |
|---|---|---|
| 1 | 4.69, 4.63, 4.44 s | about 0.05 s |
| 16 | 0.41, 0.41, 0.40 s | about 0.05 s |

- About 3 ms a file the first time and almost nothing after that. Real-time virus protection was on and is the likely cause; we did not switch it off
  to prove it.
- The same change in a checking script of ours, on its own files: 6.8 s down to 0.47 s for 1,500 files.
- **Verdict:** kept for programs that read many new files. A thread pool does not speed up a second read.
