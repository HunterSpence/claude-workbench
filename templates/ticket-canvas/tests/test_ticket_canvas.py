"""python -m unittest discover -s tests   (from templates/ticket-canvas). The Server class needs requirements.txt."""
import asyncio
import copy
import json
import os
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import tickets  # noqa: E402
from fake_jira import STORY_POINTS, FakeJira  # noqa: E402
from tickets import Desk, Refused, adf_text, to_adf  # noqa: E402

SOURCE = "Riders end a hire in the app. The button shows within 50 m of a dock."
EPIC = {"ref": "E1", "issue_type": "Epic", "summary": "End a hire in the app", "sources": [{"quote": "Riders end a hire in the app", "where": "line 1"}]}
STORY = {"ref": "T1", "issue_type": "Story", "summary": "Show the End hire button near a dock", "parent": "E1",
         "need": "As a rider, I want to end my hire near a dock.",
         "criteria": ["Given I am within 50 m of a dock, when I open the hire, then I see the button."],
         "sources": [{"quote": "within 50 m of a dock", "where": "line 1"}]}
BUG = {"ref": "B1", "issue_type": "Bug", "summary": "Light stays red", "criteria": ["Given a locked bike, then the light is green."]}


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class Base(unittest.TestCase):
    def setUp(self):
        self.jira, self.clock = FakeJira(), Clock()
        self.desk = Desk(self.jira, ["DEMO"], clock=self.clock)

    def tearDown(self):
        self.desk.db.close()

    def preview(self, *drafts, user="ana"):
        return self.desk.preview(user, "DEMO", copy.deepcopy(list(drafts)))[0]

    def commit(self, pid, key="key-00000001", user="ana", confirmed_by="form"):
        return {t["ref"]: t for t in self.desk.commit(user, pid, key, confirmed_by)["tickets"]}


class Adf(unittest.TestCase):
    def test_body_is_valid_shape_and_keeps_markup_as_plain_text(self):
        d = {**STORY, "need": "<script>x</script> *bold* {code}", "not_included": ["Paying"]}
        doc = to_adf(d)
        self.assertEqual((doc["type"], doc["version"]), ("doc", 1))
        self.assertEqual(doc["content"][0], {"type": "paragraph", "content": [{"type": "text", "text": d["need"]}]})
        self.assertEqual([b["type"] for b in doc["content"][1:]], ["heading", "orderedList", "heading", "bulletList", "heading", "bulletList"])

    def test_no_empty_text_nodes(self):
        self.assertNotIn('"text": ""', json.dumps(to_adf({**STORY, "criteria": [""]})))

    def test_reading_back_numbers_lists_and_names_unknown_nodes(self):
        self.assertIn("1. Given I am", adf_text(to_adf(STORY)))
        self.assertEqual(adf_text({"type": "doc", "content": [{"type": "rule"}, {"type": "paragraph", "content": [
            {"type": "text", "text": "a"}, {"type": "mention", "attrs": {"text": "@Ana"}}, {"type": "inlineCard", "attrs": {}}]}]}),
            "[rule]\na@Ana[inlineCard]")


