---
name: mcp-builder
description: "Build an MCP server, or wrap an existing REST or OpenAPI API as curated MCP tools, and test it."
license: MIT
compatibility: Python 3.10 or newer for the scripts; the generated project needs the MCP SDK (pinned) or Node.js.
disable-model-invocation: true
---

# mcp-builder

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

> Python: `${user_config.python}` is the interpreter chosen when the plugin was installed. If it appears unreplaced (the
> skill was copied in without the plugin), use `py -3` on Windows and `python3` on Linux, macOS and WSL, never the Microsoft
> Store `python` stub.

Take the user from "I want Claude to reach system X" to a tested server. The scripts here are stdlib only; the generated
project needs the SDK. Reasoning and the failure catalog: `docs/engineering/mcp-servers.md`.

**Never:** put a credential value in a file, a log or a test; build one tool that mixes reads and writes or takes a `method`
argument; accept caller identity as a tool argument; pass the caller's token to another service; write to stdout from a stdio
server; use an unpinned SDK. Ask before you add a connector to a shared organization.

## 1. Interrogate, then recommend
Ask: which system, who uses it (web users, Claude Code, both), how many actions, how upstream authenticates, whether calls are
per user or one service identity, how sensitive the data is. Then pick one:
- **No server:** a skill covers procedure and formatting.
- **Vendor server:** an existing first-party remote server beats building one.
- **Remote HTTP server:** anything web users touch.
- **Local stdio server:** developer tools on one machine only.
Existing REST or OpenAPI API to wrap: go to "Wrap an existing API" below; it replaces sections 2 and 3.

## 2. Plan the tools before any code
Write a table: tool name, read or write, annotations, input schema, page budget. Check it against `references/tool-design.md`
(5 to 15 tools, workflow-shaped, no identity argument). If you already have a tools/list dump, lint it:
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/lint_tools.py" tools.json
```
It flags long names, catch-all request tools, read and write mixing, missing `title` or hints, `$ref`/`anyOf`/`oneOf`/`allOf`/`const`,
identity-like arguments and instructing descriptions. Exit 1 on any finding.

## 3. Scaffold
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/scaffold_server.py" --lang py --name my-server --auth none --out ./my-server
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/scaffold_server.py" --lang ts --name my-server --auth header --http --out ./my-server
```
`--auth none|header|oauth`; `header` and `oauth` protect the HTTP channel, so they need `--http`. Python pins `mcp==2.3.0`;
TypeScript pins `@modelcontextprotocol/server@2.3.1` and `typescript` exactly. Output: the server (wiring), `engine` (plain
functions), `schemas` (flat-schema helpers), unit, contract and injection tests, an eval question file, a README with the
surface matrix and environment contract, and `.github/workflows/ci.yml` (tests plus the Inspector for `--http`).
Replace the in-memory example records with the real system, then rename the tools to match the plan.

## Wrap an existing API
Turn an API into 5 to 15 workflow tools. The product is the curation, not a mirror of the endpoints. Reasoning, GraphQL
and proxy rules and private-host access: `docs/engineering/api-bridges.md`.

**Refuses:** a catch-all `api_request(method, path)` in any spelling; forwarding the caller's token upstream; identity from a
tool argument or an unsigned header; credentials, cookies or headers as tool arguments; one tool that mixes reads and writes.

**Inventory.** Method, path, parameters (`*` = required), body fields, auth and a response-size hint. JSON documents; YAML needs PyYAML.
No spec? Write one row per operation you might need, from the vendor's reference.
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/openapi_inventory.py" openapi.json          # table
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/openapi_inventory.py" openapi.json --json   # for tooling
```
**Curate.** Copy `${CLAUDE_SKILL_DIR}/templates/worksheet.md` and decide each operation: keep, merge into a workflow tool, or drop; read or
write; a name; why a model needs it; a byte budget. Drop by default. A draft for reference only (it is marked `_draft` and the
bridge refuses it until you curate it: merge chatty reads, flip a write on deliberately, write real descriptions, delete the marker):
```bash
"${user_config.python}" "${CLAUDE_SKILL_DIR}/scripts/openapi_draft.py" openapi.json --out draft.json
```
**Build.** Copy `${CLAUDE_SKILL_DIR}/templates/bridge-python/` into the project (`bridge.py`, `worksheet.py`, `tests/`), put the curated
`worksheet.json` beside them, then check it against the spec:
```bash
"${user_config.python}" worksheet.py worksheet.json --spec openapi.json     # prints "worksheet ok" or the reasons
```
Environment contract (full table in the template README): `UPSTREAM_BASE_URL` (https; http only for localhost),
`UPSTREAM_TOKEN` (the bridge's own service credential, from the environment, never a file), `UPSTREAM_TIMEOUT`, `UPSTREAM_RETRIES`,
`BRIDGE_WORKSHEET`. Upstream failures become `isError` with the status and a hint; `Retry-After` is honoured up to a cap; redirects
are not followed; oversized responses are errors that ask for a narrower request. Free text under `text_fields` is labelled as untrusted data.

**Test.** `python -m unittest discover -s tests` in the project runs the generated contract test (tool set equals worksheet,
annotations match modes, flat schemas, unknown arguments refused). Then run the bridge against the real API with a read-only
credential and confirm that a write endpoint you did not curate in is unreachable.

**Serve.** Developer clients with a private host: `${CLAUDE_SKILL_DIR}/templates/bridge-stdio-ssh.json` (replace the `<host>`
placeholders). Web connectors, HTTP and auth: scaffold with section 3 (`--http --auth ...`), reuse `build_tool()` and
`worksheet.py`, and follow the deploy checklist. Proxying another MCP server, or GraphQL: the rules are in
`docs/engineering/api-bridges.md` (text only; no code ships).

## 4. Test, cheapest first
Unit, then in-memory contract and injection tests (generated), then the protocol layer with the pinned Inspector CLI, then the
real client. Details and exit codes: `references/testing.md`. Python: `python -m unittest discover -s tests`.
TypeScript: `npm install --ignore-scripts && npm run build && npm test`. Assert on `isError`, never on the HTTP status.
Test the test: break one registration and confirm the suite goes red.

## 5. Auth, deploy, hosts
- Auth pattern and Claude's OAuth client rules: `references/auth.md`.
- Deploy checklist for web connectors: `references/deploy.md`.
- What each host supports and its limits: `references/hosts.md`.

## 6. Eval set
Write ten independent, read-only, multi-call questions with stable, verifiable answers in `evals/questions.xml`. Run them
headless (`claude -p` with the server configured) and read which tools the model chose.

## Portability
The guidance and the lint work in a chat that only has a pasted tools/list. Scaffolding needs code execution or Claude Code.
