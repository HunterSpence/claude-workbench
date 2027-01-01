#!/usr/bin/env python3
"""The check behind `/goal mission: ...`: this script, never the agent, says whether a job is done.

  start NAME < words            save the user's words, make the job folder
  say NAME < words              add a later message from the user
  freeze NAME                   accept done.json (again after any change to it)
  approve NAME                  without MISSION_GUARD: the user has read the check commands and typed the code that `freeze` printed
  check NAME                    run every check; the last line is MISSION OPEN ... or MISSION END ...
  ask NAME                      print the fixed prompt for one fresh reviewer agent
  verdict NAME                  find that agent by its prompt and read its verdict from its own transcript
  park NAME ID guard|confirm|tried NEED [TRY TRY TRY]    only the user can unblock this item
  answer NAME ID WORDS          the user answered it (the message is looked up in the session; the reviewer reads it whole and decides)
  log NAME TEXT                 the board: a plan, finding or decision
  tried NAME TEXT               one real attempt that did not work

NAME is a short slug, or a folder path when the job should live in a folder of its own.

Make it fit this machine with variables, not with edits:
  MISSION_REVIEWER   agent name(s) allowed to judge the result, comma-separated (default blue-verify)
  MISSION_ATTACKER   agent name(s) allowed to attack the list (default red-team)
  MISSION_GUARD      path of your PreToolUse hook script, asked before every check command. A command that a script starts never
                     meets your hooks or permission rules by itself. Not set: nothing runs until the user has
                     read the commands and typed the code for them (`approve`), again after every change to one of them.

Python 3.10+ standard library; the checks run in bash (Git Bash on Windows)."""
import datetime, difflib, glob, hashlib, json, os, re, secrets, subprocess, sys, tempfile, time, traceback

HOME = os.path.expanduser("~").replace("\\", "/")
CONFIG = (os.environ.get("CLAUDE_CONFIG_DIR") or HOME + "/.claude").replace("\\", "/")
GUARD = os.environ.get("MISSION_GUARD")
REVIEWER, ATTACKER = ({n.strip() for n in os.environ.get(v, d).split(",") if n.strip()} for v, d in (("MISSION_REVIEWER", "blue-verify"), ("MISSION_ATTACKER", "red-team")))
# a bare `bash` on Windows can be WSL; the variable is the one Claude Code itself uses
BASH = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH") or ("C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else "bash")
CAPS = {"hours": 24, "helpers": 40, "rounds": 6, "weekly": 90}  # a net for a job gone wrong, not a plan
TOTAL = 480   # seconds for one whole check: the Bash tool kills at 600 and a killed check prints no last line
STUCK = 6
WAIT = 3600   # seconds before an asked reviewer counts as lost
CACHES = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".venv", ".tokensave"}
OWN = {"task.md", "done.json", "run.json", "log.md"}
LIST = "LIST"  # the judge item every job has: does the list itself serve the user's words?
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


class Refused(Exception):
    pass