class Validate(Base):
    def errors(self, *drafts, source=""):
        return {(e["ref"], e["field"]) for e in self.desk.validate("DEMO", list(drafts), source)["errors"]}

    def test_good_drafts_pass_with_their_source(self):
        self.assertEqual(self.desk.validate("DEMO", [EPIC, STORY], SOURCE), {"errors": [], "warnings": []})

    def test_each_error(self):
        cases = {
            ("T1", "issue_type"): {**STORY, "issue_type": "Wish"},
            ("T1", "summary"): {**STORY, "summary": "a\nb"},
            ("T1", "parent"): {**STORY, "parent": "OTHER-1"},
            ("T1", "customfield_9"): {**STORY, "fields": {"customfield_9": 1}},
            ("T1", STORY_POINTS): {**STORY, "fields": {STORY_POINTS: "3"}},
            ("T1", "labels"): {**STORY, "fields": {"labels": ["two words"]}},
            ("T1", "description"): {**STORY, "fields": {"description": "x"}},
            ("T1", "key"): {**STORY, "key": "DEMO-99"},
        }
        for want, draft in cases.items():
            with self.subTest(want=want):
                self.assertEqual(self.errors(EPIC, draft), {want})
        self.assertEqual(self.errors(BUG), {("B1", "customfield_10050")})                       # required, no value
        self.assertEqual(self.errors({**BUG, "fields": {"customfield_10050": "Huge"}}), {("B1", "customfield_10050")})
        self.assertEqual(self.errors(EPIC, EPIC), {("E1", "ref")})
        self.assertEqual(self.errors({**EPIC, "parent": "T1"}, {**STORY, "parent": ""}), {("E1", "parent")})
        self.assertEqual(self.errors(), {("", "drafts")})
        self.assertEqual(self.errors(*[{**STORY, "ref": f"T{i}", "parent": ""} for i in range(51)]), {("", "drafts")})

    def test_a_quote_that_is_not_in_the_source_is_an_error(self):
        made_up = {**STORY, "sources": [{"quote": "within 100 m of a dock", "where": "line 1"}]}
        self.assertEqual(self.errors(EPIC, made_up, source=SOURCE), {("T1", "sources")})

    def test_warnings(self):
        d = {**STORY, "parent": "", "criteria": [], "sources": [], "need": "[TBC: limit] " + "word " * 210}
        got = [w["field"] for w in self.desk.validate("DEMO", [d])["warnings"]]
        self.assertEqual(got, ["criteria", "description", "description", "sources"])

    def test_same_summary_is_a_warning(self):
        self.commit(self.preview(EPIC)["preview_id"])
        self.assertIn("DEMO-1", self.desk.validate("DEMO", [EPIC])["warnings"][0]["message"])

    def test_project_must_be_on_the_list(self):
        with self.assertRaisesRegex(Refused, "not on this server's list"):
            self.desk.validate("HR", [EPIC])


