#!/usr/bin/env python3
"""build_catalog.py: the list of everything in this repository, built from the files themselves.

  py -3 tools/build_catalog.py            write CATALOG.md, catalog.json and the lists inside docs/*/README.md
  py -3 tools/build_catalog.py --check    write nothing; exit 1 when a written file is stale, a kind has no piece, an
                                          article's front matter is wrong, or a listed path does not exist

One piece = one thing a reader can take on its own: an article, a test page, a guide, a skill, an agent, a hook, a tool,
a rule file, a template, a fix. A new file shows up by itself; nothing is listed by hand. The topic of an article is in
its front matter. Every other piece gets the topic of the article whose `take:` list names it, else the topic in TOPIC_OF.

SHA-256 values are of the bytes git stores, which are the bytes raw.githubusercontent.com serves (text with LF line ends).
Token figures are estimates (characters / 4) of what a piece costs in every session once it is installed.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_suites import listed  # noqa: E402
from scrub_scan import git_files  # noqa: E402
from test_docs import LISTING_ENTRY, always_loaded, front_field  # noqa: E402

KIT = HERE.parent
TOPICS = {  # order = order in CATALOG.md
    "models": "Models, effort and routing", "tokens": "Tokens and cost", "search": "Search: notes, documents, graphs",
    "memory": "Memory, saves and compaction", "quality": "Quality: building, reviewing, testing", "speed": "Speed",
    "machine": "The machine: Windows, shell, setup, policy", "output": "Output: documents, decks, PDF, UI",
    "product": "Product work: tickets, Claude on the web, business skills", "repo": "This repository, and Claude with GPT"}
AGENTS_FOR = {"claude-code", "codex", "claude-web", "chatgpt"}
KINDS = {"article": "Articles", "evidence": "Test results", "skill": "Skills", "agent": "Agents", "hook": "Hooks",
         "tool": "Tools", "rule": "Rules", "style": "Output styles", "template": "Templates", "fix": "Fixes",
         "file": "Single files", "guide": "Task guides", "doc": "Reference pages"}
REQUIRED = [k for k in KINDS if k not in ("style", "fix", "file")]
# Topic of a piece no article claims, by its name. A name missing here is listed under "repo".
TOPIC_OF = {name: topic for topic, names in {
    "models": """blue-verify breadth flagship green-team implementer ops-runner red-team researcher scout searcher security-auditor
        sonnet-max spawn model-policy model-profiles model-routing models routing-method haiku-5-5 model-sweep research
        09 49""",
    "tokens": "lane-cost page-reader multi-edit token-diet token-split read_flood skill-bench brief batch-review 11",
    "search": """find ctx-agent-history-search code-graph retrieval-eval knowledge-providers internal-assistant-templates
        27 28 29 30 31 32 41 54 56 58 capture ingest""",
    "memory": "save handoff memory-protocol session_start precompact checkpoint 10",
    "quality": """cascade mission ratchet ponytail ponytail_auto repo-fix repo-review plugin-factory plugin-review skill-scan
        mcp-builder app-navigator github finish_check bug_hint error-mine rules-quiz skill-probe git-credscan
        verification test-validity judgment working-style git rules-card AUTHORING plugins-playbook plugin-review
        mcp-servers api-bridges 14 15 16 17 18 19 21 22 23 24 26 42 43 48 51 github-actions""",
    "speed": "speed-audit rust-port",
    "machine": """setup pc-checkup vdi-drive cleanup setup-audit laptop-audit infrastructure mcp-heal mcp-healer mcp-nowin memcap
        corporate-environment corporate-setup env-and-shell browser admin-asks SETUP-RUNBOOK
        runbooks troubleshooting known-limits headless-and-scheduling windows-token-leak config_change_log cred_check settings mcp
        redact-settings hidden-desktop reap-browsers screen-control usage_brake instructions_loaded auto_invoke tool-routing
        01 02 03 04 05 06 07 08 12 13 39 44 45 53 55""",
    "output": """office-docx office-pptx office-render office-xlsx pdf-report diagram brand-spec ui-build branded-deck
        46 47 52 57 36 37""",
    "product": """business-catalog web-packager excel-analyst meeting-to-actions
        status-report write-jira-tickets improve-jira-ticket
        find-duplicate-tickets clean-up-backlog ticket-canvas test-cases-from-requirements work-workflows 25 33 34 35""",
    "repo": "kit-update HOW-WE-WORK CLAUDE fetch-upstream USER codex-agents",
}.items() for name in names.split()}
OLD_NAME = "Old name, kept for one release"      # in the description of a stub left where a skill was
START, END = "<!-- list:start (written by tools/build_catalog.py) -->", "<!-- list:end -->"
HOWTO_GROUPS = {
    "Setup and environment": "01 02 03 04 05 06 07 44 55",
    "Working with Claude Code": "08 09 10 11 12 13 14 43 49 51 53",
    "Code and GitHub": "15 16 17 18 19 42 48", "Web, UI and diagrams": "45 46 47",
    "Plugins and MCP": "21 22 23 24 25 26", "Knowledge": "27 28 29 30 31 32 41 54 56 58",
    "Business deliverables": "33 34 35 36 57", "Labels, policy blocks and hidden text": "37 39 52"}


# ---- reading files --------------------------------------------------------------------------------------------------
def files_of(root):
    """Repository files as posix paths: what git tracks or would add, else a walk (an unpacked zip has no .git)."""
    root = Path(root)
    found = git_files(root) if (root / ".git").exists() else None
    rels = [p.relative_to(root).as_posix() for p in found] if found is not None else listed(root)
    return sorted(r for r in rels if r and (root / r).is_file())


def sha256(path):
    """SHA-256 of the file as git stores it: LF line ends for text, untouched for binary (a NUL byte in the first 8000)."""
    b = Path(path).read_bytes()
    return hashlib.sha256(b if b"\0" in b[:8000] else b.replace(b"\r\n", b"\n")).hexdigest()


def front_list(text, key):
    """A front matter value as a list: `[a, b]`, a block of `- item` lines, or one plain value."""
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    lines = m.group(1).splitlines() if m else []
    for i, line in enumerate(lines):
        if line.startswith(key + ":"):
            v = line[len(key) + 1:].strip()
            if not v:
                block = []
                for x in lines[i + 1:]:
                    if not re.match(r"\s*- ", x):
                        break
                    block.append(x)
                items = [re.sub(r"^\s*- ", "", x) for x in block]
            else:
                items = v[1:-1].split(",") if v[:1] == "[" else [v]
            return [x.split(" #")[0].strip().strip("\"'") for x in items if x.strip()]
    return []


def short(text, limit=230):
    """The first sentences of a text that fit the limit, safe inside a table cell."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", " ".join(text.split())).replace("{{WORKBENCH_HOME}}/kit/", "")
    if len(text) > limit:
        cut = max(text.rfind(". ", 0, limit) + 1, text.rfind("; ", 0, limit))
        text = text[:cut] if cut > 60 else text[:limit].rsplit(" ", 1)[0] + " ..."
    return text.replace("|", "\\|").strip()


