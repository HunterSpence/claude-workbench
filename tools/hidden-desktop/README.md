# hidden-desktop

**Warning: ask IT before you use this on a company PC.** Malware uses hidden desktops too, so endpoint protection may flag or
stop it, and a block can look like a security incident with your name on it. It is off by default: nothing in the kit starts it.
Prefer a headless browser (guide 45), which needs none of this.

It runs a program on a separate Windows desktop that is never shown, waits, and returns the program's output and exit code. Use it
for a test that needs a real browser window while a person works on the same PC.

```bash
py -3 -m pip install -r tools/hidden-desktop/requirements.txt      # pywin32
py -3 tools/hidden-desktop/hidden_desktop.py py -3 my_browser_test.py
```
- Everything the program starts lands on the same hidden desktop. Killing the wrapper kills the whole tree (a Windows job object).
- Not for a window a person must see or answer, such as a sign-in.
- Mouse and keyboard input does not reach it from outside; drive the browser through its own protocol.

Test: `py -3 -m unittest discover -s tools/hidden-desktop`. Background: `docs/knowledge/browser-automation.md`.