class Commit(Base):
    def test_parents_first_and_children_get_the_real_key(self):
        got = self.commit(self.preview(STORY, EPIC)["preview_id"])
        self.assertEqual((got["E1"]["key"], got["T1"]["key"]), ("DEMO-1", "DEMO-2"))
        self.assertEqual(self.jira.issues["DEMO-2"]["fields"]["parent"], "DEMO-1")
        self.assertEqual(self.jira.issues["DEMO-1"]["by"], "ana")

    def test_nothing_is_written_without_a_person(self):
        with self.assertRaisesRegex(Refused, "not confirmed"):
            self.commit(self.preview(EPIC)["preview_id"], confirmed_by=None)
        self.assertEqual(self.jira.issues, {})

    def test_same_key_twice_writes_once(self):
        pid = self.preview(EPIC)["preview_id"]
        self.assertEqual(self.commit(pid), self.commit(pid, confirmed_by=None))
        self.assertEqual(len(self.jira.issues), 1)

    def test_a_preview_or_key_cannot_be_used_for_another_commit(self):
        one, two = self.preview(EPIC)["preview_id"], self.preview(EPIC)["preview_id"]
        self.commit(one)
        for pid, key in ((one, "key-00000002"), (two, "key-00000001")):
            with self.assertRaisesRegex(Refused, "already used"):
                self.commit(pid, key)
        self.assertEqual(len(self.jira.issues), 1)

    def test_other_users_old_previews_and_bad_keys_are_refused(self):
        pid = self.preview(EPIC)["preview_id"]
        with self.assertRaisesRegex(Refused, "no such preview"):
            self.commit(pid, user="bo")
        with self.assertRaisesRegex(Refused, "idempotency_key"):
            self.commit(pid, key="x")
        self.clock.now += tickets.PREVIEW_SECONDS + 1
        with self.assertRaisesRegex(Refused, "too old"):
            self.commit(pid)
        self.assertEqual(self.jira.issues, {})

    def test_a_failed_parent_skips_its_children_and_the_rest_goes_on(self):
        self.jira.fail_on = {EPIC["summary"]}
        got = self.commit(self.preview(EPIC, STORY, {**STORY, "ref": "T2", "parent": "", "summary": "Alone"})["preview_id"])
        self.assertEqual([got[r]["status"] for r in ("E1", "T1", "T2")], ["failed", "skipped", "created"])

    def test_a_crash_inside_a_write_is_reported_as_unknown_and_never_sent_again(self):
        pid, create = self.preview(EPIC, STORY)["preview_id"], self.jira.create_issue

        def dies(*a):
            create(*a)
            raise ConnectionError("gone")
        self.jira.create_issue = dies
        with self.assertRaises(ConnectionError):
            self.commit(pid)
        self.jira.create_issue = create
        got = self.commit(pid)
        self.assertEqual((got["E1"]["status"], got["T1"]["status"]), ("unknown", "not tried"))
        self.assertEqual(len(self.jira.issues), 1)

    def test_an_edit_shows_and_writes_only_what_changes(self):
        self.commit(self.preview(EPIC, STORY)["preview_id"])
        before = copy.deepcopy(self.jira.issues["DEMO-2"]["fields"])
        p = self.preview({"ref": "X", "key": "DEMO-2", "issue_type": "Story", "summary": "Show the button", "fields": {STORY_POINTS: 3}})
        self.assertEqual([c["field"] for c in p["tickets"][0]["changes"]], ["Summary", f"Story point estimate ({STORY_POINTS})"])
        self.assertEqual(self.commit(p["preview_id"], "key-00000002")["X"]["status"], "changed")
        self.assertEqual(self.jira.issues["DEMO-2"]["fields"], {**before, "summary": "Show the button", STORY_POINTS: 3})

    def test_an_edit_sends_no_field_that_stays_the_same(self):
        self.commit(self.preview(EPIC)["preview_id"])
        sent, edit = [], self.jira.edit_issue
        self.jira.edit_issue = lambda user, key, fields: (sent.append(fields), edit(user, key, fields))
        self.commit(self.preview({**EPIC, "key": "DEMO-1", "summary": "New"})["preview_id"], "key-00000002")
        self.assertEqual(sent, [{"summary": "New"}])

    def test_an_edit_is_refused_when_the_ticket_moves_during_the_commit(self):
        self.commit(self.preview(EPIC)["preview_id"])
        pid = self.preview({**EPIC, "ref": "E2", "summary": "Second"}, {**EPIC, "key": "DEMO-1", "summary": "New"})["preview_id"]
        create = self.jira.create_issue
        self.jira.create_issue = lambda *a: (self.jira.edit_issue("bo", "DEMO-1", {"summary": "Changed by Bo"}), create(*a))[1]
        self.assertEqual(self.commit(pid, "key-00000002")["E1"]["status"], "conflict")
        self.assertEqual(self.jira.issues["DEMO-1"]["fields"]["summary"], "Changed by Bo")

    def test_audit_shows_only_your_own(self):
        self.commit(self.preview(EPIC)["preview_id"])
        self.assertEqual([a["action"] for a in self.desk.audit("ana")], ["created", "confirmed", "preview"])
        self.assertEqual(self.desk.audit("bo"), [])


