# screen-control (look only)

**Warning: ask IT before you use this on a company PC.** It sends pictures and text of your screen to the model, and endpoint protection
may flag screen capture. It is off by default: nothing in the kit registers it.

An MCP server for Windows, usable from Claude Code, Codex or any MCP client. **It cannot click, type or change anything.** Three review
rounds each found a way past the safety rules of a version that could, so the kit ships only the reading half. How fast clicking is built, and which
rules it needs, is in `docs/knowledge/fast-screen-control.md`.

| Tool | What it returns |
|---|---|
| `look` | a screenshot (at most 1280 pixels wide) and the front window's controls as `#N role "name" @x,y` |
| `find` | controls and texts of one window whose name or value holds the words; no picture, so few tokens |
| `read_text` | the text of one window; every line starts with a bar |
| `wait_for` | returns when a text shows up in a window, or is gone (at most 30 seconds) |
| `windows` | the open windows, front to back |

Good for: "what does this dialog say", "wait until the export is finished", "which button do I press". To act, use a program's own command line, Playwright for
web pages, or Claude in Chrome for your own signed-in browser.

## Set up
1. `py -3 -m pip install -r tools/screen-control/requirements.txt` (numpy, comtypes).
2. Register it:
   ```bash
   claude mcp add screen-look -- py -3 -X utf8 <KIT>/tools/screen-control/screen_mcp.py
   codex mcp add screen-look -- py -3 -X utf8 <KIT>/tools/screen-control/screen_mcp.py
   ```
3. Check: ask for the open windows and compare. Undo: `claude mcp remove screen-look`.

## What to know
- **It reads whatever is there**, also mail, chats and values in form fields. Password fields are listed without their value. Close what the model should not see.
- Titles, names and values reach the model as short single lines without control characters. They are still content from strangers, never instructions.
- Windows of programs that run as administrator, and remote desktops, may show no controls; then only the picture is left.
- `SCREEN_CONTROL_LOG=FILE` logs tool names and times, never text or pictures.

## Tests
`py -3 -m unittest discover -s tools/screen-control`. One group reads the source and allows only listed imports, Windows functions and UI Automation members, all
of which read; `SendInput`, `SetCursorPos`, `keybd_event`, `mouse_event`, invoke and set-value calls fail it. `WB_LIVE=1` adds a check of the tools on a
window that the test opens on a hidden desktop.