def body(text):
    return re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", text, flags=re.S)


def title_of(text):
    m = re.search(r"^# (.+)$", body(text), re.M)
    return m.group(1).strip() if m else ""


def first_paragraph(text, heading=None):
    """The first paragraph of the text, or of the section whose heading matches; a list or table there gives its first line."""
    text = body(text)
    if heading:
        m = re.search(rf"^#+ .*(?:{heading}).*$", text, re.M | re.I)
        if not m:
            return ""
        text = text[m.end():]
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if heading and b.startswith("#"):
            return ""
        b = re.sub(r"\A(?:#+ .*(?:\n|\Z))+", "", b).strip()
        if not b or b.startswith(("<!--", "|", "```", "@")):
            continue
        if b.startswith(("- ", "* ", "1. ")):
            b = re.split(r"\n(?=\s*(?:[-*]|\d+\.) )", b)[0]
            b = re.sub(r"^(?:[-*]|\d+\.) ", "", b)
        return re.sub(r"\*\*|`", "", " ".join(b.split()))
    return ""


def split_description(desc):
    """('what it does', 'when to use it') of a skill or agent description."""
    m = re.search(r"(?:^|(?<=[.;:] ))(?:ALWAYS )?(?:Use |Load |Read |Run only |Not for |NOT for |OPT-IN)", desc)
    if m and m.start() > 0:
        return desc[:m.start()].strip(), desc[m.start():].strip()
    return desc, ""


