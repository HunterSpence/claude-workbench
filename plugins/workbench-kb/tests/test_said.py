"""said.py and what --pre does with it. Credential-shaped values are built at run time. Run:
    python -m unittest discover -s plugins/workbench-kb/tests -p test_said.py
"""
import testenv  # noqa: F401  first: no test knows this session

import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from test_save_port import Base, SCRIPTS, put

sys.path.insert(0, str(SCRIPTS))
import said  # noqa: E402

KEY = "AKIA" + "Q" * 16


def ts(minutes):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def typed_row(text, minutes=-5, kind="human"):
    return {"type": "user", "timestamp": ts(minutes), "origin": {"kind": kind}, "message": {"role": "user", "content": text}}


def transcript(home, sid, rows):
    return put(Path(home) / "projects" / "proj" / f"{sid}.jsonl", "".join(json.dumps(r) + "\n" for r in rows))


class Typed(Base):
    def words(self, rows, **k):
        transcript(self.claude, "s1", rows)
        return [(q, t) for _when, q, t in said.typed("s1", projects=self.claude / "projects", **k)]

    def test_what_a_person_typed_and_nothing_else(self):
        rows = [typed_row("never deploy on a Friday, except a rollback"),
                typed_row("a tool wrote this", kind="task-notification"),
                typed_row("<system-reminder>injected</system-reminder>keep the limit at 5"),
                typed_row('look: <pasted_content id="a1">someone else\'s log</pasted_content id="a1"> fix the second line'),
                {"type": "attachment", "timestamp": ts(-4), "attachment": {"type": "queued_command", "origin": {"kind": "human"}, "prompt": "also add a test"}},
                {"type": "assistant", "timestamp": ts(-3), "message": {"content": [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion"}]}},
                {"type": "user", "timestamp": ts(-2), "message": {"content": [{"type": "tool_result", "tool_use_id": "q1"}]},
                 "toolUseResult": {"answers": {"Which database?": "the second one"}}}]
        self.assertEqual(self.words(rows), [("", "never deploy on a Friday, except a rollback"), ("", "keep the limit at 5"),
                                            ("", "look:  fix the second line"), ("", "also add a test"), ("Which database?", "the second one")])

    def test_a_login_is_withheld_whole_and_a_key_is_masked(self):
        out = self.words([typed_row(f"use {KEY} for the upload", -6), typed_row("the password for the box is sword" + "fish22x")])
        self.assertIn(said.MASKED, out[0][1])
        self.assertNotIn(KEY, out[0][1])
        self.assertEqual(out[1][1], said.WITHHELD)

    def withheld(self, text):
        return said._Reader().feed(typed_row(text))[0][1] == said.WITHHELD   # one reader each: a follow-up is hidden too

    def test_a_login_name_is_seen_next_to_an_underscore_too(self):
        for text in ("DB_PASS=...", "smtp_pwd is wrong", "pw: same as before", "export PGPASSWORD first", "the pass is on the card",
                     "ADMIN_PW needs changing", "set PIN_CODE", "what is in SIM_PIN", "take db_creds from yesterday",
                     "OTP_SEED moved", "REDIS_PASS: see the sheet", "my API_TOKEN=..."):
            self.assertTrue(self.withheld(text), text)

    def test_a_login_is_seen_in_the_other_languages_too(self):
        for text in ("das Kennwort steht auf dem Zettel", "Zugangsdaten wie gestern", "die Geheimzahl hat sich geändert",
                     "la contraseña es la de siempre", "usa la misma clave", "tus credenciales van aparte",
                     "le mot de passe est dans le coffre", "mes identifiants ont changé", "note le mdp",
                     "la parola d'ordine di ieri", "le credenziali sono nel foglio", "il codice di accesso è cambiato",
                     "a senha é a mesma", "guarda a palavra-passe", "as credenciais mudaram",
                     "hasło jest to samo", "podaj haslo", "dane logowania są w sejfie"):
            self.assertTrue(self.withheld(text), text)

    def test_words_that_only_contain_those_letters_are_listed(self):
        for text in ("the compass points north", "pass the test first", "do not bypass the check", "my opinion is no",
                     "rewrite that passage", "keep the spinning wheel", "the enclave is separate", "she resigned",
                     "der Schlüssel zum Erfolg", "identify the slow part"):
            self.assertFalse(self.withheld(text), text)

    def test_the_window_is_after_since_and_up_to_until(self):
        rows = [typed_row("old", -30), typed_row("in", -10), typed_row("later", 10)]
        self.assertEqual(self.words(rows, since=ts(-20), until=ts(0)), [("", "in")])

    def test_no_transcript_is_an_empty_list(self):
        self.assertEqual(said.typed("nobody", projects=self.claude / "projects"), [])


class InPre(Base):
    def config(self, **kw):
        put(self.claude / "workbench" / "config.json", json.dumps(kw))

    def lists(self):
        return list((self.claude / "workbench" / "kb-state").rglob("said.*.md"))

    def test_nothing_is_listed_until_the_user_switches_it_on(self):
        transcript(self.claude, "sess-a", [typed_row("always answer in short bullets")])
        self.assertNotIn("said_file", self.pre())
        self.config(save_said="yes")          # only the JSON value true counts
        self.assertNotIn("said_file", self.pre())
        self.assertEqual(self.lists(), [])
        self.assertIn("said_file", self.drv("--pre", env={"SAVE_SAID": "1"})[1])

    def test_pre_lists_them_outside_the_kb_and_post_moves_the_mark(self):
        self.config(save_said=True)
        transcript(self.claude, "sess-a", [typed_row("always answer in short bullets")])
        out = self.pre()
        path = Path(out["said_file"])
        self.assertEqual(out["said"], 1)
        self.assertIn("always answer in short bullets", path.read_text(encoding="utf-8"))
        self.assertNotIn(self.root.resolve(), path.resolve().parents, "typed words never enter the KB")
        self.assertTrue(any(path.name in step for step in out["next"]))
        self.drv("--post", "--domains", "ops", "--note", "saved")
        self.assertNotIn("said_file", self.pre(), "already saved: not listed again")

    def test_the_environment_switches_it_off_over_the_config(self):
        transcript(self.claude, "sess-a", [typed_row("always answer in short bullets")])
        self.config(save_said=True)
        self.assertNotIn("said_file", self.drv("--pre", env={"SAVE_SAID": "0"})[1])
        self.config(save_said=False)
        self.assertNotIn("said_file", self.pre())
        self.assertEqual(self.lists(), [])


if __name__ == "__main__":
    unittest.main()
