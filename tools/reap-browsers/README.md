# reap-browsers

Finds headless Chrome and Edge processes whose script died without closing them. It reports; with `--apply` it closes them.

```bash
py -3 -m pip install -r tools/reap-browsers/requirements.txt       # psutil
py -3 tools/reap-browsers/reap_browsers.py                         # report only
py -3 tools/reap-browsers/reap_browsers.py --apply --log reap.log
```
A browser is closed only when all of these hold: headless; its profile folder lies directly in the temp folder; the process that
started it is gone; nothing is connected to its DevTools port; older than 15 minutes. Its temp profile is deleted with it.

- A script that starts a browser and exits on purpose, to attach again later, must keep a connection open or put the profile
  somewhere other than the temp folder.
- To run it regularly, make a Windows scheduled task yourself; the kit does not.

Test: `py -3 -m unittest discover -s tools/reap-browsers`. Background: `docs/knowledge/browser-automation.md`.
