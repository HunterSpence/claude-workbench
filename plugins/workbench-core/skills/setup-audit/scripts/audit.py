#!/usr/bin/env python3
"""Read-only health audit of a Claude Code configuration (stdlib only).

Checks the user config dir (CLAUDE_CONFIG_DIR or ~/.claude) and, optionally, a project:
archives left inside discovery paths, backup files next to live ones, dead @imports, unknown
/skill routes, missing hook targets, secret-looking values in settings env, read-only (vendor)
rule files, path-scoped rules, managed settings in force, and the always-loaded instruction size.

    python audit.py [--project DIR] [--max-kb 40] [--json]
    python audit.py --surface [--json] [--max-lines 200]     only the instruction surface (see surface())

Never prints a credential value: only file paths and key names. Never writes anything.
"""
import argparse, fnmatch, hashlib, json, os, re, stat, sys

SEV = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
ARCHIVE_RX = re.compile(r"(archive|_old|deprecated|backup|_orphaned)", re.I)
CRED_NAME_RX = re.compile(r"(settings\.json|\.claude\.json|secret|cred|\.env|token)", re.I)
SECRET_KEY_RX = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE_?KEY|AUTH)", re.I)
IMPORT_RX = re.compile(r"(?<![\w`])@((?:[~./\\]|[A-Za-z]:)?(?:\\ |[^\s`)\]])+\.(?:md|txt|json))")
ROUTE_RX = re.compile(r"(?:^|[\s`(,;])/([a-z][a-z0-9-]{2,})(?=[\s`),;.:]|$)")
BUILTIN = {"compact", "clear", "help", "config", "effort", "memory", "context", "init", "model",
           "resume", "status", "login", "logout", "agents", "skills", "hooks", "plugin", "plugins",
           "mcp", "doctor", "permissions", "review", "cost", "usage", "rewind", "statusline",
           "artifacts", "tasks", "fast", "export", "add-dir", "terminal-setup", "ide", "vim"}
PATHSEG = {"opt", "root", "tmp", "dev", "etc", "var", "usr", "home", "bin", "srv", "mnt", "proc",
           "sys", "lib", "c", "d", "mnt", "users", "library", "applications", "system"}
LINE_CAP = 200          # the documented target: "under 200 lines per CLAUDE.md file" (longer files reduce adherence)
HIDDEN_STATES = ("user-invocable-only", "off")   # skillOverrides values that hide a skill from the model
DUP_MIN = 40            # a line shorter than this (after trimming) is never counted as a duplicate
FENCE_RX = re.compile(r"```.*?```", re.S)
GENERATED_RX = re.compile(r"\bgenerated\b[^\n]{0,200}?\bfrom\b([^\n]*)", re.I)
LINK_TAGS = (0xA000000C, 0xA0000003)   # Windows reparse tags: symlink, junction (os.lstat calls a junction a folder)
SCRIPT_RX = re.compile(r"[\\/][^\\/]*\.(?:py|ps1|sh|cmd|bat|js|mjs)$")
TOKEN_RX = re.compile(r'''"([^"]*)"|'([^']*)'|([^\s"']+)''')
MANAGED_DIRS = {"nt": [r"C:\Program Files\ClaudeCode"], "darwin": ["/Library/Application Support/ClaudeCode"]}


SAY = {"link": "link, not followed", "unchecked": "not checked (outside your home and config folders, or not a plain local path)"}