def read(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        if default is None:
            raise Refused(f"missing file: {p}")
        return default


def save(p, text):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(p + ".tmp", p)


class Job:
    def __init__(self, name):
        self.dir = os.path.abspath(name).replace("\\", "/") if re.search(r"[\\/]", name) else f"{CONFIG}/state/missions/{name}"
        self.name = os.path.basename(self.dir)
        self.ref = self.name if self.dir == f"{CONFIG}/state/missions/{self.name}" else f'"{self.dir}"'  # what to type in the next command
        if not re.fullmatch(r"[\w-]+", self.name):
            raise Refused("NAME: letters, digits, - and _ only")
        self.run = json.loads(read(self.dir + "/run.json", "{}"))

    def file(self, n):
        return f"{self.dir}/{n}"

    def done(self):
        try:
            return json.loads(read(self.file("done.json")))
        except ValueError as e:
            raise Refused(f"done.json is not valid JSON: {e}")

    def outputs(self, d):
        """The deliverables, without this folder's own bookkeeping when the job lives inside them."""
        return [f for f in files_in(d["outputs"]) if not self.owns(f, d)]

    def owns(self, f, d):
        """Inside the job folder, and not named there as an output."""
        inside = [slash(p) for p in d["outputs"] if slash(p).startswith(self.dir + "/")]
        return slash(f).startswith(self.dir + "/") and not any(slash(f) == p or slash(f).startswith(p + "/") for p in inside)

    def scripts(self, d):
        """Everything else in the job folder is a check script, frozen with the list: editing one is editing the list. No folder is left out."""
        mine = OWN | {n + ".tmp" for n in OWN}
        return {f: content([f]) for f in files_in([self.dir], skip=()) if self.owns(f, d) and slash(f)[len(self.dir) + 1:] not in mine}

    def local(self, **new):
        """What was frozen and approved on this machine. Kept outside the job folder: a folder that came with a repository or a
        download can hold any run.json, and must not be able to start commands."""
        path = f"{CONFIG}/state/mission-freezes.json"
        known = json.loads(read(path, "{}"))
        mine = known.get(self.dir, {})
        if new:
            known[self.dir] = mine = {**mine, **new}
            os.makedirs(os.path.dirname(path), exist_ok=True)
            save(path, json.dumps(known, indent=1))
        return mine

    def commands(self, d):
        """Everything a check would run: the commands, where, and the scripts in the job folder that they may call."""
        return digest([[[i.get("id"), i.get("cmd"), i.get("cwd")] for i in d.get("items", []) if i.get("kind") == "cmd"], self.scripts(d)])

    def may_run(self, d):
        return bool(GUARD) or not any(i.get("kind") == "cmd" for i in d["items"]) or self.local().get("approved") == self.commands(d)

    def frozen(self):
        """The accepted list, or a refusal when it is new or was changed."""
        d = self.done()
        if self.local().get("frozen") != digest([digest(d), self.run.get("scripts")]):
            raise Refused("done.json was never frozen on this machine or has changed since: read its commands, then run `freeze`")
        if not self.may_run(d):
            raise Refused("the check commands were not approved by the user: run `freeze`")
        if self.run.get("hash") != digest(d):
            raise Refused("done.json was never frozen or has changed since: run `freeze`")
        if other := moved(self.run["scripts"], self.scripts(d)):
            raise Refused(f"changed in the job folder since the freeze: {', '.join(other)}. A check script: `freeze` again. A result: move it to the outputs")
        return d

    def given(self, kind, item):
        """What the user answered, or what is parked, for exactly this item: a reworded item starts clean."""
        x = self.run.get(kind, {}).get(item["id"])
        return x if x and x["text"] == item["text"] else None

    def store(self):
        now, sid = time.time(), os.environ.get("CLAUDE_CODE_SESSION_ID")
        # active time: a gap over an hour is a pause (usage limit, sleep, closed window), not work
        self.run["active"] = self.run.get("active", 0) + min(now - self.run.get("last_call", now), 3600)
        self.run["last_call"] = now
        if sid and sid not in self.run.setdefault("sessions", []):
            self.run["sessions"].append(sid)
        save(self.file("run.json"), json.dumps(self.run, indent=1, ensure_ascii=False))


def flat(x):
    """One line: text from the list or from an agent must never be able to print a line of its own."""
    return " ".join(str(x).split())


def digest(x):
    return hashlib.sha256((x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:16]


def slash(p):
    return os.path.abspath(p).replace("\\", "/")


def moved(old, new):
    return sorted(os.path.basename(f) for f in {*old, *new} if old.get(f) != new.get(f))


def files_in(paths, skip=CACHES):
    # shortcut: links to other folders are not followed, name the real folder in `outputs`
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = [x for x in dirs if x not in skip]
                out += [os.path.join(root, n) for n in names]
        elif os.path.exists(p):
            out.append(p)
        if len(out) > 20000:
            raise Refused("outputs hold over 20,000 files: name the folder with the result")
    return sorted(set(out))


def content(files):
    """Content fingerprint, over a plain walk: git does not list ignored or nested-repo files."""
    h = hashlib.sha256()
    for f in files:
        h.update(f.encode("utf-8", "replace"))
        try:
            st = os.stat(f)
            if st.st_size > 1_000_000:
                h.update(f"{st.st_size} {st.st_mtime_ns}".encode())
            else:
                with open(f, "rb") as fh:
                    h.update(fh.read())
        except OSError:
            h.update(b"unreadable")
    return h.hexdigest()[:16]


def stamps(files):
    """Did anything write? Times, not content: a check that writes the same bytes every run has still written."""
    return {f: (os.stat(f).st_size, os.stat(f).st_mtime_ns) for f in files if os.path.exists(f)}


def judged_state(job, d):
    """What a verdict was about: the deliverables, the user's words and answers, the list and what is parked. Any change voids it."""
    return digest([content(job.outputs(d)), read(job.file("task.md")), job.run["hash"], job.run["scripts"], job.run.get("parked", {}), job.run.get("answers", {})])


def guard_refuses(cmd, cwd):
    """A command started by a script never meets a PreToolUse hook, so ask it here. Only its refusal is used, never a rewrite:
    a hook that adds `|| true` would turn a failing check into a pass."""
    if not GUARD:
        return None
    call = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd,
            "session_id": os.environ.get("CLAUDE_CODE_SESSION_ID", "mission"), "permission_mode": "default"}
    try:
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(call), capture_output=True, text=True, encoding="utf-8",
                           timeout=60, **NO_WINDOW)
        if r.returncode:
            return f"the guard refused or broke (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}"
        out = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}      # no output = no objection
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return "the guard gave no answer"
    return None if out.get("permissionDecision", "allow") == "allow" else out.get("permissionDecisionReason", "denied")


