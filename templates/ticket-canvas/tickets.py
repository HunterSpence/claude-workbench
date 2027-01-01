"""Drafts, checks, preview, commit and audit. Standard library only: no MCP and no HTTP in here.

A draft is a dict: ref, issue_type, summary, and optionally key (an existing ticket to edit), need, criteria, not_included,
sources [{quote, where}], fields {field id: value}, and parent (the ref of another draft, or an issue key)."""
import difflib
import hashlib
import json
import re
import secrets
import sqlite3
import time
import unicodedata

from fake_jira import JiraError

MAX_BATCH = 50              # Jira's own limit for one bulk create; a person cannot review more in one go anyway
MAX_SUMMARY = 255
LONG_TICKET = 200           # words; a warning, not an error
PREVIEW_SECONDS = 30 * 60
FORM_LIMIT = 4000           # characters Claude shows of a form's message; it can cut the rest
REF = re.compile(r"[A-Za-z][A-Za-z0-9_.]{0,19}")      # no hyphen, so a ref can never look like an issue key
TBC = re.compile(r"\[TBC\b", re.I)


class Refused(Exception):
    """A request that is not carried out. The text is safe to show to the model and the user."""


# ---- text and ADF -----------------------------------------------------------------------------------------------
def _text(s):
    return {"type": "text", "text": s}


def _para(s):
    return {"type": "paragraph", "content": [_text(s)] if s else []}      # ADF refuses an empty text node


def _list(kind, items):
    return {"type": kind, "content": [{"type": "listItem", "content": [_para(i)]} for i in items]}


def _heading(s):
    return {"type": "heading", "attrs": {"level": 3}, "content": [_text(s)]}


def to_adf(draft):
    """The ticket body as Atlassian Document Format. Everything goes in as plain text: no markup from a draft is parsed."""
    out = [_para(draft["need"])] if draft.get("need") else []
    for title, kind, items in (
            ("Done when", "orderedList", draft.get("criteria")),
            ("Not included", "bulletList", draft.get("not_included")),
            ("Source", "bulletList", [f'"{s["quote"]}" ({s["where"]})' for s in draft.get("sources") or []])):
        if items:
            out += [_heading(title), _list(kind, items)]
    return {"type": "doc", "version": 1, "content": out}


def adf_text(node):
    """Readable text of an ADF document, one line per block. Unknown nodes are named, never dropped silently."""
    lines = []

    def inline(n):
        if n["type"] == "text":
            links = [m["attrs"]["href"] for m in n.get("marks") or [] if m["type"] == "link"]
            return n["text"] + "".join(f" (link: {h})" for h in links)
        if n["type"] == "hardBreak":
            return "\n"
        return (n.get("attrs") or {}).get("text") or f"[{n['type']}]"

    def walk(n, mark=""):
        kind, content = n["type"], n.get("content") or []
        if kind in ("paragraph", "heading", "codeBlock"):
            lines.append(mark + "".join(map(inline, content)))
        elif kind in ("bulletList", "orderedList"):
            for i, item in enumerate(content, 1):
                for j, child in enumerate(item.get("content") or []):
                    walk(child, (f"{i}. " if kind == "orderedList" else "- ") if j == 0 else "  ")
        elif content:
            for c in content:
                walk(c, mark)
        else:
            lines.append(mark + f"[{kind}]")
    if node:
        walk(node)
    return "\n".join(lines)


def words(draft):
    return len(" ".join([draft["summary"], adf_text(to_adf(draft))]).split())


PLAIN = {"doc", "paragraph", "heading", "text", "bulletList", "orderedList", "listItem"}


def rich_parts(node):
    """Names of the formatting and blocks that plain text cannot carry: they are gone after this server replaces the text."""
    found = {m["type"] for m in node.get("marks") or []} | ({node["type"]} - PLAIN)
    return found.union(*map(rich_parts, node.get("content") or []))


def visible(s):
    """The text with everything a reader cannot see written out: control characters, odd line breaks, direction marks."""
    return "".join(f"\\u{ord(c):04x}" if c not in "\n\t" and unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp", "Cs", "Co") else c
                   for c in s)