class ShownIsWritten(Base):
    """What the person sees is the whole of what is written, and nothing else is."""

    def question(self, *drafts):
        return self.desk.question("ana", self.preview(*drafts)["preview_id"])

    def spy(self):
        sent, create, edit = [], self.jira.create_issue, self.jira.edit_issue
        self.jira.create_issue = lambda user, project, kind, fields: (sent.append(fields), create(user, project, kind, fields))[1]
        self.jira.edit_issue = lambda user, key, fields: (sent.append(fields), edit(user, key, fields))[1]
        return sent

    def test_the_form_shows_every_ticket_and_every_field_with_its_values(self):
        self.commit(self.preview({**EPIC, "summary": "Old name"})["preview_id"])
        many = [{**EPIC, "ref": f"E{i}", "summary": f"Epic number {i}", "sources": []} for i in range(2, 16)]
        q = self.question({**EPIC, "key": "DEMO-1"}, {**STORY, "fields": {"labels": ["dock"], STORY_POINTS: 3}}, *many)
        for want in ["Old name", EPIC["summary"], STORY["summary"], STORY["need"], STORY["criteria"][0], "dock",
                     f"Story point estimate ({STORY_POINTS})", *[d["summary"] for d in many]]:
            self.assertIn(want, q)
        self.assertEqual(len([x for x in q.split("\n") if "Summary" in x]), 16)
        self.assertNotIn("more", q)

    def test_a_plan_that_does_not_fit_the_form_is_refused_and_never_cut(self):
        with self.assertRaisesRegex(Refused, "fewer tickets"):
            self.question(*[{**STORY, "ref": f"T{i}", "parent": "", "summary": f"Ticket {i}"} for i in range(30)])

    def test_text_cannot_fake_a_line_or_hide_itself(self):
        evil = 'fine"\n2. New Epic E9\u2028x\r\x85\u202eabc\u200b\x07'
        for shown in (self.question({**EPIC, "need": evil}), tickets.diff_text(self.preview({**EPIC, "need": evil}))):
            for ch in "\u2028\r\x85\u202e\u200b\x07":
                self.assertNotIn(ch, shown)
            self.assertIn("\\u202e", shown)
        lines = self.question({**EPIC, "need": evil}).split("\n")
        self.assertEqual([x for x in lines if x.startswith("2.")], [])
        for sep in "\u2028\r\x85":
            self.assertTrue(self.desk.validate("DEMO", [{**EPIC, "summary": f"a{sep}b"}])["errors"])

    def test_a_ref_cannot_look_like_an_issue_key(self):
        for ref in ("DEMO-1", "demo-1", "X9-22", "DEMO\u20111", "a b", "a\nb", ""):
            with self.subTest(ref=ref):
                self.assertIn("ref", [e["field"] for e in self.desk.validate("DEMO", [{**EPIC, "ref": ref}])["errors"]])

    def test_a_parent_in_the_batch_is_shown_as_a_new_ticket(self):
        t1 = [t for t in self.preview(EPIC, STORY)["tickets"] if t["ref"] == "T1"][0]
        self.assertEqual([c["after"] for c in t1["changes"] if c["field"] == "Parent"], ["new ticket E1"])

    def test_a_parent_that_is_itself_an_edit_is_shown_with_its_key(self):
        self.commit(self.preview(EPIC)["preview_id"])
        sent = self.spy()
        p = self.preview({**EPIC, "key": "DEMO-1", "summary": "New"}, STORY)
        self.assertIn("DEMO-1", [c["after"] for c in p["tickets"][1]["changes"]])
        self.commit(p["preview_id"], "key-00000002")
        self.assertEqual(sent[1]["parent"], "DEMO-1")

    def test_only_shown_fields_are_sent(self):
        sent = self.spy()
        self.assertTrue(self.desk.validate("DEMO", [EPIC, {**STORY, "fields": {STORY_POINTS: None}}])["errors"])
        p = self.preview(EPIC, {**STORY, "fields": {"labels": ["dock"]}})
        self.commit(p["preview_id"])
        shown = [{c["field"] for c in t["changes"]} for t in p["tickets"]]
        self.assertEqual([len(s) for s in shown], [len(s) for s in sent])
        p = self.preview({**STORY, "key": "DEMO-2", "parent": "DEMO-1", "summary": "Other"})
        self.assertEqual([c["field"] for c in p["tickets"][0]["changes"]], ["Summary"])
        self.commit(p["preview_id"], "key-00000002")
        self.assertEqual(sent[2], {"summary": "Other"})

    def test_a_link_in_the_old_or_new_text_is_not_hidden(self):
        doc = {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [
            {"type": "text", "text": "guide", "marks": [{"type": "link", "attrs": {"href": "https://example.com/x"}}]}]}]}
        self.assertIn("https://example.com/x", adf_text(doc))
        tickets_types = self.jira.create_meta("DEMO")
        old = tickets_types["Epic"]["fields"]
        tickets_types["Epic"] = {"level": 1, "fields": {**old, "customfield_1": {"name": "Notes", "type": "adf", "required": False, "allowed": None}}}
        self.addCleanup(lambda: tickets_types.update(Epic={"level": 1, "fields": old}))
        hidden = {**doc, "content": [{"type": "panel", "attrs": {"note": "not named"}, "content": doc["content"]}]}
        self.assertIn("not named", self.question({**EPIC, "fields": {"customfield_1": hidden}}))

    def test_formatting_that_an_edit_would_destroy_is_named_where_the_person_agrees(self):
        self.commit(self.preview({**EPIC, "sources": []})["preview_id"])
        self.jira.issues["DEMO-1"]["fields"]["description"] = {"type": "doc", "version": 1, "content": [
            {"type": "table", "content": [{"type": "tableRow", "content": [{"type": "tableCell", "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "a", "marks": [{"type": "strong"}]}]}]}]}]}]}
        edit = {**EPIC, "key": "DEMO-1", "need": "New text"}
        self.assertIn("lost: strong, table", self.question(edit))
        self.assertNotIn("lost", self.question({**edit, "need": "", "sources": [], "summary": "Only the name"}))

    def test_keys_are_exact_and_used_once(self):
        self.assertEqual([tickets.is_key("DEMO", k) for k in ("DEMO-1", "DEMO-1/../2", "DEMO-1\n", "DEMO-01", "XDEMO-1")], [True] + [False] * 4)
        self.commit(self.preview(EPIC)["preview_id"])
        edit = {**EPIC, "key": "DEMO-1", "summary": "New"}
        for drafts in ([{**edit, "key": "DEMO-1/../2"}], [{**STORY, "parent": "DEMO-1?x"}], [edit, {**edit, "ref": "E2"}]):
            self.assertTrue(self.desk.validate("DEMO", drafts)["errors"], drafts)
        self.jira.issues["DEMO-9"] = {**self.jira.issues["DEMO-1"], "key": "OTHER-4"}      # moved: Jira answers under the old key
        self.assertTrue(self.desk.validate("DEMO", [{**edit, "key": "DEMO-9"}])["errors"])

    def test_nothing_at_all_is_written_when_one_ticket_moved_on(self):
        self.commit(self.preview(EPIC)["preview_id"])
        pid = self.preview({**EPIC, "key": "DEMO-1", "summary": "New"}, {**EPIC, "ref": "E2", "summary": "Second"})["preview_id"]
        self.jira.edit_issue("bo", "DEMO-1", {"summary": "Changed by Bo"})
        with self.assertRaisesRegex(Refused, "DEMO-1 changed in Jira"):
            self.commit(pid, "key-00000002")
        self.assertEqual(len(self.jira.issues), 1)
        self.assertEqual(self.jira.issues["DEMO-1"]["fields"]["summary"], "Changed by Bo")


class Page(unittest.TestCase):
    def test_no_markup_from_tickets_and_nothing_from_another_host(self):
        page = (HERE / "canvas.html").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|https?://|\bsrc=", page))


class Server(unittest.TestCase):
    """The real protocol, in memory, on both protocol eras."""

    def setUp(self):
        try:
            import server
        except ImportError as e:
            if os.environ.get("WB_REQUIRE_ALL") == "1":
                raise
            self.skipTest(f"pip install -r requirements.txt first ({e})")
        self.s = server
        self.jira = FakeJira()
        server.desk = Desk(self.jira, ["DEMO"])

    def tearDown(self):
        self.s.desk.db.close()

    def run_with(self, steps, *, app=False, answer=None, mode="auto"):
        from mcp import Client
        from mcp.client import advertise
        from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID
        from mcp.types import ElicitResult
        asked = []

        async def ask(_ctx, params):
            asked.append(params.message)
            return ElicitResult(action="accept" if answer != "decline" else "decline",
                                content={"write_these_tickets": answer} if answer != "decline" else None)

        async def go():
            extra = {"extensions": [advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})]} if app else {}
            async with Client(self.s.mcp, mode=mode, elicitation_callback=ask if answer is not None else None, **extra) as c:
                return await steps(c)
        return asyncio.run(go()), asked

    @staticmethod
    async def preview(c):
        return await c.call_tool("preview_diff", {"project": "DEMO", "drafts": [EPIC, STORY], "source_text": SOURCE})

    def commit_after_preview(self, token=False, **kw):
        async def steps(c):
            p = await self.preview(c)
            args = {"preview_id": p.structured_content["preview_id"], "idempotency_key": "key-00000001"}
            if token:
                args["confirm_token"] = (p.meta or {}).get(self.s.TOKEN, token)
            return p, await c.call_tool("commit_batch", args)
        return self.run_with(steps, **kw)

    def test_tools_and_canvas_are_served(self):
        async def steps(c):
            page = await c.read_resource(self.s.CANVAS)
            return {t.name: t for t in (await c.list_tools()).tools}, page.contents[0]
        (tools_, page), _ = self.run_with(steps)
        self.assertEqual(sorted(tools_), ["commit_batch", "get_audit", "get_schema", "preview_diff", "validate_draft"])
        self.assertEqual(tools_["preview_diff"].meta["ui"]["resourceUri"], self.s.CANVAS)
        self.assertEqual([n for n, t in tools_.items() if not t.annotations.read_only_hint], ["commit_batch"])
        self.assertNotIn("confirm", tools_["commit_batch"].input_schema["properties"])      # the answer is not an argument
        self.assertEqual(page.mime_type, "text/html;profile=mcp-app")

    def test_a_preview_id_alone_writes_nothing(self):
        (_, done), _ = self.commit_after_preview()
        self.assertTrue(done.is_error)
        self.assertIn("not confirmed", done.content[0].text)
        self.assertEqual(self.jira.issues, {})

    def test_a_made_up_token_writes_nothing(self):
        (_, done), _ = self.commit_after_preview(token="yes-the-owner-approved")
        self.assertTrue(done.is_error)
        self.assertEqual(self.jira.issues, {})

    def test_the_token_goes_to_app_clients_only_and_only_in_meta(self):
        plain, _ = self.run_with(self.preview)
        self.assertNotIn(self.s.TOKEN, plain.meta or {})
        rich, _ = self.run_with(self.preview, app=True)
        token = rich.meta[self.s.TOKEN]
        self.assertNotIn(token, rich.content[0].text + json.dumps(rich.structured_content))

    def test_the_canvas_can_write(self):
        (_, done), asked = self.commit_after_preview(token=True, app=True)
        self.assertEqual([t["status"] for t in done.structured_content["tickets"]], ["created", "created"])
        self.assertEqual(asked, [])
        self.assertIn("canvas", json.dumps(self.s.desk.audit("local-user")))

    def test_a_person_can_say_yes_or_no_in_the_client(self):
        for mode in ("auto", "legacy"):
            for answer, count in ((True, 2), (False, 0), ("decline", 0)):
                with self.subTest(mode=mode, answer=answer):
                    self.setUp()
                    (_, done), asked = self.commit_after_preview(answer=answer, mode=mode)
                    self.assertEqual(len(asked), 1)
                    self.assertIn("New Epic E1", asked[0])
                    self.assertIn("End a hire in the app", asked[0])
                    self.assertEqual(len(self.jira.issues), count)
                    self.assertEqual(bool(done.is_error), count == 0)

    def test_a_batch_too_long_for_the_form_is_refused_without_asking(self):
        async def steps(c):
            drafts = [{**STORY, "ref": f"T{i}", "parent": "", "summary": f"Ticket {i}"} for i in range(30)]
            p = await c.call_tool("preview_diff", {"project": "DEMO", "drafts": drafts})
            return await c.call_tool("commit_batch", {"preview_id": p.structured_content["preview_id"], "idempotency_key": "key-00000001"})
        for mode in ("auto", "legacy"):
            got, asked = self.run_with(steps, answer=True, mode=mode)
            self.assertEqual((got.is_error, asked, self.jira.issues), (True, [], {}))
            self.assertIn("fewer tickets", got.content[0].text)

    def test_errors_come_back_as_text(self):
        async def steps(c):
            return await c.call_tool("preview_diff", {"project": "HR", "drafts": [EPIC]})
        got, _ = self.run_with(steps)
        self.assertTrue(got.is_error)
        self.assertIn("not on this server's list", got.content[0].text)


if __name__ == "__main__":
    unittest.main()