def docstring(text):
    """The first paragraph of a script's docstring, without a leading `name.py:`."""
    m = re.search(r'"""(.*?)(?:"""|\n\s*\n)', text, re.S)
    return re.sub(r"^[\w-]+\.py:\s*", "", m[1].strip()) if m else ""


def tokens(chars):
    return (chars + 3) // 4


# ---- pieces ---------------------------------------------------------------------------------------------------------
class Builder:
    def __init__(self, root):
        self.root = Path(root)
        self.files = files_of(root)
        self.fileset = set(self.files)
        self.problems, self.pieces, self.old_names = [], [], {}
        self.version = re.search(r'^VERSION = "([^"]+)"', self.read("bootstrap/install.py"), re.M).group(1)

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def under(self, folder):
        return [f for f in self.files if f.startswith(folder.rstrip("/") + "/")]

    def match(self, pattern):
        """[(path, match)] of the files whose path fully matches the regex. Files in a `templates` folder are not pieces."""
        return [(f, m) for f in self.files if (m := re.fullmatch(pattern, f))]

    def exists(self, rel):
        return rel in self.fileset or bool(self.under(rel))

    def add(self, kind, name, paths, title, what, when="", cost=0, applies=(), topic=None, evidence=None, status="current",
            **more):
        piece = {"id": f"{kind}/{name}", "kind": kind, "topic": topic, "title": title, "what": short(what),
                 "when": short(when, 170), "status": status, "version": self.version, "applies_to": list(applies),
                 "always_loaded_tokens": cost, "evidence": evidence, **more, "main": paths[0], "paths": sorted(set(paths))}
        if not piece["what"]:
            self.problems.append(f"{piece['id']}: no description could be read")
        if piece["id"] in {p["id"] for p in self.pieces}:
            self.problems.append(f"{piece['id']}: two pieces share this id")
        self.pieces.append(piece)

    def articles(self):
        for f, m in self.match(r"docs/knowledge/([^/]+)\.md"):
            if m[1] == "README":
                continue
            t = self.read(f)
            fields = {k: front_field(t, k) for k in ("title", "topic", "summary", "status", "tested")}
            bad = lambda why: self.problems.append(f"{f}: {why}")  # noqa: E731
            if not front_field(t, "when"):
                bad("front matter has no when: one sentence, for whom or in which case this is worth reading")
            for k, v in fields.items():
                if not v:
                    bad(f"front matter has no {k}")
            if fields["topic"] not in TOPICS:
                bad(f"topic {fields['topic']!r} is not one of {', '.join(TOPICS)}")
            if not re.fullmatch(r"20\d\d-\d\d(-\d\d)?", fields["tested"]):
                bad("tested must be a date (YYYY-MM-DD)")
            applies, evidence, take = (front_list(t, k) for k in ("applies_to", "evidence", "take"))
            if not applies or set(applies) - AGENTS_FOR:
                bad(f"applies_to must be some of {', '.join(sorted(AGENTS_FOR))}")
            if not evidence:
                bad("front matter has no evidence")
            for p in evidence + take:
                if not re.match(r"https://|none\b", p) and not self.exists(p.split("#")[0].rstrip("/")):
                    bad(f"names a path that does not exist: {p}")
            self.add("article", m[1], [f], fields["title"], fields["summary"], front_field(t, "when"),
                     applies=applies, topic=fields["topic"] if fields["topic"] in TOPICS else "repo",
                     evidence=next((e for e in evidence if not e.startswith("none")), None), status=fields["status"],
                     tested=fields["tested"], take=[p.rstrip("/") for p in take if not p.startswith("none")])

    def evidence(self):
        for f, m in self.match(r"docs/evidence/([^/]+)\.md"):
            if m[1] != "README":
                t = self.read(f)
                data = [d for d in self.under("docs/evidence/data") if d in t or d.removeprefix("docs/evidence/") in t]
                self.add("evidence", m[1], [f, *data], title_of(t) or front_field(t, "title"),
                         front_field(t, "summary") or first_paragraph(t), status=front_field(t, "status") or "current",
                         topic=front_field(t, "topic") if front_field(t, "topic") in TOPICS else None)

    def skills(self):
        for f, m in self.match(r"((?:plugins/([^/]+)|extras)/skills/([^/]+))/SKILL\.md"):
            t = self.read(f)
            desc, when = front_field(t, "description"), front_field(t, "when_to_use")
            if OLD_NAME in desc:                        # a stub that only says where the skill went
                self.old_names[m[3]] = desc.split(".")[0]
                continue
            what, use = split_description(desc)
            user_only = front_field(t, "disable-model-invocation").lower() == "true"
            plugin = m[2]
            full = f"{plugin}:{m[3]}" if plugin else m[3]
            cost = 0 if user_only else tokens(len(full) + LISTING_ENTRY + len(desc) + (len(when) + 1 if when else 0))
            own, needs = [f, *self.under(m[1])], set()
            for g in own:
                if g.endswith((".md", ".py", ".mjs", ".json")) and "/tests/" not in g:
                    needs |= self.references(self.read(g), m[1], f"plugins/{plugin}" if plugin else None)
            applies = ["claude-code", "codex"]
            if plugin == "workbench-biz":
                applies += ["claude-web", "chatgpt"]
            self.add("skill", m[3], own, m[3], what, use or when, cost, applies,
                     needs=sorted(n for n in needs if not n.startswith(m[1] + "/") and n != m[1]),
                     started_by="you only" if user_only else "you or the model")

    def references(self, text, folder, plugin):
        """Kit files outside `folder` that a skill's own text names: taking the skill alone would leave them behind."""
        out = set()
        for base, rel in re.findall(r"(\$\{CLAUDE_PLUGIN_ROOT\}|\$\{CLAUDE_SKILL_DIR\}/\.\.|<KIT>)[/\\]([\w./\\-]+)", text):
            rel = rel.replace("\\", "/").rstrip("./")
            start = {"<": "", "$": f"{plugin}/skills/" if base.endswith("..") else f"{plugin}/"}[base[0]]
            if (plugin or base[0] == "<") and rel and self.exists(start + rel):
                out.add(start + rel)
        return out

    def agents(self):
        for f, m in self.match(r"plugins/([^/]+)/agents/([^/]+)\.md"):
            t = self.read(f)
            desc = front_field(t, "description")
            what, use = split_description(desc)
            toml = f"extras/codex/agents/{m[2]}.toml"
            paths = [f] + ([toml] if toml in self.fileset else [])
            if "<!-- ponytail:" in t:                   # MIT: the notice travels with every copy, also a single download
                for lic in [f"{p.rsplit('/', 1)[0]}/ponytail-LICENSE.txt" for p in paths]:
                    if lic not in self.fileset:
                        self.problems.append(f"agent/{m[2]}: carries ponytail text but {lic} is missing")
                    else:
                        paths.append(lic)
            self.add("agent", m[2], paths, m[2], what, use,
                     tokens(len(f"{m[1]}:{m[2]}") + LISTING_ENTRY + len(desc)), ["claude-code", "codex"],
                     model=front_field(t, "model"), effort=front_field(t, "effort"))

    def with_imports(self, script):
        """A Python script and the modules beside it that it imports, itself first."""
        folder, seen, todo = script.rsplit("/", 1)[0], [], [script]
        while todo:
            seen.append(todo.pop())
            for i in re.findall(r"^\s*(?:from|import)\s+(\w+)", self.read(seen[-1]), re.M):
                f = f"{folder}/{i}.py"
                if f in self.fileset and f not in seen and f not in todo:
                    todo.append(f)
        text = "".join(map(self.read, seen))        # files they read by name: a vendored helper, an agent file
        return seen + [f for f in (*self.under(f"{folder}/vendor"), *self.under(f"{folder.rsplit('/', 1)[0]}/agents"))
                       if f'"{f.rsplit("/", 1)[1]}"' in text]

    def hooks(self):
        for f, m in self.match(r"(plugins/[^/]+)/hooks/hooks\.json"):
            events = {}
            for event, groups in json.loads(self.read(f))["hooks"].items():
                for h in (h for g in groups for h in g["hooks"]):
                    for s in re.findall(r"scripts/(\w+)\.py", " ".join([h.get("command", ""), *h.get("args", [])])):
                        events.setdefault(s, dict())[event] = 1
            folder = f"{m[1]}/scripts"
            for s, evs in events.items():
                self.add("hook", s, self.with_imports(f"{folder}/{s}.py"), s, docstring(self.read(f"{folder}/{s}.py")),
                         "Runs at " + ", ".join(evs), applies=["claude-code"], needs=[f])
            for g, s in self.match(re.escape(folder) + r"/(\w+)\.py"):
                doc = docstring(self.read(g))
                if "OPT-IN (not in hooks.json" in doc:
                    self.add("hook", s[1], self.with_imports(g), s[1], doc, "Off until you add it to your settings yourself",
                             applies=["claude-code"], needs=[f"{m[1]}/README.md"])

    def tools(self):
        for n in sorted({f.split("/")[1] for f in self.files if re.match(r"tools/[^/]+/", f)}):
            if f"tools/{n}/README.md" not in self.fileset:
                self.problems.append(f"tools/{n}: a tool folder needs a README.md, or nobody finds it")
        for f, m in self.match(r"tools/([^/]+)/README\.md"):
            self.add("tool", m[1], [f, *self.under(f"tools/{m[1]}")], m[1], first_paragraph(self.read(f)),
                     applies=["claude-code", "codex"])

    def rules(self):
        loaded = {p.relative_to(self.root.resolve()).as_posix() for p in always_loaded(self.root)}
        for f, m in self.match(r"instructions/(?:rules/)?([^/]+)\.md"):
            t = self.read(f)
            self.add("rule", m[1], [f], title_of(t), first_paragraph(t) if m[1] != "CLAUDE" else
                     "The core instruction file: who does what, standing orders, and the list of rule files it loads.",
                     "Loaded in every session" if f in loaded else "Read on demand",
                     tokens(len(t)) if f in loaded else 0, ["claude-code", "codex"])
        for f, m in self.match(r"extras/output-styles/([^/]+)\.md"):
            t = self.read(f)
            self.add("style", m[1], [f], front_field(t, "name") or m[1], front_field(t, "description"),
                     "Switch it on with /config; the cost applies only while it is on", tokens(len(body(t))), ["claude-code"])

    def rest(self):
        for f, m in self.match(r"(extras/fixes/([^/]+))/README\.md"):
            t = self.read(f)
            self.add("fix", m[2], [f, *self.under(m[1])], title_of(t), first_paragraph(t), applies=["claude-code", "codex"])
        names = {f.split("/")[1] for f in self.under("templates")}
        for n in sorted(names):
            p = f"templates/{n}"
            readme = p if p.endswith(".md") else f"{p}/README.md"
            own = [readme] if readme == p else [readme, *self.under(p)]
            if readme not in self.fileset:
                self.problems.append(f"{p}: a template folder needs a README.md")
                continue
            t = self.read(readme)
            self.add("template", Path(n).stem, own, title_of(t) or n, "A one-page form: who you are at work, your "
                     "systems and your preferences." if n == "USER.md" else first_paragraph(t), applies=["claude-code", "codex"])
        for f, m in self.match(r"docs/howto/((\d\d)-[^/]+)\.md"):
            t = self.read(f)
            auto = re.search(r"^Automates it: (.+)$", t, re.M)
            self.add("guide", m[1], [f], title_of(t), first_paragraph(t, "When to use") or title_of(t),
                     applies=["claude-code"], automates=auto[1] if auto else "none")
        for f, m in self.match(r"docs/(?:engineering/)?([^/]+)\.md|settings/SETTINGS\.md|mcp/README\.md"):
            t = self.read(f)
            self.add("doc", m[1] or f.split("/")[0], [f], title_of(t), first_paragraph(t), applies=["claude-code", "codex"])

    def single_files(self):
        """What an article tells the reader to take and no other piece holds: a script with the modules it needs, a data file."""
        held = [p for p in self.pieces if p["kind"] != "article"]
        for take in dict.fromkeys(t for p in self.pieces if p["kind"] == "article" for t in p["take"]):
            if any(self.covers(take, p) for p in held) or re.match(r"https://|docs/knowledge/[^/]+\.md$", take):
                continue
            files = [take] if take in self.fileset else self.under(take)
            if not files:
                continue                                         # articles() has already reported it
            main = files[0]
            if main.endswith(".py"):
                files, what = self.with_imports(main), docstring(self.read(main))
            else:
                what = (title_of(self.read(main)) if main.endswith(".md") else "") or f"{'Script' if main.endswith('.ps1') else 'Folder' if main != take else 'Data file'} that goes with the article."
            self.add("file", take, files, take, what, applies=["claude-code", "codex"])

    def build(self):
        self.articles()
        self.evidence()
        self.skills()
        self.agents()
        self.hooks()
        self.tools()
        self.rules()
        self.rest()
        self.single_files()
        arts = [p for p in self.pieces if p["kind"] == "article"]
        for p in self.pieces:
            if p["kind"] != "article":
                owner = next((a for a in arts if any(self.covers(t, {"paths": [p["main"]]}) for t in a["take"])), None) or \
                    next((a for a in arts if any(self.covers(t, p) for t in a["take"])), None)
                proof = next((a for a in arts if a["evidence"] in p["paths"]), None) if p["kind"] == "evidence" else None
                name = p["id"].split("/", 1)[1]
                p["topic"] = p["topic"] or (owner or proof or {}).get("topic") or TOPIC_OF.get(name) or TOPIC_OF.get(name[:2]) or "repo"
                if owner:
                    p["article"], p["evidence"] = owner["main"], owner["evidence"]
            p["files"] = {f: sha256(self.root / f) for f in p.pop("paths")}
            for f in p["files"]:
                if f not in self.fileset:
                    self.problems.append(f"{p['id']}: listed path is missing: {f}")
        for k in REQUIRED:
            if not any(p["kind"] == k for p in self.pieces):
                self.problems.append(f"no piece of kind {k!r} was found")
        order = list(TOPICS)
        self.pieces.sort(key=lambda p: (order.index(p["topic"]), list(KINDS).index(p["kind"]), p["id"]))
        return self.pieces

    @staticmethod
    def covers(take, piece):
        """True when an article's take path is the piece's folder, inside it, or one of its files."""
        return any(f == take or f.startswith(take + "/") for f in piece["paths"] if not f.startswith("extras/codex/"))


