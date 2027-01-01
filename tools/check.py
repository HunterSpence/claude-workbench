#!/usr/bin/env python3
"""check.py: every fast check of this repository, with one command. The same command runs in CI.

  py -3 tools/check.py            run them all; exit 1 when one fails
  py -3 tools/check.py --fix      first rewrite every generated file (catalog, lists, Codex files, model tables), then check
  py -3 tools/check.py --no-tests only the checks, not the unit tests

Checks: JSON files parse; relative Markdown links and anchors resolve; skill and agent headers are valid and portable; the
catalog, the Codex files, the model tables and the pin in UPDATE.md are current; no credential, address or user path is in any
file (tools/scrub_scan.py). A check that finds nothing to look at fails. The unit tests here are the fast ones (under two
minutes). The full suite is tools/run_suites.py. Python 3.10+ standard library, no network.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_catalog import files_of  # noqa: E402
from test_docs import front_field  # noqa: E402

KIT = HERE.parent
GENERATORS = [["tools/test_models_doc.py", "--render"], ["tools/test_docs.py", "--render-routing"], ["tools/build_codex.py"],
              ["tools/build_catalog.py"]]                                 # the catalog last: it hashes what the others write
CHECKS = [["tools/build_codex.py", "--check"], ["tools/build_catalog.py", "--check"], ["tools/pin_update.py", "--check"],
          ["tools/scrub_scan.py"]]
# Suites that need no package, no browser and no network. `tools` also holds the checks of the generated model tables.
FAST = ["tools", "settings", "mcp/tests", "plugins/workbench-biz/tests", "plugins/workbench-core/scripts/tests",
        "plugins/workbench-core/skills/web-packager/tests", "plugins/workbench-core/skills/setup/scripts", "extras/skills/mission/scripts", "tools/skill-probe",
        "tools/rules-quiz", "tools/fetch-upstream", "tools/multi-edit", "tools/lane-cost",
        "tools/reap-browsers", "tools/screen-control", "templates/ticket-canvas/tests", "docs/knowledge/assets"]
CODEX_NOTE = "**In Codex** nothing fills in"        # an unfilled path would be looked up in the working directory
SPEC = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}     # agentskills.io/specification
CLAUDE_KEYS = {"when_to_use", "disable-model-invocation", "user-invocable", "argument-hint", "arguments", "model", "effort",
               "context", "agent", "paths", "hooks", "shell", "disallowed-tools"}           # Claude Code extras; Codex has no equal
AGENT_KEYS = {"name", "description", "model", "effort", "tools", "disallowedTools", "color", "skills", "memory", "maxTurns",
              "background", "isolation", "experimental", "omitClaudeMd"}


def check_json(root, files):
    """Every .json file parses. Files under a templates folder may hold placeholders and are the scaffold tests' job."""
    bad, seen = [], 0
    for f in files:
        if f.endswith(".json") and "templates" not in f.split("/")[:-1]:
            seen += 1
            try:
                json.loads((root / f).read_text(encoding="utf-8"))
            except ValueError as e:
                bad.append(f"{f}: {e}")
    return seen, bad


def slug(heading):
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"<[^>]+>", "", heading).strip().lower())
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def prose_lines(text):
    """(line number, line) outside fenced blocks, with code spans blanked."""
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s*(?:>\s*)*(`{3,}|~{3,})", line)
        if m and (fence is None or m[1].startswith(fence)):
            fence = None if fence else m[1]
        elif fence is None:
            yield n, re.sub(r"(`+).*?\1", "``", line)


def anchors(text):
    out, count = set(), {}
    fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if m:
            a = slug(m[1])
            out.add(a if a not in count else f"{a}-{count[a]}")
            count[a] = count.get(a, 0) + 1
        out |= set(re.findall(r'<a\s+(?:name|id)="([^"]+)"', line))
    return out


def check_links(root, files):
    """Relative links of every Markdown file point at a file, a folder, and a heading that exist."""
    known = set(files) | {"/".join(f.split("/")[:i]) for f in files for i in range(1, f.count("/") + 1)} | {"."}
    bad, seen, heads = [], 0, {}
    for f in files:
        if not f.endswith(".md") or "/templates/" in f:             # a template's links are for the app it becomes part of
            continue
        text = (root / f).read_text(encoding="utf-8", errors="replace")
        for n, line in prose_lines(text):
            links = re.findall(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)", line) + \
                re.findall(r"^ {0,3}\[[^\]^]+\]:\s+(\S+)(?:\s+\"[^\"]*\")?\s*$", line)
            for t in links:
                if re.match(r"[a-z][a-z0-9+.-]*:", t, re.I):
                    continue
                seen += 1
                path, _, frag = t.partition("#")
                parts = [] if path.startswith("/") else f.split("/")[:-1]
                for p in unquote(path).strip("/").split("/") if path else [f.split("/")[-1]]:
                    parts = parts[:-1] if p == ".." else parts if p in ("", ".") else parts + [p]
                target = "/".join(parts) or "."
                if target not in known:
                    bad.append(f"{f}:{n}: {t} does not exist")
                elif frag and target.endswith(".md"):
                    if target not in heads:
                        heads[target] = anchors((root / target).read_text(encoding="utf-8", errors="replace"))
                    if frag not in heads[target]:
                        bad.append(f"{f}:{n}: {t} names a heading that does not exist")
    return seen, bad


