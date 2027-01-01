"""Auto-ponytail: put the ponytail rules into a session once, when build work starts, so nobody has to type /ponytail.
Triggers once per agent context:
  - PostToolUse: the first Read, Write, Edit, MultiEdit or NotebookEdit of a code file (not of a scratch file);
  - UserPromptSubmit: a prompt with clear build intent ("implement", "refactor", "add an endpoint", ...).
The rules come with ponytail's codebase map (vendor/ponytail-map.js, needs node). SessionStart(compact) re-arms the trigger,
because compaction can drop the injected text. SubagentStart (flagship, implementer): they carry the rules in their own
definition, so they get the map only. Agents that never write code get nothing.
When the stock ponytail plugin is enabled it injects the rules itself, so this hook adds no second copy (the builders
still get the map: the plugin's subagent hook sends rules only).
Text source: the marker block in agents/flagship.md. Fails open: any error prints nothing and exits 0."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _wb  # noqa: E402

SRC = HERE.parent / "agents" / "flagship.md"
MAP_JS = HERE / "vendor" / "ponytail-map.js"
BUILDERS = {"flagship", "implementer"}
NO_RULES = BUILDERS | {"breadth", "researcher", "searcher", "red-team", "blue-verify", "green-team", "scout", "security-auditor"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".cs",
            ".c", ".cc", ".cpp", ".h", ".hpp", ".swift", ".sql", ".sh", ".ps1", ".css", ".scss", ".html", ".vue",
            ".svelte", ".ipynb"}
# a probe written under a scratch or temp folder is not build work
SCRATCH = re.compile(r"(?i)(?:^|/)(?:scratch|scratchpad|tmp)/|/AppData/Local/Temp/")
INTENT = re.compile(
    r"\b(implement(?:s|ing)?\b|refactor(?:s|ing)?\b|fix (?:the |this |that |a )?(?:bug|test|error|crash|build|endpoint|function)"
    r"|add (?:an? |the |new )?(?:endpoint|component|feature|function|method|route|test|page|api|column|migration)"
    r"|write (?:an? |the )?(?:script|function|test|class|module|endpoint|component)"
    r"|build (?:an? |the |me an? )?(?:app|feature|component|endpoint|api|script|tool|page|service|cli|bot|site))",
    re.I)


def ruleset():
    m = re.search(r"<!-- ponytail:full.*?-->\n(.*?)\n<!-- /ponytail -->", SRC.read_text(encoding="utf-8"), re.S)
    return m.group(1) if m else None


def stock_plugin_on(project):
    """True when enabledPlugins turns a `ponytail@...` plugin on; a nearer settings file wins.
    shortcut: a plugin loaded with --plugin-dir or forced by managed settings is not seen, read `/plugin` then."""
    files = [_wb.claude_home() / "settings.json"]
    if project:
        files += [Path(project) / ".claude" / "settings.json", Path(project) / ".claude" / "settings.local.json"]
    on = {}
    for f in files:
        try:
            enabled = json.loads(f.read_text(encoding="utf-8-sig")).get("enabledPlugins")
            on.update({k: v for k, v in enabled.items() if k.split("@")[0] == "ponytail"})
        except (OSError, ValueError, AttributeError):
            continue
    return any(on.values())


def codebase_map(cwd):
    """ponytail's map of what already exists in cwd, or "" on any failure."""
    if os.environ.get("PONYTAIL_MAP") == "0" or not cwd:
        return ""
    node = shutil.which("node")
    # never a node that lives in the repository being mapped (Windows looks in the current folder first)
    if not node or not os.path.isabs(node) or Path(node).resolve().parent == Path(cwd).resolve():
        return ""
    env = dict(os.environ, NoDefaultCurrentDirectoryInExePath="1")   # the same for the git that node starts
    n = int(env.get("GIT_CONFIG_COUNT") or 0)   # a repository's own core.fsmonitor command must not run for a map
    env.update({"GIT_CONFIG_COUNT": str(n + 1), f"GIT_CONFIG_KEY_{n}": "core.fsmonitor", f"GIT_CONFIG_VALUE_{n}": "false"})
    try:
        return subprocess.run([node, str(MAP_JS)], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=3,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def emit(event, text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))


def main():
    d = _wb.read_event()
    ev, sid = d.get("hook_event_name"), re.sub(r"[^A-Za-z0-9-]", "", str(d.get("session_id") or "nosid"))
    agent = str(d.get("agent_type") or "").split(":")[-1]
    if ev == "SubagentStart":
        if agent in BUILDERS:
            m = codebase_map(d.get("cwd"))
            if m:
                emit(ev, m)
        return
    state = _wb.workbench_home() / "state" / "ponytail-auto"
    key = state / f"{sid}__{re.sub(r'[^A-Za-z0-9-]', '', str(d.get('agent_id') or 'main'))}"
    state.mkdir(parents=True, exist_ok=True)
    if ev == "SessionStart":
        if d.get("source") == "compact":
            for f in state.glob(f"{sid}__*"):
                f.unlink(missing_ok=True)
        now = time.time()   # forget sessions older than a week
        for f in state.glob("*__*"):
            if now - f.stat().st_mtime > 7 * 86400:
                f.unlink(missing_ok=True)
        return
    if agent in NO_RULES or key.exists():
        return
    if ev == "PostToolUse":
        ti = d.get("tool_input") or {}
        fp = str(ti.get("file_path") or ti.get("notebook_path") or "").replace("\\", "/")
        if Path(fp).suffix.lower() not in CODE_EXT or SCRATCH.search(fp):
            return
    elif ev != "UserPromptSubmit" or not INTENT.search(str(d.get("prompt") or "")):
        return
    if stock_plugin_on(os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd")):
        return
    text = ruleset()
    if not text:
        return
    try:
        with open(key, "x", encoding="utf-8") as f:   # two parallel Reads: one of them injects
            f.write(ev)
    except FileExistsError:
        return
    m = codebase_map(d.get("cwd"))
    emit(ev, "Build work started, so ponytail (full) is now on for code changes in this session; research, regulated "
             "answers, plans and documents keep full depth:\n\n" + text + ("\n\n" + m if m else ""))


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