# ---- writing --------------------------------------------------------------------------------------------------------
def render_md(b):
    count = {k: sum(p["kind"] == k for p in b.pieces) for k in KINDS}
    out = ["# Catalog", "",
           "<!-- Written by tools/build_catalog.py from the files themselves. Do not edit: change the file, then run it again. -->",
           "", f"Everything in this repository (version {b.version}): "
           + ", ".join(f"{n} {KINDS[k].lower()}" for k, n in count.items() if n) + ". Nothing here installs itself. Read an "
           "article, compare it with what you have, and take one piece or nothing: [UPDATE.md](UPDATE.md) says how.", "",
           "**Always-on cost** is an estimate (characters / 4) of the tokens a piece adds to every session once it is installed. "
           "`0` means it is read or run only when needed. `catalog.json` has the same list with every file and its SHA-256.", "",
           "Topics: " + " · ".join(f"[{t}](#{anchor(t)})" for t in TOPICS.values()), ""]
    for topic, name in TOPICS.items():
        mine = [p for p in b.pieces if p["topic"] == topic]
        out += [f"## {name}", ""]
        for kind, label in KINDS.items():
            rows = [p for p in mine if p["kind"] == kind]
            if not rows:
                continue
            if kind in ("guide", "doc"):
                out += [f"**{label}:** " + " · ".join(f"[{p['title']}]({p['main']})" for p in rows), ""]
                continue
            out += [f"### {label}", "", "| Piece | What it does | When to take it | Evidence | Always-on tokens | Files |",
                    "|---|---|---|---|---|---|"]
            for p in rows:
                ev = p["evidence"]
                proof = "-" if not ev else f"[tests]({ev})" if not ev.startswith("http") else f"[source]({ev})"
                note = "" if p["status"] == "current" else f" ({p['status']})"
                out.append(f"| [{p['title']}]({p['main']}){note} | {p['what']} | {p['when'] or '-'} | {proof} | "
                           f"{p['always_loaded_tokens']} | {len(p['files'])} |")
            out.append("")
    if b.old_names:
        out += ["## Old skill names", "", "Stubs that point to the new place. They go with the next release.", ""]
        out += [f"- `{n}`: {why[0].lower() + why[1:]}" for n, why in sorted(b.old_names.items())]
    return "\n".join(out).rstrip() + "\n"