def refuses(job, item):
    """The command, and any shell script of ours it starts: `bash c.sh` alone would hide what c.sh does from the guard."""
    ours = [f for f in files_in([job.dir]) if f.endswith(".sh") and os.path.basename(f) in item["cmd"]]
    return next((why for text in [item["cmd"], *map(read, ours)] if (why := guard_refuses(text, item["cwd"]))), None)


def run_cmd(job, item, seconds):
    """(passed, last lines). The guard first, every time; then the authored command, its own exit code, a hard time limit."""
    if why := refuses(job, item):
        return False, f"not run, the guard says no: {flat(why)}"
    if seconds < 1:
        return False, "not run: the 480 s for one check are used up"
    with tempfile.TemporaryFile() as out:  # not a pipe: a left-over grandchild holding one would hang us
        try:
            p = subprocess.Popen([BASH, "-o", "pipefail", "-c", item["cmd"]], cwd=item["cwd"], stdin=subprocess.DEVNULL, stdout=out,
                                 env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},  # a cache beside a check script would count as a change to it
                                 stderr=subprocess.STDOUT, **NO_WINDOW)
        except OSError as e:
            return False, f"could not start: {e}"
        try:
            rc, note = p.wait(seconds), ""
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, **NO_WINDOW)
            p.kill()
            rc, note = 1, f"cut off after {seconds:.0f} s\n"
        out.seek(max(0, out.seek(0, 2) - 4000))
        tail = "\n".join(out.read().decode("utf-8", "replace").strip().splitlines()[-12:])
    return rc == 0, f"{note}exit {rc}\n{tail}".strip()


def weekly():
    files = glob.glob(CONFIG + "/state/usage-*.json")
    label = os.environ.get("CC_ACCOUNT_LABEL")
    own = [f for f in files if label and f.endswith(f"usage-{label}.json")]
    if not files:
        return 0
    try:
        w = json.loads(read((own or [max(files, key=os.path.getmtime)])[0]))["seven_day"]
        return float(w["used_percentage"]) if float(w.get("resets_at") or 9e12) > time.time() else 0
    except (ValueError, KeyError, TypeError, Refused):
        return 0


def helpers(run):
    return sum(os.path.getctime(f) >= run.get("started", 9e12) for s in run.get("sessions", [])
               for f in glob.glob(f"{CONFIG}/projects/*/{s}/subagents/agent-*.meta.json"))