def front_keys(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    return re.findall(r"^([A-Za-z_-]+):", m[1], re.M) if m else []


def check_headers(root, files):
    """Skill and agent front matter: the limits of the open standard, and only keys Claude Code or the standard knows."""
    bad, seen = [], 0
    for f in files:
        skill = re.fullmatch(r"(?:plugins/[^/]+|extras)/skills/([^/]+)/SKILL\.md", f)
        agent = re.fullmatch(r"plugins/[^/]+/agents/([^/]+)\.md", f)
        if not skill and not agent:
            continue
        seen += 1
        text = (root / f).read_text(encoding="utf-8")
        name, desc, when = (front_field(text, k) for k in ("name", "description", "when_to_use"))
        keys = front_keys(text)
        if name != (skill or agent)[1]:
            bad.append(f"{f}: name {name!r} is not the name of its folder or file")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
            bad.append(f"{f}: name must be 1 to 64 of a-z, 0-9 and single hyphens")
        if not 1 <= len(desc) <= 1024:
            bad.append(f"{f}: the description has {len(desc)} characters; the standard allows 1 to 1024")
        if len(front_field(text, "compatibility")) > 500:
            bad.append(f"{f}: compatibility is over 500 characters")
        for k in sorted(set(keys) - (SPEC | CLAUDE_KEYS if skill else AGENT_KEYS)):
            bad.append(f"{f}: unknown header key {k!r}")
        for k in sorted({k for k in keys if keys.count(k) > 1}):
            bad.append(f"{f}: header key {k!r} is there twice")
        if skill and len(desc) + len(when) > 1536:
            bad.append(f"{f}: description and when_to_use are over 1,536 characters: Claude Code cuts the rest")
        if skill and re.search(r"\$\{(?:CLAUDE_|user_config)", text) and CODEX_NOTE not in text:
            bad.append(f"{f}: uses a variable only Claude Code fills in, without the \"{CODEX_NOTE}\" note under the title")
        if skill and len(text.splitlines()) > 500:
            bad.append(f"{f}: over 500 lines: move detail to references/")
    return seen, bad


def run(cmd, root):
    r = subprocess.run([sys.executable, "-X", "utf8", *cmd], cwd=root, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--no-tests", action="store_true")
    ap.add_argument("--root", default=str(KIT))
    a = ap.parse_args(argv)
    root, failed = Path(a.root).resolve(), []
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    def report(name, bad, note, t0):
        print(f"{'FAIL' if bad else 'ok  '} {name} ({note}, {time.time() - t0:.0f}s)", flush=True)
        for b in bad:
            print("     " + b.replace("\n", "\n     "))
        if bad:
            failed.append(name)

    if a.fix:
        for cmd in GENERATORS:
            t0 = time.time()
            rc, out = run(cmd, root)
            report("write " + " ".join(cmd), [out[-1500:]] if rc else [], "written", t0)
    files = files_of(root)
    for name, check in (("json", check_json), ("links", check_links), ("skill and agent headers", check_headers)):
        t0 = time.time()
        seen, bad = check(root, files)
        report(name, bad or ([] if seen else ["nothing was found to check"]), f"{seen} checked", t0)
    for cmd in CHECKS:
        t0 = time.time()
        rc, out = run(cmd, root)
        report(" ".join(cmd), [out[-3000:]] if rc else [], out.splitlines()[-1] if out else "no output", t0)
    if not a.no_tests:
        only = [d for d in FAST if (root / d).is_dir()]
        for d in only:
            t0 = time.time()
            rc, out = run(["-m", "unittest", "discover", "-s", d, "-p", "test_*.py"], root)
            ran = re.search(r"^Ran (\d+) tests?", out, re.M)
            none = not ran or ran[1] == "0"
            report(f"tests {d}", [out[-3000:]] if rc or none else [], f"{ran[1] if ran else 0} tests", t0)
    print(f"RESULT: {'FAIL: ' + ', '.join(failed) if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