def one_line(s):
    """One quoted line. A quote or a line break inside is escaped, so a value cannot look like the next line of the list."""
    return visible(json.dumps(s, ensure_ascii=False))


def is_key(project, s):
    return re.fullmatch(re.escape(project) + r"-[1-9]\d*", s, re.ASCII) is not None


# ---- checks -----------------------------------------------------------------------------------------------------
def _norm(s):
    return " ".join(s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').casefold().split())


def field_value_error(value, field):
    kind, allowed = field["type"], field["allowed"]
    if value is None:
        return "has no value: leave the field out"
    if allowed and value not in allowed:
        return f"must be one of {', '.join(allowed)}"
    if kind == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
        return "must be a number"
    if kind == "labels" and not (isinstance(value, list) and all(isinstance(v, str) and v and " " not in v for v in value)):
        return "must be a list of labels without spaces"
    return None


def validate(jira, project, drafts, source_text=""):
    """{errors: [{ref, field, message}], warnings: [...]}. An error blocks the preview; a warning is for the reader."""
    errors, warnings = [], []

    def err(ref, field, message):
        errors.append({"ref": ref, "field": field, "message": message})

    def warn(ref, field, message):
        warnings.append({"ref": ref, "field": field, "message": message})

    types = jira.create_meta(project)
    if not drafts:
        err("", "drafts", "no drafts")
    if len(drafts) > MAX_BATCH:
        err("", "drafts", f"{len(drafts)} drafts; at most {MAX_BATCH} in one batch")
    by_ref, keys = {}, set()
    for d in drafts:
        if not REF.fullmatch(d["ref"]):
            err(d["ref"], "ref", "a letter, then up to 19 letters, digits, '_' or '.'; no hyphen, so that it cannot look like an issue key")
        if d["ref"] in by_ref:
            err(d["ref"], "ref", "used twice")
        if d.get("key") and d["key"] in keys:
            err(d["ref"], "key", f"{d['key']} is in this batch twice")
        keys.add(d.get("key"))
        by_ref[d["ref"]] = d
    source = _norm(source_text)
    for d in drafts:
        ref, summary, given = d["ref"], d["summary"], d.get("fields") or {}
        if d["issue_type"] not in types:
            err(ref, "issue_type", f"{d['issue_type']} is not in {project}; it has {', '.join(types)}")
            continue
        if not summary.strip() or len(summary.splitlines()) != 1 or len(summary) > MAX_SUMMARY:
            err(ref, "summary", f"must be one line of 1 to {MAX_SUMMARY} characters")
        fields = types[d["issue_type"]]["fields"]
        for fid, value in given.items():
            if fid in ("summary", "description", "parent"):
                err(ref, fid, "comes from the draft, not from fields")
            elif fid not in fields:
                err(ref, fid, f"not a field of {d['issue_type']} in {project}")
            elif message := field_value_error(value, fields[fid]):
                err(ref, fid, f"{fields[fid]['name']} {message}")
        if not d.get("key"):
            for fid, f in fields.items():
                if f["required"] and fid != "summary" and fid not in given:
                    err(ref, fid, f"{f['name']} is required" + (f": {', '.join(f['allowed'])}" if f["allowed"] else ""))
        _check_parent(jira, project, d, by_ref, types, err)
        if d.get("key"):
            _check_existing(jira, project, d, err)
        elif same := jira.find_by_summary(project, summary):
            warn(ref, "summary", f"the same summary exists: {', '.join(same)}")
        body = adf_text(to_adf(d))
        if d["issue_type"] != "Epic" and not d.get("criteria"):
            warn(ref, "criteria", "no acceptance criteria")
        if TBC.search(summary + body):
            warn(ref, "description", "still has a [TBC]")
        if words(d) > LONG_TICKET:
            warn(ref, "description", f"{words(d)} words; people stop reading long tickets")
        if not d.get("sources"):
            warn(ref, "sources", "no source: nothing shows where this came from")
        for s in d.get("sources") or []:
            if source and _norm(s["quote"]) not in source:
                err(ref, "sources", f"the quote is not in the source text: {s['quote'][:80]}")
    return {"errors": errors, "warnings": warnings}


def _check_parent(jira, project, d, by_ref, types, err):
    parent = d.get("parent")
    if not parent:
        return
    if parent in by_ref:
        parent_type = by_ref[parent]["issue_type"]
    else:
        if not is_key(project, parent):
            return err(d["ref"], "parent", f"{parent} is neither a ref in this batch nor a key in {project}")
        try:
            parent_type = jira.get_issue(parent)["type"]
        except JiraError as e:
            return err(d["ref"], "parent", str(e))
    if parent_type in types and types[parent_type]["level"] <= types[d["issue_type"]]["level"]:
        err(d["ref"], "parent", f"a {parent_type} cannot be the parent of a {d['issue_type']}")


def _check_existing(jira, project, d, err):
    if not is_key(project, d["key"]):
        return err(d["ref"], "key", f"{d['key']} is not an issue key in {project}")
    try:
        existing = jira.get_issue(d["key"])
    except JiraError as e:
        return err(d["ref"], "key", str(e))
    if existing["key"] != d["key"]:                         # Jira answers under the old key after a move
        return err(d["ref"], "key", f"{d['key']} is now {existing['key']}")
    if existing["type"] != d["issue_type"]:
        err(d["ref"], "issue_type", f"{d['key']} is a {existing['type']}; the type cannot change here")


# ---- preview, commit, audit -------------------------------------------------------------------------------------
class Desk:
    """Previews and commits, kept in SQLite so that they survive a restart and a second server process."""

    def __init__(self, jira, projects, path=":memory:", clock=time.time):
        self.jira, self.projects, self.clock = jira, frozenset(projects), clock
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS preview(id TEXT PRIMARY KEY, user TEXT, project TEXT, plan TEXT, token TEXT, made REAL);
          CREATE TABLE IF NOT EXISTS batch(preview TEXT PRIMARY KEY, user TEXT, key TEXT, confirmed_by TEXT, UNIQUE(user, key));
          CREATE TABLE IF NOT EXISTS result(preview TEXT, ref TEXT, status TEXT, issue TEXT, message TEXT, PRIMARY KEY(preview, ref));
          CREATE TABLE IF NOT EXISTS audit(at REAL, user TEXT, action TEXT, preview TEXT, detail TEXT);""")

    def allow(self, project):
        if project not in self.projects:
            raise Refused(f"project {project} is not on this server's list: {', '.join(sorted(self.projects))}")

    def schema(self, project):
        self.allow(project)
        return {t: {"fields": m["fields"]} for t, m in self.jira.create_meta(project).items()}

    def validate(self, project, drafts, source_text=""):
        self.allow(project)
        return validate(self.jira, project, drafts, source_text)

    def preview(self, user, project, drafts, source_text=""):
        """(public preview, confirm token). The token goes to the canvas only, never into text the model reads."""
        found = self.validate(project, drafts, source_text)
        if found["errors"]:
            raise Refused("fix these first: " + "; ".join(f"{e['ref']} {e['field']}: {e['message']}" for e in found["errors"]))
        types, by_ref = self.jira.create_meta(project), {d["ref"]: d for d in drafts}
        items = []
        for d in sorted(drafts, key=lambda d: -types[d["issue_type"]]["level"]):            # parents first
            old = self.jira.get_issue(d["key"]) if d.get("key") else None
            body, parent = to_adf(d), d.get("parent")
            wanted = {"summary": (d["summary"], d["summary"])}                               # field: (value, how it reads)
            if body["content"] or not old:                                                  # an edit without a body keeps the old one
                wanted["description"] = (body, adf_text(body))
            wanted.update({fid: (v, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for fid, v in (d.get("fields") or {}).items()})
            if parent in by_ref and not by_ref[parent].get("key"):
                wanted["parent"] = ({"ref": parent}, f"new ticket {parent}")
            elif parent:
                key = by_ref[parent]["key"] if parent in by_ref else parent
                wanted["parent"] = (key, key)
            changes = []            # the one list that is shown AND written: _write reads nothing else
            for fid, (value, reads) in wanted.items():
                before = old["fields"].get(fid) if old else None
                if before != value:
                    name = types[d["issue_type"]]["fields"][fid]["name"]
                    changes.append({"id": fid, "value": value, "field": f"{name} ({fid})" if fid.startswith("customfield_") else name,
                                    "before": visible(_reads(before)), "after": visible(reads)})
            items.append({"ref": d["ref"], "key": d.get("key"), "issue_type": d["issue_type"], "version": old["version"] if old else None,
                          "changes": changes, "warnings": [w["message"] for w in found["warnings"] if w["ref"] == d["ref"]]})
        pid, token = secrets.token_hex(8), secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO preview VALUES(?,?,?,?,?,?)", (pid, user, project, json.dumps(items), _hash(token), self.clock()))
        self._log(user, "preview", pid, f"{len(items)} tickets in {project}")
        public = [{"ref": i["ref"], "key": i["key"], "issue_type": i["issue_type"], "warnings": i["warnings"],
                   "changes": [{k: c[k] for k in ("field", "before", "after")} for c in i["changes"]]} for i in items]
        return {"preview_id": pid, "project": project, "expires_in_minutes": PREVIEW_SECONDS // 60, "tickets": public}, token

    def load(self, user, pid):
        row = self.db.execute("SELECT project, plan, token, made FROM preview WHERE id=? AND user=?", (pid, user)).fetchone()
        if not row:
            raise Refused("no such preview for you; call preview_diff first")
        return {"project": row[0], "items": json.loads(row[1]), "token": row[2], "made": row[3]}

    def token_ok(self, user, pid, token):
        return bool(token) and secrets.compare_digest(self.load(user, pid)["token"], _hash(token))

    def question(self, user, pid):
        """What a person is asked: the whole stored plan, or a refusal. Never a shortened one, and never the model's words."""
        p = self.load(user, pid)
        lines = [f"Write these {len(p['items'])} ticket(s) to {p['project']}?"]
        for n, i in enumerate(p["items"], 1):
            lines.append(f"{n}. " + (f"Change {i['key']}" if i["key"] else f"New {i['issue_type']} {i['ref']}") + ("" if i["changes"] else ": no change"))
            for c in i["changes"]:
                lines.append(f"- {c['field']}: " + (f"{one_line(c['before'])} becomes " if i["key"] else "") + one_line(c["after"]))
        text = "\n".join(lines)
        if len(text) > FORM_LIMIT:
            raise Refused(f"this plan is {len(text)} characters and a form shows {FORM_LIMIT}, so a person could not see all of it. "
                          "Preview fewer tickets at a time, or confirm in the canvas. Nothing was written")
        return text

    def finished(self, user, pid, key):
        """The earlier answer when this exact commit already ran, else None. Refuses a key or a preview used otherwise."""
        rows = self.db.execute("SELECT preview, key FROM batch WHERE (user=? AND key=?) OR preview=?", (user, key, pid)).fetchall()
        if not rows:
            return None
        if rows != [(pid, key)]:
            raise Refused("this preview or this idempotency key was already used for another commit; make a new preview")
        return self._report(pid)

    def commit(self, user, pid, key, confirmed_by):
        """Write the stored plan. `confirmed_by` says how a person agreed; without it nothing is written."""
        if not re.fullmatch(r"[\w.:-]{8,100}", key or ""):
            raise Refused("idempotency_key: 8 to 100 letters, digits, '.', ':', '_' or '-'")
        p = self.load(user, pid)
        if done := self.finished(user, pid, key):
            return done
        if not confirmed_by:
            raise Refused("a person has not confirmed this preview, so nothing was written; confirm it in the canvas, or in a client that can show a question")
        if self.clock() - p["made"] > PREVIEW_SECONDS:
            raise Refused("the preview is too old; make a new one so that you approve what is true now")
        self.allow(p["project"])
        moved = [i["key"] for i in p["items"] if i["key"] and self.jira.get_issue(i["key"])["version"] != i["version"]]
        if moved:
            raise Refused(f"{', '.join(moved)} changed in Jira after the preview, so nothing was written; make a new preview")
        try:            # the primary key is the lock: a second process that commits the same preview fails here
            self.db.execute("INSERT INTO batch VALUES(?,?,?,?)", (pid, user, key, confirmed_by))
        except sqlite3.IntegrityError:
            return self.finished(user, pid, key)
        self.db.executemany("INSERT INTO result VALUES(?,?,'not tried',NULL,'')", [(pid, i["ref"]) for i in p["items"]])
        self._log(user, "confirmed", pid, confirmed_by)
        made = {}
        for i in p["items"]:
            status, issue, message = self._write(user, p["project"], i, made, pid)
            self._result(pid, i["ref"], status, issue, message)
            self._log(user, status, pid, " ".join(x for x in (i["ref"], issue, message) if x))
            if status in ("created", "changed", "unchanged"):
                made[i["ref"]] = issue
        return self._report(pid)

    def _write(self, user, project, i, made, pid):
        fields = {c["id"]: c["value"] for c in i["changes"]}
        if isinstance(fields.get("parent"), dict):
            ref = fields["parent"]["ref"]
            if ref not in made:
                return "skipped", None, f"its parent {ref} was not written"
            fields["parent"] = made[ref]
        if i["key"] and not fields:
            return "unchanged", i["key"], ""
        # "unknown" is stored before the call. If the process dies inside it, the ticket stays unknown and is never sent twice.
        self._result(pid, i["ref"], "unknown", i["key"], "started, no answer seen: look in Jira before you try again")
        try:
            if not i["key"]:
                return "created", self.jira.create_issue(user, project, i["issue_type"], fields), ""
            if self.jira.get_issue(i["key"])["version"] != i["version"]:
                return "conflict", i["key"], "changed in Jira after the preview; make a new preview"
            self.jira.edit_issue(user, i["key"], fields)
            return "changed", i["key"], ""
        except JiraError as e:          # Jira said no: nothing was written. Any other exception leaves "unknown" in place
            return "failed", i["key"], str(e)

    def audit(self, user, limit=50):
        rows = self.db.execute("SELECT at, action, preview, detail FROM audit WHERE user=? ORDER BY rowid DESC LIMIT ?",
                               (user, max(1, min(limit, 200))))
        return [dict(zip(("at", "action", "preview_id", "detail"), r)) for r in rows]

    def _result(self, pid, ref, status, issue, message):
        self.db.execute("UPDATE result SET status=?, issue=?, message=? WHERE preview=? AND ref=?", (status, issue, message, pid, ref))

    def _report(self, pid):
        rows = self.db.execute("SELECT ref, status, issue, message FROM result WHERE preview=? ORDER BY rowid", (pid,)).fetchall()
        return {"preview_id": pid, "tickets": [dict(zip(("ref", "status", "key", "message"), r)) for r in rows]}

    def _log(self, user, action, pid, detail):
        self.db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (self.clock(), user, action, pid, detail))


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _reads(value):
    """How a value from Jira reads in a preview."""
    if value is None:
        return ""
    if isinstance(value, dict) and value.get("type") == "doc":
        lost = sorted(rich_parts(value) - {"tableRow", "tableCell", "tableHeader"})
        return adf_text(value) + (f"\n(formatting that will be lost: {', '.join(lost)})" if lost else "")
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def diff_text(preview):
    """The preview for a client that shows text only."""
    out = [f"Preview {preview['preview_id']} for {preview['project']}, valid {preview['expires_in_minutes']} minutes. Nothing is written yet."]
    for t in preview["tickets"]:
        out.append(f"\n{t['ref']}: " + (f"change {t['key']}" if t["key"] else f"new {t['issue_type']}"))
        for c in t["changes"]:
            if t["key"]:
                lines = difflib.ndiff(c["before"].splitlines(), c["after"].splitlines())
                out += [f"  {c['field']}:"] + ["    " + x for x in lines if not x.startswith("?")]
            else:
                out.append(f"  {c['field']}: " + c["after"].replace("\n", "\n    "))
        out += [f"  Check: {w}" for w in t["warnings"]] + ([] if t["changes"] else ["  no change"])
    return "\n".join(out)