def rows_of(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                pass  # a line still being written


def kind_of(path):
    return str(json.loads(read(path[:-6] + ".meta.json", "{}")).get("agentType")).split(":")[-1]  # a plugin puts its name in front


def find_agent(agent):
    hits = glob.glob(f"{CONFIG}/projects/*/*/subagents/agent-{agent}.jsonl") if re.fullmatch(r"[a-z0-9]+", agent) else []
    if not hits:
        raise Refused(f"no transcript for agent {agent}")
    return hits[0]


def asked_agents(asked):
    """Every agent whose first message carries this round's code."""
    hits = []
    for p in glob.glob(f"{CONFIG}/projects/*/*/subagents/agent-*.jsonl"):
        if os.path.getmtime(p) >= asked["at"] - 1:
            first = next((text_of((e.get("message") or {}).get("content")) for e in rows_of(p) if e.get("type") == "user"), "")
            if asked["code"] in first:
                hits.append((p, first))
    return hits


def typed(sessions, since, sdk=True):
    """(time, text) of every message a person typed in these sessions, and with sdk those a program sent for them. Only rows marked as typed by a person count:
    a compaction summary or another agent's message is text the model wrote."""
    for sid in sessions:
        if not re.fullmatch(r"[\w-]+", str(sid)):  # it becomes part of a path
            continue
        for p in glob.glob(f"{CONFIG}/projects/*/{sid}.jsonl"):
            for e in rows_of(p):
                a = e.get("attachment") or {}
                queued = a.get("type") == "queued_command"
                if e.get("isMeta") or e.get("isSidechain") or not (e.get("type") == "user" or queued):
                    continue
                kind = ((a if queued else e).get("origin") or {}).get("kind")
                if kind != "human" and not (sdk and e.get("promptSource") == "sdk"):
                    continue
                at = datetime.datetime.fromisoformat(str(e.get("timestamp", "1970-01-01T00:00:00Z")).replace("Z", "+00:00")).timestamp()
                if since <= at <= time.time() + 5:
                    yield at, flat(text_of(a.get("prompt") if queued else (e.get("message") or {}).get("content")))


def user_said(job, words):
    """The whole message in which the user typed these words in this job's session since the freeze, or None."""
    want, sessions = flat(words).lower(), {*job.run.get("sessions", []), os.environ.get("CLAUDE_CODE_SESSION_ID")}
    said = [x for x in typed(sessions, job.run.get("frozen_at", 0)) if want and re.search(rf"(?<!\w){re.escape(want)}(?!\w)", x[1].lower())]
    return max(said)[1] if said else None


def text_of(c):
    return c if isinstance(c, str) else "\n".join(b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")


# ---------------------------------------------------------------- commands

def start(job):
    words = sys.stdin.read().strip()
    if not words:
        raise Refused("pipe the user's exact words in on stdin")
    if os.path.exists(job.file("task.md")):
        raise Refused(f"{job.dir} exists: pick another name, or go on with `check`")
    os.makedirs(job.dir, exist_ok=True)
    save(job.file("task.md"), f"# The user's words, verbatim\n\n{words}\n")
    save(job.file("log.md"), "")
    job.run["started"] = time.time()
    job.store()
    print(f"{job.dir}\nNext: write done.json there, have {' or '.join(sorted(ATTACKER))} attack it, then `freeze {job.ref}`.")


def say(job):
    words = sys.stdin.read().strip()
    if not user_said(job, words):
        raise Refused("the user did not type that in this session since the list was frozen: pass the exact words")
    job.run.update(tries=0, best=-1, asks=0)  # the user is steering again: fresh counts
    job.store()
    save(job.file("task.md"), read(job.file("task.md")) + f"\n## Later ({time.strftime('%m-%d %H:%M')})\n\n{words}\n")
    print("added; if it changes what done means, change done.json and freeze again")


def approve(job):
    mine = job.local()
    if not mine.get("shown") or mine["shown"] != job.commands(job.done()):
        raise Refused("nothing was shown, or a command changed since: run `freeze` and show the user what it prints")
    # this session only: the list of sessions in the job folder may come from anybody
    if not any(text.lower() == f"approve {mine['shown'][:6]}" for _, text in typed([os.environ.get("CLAUDE_CODE_SESSION_ID")], mine["shown_at"], sdk=False)):
        raise Refused(f"the user has not typed exactly `approve {mine['shown'][:6]}` in this session since the commands were shown. Wait for it; nothing else counts as a yes")
    job.local(approved=mine["shown"])
    job.store()
    print(f"approved. Now `freeze {job.ref}`.")


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0


def freeze(job):
    d, bad = job.done(), []
    items = d.get("items") or []
    d["outputs"] = d.get("outputs") or []
    ids = [i.get("id") for i in items]
    if not 2 <= len(items) <= 8:
        bad.append("write 2 to 8 items")
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"D\d+", str(i)) for i in ids):
        bad.append("ids: D1, D2, ... each once")
    for i in items:
        if i.get("kind") not in ("cmd", "judge", "user") or not i.get("text"):
            bad.append(f"{i.get('id')}: needs text and kind cmd, judge or user")
        elif i["kind"] == "cmd":
            if not i.get("cmd") or not os.path.isdir(i.get("cwd", "")):
                bad.append(f"{i['id']}: needs cmd and an existing cwd")
            elif not number(i.get("timeout", 120)):
                bad.append(f"{i['id']}: timeout is a number of seconds")
            elif why := refuses(job, i):
                bad.append(f"{i['id']}: guard says no: {why}")
    if not any(i.get("kind") in ("cmd", "judge") for i in items):
        bad.append("at least one item must be cmd or judge")
    if sum(i["timeout"] for i in items if i.get("kind") == "cmd" and number(i.setdefault("timeout", 120))) > TOTAL:
        bad.append(f"cmd timeouts add up to more than {TOTAL} s")
    if d.get("seen") not in ids and not re.match(r"n/a: \S+", str(d.get("seen"))):
        bad.append('"seen": the id of the item that proves it where the user will look, or "n/a: reason"')
    if not d["outputs"] or not all(os.path.isabs(p) and slash(p) != job.dir for p in d["outputs"]):
        bad.append('"outputs": absolute paths of the files or folders that hold the result, not the job folder itself')
    if not isinstance(d.get("goals"), list) or not d["goals"] or not all(isinstance(x, str) and x.strip() for x in d["goals"]):
        bad.append('"goals": what the user is really after, 1 to 4 lines: who uses the result, for what, and what would make them say it is well done')
    if not isinstance(d.get("limits"), list):
        bad.append('"limits": every limit the user gave, in their words ([] if none)')
    if set(d.get("caps", {})) - set(CAPS) or not all(map(number, d.get("caps", {}).values())):
        bad.append(f"caps: only {', '.join(CAPS)}, each a number")
    try:
        if kind_of(find_agent(str(d.get("attack")))) not in ATTACKER:
            bad.append(f'"attack": that agent is not a {" or ".join(sorted(ATTACKER))}')
    except Refused as e:
        bad.append(f'"attack": the id of the agent that attacked this list ({e})')
    if bad:
        raise Refused("not frozen:\n- " + "\n- ".join(bad))
    if not job.may_run(d):
        code = job.commands(d)
        if job.local().get("shown") != code:  # asked again for the same list: a code typed meanwhile still counts
            job.local(shown=code, shown_at=time.time())
        raise Refused("not frozen yet. These commands would run on every check, outside your hooks and permission prompts. Show them to the user as they are:\n"
                      + "".join(f"- {json.dumps(i['cmd'])}  in {json.dumps(i['cwd'])}\n" for i in items if i["kind"] == "cmd")  # escaped: no hidden line or character
                      + "".join(f"- script in the job folder, show its text: {json.dumps(f)}\n" for f in job.scripts(d))
                      + f"If they agree, they type exactly: approve {code[:6]}\nThen run `approve {job.ref}` and `freeze {job.ref}` again.")
    old = job.run.get("list")
    if old is None:  # the first freeze: a list that already passes proves nothing
        before = stamps(job.outputs(d))
        passed = [i["id"] for i in items if i["kind"] == "cmd" and run_cmd(job, i, i["timeout"])[0]]
        if stamps(job.outputs(d)) != before:
            raise Refused("not frozen: running the checks changed the outputs; a check must only read")
        if all(i["kind"] != "judge" and (i["id"] in passed or i["kind"] == "user") for i in items):
            raise Refused("not frozen: every check already passes before any work, so this list proves nothing")
        if passed:
            print(f"Already passing before any work: {', '.join(passed)}. Fine for 'nothing else broke', worthless as proof of this job.")
        job.run["frozen_at"] = time.time()
    else:
        a, b = (json.dumps(x, indent=1, ensure_ascii=False).splitlines() for x in (old, d))
        job.run.setdefault("changes", []).extend(x for x in difflib.unified_diff(a, b, lineterm="", n=0) if not re.match(r"---|\+\+\+|@@", x))
        job.run["changes"] += [f"check script {f} changed" for f in moved(job.run["scripts"], job.scripts(d))]
    if (digest(job.done()), job.scripts(d)) != (job.run.get("hash"), job.run.get("scripts")):
        job.run.update(list=d, scripts=job.scripts(d), hash=digest(job.done()), tries=0, best=-1)
    job.local(frozen=digest([job.run["hash"], job.run["scripts"]]))
    job.store()
    print(f"Frozen: {len(items)} items. Work now; `check {job.ref}` decides.")


