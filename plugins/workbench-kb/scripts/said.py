#!/usr/bin/env python3
"""said.py: what the user typed in one session since its last completed save, word for word. No model, no network.

A save written from memory keeps a user's rule weaker than it was said; this list lets the save quote it. typed() reads
the session's transcript (<Claude home>/projects/*/<session id>.jsonl) and returns the rows a person typed: messages,
messages typed while a turn was running, and picks in question dialogs. Commands, injected reminders and pasted blocks are
left out, credential-shaped values are masked, and a message that talks about a password, a key or a card is withheld whole
with a pointer to the transcript. save_driver.py --pre writes the list to <workbench home>/kb-state/<key>/said.<session>.md:
on this machine only, outside the KB (so never committed or pushed). Another session's list is removed at its next --pre
once it is a day old; until such a --pre runs, the file stays.

Off unless you switch it on: "save_said": true in <workbench home>/config.json, or SAVE_SAID=1 (SAVE_SAID=0 wins over both).
Known limits: it reads Claude Code transcripts only (not Codex); it knows login words in English, German, Spanish, French,
Italian, Portuguese and Polish only; a secret typed with none of those words and in no known shape is listed as it was typed; a Claude Code that does not mark typed rows with
origin.kind "human" gives an empty list.
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

import kb_audit
import secretscan

MAX_MSG = 6000   # characters; a longer "typed" message is an untagged paste
_DROP = re.compile(r"<(system-reminder|local-command-[a-z]+|command-name|command-message)\b[^>]*>.*?</\1>|</?command-args>", re.S)
_PASTE = re.compile(r"<pasted_content id=\"([^\"]+)\">.*?</pasted_content id=\"\1\">", re.S)   # both tags carry the same id
_LOOSE = re.compile(r"</?pasted_content\b.*", re.S)   # any other such tag: nobody can tell what follows was typed, so it goes
_LOGIN = re.compile(r"\b(?:password|passcode|passphrase|pin|otp|2fa code|code)\b\W{0,3}(?:is|was|=)?\W{0,3}(?=\S*[\d!@#$%^&*])[^\s,;)]{4,}", re.I)
MASKED = "[masked]"
# A login is never cut out of a sentence: a pattern for the value either leaks some wording or eats a decision. A message that
# so much as talks about one is withheld whole; a false match costs one look at the transcript.
WITHHELD = "[withheld: it mentions a login, a card or a recovery phrase; read it in the transcript]"
# The short words are bounded by "not a letter", never \b: to \b an underscore is a letter, so DB_PASS and smtp_pwd got through.
_LOGIN_TALK = re.compile(r"(?i)passw|passc|passphr|(?<![A-Za-z])pass(?:es)?(?![A-Za-z])(?=\W{0,3}(?:is|for|:|=|\?|$))|(?<=_)pass(?![A-Za-z])|wi-?fi pass"
                         r"|(?<![A-Za-z])(?:pw|pwd|pin|otp|2fa|cvv|cvc|creds?|credentials?|mnemonic)(?![A-Za-z])"
                         r"|\blog(?:ged)?[ -]?ins?\b|\bsign[ -]?in\b|(?:sms|security|verification|access|backup|one-time) codes?\b|(?:api|access|auth|secret|private) (?:key|token)"
                         r"|(?:seed|recovery|secret) (?:phrase|words)|\bseed\s*:|api[ _-]?key|(?<![A-Za-z])(?:token|secret|key)\s*(?:is\b|[:=])|(?:door|gate|entry) code|\bpass\b\W{1,3}(?=\S*\d)(?=\S*[^\W\d])\S{4,}"
                         r"|\b\d{4}([ .-]?)\d{4}\1\d{4}\1\d{1,7}\b|\b3\d{3}[ .-]?\d{6}[ .-]?\d{5}\b"
                         # German, Spanish, French, Italian, Portuguese, Polish ("passwort" and "password" are passw above)
                         r"|kennw(?:o|ö|oe)rt|zugangs(?:daten|codes?)|anmeldedaten|geheimzahl|(?:sicherheits|best(?:ä|ae)tigungs)code|einloggen"
                         r"|contrase(?:ñ|n)|(?<![A-Za-z])(?:claves?|senhas?|mdp)(?![A-Za-z])|credencia(?:l|is)|iniciar sesi"
                         r"|mot de passe|identifiants|code secret|parola (?:d.ordine|chiave|segreta)|credenziali|codice (?:di accesso|segreto)"
                         r"|palavra[- ]passe|c(?:ó|o)digo de acesso|(?<![A-Za-z])has(?:ł|l)(?:o|a|em|u)(?![A-Za-z])|logowani|zaloguj|po(?:ś|s)wiadcze")
_ASKS_VALUE = re.compile(r"(?i)\b(?:codes?|tokens?|keys?|secrets?)\b")
_PLAIN = re.compile(r"(?i)\W*(?:yes|no|ok|okay|both|none|\$?[\d.,]+ ?[a-z%]{0,3})\W*")
_BARE = re.compile(r"(?!https?://)(?=\S*\d)(?=\S*[^\W\d])[^\s/\\]{6,}")   # one word of letters and digits: a password sent alone


def enabled():
    env = os.environ.get("SAVE_SAID")
    if env in ("0", "1"):
        return env == "1"
    try:
        return json.loads((kb_audit.workbench_home() / "config.json").read_text(encoding="utf-8-sig")).get("save_said") is True
    except (OSError, ValueError, AttributeError):
        return False


def _mask(raw):
    """Credential-shaped values out, BEFORE anything cuts or joins the text (a cut secret no longer has its shape)."""
    raw = raw.encode("utf-8", "replace").decode("utf-8")   # half an emoji can be read but never written
    hide = [False] * len(raw)
    for a, b in secretscan.scan_text(raw, values_only=True) + [m.span() for m in _LOGIN.finditer(raw)]:
        hide[a:b] = [True] * (b - a)
    if any(hide):
        raw = "".join(c if not hide[k] else MASKED if not k or not hide[k - 1] else "" for k, c in enumerate(raw))
    return raw


def _text(body, pastes=False):
    """The text blocks of a message body, without injected, command and (unless `pastes`) pasted parts, masked."""
    if isinstance(body, list):
        body = "\n".join(b.get("text") or "" for b in body if isinstance(b, dict) and b.get("type") == "text")
    body = _DROP.sub("", body if isinstance(body, str) else "")
    return _mask((body if pastes else _LOOSE.sub("", _PASTE.sub("", body))).strip())


def _answer(q, a):
    """A pick or a text typed into a question dialog stands apart from its question, so the question is judged too."""
    if _PLAIN.fullmatch(a) and not re.fullmatch(r"\W*\d{4,}\W*", a):
        return a
    hidden = _LOGIN_TALK.search(q) or _LOGIN_TALK.search(a) or _BARE.fullmatch(a.strip()) or _ASKS_VALUE.search(q) and len(a.split()) == 1
    return WITHHELD if hidden else _mask(a)


class _Reader:
    """feed() every row in order: [(question answered or "", text)] typed by a person in that row."""

    def __init__(self):
        self.asked, self.login, self.last = set(), False, (None, False)

    def feed(self, j):
        body, att, res = (j.get("message") or {}).get("content"), j.get("attachment") or {}, j.get("toolUseResult")
        if j.get("isSidechain") or j.get("isMeta") or j.get("isCompactSummary"):
            return []
        if j.get("type") == "assistant":
            self.asked |= {b["id"] for b in body or [] if isinstance(b, dict) and b.get("name") == "AskUserQuestion"}
            return []
        if (j.get("origin") or att.get("origin") or {}).get("kind") == "human":
            body = att.get("prompt") if att.get("type") == "queued_command" else body
            t, whole = _text(body), _text(body, pastes=True)
            if self.last[0] != whole:   # a queued message is recorded twice: the second record keeps the first one's verdict
                hide = _LOGIN_TALK.search(whole) or _BARE.fullmatch(t) or self.login and len(t.split()) <= 5 and (not _PLAIN.fullmatch(t) or re.search(r"\d{3}", t))
                self.login = bool(_LOGIN_TALK.search(whole))   # "here is the password:" and the password can be two messages
                self.last = whole, hide
            return [("", WITHHELD if self.last[1] else t)] if t else []
        if isinstance(res, dict) and isinstance(res.get("answers"), dict) and any(
                isinstance(b, dict) and b.get("tool_use_id") in self.asked for b in (body if isinstance(body, list) else [])):
            for q, a in res["answers"].items():
                self.login = bool(_LOGIN_TALK.search(f"{q}\n{a}"))
            return [(WITHHELD if _LOGIN_TALK.search(str(q)) else _mask(str(q)), _answer(str(q), str(a))) for q, a in res["answers"].items() if a]
        return []


def typed(session, since="", until="9", projects=None):
    """[(local time, question or "", text)] typed after `since` and up to `until` (ISO, UTC) in that session."""
    projects = projects or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    path = next(iter(sorted(projects.glob(f"*/{session}.jsonl"))), None) if session else None
    if path is None:
        return []
    reader, seen, out = _Reader(), set(), []
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            if '"human"' not in ln and "AskUserQuestion" not in ln and '"answers"' not in ln:   # most of a transcript is neither
                continue
            try:
                j = json.loads(ln)
                said, ts = reader.feed(j), j.get("timestamp") or ""
            except (ValueError, AttributeError, TypeError, KeyError):   # a torn or odd row costs that row only
                continue
            for q, t in said:
                if (q, t, ts[:16]) in seen or not since < ts <= until:
                    continue
                seen.add((q, t, ts[:16]))
                if len(t) > MAX_MSG:
                    t = f"{t[:MAX_MSG]} [... {len(t) - MAX_MSG} more characters, probably pasted: read the transcript]"
                out.append((datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M"), q, t))
    return out
