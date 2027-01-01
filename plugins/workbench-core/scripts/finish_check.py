"""Stop hook, OPT-IN (not in hooks.json; README.md shows how to switch it on): when the last reply hands the user a list of
work Claude could still do itself, block the stop once and tell it to do that work. Waiting on running agents and asking
before an outward or paid step both pass. Loop-safe via stop_hook_active; fails open."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _wb  # noqa: E402
from cred_check import last_assistant_text  # noqa: E402

UNFINISHED = re.compile(
    r"(?i)(\b(?:I|we) still (?:need|have) to\b|\bstill to (?:do|finish|fix|run|build|merge|apply)\b"
    r"|\bwe still have\b|\b(?:remaining|left to do|still open|not done yet|to-?do)\s*:"
    r"|\b(?:next|then),? I(?:'ll| will) (?:do|run|fix|build|merge|finish|apply|handle)\b"
    r"|\b(?:I|we) haven't (?:yet )?(?:done|finished|merged|run|applied)\b(?! anything)"
    r"|\b(?:want me to|shall I|should I)\b|\bif you want,? I can\b|\bsay the word\b)")
WAITING = re.compile(r"(?i)(\b(still running|waiting (?:on|for)|in flight|running now|being (?:built|written|reviewed)"
                     r"|will report|when (?:it|they) (?:finish|land)|in review|auto-merging)\b|👤|\byour (?:go|ok|pick)\b|\bsend it\b|\birreversible\b)")
# "Do you want me to send it?" is the ask a confirm-first rule demands: an outward or paid verb right after the ask passes.
OUTWARD_ASK = re.compile(r"(?i)(?:want me to|shall I|should I|I can|I(?:'ll| will))\s+(?:book|reserve|ask|email|mail|send|text|message|call"
                         r"|reply|post|pay|buy|order|cancel|subscribe|submit|sign|delete)\b")
# A decision asked as a question with a recommendation ("Should I keep it? I'd say yes.") passes too.
ADVISED_ASK = re.compile(r"(?i)(?:want me to|shall I|should I)\b[^\n?]*\?[^\n]{0,40}\b(?:I(?:'d| would) (?:say|pick|go)|I recommend|my pick)\b")
REASON = ("Finish to the end: your reply lists work you can still do yourself. Do it now instead of reporting it. End the turn "
          "only to wait on running agents, or for a step only the user can take (money, an irreversible or outward act); then "
          "say only that. If the offered work goes beyond what was asked, drop the offer. The user has read that reply: "
          "never repeat it.")


def verdict(text):
    if not text or WAITING.search(text):
        return False
    return any(not OUTWARD_ASK.search(text, m.start(), m.end() + 12) and not ADVISED_ASK.match(text, m.start())
               for m in UNFINISHED.finditer(text))


def main():
    d = _wb.read_event()
    if d.get("stop_hook_active"):
        return
    text = d.get("last_assistant_message")
    tp = d.get("transcript_path")
    if not text and isinstance(tp, str) and os.path.isfile(tp):
        text = last_assistant_text(tp)
    if verdict(text):
        print(json.dumps({"decision": "block", "reason": REASON}))


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):          # a Windows machine without UTF-8 mode prints cp1252: garbled, or a crash
            _s.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