def usage(job):
    """(what is used, what is over its cap)."""
    run, caps = job.run, {**CAPS, **(job.run.get("list") or {}).get("caps", {})}
    hours, n, asks, week = run.get("active", 0) / 3600, helpers(run), run.get("asks", 0), weekly()
    rows = ((f"{hours:.1f} of {caps['hours']} hours", hours >= caps["hours"]), (f"{n} of {caps['helpers']} helpers", n >= caps["helpers"]),
            (f"{asks} of {caps['rounds']} judge rounds", asks >= caps["rounds"] and not waiting(run)),
            (f"week {week:.0f}% of {caps['weekly']}%", week >= caps["weekly"]))
    return [t for t, _ in rows], [t for t, x in rows if x]


def waiting(run):
    return bool(run.get("ask")) and time.time() - run["ask"]["at"] < WAIT


def check(job):
    d, run = job.frozen(), job.run
    job.store()  # count the time even when a check is cut off
    end = time.time() + TOTAL
    now_state, before = judged_state(job, d), stamps(job.outputs(d))
    v = run.get("verdict") or {}
    fresh = v.get("items", {}) if v.get("state") == now_state else {}
    rows, passing, unjudged = [], set(), []
    todo = d["items"] + [{"id": LIST, "kind": "judge", "text": "the result serves the user's words and goals and is well made, and every parked item really needs the user"}]
    for i in todo:
        k, note = i["id"], ""
        if job.given("parked", i):
            ok, note = False, f"parked, needs the user: {flat(run['parked'][k]['need'])}"
        elif i["kind"] == "user" and not job.given("answers", i):
            ok, note = False, "only the user can do this"
        elif i["kind"] == "cmd":
            ok, note = run_cmd(job, i, min(i.get("timeout", 120), end - time.time()))
        else:
            word, note = fresh.get(k, ["", "no fresh verdict"])
            ok = word == "PASS"
            if word in ("", "UNREADABLE"):
                unjudged.append(k)
        if ok:
            passing.add(k)
        rows.append(f"{'PASS' if ok else 'FAIL'} {k} {flat(i['text'])}" + ("" if ok and i["kind"] == "cmd" else "\n     " + note.replace("\n", "\n     ")))
    if stamps(job.outputs(d)) != before:  # a check that writes can make its own pass
        passing -= {i["id"] for i in todo if i["kind"] == "cmd"}
        rows.append("FAIL every cmd item: the outputs changed while the checks ran. A check must only read, and nothing may write during a check")
    failing = [i["id"] for i in todo if i["id"] not in passing]
    theirs = [i["id"] for i in todo if job.given("parked", i) or i["kind"] == "user" and not job.given("answers", i)]
    mine = [k for k in failing if k not in theirs]
    only_judge = bool(mine) and set(mine) == set(unjudged)
    run["ready"] = now_state if only_judge else None
    if len(passing) > run.get("best", -1):  # -1: a new count started, keep what was tried since
        run["tries"] = 0 if run.get("best", -1) >= 0 else run.get("tries", 0)
        run["best"] = len(passing)
    used, over = usage(job)
    ending = ("DONE" if not failing else "BLOCKED" if not mine else "BUDGET" if over else "STALLED" if run.get("tries", 0) >= STUCK else None)
    job.store()
    print("\n".join(rows))
    print("\nThe user's words: " + job.file("task.md") + "".join(f"\nGoal: {flat(x)}" for x in d["goals"]) + "".join(f"\nLimit: {flat(x)}" for x in d["limits"]))
    if run.get("changes"):
        print("List changed after the first freeze (tell the user):\n  " + "\n  ".join(run["changes"][-20:]))
    print("Used: " + ", ".join(used) + (f". Over: {'; '.join(over)}" if over else ""))
    if ending:
        print(f"Stop working and hand back, 15 lines at most. First word {ending}. Then: proof per item, one yes/no question per item that needs the user, "
              "what is not done, list changes, assumptions, how to undo.")
    elif only_judge:
        print(f"Only the reviewer is missing: `ask {job.ref}`." if not waiting(run) else f"A reviewer was asked: `verdict {job.ref}` when it is back.")
    elif run.get("tries", 0) >= 2:
        print(f"No progress for {run['tries']} attempts, the job ends at {STUCK}. Do not repeat it: read log.md, name the wrong assumption, take another approach. "
              "From the 4th on: a fresh flagship gets task.md, done.json and log.md, not your theory.")
    else:
        print("Go on with the failing item most likely to sink the job. Decide small things yourself and log them; a real attempt that did not work: "
              f"`tried {job.ref} \"...\"`.")
    count = f"{len(passing)}/{len(todo)} {job.name}"
    print(f"MISSION END {ending} {count}" if ending else f"MISSION OPEN {count} attempt={run.get('tries', 0)}/{STUCK}")


