"""PreToolUse hook on every tool, OPT-IN (not in hooks.json; README.md shows how to switch it on): the usage brake. It stops
a session before a usage limit cuts it off mid-change, so the work gets saved.

  - at WORKBENCH_BRAKE_PCT (default 99) of a weekly, 5-hour or spend window: only saving calls run;
  - one point below: a subagent is ended (only saving calls, then it returns what it has); the main session gets ONE
    denial that says save now, and starts no new agent.

The reading is <workbench home>/state/usage.json, written by the kit's statusline from Claude Code's `rate_limits`. Those
exist for Pro and Max subscribers, or behind a gateway that sets a spend limit: with no reading the hook does nothing. The
brake lifts by itself when the window resets. Off for a while: put an epoch time in state/usage-brake-off. Fails open."""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wb  # noqa: E402

LABELS = (("seven_day", "weekly"), ("five_hour", "5-hour"), ("spend_limit", "spend limit"))
READ_ONLY = {"Read", "Glob", "Grep", "TaskStop", "ToolSearch"}
# one save command and nothing chained after it
SAVE_CMD = re.compile(r"""^\s*(?:git(?:\s+-C\s+\S+)?\s+(?:add|commit|push|status|diff|log)\b"""
                      r"""|(?:py(?:\s+-3)?|python3?)\s[^;&|\n]*save_driver\.py["']?)(?:"[^"$`]*"|'[^']*'|[^;&|`$<>\n"'])*$""", re.I)
SAVE_PATH = re.compile(r"(?i)handoff|resume|STATE\.md$|/kb/|/claude-kb/")


def readings(home):
    """[(label, used %)] for every window that has not reset yet."""
    with open(home / "state" / "usage.json", encoding="utf-8") as f:
        d = __import__("json").load(f)
    out = []
    for key, label in LABELS:
        w = d.get(key)
        if isinstance(w, dict) and isinstance(w.get("used_percentage"), (int, float)):
            reset = w.get("resets_at")
            if not (isinstance(reset, (int, float)) and reset <= time.time()):
                out.append((label, w["used_percentage"]))
    return out


def saves(tool, ti):
    if tool in READ_ONLY:
        return True
    if tool in ("Bash", "PowerShell"):
        return bool(SAVE_CMD.match(str(ti.get("command") or "")))
    if tool in ("Write", "Edit"):
        return bool(SAVE_PATH.search(str(ti.get("file_path") or "").replace("\\", "/")))
    return tool == "Skill" and str(ti.get("skill") or "").split(":")[-1] in ("save", "handoff")


def first_time(home, key):
    try:
        with open(home / "state" / f"usage-brake-told-{key}", "x"):
            return True
    except FileExistsError:
        return False


def main():
    d = _wb.read_event()
    home, stop = _wb.workbench_home(), float(os.environ.get("WORKBENCH_BRAKE_PCT") or 99)
    try:
        if float((home / "state" / "usage-brake-off").read_text().strip()) > time.time():
            return
    except (OSError, ValueError):
        pass
    hits = [(n, p) for n, p in readings(home) if p >= stop - 1]
    tool, ti = str(d.get("tool_name") or ""), d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    if not hits or saves(tool, ti):
        return
    why = ", ".join(f"{n} {p:g}%" for n, p in hits)
    if max(p for _, p in hits) >= stop:
        text = (f"Usage brake: {why} (stop at {stop:g}%). This call was NOT run. Save now and end your turn: one journal line "
                "with what is open and the exact next step, then commit finished work. A subagent returns what it has, marked "
                "PARTIAL.")
    elif d.get("agent_id"):
        text = (f"Usage brake: {why}. END this subagent: this call was NOT run and only saving calls will run. Commit your work, "
                "note where you are (done, next step) and return it as your report, marked PARTIAL.")
    else:
        sid = re.sub(r"[^A-Za-z0-9-]", "", str(d.get("session_id") or "nosid"))
        if not first_time(home, sid) and tool not in ("Agent", "Task", "Workflow"):
            return
        text = (f"Usage brake: {why}. SAVE NOW: this call was NOT run, repeat it after saving. Journal what is open and the next "
                "step, commit finished work, and start no new agent.")
    _wb.emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=text)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