def claude_home():
    return os.path.abspath(os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"))


def managed_dirs():
    if os.name == "nt":
        return MANAGED_DIRS["nt"]
    return MANAGED_DIRS["darwin"] if sys.platform == "darwin" else ["/etc/claude-code"]


def look(path, bases):
    """What may be said about a path that a settings or instruction file names: (state, normalised path).
    "ok", "missing", "link" (a symlink or junction on the way, never followed) or "unchecked". Only a path on a drive letter
    (a plain absolute path off Windows) under one of `bases` is ever touched: anything else may be a server in one of many
    spellings, and even asking whether it exists sends the user's credentials there. The rest is decided on the text alone."""
    p = os.path.normpath(os.path.expanduser(path))
    if not re.match(r"[A-Za-z]:\\" if os.name == "nt" else r"/(?!/)", p):
        return "unchecked", p
    # longest first: a config folder that is itself a link (dotfiles) is followed, because you pointed the audit at it
    for base in sorted((os.path.abspath(b) for b in bases if b), key=len, reverse=True):
        if os.path.normcase(p) == os.path.normcase(base) or os.path.normcase(p).startswith(os.path.join(os.path.normcase(base), "")):
            break
    else:
        return "unchecked", p
    cur = base
    for part in filter(None, p[len(base):].split(os.sep)):
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            return "missing", p
        except OSError:
            return "unchecked", p
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in LINK_TAGS:
            return "link", p
    return "ok", p


def bases(home, project=None):
    """Where a named path may be looked at: your home, the config folder and the project you asked to audit."""
    return [os.path.expanduser("~"), home, project]


def walk(top, inside):
    """(folder, subfolder names, file names, names of links) under `top`, for every folder listing here. Each entry goes
    through look(), `top` included: a link or junction is named and never entered. Prune by editing the subfolder list, as
    with a tree walk."""
    stack = [top] if look(top, inside)[0] == "ok" else []
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        dirs, files, links = [], [], []
        for e in entries:
            state = look(e.path, inside)[0]
            if state == "link":
                links.append(e.name)
            elif state == "ok":
                (dirs if e.is_dir(follow_symlinks=False) else files).append(e.name)
        yield folder, dirs, files, links
        stack += [os.path.join(folder, d) for d in dirs]


def listed(top, pattern, inside):
    """Paths under `top` that match `pattern` ("*/SKILL.md": each part is a name pattern; "**/*.md": any depth). A linked
    subfolder counts for its name: skills/<name>/SKILL.md is reported without going in."""
    parts = pattern.split("/")
    deep = parts[0] == "**"
    out = []
    for folder, dirs, files, links in walk(top, inside):
        rel = os.path.relpath(folder, top)
        here = [] if rel == "." else rel.split(os.sep)
        if deep:
            out += [os.path.join(folder, f) for f in files if fnmatch.fnmatch(f, parts[-1])]
            continue
        dirs[:] = [d for d in dirs if len(here) < len(parts) - 1 and fnmatch.fnmatch(d, parts[len(here)])]
        if len(here) == len(parts) - 1:
            out += [os.path.join(folder, f) for f in files if fnmatch.fnmatch(f, parts[-1])]
        elif len(here) == len(parts) - 2:
            out += [os.path.join(folder, name, parts[-1]) for name in links if fnmatch.fnmatch(name, parts[-2])]
    return out


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def load_json(path):
    t = read(path)
    if t is None:
        return None
    try:
        return json.loads(t)
    except ValueError:
        return "INVALID"


def strip_code(text):
    """Imports and routes inside fenced blocks or code spans are literal text, not references."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def imports_of(path, text):
    out = []
    for m in IMPORT_RX.findall(strip_code(text)):
        p = os.path.expanduser(m.replace("\\ ", " "))
        if not os.path.isabs(p):
            p = os.path.join(os.path.dirname(path), p)
        out.append((m, os.path.normpath(p)))
    return out


def frontmatter(text):
    m = re.match(r"---\s*\n(.*?)\n---", text or "", re.S)
    return m.group(1) if m else ""


def loaded_set(home, project):
    """Files Claude Code loads at launch: CLAUDE.md files, their imports (4 hops), unconditional rules."""
    roots = [os.path.join(home, "CLAUDE.md")]
    if project:
        roots += [os.path.join(project, "CLAUDE.md"), os.path.join(project, ".claude", "CLAUDE.md"),
                  os.path.join(project, "CLAUDE.local.md")]
    seen, dead = {}, []

    def mine(p):
        """A file this audit opens by name: not one reached through a link (a project can link to anywhere)."""
        state = look(p, bases(home, project))[0]
        if state in ("link", "unchecked"):
            dead.append((p, p, state))
        return state == "ok"

    rules = []
    for top in [os.path.join(home, "rules")] + ([os.path.join(project, ".claude", "rules")] if project else []):
        if mine(top):
            for folder, _, files, links in walk(top, bases(home, project)):
                rules += [os.path.join(folder, f) for f in files if f.endswith(".md")]
                dead += [(os.path.join(folder, name), os.path.join(folder, name), "link") for name in links]
    frontier = [(r, 0) for r in roots if mine(r)]
    for r in rules:
        t = read(r)
        if t is not None and not re.search(r"^paths\s*:", frontmatter(t), re.M):
            frontier.append((r, 0))
    while frontier:
        p, depth = frontier.pop()
        if p in seen:
            continue
        t = read(p)
        if t is None:
            continue
        seen[p] = len(t.encode("utf-8"))
        if depth >= 4:
            continue
        for raw, q in imports_of(p, t):
            state, q = look(q, bases(home, project))
            if state == "ok":
                frontier.append((q, depth + 1))
            else:
                dead.append((p, raw, state))
    return seen, dead, rules


def personal_names(home, project=None):
    """Skills and commands that skillOverrides can change: the user's and the project's own, and the skills the organisation syncs
    into skills/synced/<organisation>_<user>/<skill>/ (Claude Code puts them two folders down)."""
    roots = [home] + ([os.path.join(project, ".claude")] if project else [])
    names = set()
    inside = bases(home, project)
    for r in roots:
        for top, pattern in ((os.path.join(r, "skills"), "*/SKILL.md"), (os.path.join(r, "skills", "synced"), "*/*/SKILL.md")):
            names |= {os.path.basename(os.path.dirname(p)) for p in listed(top, pattern, inside)}
        names |= {os.path.splitext(os.path.basename(p))[0] for p in listed(os.path.join(r, "commands"), "**/*.md", inside)}
    return names


def plugin_names(home):
    names = set()
    inst = load_json(os.path.join(home, "plugins", "installed_plugins.json"))
    if isinstance(inst, dict):
        for key, entries in (inst.get("plugins") or {}).items():
            pname = key.split("@")[0]
            names.add(pname)
            for e in entries or []:
                ip = (e or {}).get("installPath") or ""
                if look(ip, bases(home))[0] != "ok":
                    continue
                for sk in listed(os.path.join(ip, "skills"), "*/SKILL.md", bases(home)) + listed(os.path.join(ip, "commands"), "*.md", bases(home)):
                    n = os.path.splitext(os.path.basename(sk))[0] if sk.endswith(".md") and not sk.endswith("SKILL.md") \
                        else os.path.basename(os.path.dirname(sk))
                    names |= {n, f"{pname}:{n}"}
    return names


def known_names(home):
    return personal_names(home) | plugin_names(home)


def skill_overrides(home, project=None):
    """{skill: (state, settings file)} merged user < project < project-local (the later file wins)."""
    out = {}
    files = [os.path.join(home, "settings.json"), os.path.join(home, "settings.local.json")]
    if project:
        files += [f for f in (os.path.join(project, ".claude", "settings.json"), os.path.join(project, ".claude", "settings.local.json"))
                  if look(f, bases(home, project))[0] == "ok"]
    for f in files:
        s = load_json(f)
        if isinstance(s, dict) and isinstance(s.get("skillOverrides"), dict):
            for k, v in s["skillOverrides"].items():
                if isinstance(v, str):
                    out[k] = (v, f)
    return out


def core_roots(home, project):
    roots = [os.path.join(home, "CLAUDE.md")]
    if project:
        roots += [os.path.join(project, "CLAUDE.md"), os.path.join(project, ".claude", "CLAUDE.md"),
                  os.path.join(project, "CLAUDE.local.md")]
    return [r for r in roots if look(r, bases(home, project))[0] == "ok"]


def norm_line(ln):
    ln = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", ln.strip())
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", ln)).lower()


def duplicate_lines(files):
    """Lines of 40+ characters that occur twice or more across the given files (or twice in one). Fenced code, headings,
    imports and table rules are skipped. Reports locations and a short digest, never the text: a line may hold a secret."""
    seen = {}
    for p in files:
        t = read(p)
        if t is None:
            continue
        fenced = False
        for n, raw in enumerate(t.split("\n"), 1):
            if raw.lstrip().startswith("```"):
                fenced = not fenced
                continue
            ln = norm_line(raw)
            if fenced or len(ln) < DUP_MIN or ln.startswith(("#", "@", "<!--", "|-", "|:")) or not re.search(r"[a-z]", ln):
                continue
            seen.setdefault(ln, []).append(f"{p}:{n}")
    rows = [{"id": hashlib.sha1(k.encode("utf-8")).hexdigest()[:8], "count": len(v), "at": v[:6]} for k, v in seen.items() if len(v) > 1]
    return sorted(rows, key=lambda r: (-r["count"], r["id"]))[:50]


def generated_drift(files, home, project):
    """A file whose first lines say it is generated from `some/source.ext` is stale when that source changed more than a
    day later, and orphaned when the source cannot be found (relative to the file, the project or the config folder)."""
    out = []
    for p in files:
        head = "\n".join((read(p) or "").split("\n")[:15])
        m = GENERATED_RX.search(head)
        if not m:
            continue
        for tok in re.findall(r"`([^`\s]+)`", m.group(1)):
            if "." not in tok and "/" not in tok:
                continue
            found = [look(os.path.join(b, tok), bases(home, project)) for b in (os.path.dirname(p), project, home) if b]
            src = next((c for state, c in found if state == "ok"), None)
            if src is None:
                unknown = next((state for state, _ in found if state != "missing"), None)
                out.append({"file": p, "source": tok, "kind": unknown or "orphan"})
            elif os.path.getmtime(src) - os.path.getmtime(p) > 86400:
                out.append({"file": p, "source": tok, "kind": "stale"})
    return out


def surface(home, project=None, max_kb=40, max_lines=LINE_CAP):
    """The instruction surface: what is loaded at launch, and what is wrong with it. Report-only.
    {"surface": {"bytes", "core_lines", "rules_over_cap", "paths_rules", "duplicates", "dead_refs", "generated_drift",
    "hidden_skills", "not_checked"}, "exit": 0|1}. exit is 1 when anything but paths_rules and not_checked is non-empty,
    core_lines passes the cap or the loaded bytes pass max_kb (both of those are information, not defects)."""
    loaded, dead, rules = loaded_set(home, project)
    texts = {r: read(r) or "" for r in rules}
    paths_rules = sorted(r for r, t in texts.items() if re.search(r"^paths\s*:", frontmatter(t), re.M))
    over = [{"file": r, "lines": t.count("\n") + 1, "cap": max_lines} for r, t in sorted(texts.items())
            if r not in paths_rules and t.count("\n") + 1 > max_lines]
    core_lines = max([(read(r) or "").count("\n") + 1 for r in core_roots(home, project)] or [0])
    dead_refs = [{"file": f, "ref": raw, "kind": "import"} for f, raw, state in dead if state == "missing"]
    not_checked = [{"file": f, "ref": raw, "state": state} for f, raw, state in dead if state != "missing"]
    names = personal_names(home, project) | plugin_names(home)
    for p in sorted(loaded):
        for cmd in sorted(set(ROUTE_RX.findall(strip_code(read(p) or "")))):
            if cmd not in names and cmd not in BUILTIN and cmd not in PATHSEG:
                dead_refs.append({"file": p, "ref": f"/{cmd}", "kind": "route"})
    hidden, personal = [], personal_names(home, project)
    plugin_only = plugin_names(home) - personal
    ov = skill_overrides(home, project)
    for p in sorted(loaded):
        for cmd in sorted(set(ROUTE_RX.findall(FENCE_RX.sub("", read(p) or "")))):
            state, where = ov.get(cmd, ("on", None))
            if state in HIDDEN_STATES and cmd not in plugin_only:     # skillOverrides never applies to a plugin's skills
                hidden.append({"skill": cmd, "state": state, "routed_in": p, "set_in": where})
    total = sum(loaded.values())
    drift = generated_drift(sorted(loaded) + paths_rules, home, project)
    not_checked += [{"file": g["file"], "ref": g["source"], "state": g["kind"]} for g in drift if g["kind"] in ("link", "unchecked")]
    sf = {"bytes": total, "core_lines": core_lines, "rules_over_cap": over, "paths_rules": paths_rules,
          "duplicates": duplicate_lines(sorted(loaded) + paths_rules), "dead_refs": dead_refs,
          "generated_drift": [g for g in drift if g["kind"] in ("orphan", "stale")], "hidden_skills": hidden,
          "not_checked": not_checked}
    bad = core_lines > max_lines or total > max_kb * 1024 or any(sf[k] for k in
          ("rules_over_cap", "duplicates", "dead_refs", "generated_drift", "hidden_skills"))
    return {"surface": sf, "exit": 1 if bad else 0}


def audit(home, project=None, max_kb=40):
    F = []
    add = lambda sev, where, what, fix: F.append({"severity": sev, "file": where, "finding": what, "fix": fix})

    # 1. archives inside discovery paths (agents/rules/commands/skills are scanned recursively)
    roots = [os.path.join(home, d) for d in ("agents", "rules", "commands", "skills")]
    if project:
        roots.append(os.path.join(project, ".claude"))
    inside = bases(home, project)
    for r in roots:
        for dp, dns, _, _ in walk(r, inside):
            dns[:] = [d for d in dns if d not in ("node_modules", ".git", "worktrees")]
            for d in list(dns):
                if ARCHIVE_RX.search(d):
                    add("HIGH", os.path.join(dp, d), "archive folder inside a discovery path is still loaded",
                        "move it OUT of the discovery root (a sibling folder)")
                    dns.remove(d)

    # 2. backup files next to live ones
    for dp, dns, fns, _ in walk(home, inside):
        dns[:] = [d for d in dns if d not in ("backups", "projects", "node_modules", ".git", "plugins")]
        if dp[len(home):].count(os.sep) > 3:
            dns[:] = []
        for fn in fns:
            if re.search(r"\.bak|\.orig$|~$", fn):
                p = os.path.join(dp, fn)
                if CRED_NAME_RX.search(fn):
                    add("CRITICAL", p, "backup of a credential-bearing file", "review, redact or move to a protected backup folder; do not open it in a shared screen")
                else:
                    add("MEDIUM", p, "backup file next to live config (grep and globs read it)", "move to a backup folder")

    # 3 + 7. always-loaded instructions, dead imports, size
    loaded, dead, rules = loaded_set(home, project)
    for src, raw, state in dead:
        if state == "missing":
            add("MEDIUM", src, f"dead @import -> {raw}", "fix the path or remove the import")
    total = sum(loaded.values())
    sev = "MEDIUM" if total > max_kb * 1024 else "INFO"
    add(sev, home, f"always-loaded instructions: {len(loaded)} files, {total} bytes (~{total // 4} tokens)",
        "demote rarely-needed text into skills or path-scoped rules" if sev != "INFO" else "-")

    # 8 + 9. rule files: read-only (vendor-owned) and path-scoped
    for r in rules:
        t = read(r) or ""
        if not os.access(r, os.W_OK):
            add("LOW", r, "read-only rule file (written by an installer); an upgrade can rewrite it", "name the owning tool; re-check after its upgrades")
        if re.search(r"^paths\s*:", frontmatter(t), re.M):
            add("INFO", r, "path-scoped rule: absent until a matching file is read (and after /compact)", "keep anything that must always hold unconditional")

    # 4. /routes to skills that do not exist
    names = personal_names(home, project) | plugin_names(home)
    for p in loaded:
        for cmd in sorted(set(ROUTE_RX.findall(strip_code(read(p) or "")))):
            if cmd not in names and cmd not in BUILTIN and cmd not in PATHSEG:
                add("LOW", p, f"routes to /{cmd}, which is not an installed skill or command", "install it, fix the name, or drop the route")

    # 4b. the surface checks that are not already findings above: hidden skills, over-long files, repeated lines, drift
    sf = surface(home, project, max_kb)["surface"]
    for h in sf["hidden_skills"]:
        add("MEDIUM", h["routed_in"], f"routes to /{h['skill']}, which skillOverrides sets to \"{h['state']}\" ({h['set_in']}): "
            "the model cannot invoke it, so the route cannot be followed",
            "set it back to on or name-only, or word the route as something only the user can run")
    if sf["core_lines"] > LINE_CAP:
        add("MEDIUM", home, f"a CLAUDE.md file has {sf['core_lines']} lines (target under {LINE_CAP})", "move parts into path-scoped rules or skills")
    for r in sf["rules_over_cap"]:
        add("LOW", r["file"], f"unconditional rule file of {r['lines']} lines (target under {r['cap']})", "split it, or scope part of it with paths:")
    for d in sf["duplicates"]:
        add("LOW", d["at"][0], f"the same line appears {d['count']} times (id {d['id']}; also {', '.join(d['at'][1:3]) or 'in this file'})",
            "keep it in one file and link to it from the others")
    for n in sf["not_checked"]:
        add("LOW", n["file"], f"{SAY[n['state']]}: {n['ref']}", "check it yourself; do not open a path you do not know")
    for g in sf["generated_drift"]:
        add("MEDIUM", g["file"], f"generated file is {g['kind']} against {g['source']}", "regenerate it with the command named in its header")

    # 5 + 6. settings: hook targets and secret-looking env values
    for sp in [os.path.join(home, "settings.json")] + ([os.path.join(project, ".claude", "settings.json")] if project and look(os.path.join(project, ".claude", "settings.json"), bases(home, project))[0] == "ok" else []):
        s = load_json(sp)
        if s == "INVALID":
            add("HIGH", sp, "settings file is not valid JSON", "fix the syntax; Claude Code ignores it")
            continue
        if not isinstance(s, dict):
            continue
        for ev, entries in (s.get("hooks") or {}).items():
            for e in entries or []:
                for h in (e or {}).get("hooks") or []:
                    # quoted or bare words of the shell form, and each whole argument of the exec form
                    words = ["".join(x) for x in TOKEN_RX.findall(h.get("command") or "")] + [x for x in h.get("args") or [] if isinstance(x, str)]
                    for m in words:
                        if not SCRIPT_RX.search(m) or "$" in m or "%" in m:     # a variable: only the running hook knows it
                            continue
                        state, _ = look(m, bases(home, project))
                        if state == "missing":
                            add("HIGH", sp, f"[{ev}] hook target missing: {m}", "fix the path; a missing target fails on every matching event")
                        elif state != "ok":
                            add("LOW", sp, f"[{ev}] hook target {SAY[state]}: {m}", "check it yourself; do not open a path you do not know")
        for k, v in (s.get("env") or {}).items():
            if SECRET_KEY_RX.search(k) and isinstance(v, str) and v and not v.startswith(("<", "${", "$")):
                add("HIGH", sp, f"env.{k} holds a literal value that looks like a credential", "move it to the OS credential store or an untracked env file; rotate it if the file was ever shared")

    # 10. managed settings in force (informational, never edited)
    for d in managed_dirs():
        for fn in ("managed-settings.json", "managed-mcp.json"):
            p = os.path.join(d, fn)
            if os.path.exists(p):
                add("INFO", p, "managed configuration present; it outranks user settings", "never edit or work around it")
        if os.path.isdir(os.path.join(d, "managed-settings.d")):
            add("INFO", os.path.join(d, "managed-settings.d"), "managed settings drop-in folder present", "-")

    F.sort(key=lambda f: SEV.index(f["severity"]))
    return F


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--home", default=claude_home(), help="Claude config dir (default: CLAUDE_CONFIG_DIR or ~/.claude)")
    ap.add_argument("--project", help="also audit this project's CLAUDE.md, .claude/ rules and settings")
    ap.add_argument("--max-kb", type=int, default=40, help="warn when always-loaded instructions exceed this many KB")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--surface", action="store_true", help="only the instruction-surface report (exit 1 when it finds anything)")
    ap.add_argument("--max-lines", type=int, default=LINE_CAP, help="line target per instruction file for --surface")
    a = ap.parse_args()
    if a.surface:
        r = surface(os.path.abspath(a.home), os.path.abspath(a.project) if a.project else None, a.max_kb, a.max_lines)
        if a.json:
            print(json.dumps(r, indent=1))
        else:
            sf = r["surface"]
            print(f"surface: {sf['bytes']} bytes always loaded, longest CLAUDE.md {sf['core_lines']} lines")
            for k in ("rules_over_cap", "paths_rules", "duplicates", "dead_refs", "generated_drift", "hidden_skills", "not_checked"):
                print(f"  {k}: {len(sf[k])}")
                for x in sf[k]:
                    print(f"    {x if isinstance(x, str) else json.dumps(x)}")
            print("Report only: nothing was changed.")
        return r["exit"]
    F = audit(os.path.abspath(a.home), os.path.abspath(a.project) if a.project else None, a.max_kb)
    if a.json:
        print(json.dumps(F, indent=1))
        return 0
    print("| Severity | File | Finding | Fix |\n|---|---|---|---|")
    for f in F:
        print(f"| {f['severity']} | {f['file']} | {f['finding']} | {f['fix']} |")
    counts = {s: sum(1 for f in F if f["severity"] == s) for s in SEV}
    print("\n" + " · ".join(f"{s} {n}" for s, n in counts.items() if n) + "\nReport only: nothing was changed.")
    return 1 if counts["CRITICAL"] or counts["HIGH"] else 0


if __name__ == "__main__":
    sys.exit(main())