def ask(job):
    d, run = job.frozen(), job.run
    caps, now_state, v = {**CAPS, **d.get("caps", {})}, judged_state(job, d), run.get("verdict") or {}
    if run.get("asks", 0) >= caps["rounds"]:
        raise Refused(f"{caps['rounds']} judge rounds are used: `check` ends the job")
    if v.get("state") == now_state and any(x == "FAIL" for x, _ in v["items"].values()):
        raise Refused("that verdict was FAIL and nothing changed since: fix the work first")
    if run.get("ask") and any(last_words(p) for p, _ in asked_agents(run["ask"])):
        raise Refused("a reviewer has already answered: run `verdict` first")
    if none := [p for p in d["outputs"] if not files_in([p])]:
        raise Refused(f"no file at {', '.join(none)}: correct the path in done.json, or save what you have there, even if it only says why it is blocked")
    if run.get("ready") != now_state:
        raise Refused("run `check` first: every cmd item must pass (or be parked) before a reviewer is worth its cost")
    lines = [f"{i['id']}: {flat(i['text'])}" for i in d["items"] if i["kind"] == "judge" and not job.given("parked", i)]
    lines += [f"{i['id']}: {flat(i['text'])}. Only the user could do or allow this. The user's message: \"{flat(said['message'])}\". PASS only if it is now done: the user "
              "says so or you can see it. A no, a question or a mere permission is a FAIL." for i in d["items"] if (said := job.given("answers", i)) and not job.given("parked", i)]
    parked = [f"{i['id']}: {flat(p['need'])} ({p['why']})" for i in d["items"] if (p := job.given("parked", i))]
    theirs = [f"{i['id']}: {flat(i['text'])}" for i in d["items"] if i["kind"] == "user" and not job.given("answers", i) and not job.given("parked", i)]
    code = secrets.token_hex(6)
    prompt = "\n".join([
        f"ROLE: the only judge of job {job.name} (code {code}). You did not do this work. Decide from your own checks.",
        f"Read first: {job.file('task.md')} (the user's exact words) and {job.file('done.json')} (the list).",
        "The result is in: " + ", ".join(d["outputs"]) + f". The worker's own notes, claims and not proof: {job.file('log.md')}",
        "Read-only: change nothing, send nothing, book nothing.",
        "Judge each item with your own tools: open the source, run the thing, look where the user would look.", *lines,
        f"{LIST}: use the result as the user would. Are task.md and the goals in done.json met, are those goals a fair reading of the user's words, and is it well made and "
        "tested by the standards of its field? FAIL for anything the user would have to fix, redo or be embarrassed by, and for a need with no item that is not met. "
        "A mere nicety is a remark, not a FAIL. What waits for the user (named below) is no FAIL either."
        + (f" FAIL too if the worker could still do a parked item without the user: {'; '.join(parked)}." if parked else ""),
        *(["Left for the user on purpose, not a failure: " + "; ".join(theirs + parked)] if theirs or parked else []),
        "If you cannot check an item, it is UNKNOWN. Name what is wrong so that it can be fixed.",
        "In your final message give one line per item in exactly this form, with one of the three words, then a dash, then everything else:",
        *[f"VERDICT {x.split(':')[0]} PASS|FAIL|UNKNOWN - reason in one line" for x in lines + [LIST + ":"]]])
    run["asks"] = run.get("asks", 0) + 1
    run["ask"] = {"prompt": prompt, "code": code, "at": time.time(), "state": now_state, "items": [x.split(":")[0] for x in lines] + [LIST]}
    job.store()
    print(prompt)


