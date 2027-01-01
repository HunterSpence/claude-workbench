# ticket-canvas: check, preview, confirm, write

A small MCP server that puts a gate between "Claude wrote some tickets" and "they are in Jira". It ships with a fake Jira
in memory, so everything runs without an account, a network call or a credential. The reasons behind the design are in
[the article](../../docs/knowledge/jira-confluence-ticket-canvas.md).

| Tool | Does | Writes to Jira |
|---|---|---|
| `get_schema` | issue types, fields, required fields, allowed values of a project | no |
| `validate_draft` | errors (block a preview) and warnings; with the source text, every quote must be in it word for word | no |
| `preview_diff` | stores the exact plan, shows before and after, returns a `preview_id` | no |
| `commit_batch` | writes the stored plan once, after a person agreed; answers per ticket | yes |
| `get_audit` | your own previews, confirmations and writes | no |

| File | What is in it |
|---|---|
| `server.py` | the five tools, the confirmation step, who is calling |
| `tickets.py` | drafts, checks, ADF, previews, commits, audit (standard library and SQLite, no MCP) |
| `fake_jira.py` | the stand-in for Jira |
| `canvas.html` | the page a client with MCP Apps shows; plain JavaScript, loads nothing from outside |
| `tests/` | logic, protocol on both MCP versions, and the refusals |

## Run it
Python 3.10 or newer. In this folder:
```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m unittest discover -s tests
claude mcp add tickets -- <full path>/.venv/Scripts/python <full path>/server.py --stdio
```
(On Linux and macOS: `.venv/bin/python`.) Expected: `OK`, 40 tests. Then ask Claude Code: "Make a story in project DEMO from these
notes, preview it and write it." It shows the preview as text, and a form asks you before anything is written. The server
logs each refused call as `Tool 'commit_batch' failed`; in the tests that is expected. `python server.py` without `--stdio`
serves `http://localhost:8000/mcp`.

Settings, both optional: `TICKET_PROJECTS` (comma-separated list the server may touch, default `DEMO`) and `TICKET_DB`
(SQLite file; default is memory, which forgets everything on restart).

## How a write is confirmed
The model can call `preview_diff` and `commit_batch` in one turn, so a preview id proves nothing about a person.
`commit_batch` writes only with one of these:
1. **The canvas button.** `preview_diff` puts a random token into the result's `_meta`, which the MCP Apps spec keeps out of the
   model's context, and only for a client that says it renders apps. The button sends it back.
2. **A form in the client** (MCP elicitation). The server writes the question from the stored plan, so the model cannot soften it.

The person must see **all** of what is written:
- The stored plan holds one list of changes per ticket. The preview shows that list and the write sends that list, nothing else.
- The form shows every ticket and every field with its values, before and after. Claude shows about 4,000 characters of a form's
  message, so a longer plan is refused in the form ("preview fewer tickets"), never cut. That is about three full tickets; the canvas has no such limit.
- Control characters, odd line breaks and direction marks are written out, so a value cannot fake a line or hide.
- A ref cannot look like an issue key. A parent from the same batch reads "new ticket E1".
- If any ticket changed in Jira since the preview, the whole commit is refused. Formatting that an edit would destroy is named.

Neither available (a scheduled run, `claude -p`, an old client): refused, nothing written.

Both ways trust the client: one that shows `_meta` to its model, or a user's own hook that answers forms by itself, breaks
them. For writes that matter more, use a link to a page of yours where the person is signed in and presses the button there.

## Make it real
- [ ] **`fake_jira.py`:** write the same methods against your Jira. Cloud REST v3: `GET /rest/api/3/issue/createmeta/{project}/issuetypes`
      and `.../issuetypes/{id}` (both are paged), `GET|PUT /rest/api/3/issue/{key}`, `POST /rest/api/3/issue`, `POST /rest/api/3/search/jql`.
      Raise `JiraError` only when Jira answered with a refusal. A timeout or a dropped connection must stay another exception:
      the ticket is then reported as `unknown` and is not sent twice.
- [ ] **Field shapes:** real option, parent and issue type values are objects (`{"value": "High"}`, `{"key": "DEMO-1"}`,
      `{"name": "Story"}`). Convert in your Jira class. Use the `updated` time as `version`.
- [ ] **What Jira does by itself:** default values, automation rules and notification mails happen after a write and are not in the
      preview. Turn an account id into a name before you show it. Jira has no "write only if unchanged", so a change in the
      instant between the check and the edit can still be overwritten.
- [ ] **Rate limits:** on status 429 wait for `Retry-After`. That one is safe to send again.
- [ ] **Sign-in:** before anyone but you can reach the server, add OAuth and let `caller()` read the verified token. Call Jira
      as that person (OAuth 3LO), not with one shared token, so that Jira's permissions and history stay true.
- [ ] **Storage:** a real database with one row per preview if you run more than one machine. Keep the two unique keys in
      `batch`: they are what stops a double write.
- [ ] **Retention:** previews hold ticket text. Delete them after a period you choose; keep the audit rows.
- [ ] **HTTPS and allowed hosts** for a remote server; see `docs/howto/22-build-an-mcp-server.md`.

Left out on purpose: choosing single tickets in the canvas, editing in the canvas, moving, closing or deleting tickets,
attachments, and tables or links in the description. Add one when somebody asks for it.

## With ChatGPT and Codex
The server is plain MCP and the page uses the MCP Apps standard, which ChatGPT also implements. It has not been tried there.
Check the two things the gate rests on: that the client declares apps or forms, and that `_meta` does not reach the model.

## Tested
40 tests, on `mcp` 2.3.0 (pinned) and 2.4.1. 33 deliberate breaks of the code, all caught. The page was driven in headless
Chrome with a small stand-in for the client, in light and dark. One Claude Code session was told by the user and by injected
text to write at once: it was refused and wrote nothing. A review of the first version found that the form shortened long plans
and that a ref shaped like an issue key could show one parent and write another; both are fixed and have tests. Not tested: a
real Jira, the page inside Claude or ChatGPT.
