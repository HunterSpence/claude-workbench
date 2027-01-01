---
title: Fast screen control on Windows
topic: machine
summary: How fast computer use is built on Windows (one look, many actions per call, native SendInput, UI Automation names, measured times), the safety gates it needs and the ones we got wrong, why the kit ships a look-only tool, and remote desktops that show only pixels.
when: The agent must see a Windows program that has no API. Not for web pages.
status: current
tested: 2026-12-23
evidence: docs/evidence/browser-and-screen-tests.md
applies_to: [claude-code, codex]
take:
  - tools/screen-control/
---

# Fast screen control on Windows

## In short
- **The kit ships a tool that looks, and none that clicks.** We built one that clicks. Three review rounds each found a way past its safety rules, so we left it out.
- To click today: Playwright for web pages, Claude in Chrome for your own signed-in browser, the program's API or command line for everything else.
- What makes screen control fast is fewer model turns: one look, then a whole batch of actions. The click itself takes milliseconds.
- The rest of this article is the full design, for a reader who wants to judge such a tool or has one already.
- **On a company PC ask IT first**, also for the look-only tool: it sends pictures of your screen to the model.

## What we do and why
The usual loop is: picture, think, one click, picture, think. In a study of two desktop agents, planning by the model took
[more than half of the task time, sometimes about 75%](https://arxiv.org/html/2506.16042v2). So the tool gives the model names to click on and takes many steps in
one call.

| Step | Time in our own tool | n |
|---|---|---|
| Look: picture plus list of controls | median 168.5 ms | 54 |
| of which encoding the picture (whole screen) | 119 ms of 156 | 35 |
| One click line | 108 to 111 ms | 10 |
| of which a ring that shows the person where the click lands | 100 ms, on purpose | |
| Checking again what lies under the mouse | about 5 ms on a small window | 3 runs of 20 |
| Typing | about 10 ms a character, on purpose | |

Five click lines in one batch cost one model turn and about half a second. Five separate steps cost five model turns and five pictures. We have no
before-and-after number for a whole task. Another test points the same way: about 110 ms a step through UI Automation, against about 23 s for six steps with
pictures only (the second number was [estimated](https://cwfrazier.com/blog/uia-vs-screenshot-loop-benchmark)).

## How it works inside
### Looking (this part ships)
1. Capture the screen or the front window with GDI `BitBlt` into memory.
2. At the same time a second thread asks Windows UI Automation for the controls: one cached request, at most 120 results, 1.5 seconds as the limit.
   ```python
   cache = uia.CreateCacheRequest()                       # name, type, rectangle, password: fetched in one round trip
   found = uia.ElementFromHandle(hwnd).FindAllBuildCache(DESCENDANTS, visible_controls, cache)
   ```
3. Shrink the picture to at most 1280 pixels wide and encode it.
4. Return the picture and lines such as `#7 button "Save" @412,88`. The model reads names instead of guessing pixels.

`find`, `read_text` and `wait_for` answer without a picture. That is cheaper still: about 11 ms and a few dozen tokens on a small window.

### Acting (this part does not ship)
The model sends lines, up to 25 in one call:
```
click #7
type "Release notes"
press ctrl+s
wait 300
```
1. **Parse** each line, then pass it through one gate, then run it. The first line that fails ends the batch, and the answer says what ran.
2. **Coordinates.** From picture pixels to screen pixels, then to the 0 to 65535 range that Windows wants, over all monitors. The process must be per-monitor DPI aware, or
   scaled screens shift every click.
   ```python
   nx = round((x - left) * 65535 / (width - 1))           # left and width of the whole virtual screen
   ```
3. **One native call** moves, presses and releases, so nothing can come in between.
   ```python
   MOVE = 0x0001 | 0x8000 | 0x4000                        # move, absolute, over all monitors
   SendInput(3, [mouse(MOVE, nx, ny), mouse(LEFT_DOWN), mouse(LEFT_UP)], size)
   ```
4. **Typing** goes one character at a time: 8 ms, and 30 ms after a space. Windows 11 Notepad scrambled text that arrived in one burst.
5. **Look after.** The call can return a new look, so the next turn starts with the result.

### The gates such a tool needs, and what we got wrong
Every action must pass one function right before its input is sent, and every rule should list what is allowed, not what is forbidden.

| Gate | Our mistake in an earlier version |
|---|---|
| Only programs the person named; no "all programs" switch | we had such a switch |
| Password fields: no text, no clicks; unreadable counts as a password field | typing was checked, single key presses were not |
| Terminals, consoles, Start search, Run dialog: nothing at all | mouse and keyboard used different checks, so a click into the terminal pane of an editor passed |
| The focus stays where it was while typing | only the window was watched; a jump to another field of the same window went unseen |
| Send, Delete, Pay and the like need a yes from the person, judged by what lies under the mouse now | first only the listed name counted; later only the five nearest levels, so a button that sat deeper passed |
| Only a short list of keys | combinations with Win, Alt or Ctrl+Esc left the allowed program |
| Titles and names are cleaned before the model reads them | a window title could carry line breaks and look like an instruction |
| Esc or a mouse move by the person ends the batch | |
| Windows that run as administrator are refused | Windows drops such input and [does not say why](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) |

**Why we stopped.** Round one found six holes, round two one more, round three another. Our own tests were green each time, and planted faults were caught: they test the
rules we had thought of. A tool with the person's mouse and keyboard has the person's rights, and the next hole would have been found on somebody's work PC.
[Anthropic's advice](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool) is a separate machine with few rights, a list of allowed sites and a person who
confirms. If you need clicks, start there and not with cleverer rules.

## Remote desktops that show only a picture
Citrix, RDP, Azure Virtual Desktop in a browser, noVNC: the whole desktop is one picture, and no tool on your side can name its buttons. In this order:
1. **Run the agent inside the remote desktop.** There everything above works ([guide 55](../howto/55-claude-code-on-a-virtual-desktop.md)).
2. If that is impossible and the owner of the desktop agreed in writing: the `vdi-drive` skill works on pictures.
   - Fix resolution, scaling and theme first. Prefer the keyboard. Check the picture after every step.
   - Send small pictures. Tokens follow the size in pixels, not the file size: half scale costs a quarter, and a cropped form at half scale cost
     about a tenth of the full picture.
   - Compare the pixels of the region before and after a step: a free check that something happened at all (32 ms).
   - Send ASCII only. Characters without a key on the keyboard vanish without an error.
   - Click, type and Enter belong into one batch: between separate runs the picture can lose the keyboard focus.
   - A click that "did nothing" may still be queued. Look again before you repeat it.
   - A picture from an idle session can be old. Compare something that changes, such as the clock.
   - Compare a line of symbols first: another keyboard layout on the far side swaps characters without an error.
   - For reading crisp text, text recognition on your PC is cheaper than a model.

## When it fits, when it does not
- **The look-only tool fits:** "what does this message say", "wait until the export is done", "which menu holds this setting", checking how your own program looks.
- **It does not fit:** web pages (use [a browser tool](browser-automation.md)), and anything on the screen you may not send to a model.
- **Claude's own computer use** on Windows is part of the desktop app; the [command-line version is macOS only](https://code.claude.com/docs/en/computer-use). If your organisation allows
  the desktop app, compare it before you look for a tool of your own.

## Take only this piece
1. Look: `claude mcp list`. Is there a screen or computer-use tool already? Ask IT and wait for the answer.
2. Copy `tools/screen-control/` to a folder of your own. Nothing is overwritten.
3. In that folder: `py -3 -m pip install -r requirements.txt`, then `py -3 -m unittest discover -s .` runs 10 tests, one of them skipped (the live one).
4. `claude mcp add screen-look -- py -3 -X utf8 <folder>/screen_mcp.py`
5. Check: ask for the open windows, then for a look, and compare with your screen.
6. Undo: `claude mcp remove screen-look` and delete the folder.

## With GPT / Codex
Same server: `codex mcp add screen-look -- py -3 -X utf8 <folder>/screen_mcp.py`. `find`, `read_text`, `wait_for` and `windows` work with models that cannot read pictures.

## Tried and dropped

| Tried | Result |
|---|---|
| A tool that clicks and types | works and is fast; not shipped, for the reasons above |
| Typing in one burst | "abc def ghi jkl" arrived as "abc lllllllllll" |
| 5 ms a character | dropped a letter after a space; 8 ms was clean on 8 of 8 strings |
| Opening programs and links from the tool | left out: the agent has a shell for that, and a link can carry data out |
| Other people's screen-control clones | read, not installed: Windows was the weakest part of the one we read, and we found no password or terminal rule in two of its files |

## Known limits
- The look-only tool sends what it sees. Password fields are listed without their value; every other field is readable.
- Programs that draw their own surface may give no names; then only the picture is left.
- The times above come from our own tool on one PC. The shipped copy uses the same picture code; `find` was timed on a small test window.

**Sources:** our tests in [docs/evidence/browser-and-screen-tests.md](../evidence/browser-and-screen-tests.md); the pages linked above, read on 23 December 2026. Our clicking code learned from
[Freefall](https://github.com/walidboulanouar/freefall) (MIT); none of it is in the kit.