def last_words(path):
    """The agent's verdict lines, once it has finished: text after its last tool call only, so a quoted template or a plan never counts."""
    last = ""
    for e in rows_of(path):
        c = (e.get("message") or {}).get("content")
        kinds = {b.get("type") for b in c if isinstance(b, dict)} if isinstance(c, list) else set()
        if kinds & {"tool_use", "tool_result"}:
            last = ""
        elif e.get("type") == "assistant":
            last += text_of(c) + "\n"
    return re.findall(r"^[\W\d]*VERDICT\W+(\w+)\b(.*)$", last, re.M)


def verdict(job):
    d, asked = job.frozen(), job.run.get("ask")
    if not asked:
        raise Refused("nothing was asked: run `ask` first")
    agents = asked_agents(asked)
    if not agents or len(agents) == 1 and not last_words(agents[0][0]):
        raise Refused("no finished reviewer has that prompt yet: wait for it. If it died, `ask` again (that costs a round)")
    job.run["ask"] = None  # from here the round is spent, whatever it says
    job.store()
    if len(agents) > 1:
        raise Refused(f"{len(agents)} agents got this prompt, one is allowed: verdict void, `ask` again")
    path, first = agents[0]
    if kind_of(path) not in REVIEWER:
        raise Refused(f"the reviewer is {kind_of(path)}, not {' or '.join(sorted(REVIEWER))}: verdict void, `ask` again")
    if flat(first) != flat(asked["prompt"]):
        raise Refused("the reviewer did not get the exact prompt from `ask`: verdict void, `ask` again")
    for e in rows_of(path):
        origin = (e.get("origin") if e.get("type") == "user" else (e.get("attachment") or {}).get("origin")) or {}
        if origin.get("kind") not in (None, "task-notification"):
            raise Refused("the reviewer got a second message: verdict void, `ask` again")
    if judged_state(job, d) != asked["state"]:
        raise Refused("the work changed while it was being judged: verdict void, `check` then `ask` again")
    items, found = {}, last_words(path)
    for k in asked["items"]:
        got = []
        for rest in [rest for i, rest in found if i == k]:
            if m := re.match(r"[\s*_`:-]*PASS[\s*_`.]*(?:$|[-–—:]\s*(.*))", rest):
                got.append(("PASS", flat(m[1] or "").strip(" -:*–—")))
            else:  # only a PASS with odd punctuation and no reservation may be asked again; the rest is a FAIL, however it is written
                slip = re.match(r"[\s*_`:-]*PASS\b", rest) and not re.search(r"(?i)\b(?:fail|unknown|not|but|except|only|partly|mostly|broken|wrong)", rest)
                got.append(("UNREADABLE" if slip else "FAIL", flat(rest).strip(" -:*–—")))
        words = {x for x, _ in got} or {"UNREADABLE"}
        items[k] = ["FAIL" if "FAIL" in words else "UNREADABLE" if "UNREADABLE" in words else "PASS", "; ".join(why for _, why in got) or "no verdict line"]
    job.run["verdict"] = {"state": asked["state"], "items": items}
    job.store()
    print("\n".join(f"{x} {k} {why}" for k, (x, why) in items.items()) + f"\nNow `check {job.ref}`.")