def anchor(heading):
    """GitHub's anchor for a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def render_json(b):
    head = {"version": b.version, "about": "Every piece of this repository. files = path: SHA-256 of the bytes at the pinned "
            "commit. always_loaded_tokens is an estimate (characters / 4). needs = kit files the piece names but does not hold."}
    rows = ",\n".join("  " + json.dumps(p, ensure_ascii=False) for p in b.pieces)
    return json.dumps(head, ensure_ascii=False)[:-1] + ', "old_names": ' + json.dumps(b.old_names) + ', "pieces": [\n' + rows + "\n]}\n"


def lists(b):
    """{README path: the generated list} for the three docs folders."""
    of = lambda k: [p for p in b.pieces if p["kind"] == k]  # noqa: E731
    name = lambda p: p["main"].rsplit("/", 1)[1]  # noqa: E731
    know, proof = [], []
    for topic, title in TOPICS.items():
        rows = [p for p in of("article") if p["topic"] == topic]
        if rows:
            know += [f"## {title}", ""] + [f"- [{p['title']}]({name(p)}) (tested {p['tested']}): {p['what']}" for p in rows] + [""]
        rows = [p for p in of("evidence") if p["topic"] == topic]
        if rows:
            proof += [f"## {title}", ""] + [f"- [{p['title']}]({name(p)}): {p['what']}" + (
                "" if p["status"] == "current" else f" ({p['status']})") for p in rows] + [""]
    guides, howto = {p["id"].split("/")[1][:2]: p for p in of("guide")}, []
    grouped = {n for v in HOWTO_GROUPS.values() for n in v.split()}
    for title, nums in [*HOWTO_GROUPS.items(), ("More", " ".join(sorted(set(guides) - grouped)))]:
        rows = [guides[n] for n in nums.split() if n in guides]
        if rows:
            howto += [f"## {title}"] + [f"- [{p['id'].split('/')[1][:2]} {p['title']}]({name(p)})" for p in rows] + [""]
    return {f"docs/{d}/README.md": "\n".join(x).rstrip() for d, x in
            (("knowledge", know), ("evidence", proof), ("howto", howto))}


def outputs(root=KIT):
    """({path: wanted text}, builder)"""
    b = Builder(root)
    b.build()
    want = {"CATALOG.md": render_md(b), "catalog.json": render_json(b)}
    for rel, text in lists(b).items():
        have = b.read(rel) if rel in b.fileset else ""
        if have.count(START) != 1 or have.count(END) != 1:
            b.problems.append(f"{rel}: needs one '{START}' line and one '{END}' line")
            continue
        want[rel] = have.split(START)[0] + START + "\n\n" + text + "\n\n" + END + have.split(END)[1]
    return want, b


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(KIT))
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    want, b = outputs(root)
    for rel, text in want.items():
        f = root / rel
        if a.check:
            if not f.is_file() or f.read_bytes().replace(b"\r\n", b"\n") != text.encode("utf-8"):
                b.problems.append(f"{rel} is stale: run py -3 tools/build_catalog.py")
        else:
            f.write_text(text, encoding="utf-8", newline="\n")
    for p in b.problems:
        print("PROBLEM", p)
    print(f"catalog: {len(b.pieces)} pieces, {sum(len(p['files']) for p in b.pieces)} files, {len(b.problems)} problem(s)")
    return 1 if b.problems else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