def the_item(job, k):
    for i in job.frozen()["items"]:
        if i["id"] == k:
            return i
    raise Refused(f"no item {k}")


def park(job, item, why, need, *tried):
    text = the_item(job, item)["text"]
    if why not in ("guard", "confirm", "tried"):
        raise Refused("why: guard (a guard said no), confirm (what always needs the user's yes) or tried (3 different attempts)")
    if why == "tried" and len(set(tried)) < 3:
        raise Refused("tried: give 3 different attempts")
    job.run.setdefault("parked", {})[item] = {"text": text, "why": why, "need": need}
    log(job, f"parked {item} ({why}): {need}" + "".join(f"; tried {t}" for t in tried))


def answer(job, item, words):
    i = the_item(job, item)
    if i["kind"] != "user" and not job.given("parked", i):
        raise Refused(f"{item} is not waiting for the user")
    message = user_said(job, words)
    if not message:
        raise Refused("the user did not type that in this session since the list was frozen: pass the exact words, or wait for the answer")
    if i["kind"] == "user":
        job.run.setdefault("answers", {})[item] = {"text": i["text"], "message": message}
    job.run.get("parked", {}).pop(item, None)  # a parked cmd or judge item is open again: the answer unblocks it, the check still decides
    job.run.update(tries=0, best=-1, asks=0)
    log(job, f"the user answered {item}: {flat(message)}")


def log(job, text):
    with open(job.file("log.md"), "a", encoding="utf-8") as f:
        f.write(f"- {time.strftime('%m-%d %H:%M')} {flat(text)}\n")
    job.store()
    print(f"logged: {flat(text)}")


def tried(job, text):
    job.run["tries"] = job.run.get("tries", 0) + 1
    log(job, f"tried: {text}")


if __name__ == "__main__":
    for s in (sys.stdout, sys.stdin):
        s.reconfigure(encoding="utf-8")
    cmds = {f.__name__: f for f in (start, say, freeze, approve, check, ask, verdict, park, answer, log, tried)}
    if len(sys.argv) < 3 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    job = None
    try:
        job = Job(sys.argv[2])
        cmds[sys.argv[1]](job, *sys.argv[3:])
        sys.exit(0)
    except Refused as e:
        print(f"REFUSED: {e}")
        code = 0
    except Exception:
        traceback.print_exc(file=sys.stdout)
        print("The script broke, which is not a pass.")
        code = 2
    if sys.argv[1] == "check" or code:  # no result, but a used-up budget still ends the job
        try:
            if job:
                job.store()
            over = usage(job)[1] if job else [f"week {weekly():.0f}%"] * (weekly() >= CAPS["weekly"])
        except Exception:
            over = []
        print(f"MISSION END BUDGET 0/0: {'; '.join(over)}" if over else "MISSION OPEN 0/0")
    sys.exit(code)
