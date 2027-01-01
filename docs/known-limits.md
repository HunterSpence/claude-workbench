# Known limits

What this release does not do, or does only partly, and why. Read it before you promise a feature to a colleague. Fixes for things that should work are in `docs/troubleshooting.md`.

## Capture, meetings and mail
- **Teams and Outlook on the web are not capture sources yet.** Those web apps read their data with POST requests,
  and capture aborts any request that is not a GET. A later release may add a short allowlist of read-only POST
  endpoints per source; that needs a live tenant to design and test.
- **Meeting Recap download is not automated,** for the same reason. Meeting transcripts reach the knowledge layer
  two ways: you click Download in Teams and save the file in the drop folder (`<DATA>/captured/_drop/meetings/`),
  and `ingest` does the rest; or the Graph route, once IT enables it.
- **A transcript you can only view is not extracted.** The organiser's download control and the tenant's
  transcript settings decide what ingest can read.
- **Graph access to transcripts is off by default in most tenants.** The Graph route then stops with an ask-IT text
  (`docs/admin-asks.md`, section 3).
- **Classic Outlook covers its cached window only** (the period your Outlook keeps offline). New
  Outlook has no object model, so use the Graph route there. A security prompt or a programmatic-access block is a
  hard stop.
- **Mail and meeting ingest is experimental.**
- **Capture depends on the page layout.** Each source finds elements through a short selector list. When an intranet
  redesign moves them, capture stops with a report instead of guessing; the source needs a selector update.
- **A server redirect to a foreign host costs one GET** before capture notices and stops.
- **Capture needs Edge automation allowed.** If policy disables `RemoteDebuggingAllowed`, capture cannot run; if
  `HeadlessModeEnabled` is off, it runs in a visible window.
- **No recording.** Nothing in the kit records audio, video or the screen of a meeting.

## Platform and network
- **Native Windows has no command sandbox.** Claude Code's sandbox works in WSL2 only, so run unfamiliar code there.
  For the same reason `sandbox.failIfUnavailable` stops Claude Code at startup on native Windows: the vendor's sandbox page
  says the sandbox does not run there, so with that setting Claude Code exits. Leave it out of a profile for Windows
  machines (`settings/SETTINGS.md`).
- **SOCKS proxies are not supported by Claude Code.** A proxy that needs NTLM or Kerberos needs a gateway that speaks
  it; the capability report marks HTTP 407 as `proxy-auth` and re-tests it once with negotiate authentication.
- **GitHub Enterprise Server and MCP:** the hosted GitHub MCP endpoint serves github.com and GHE.com only. On
  Enterprise Server use the `gh` CLI (the `github` skill); the local server there is experimental
  (`mcp/README.md`).
- **Claude Code's own usage telemetry stays on by default.** `DO_NOT_TRACK` and `DISABLE_TELEMETRY` would also turn
  off feature-flag fetching and with it some features, so the profiles leave them unset; setup sets `DO_NOT_TRACK=1`
  only for the tools it runs (`settings/SETTINGS.md` has the list if your policy requires telemetry off).
- **A laptop that sleeps can end a long unattended run.** On modern-standby hardware Windows quiesces the network in sleep
  unless Remote Desktop or a background app needs it, so a headless run or an SSH session can drop when the lid closes or
  the idle timer fires. The kit does not change power settings, and a managed power policy may override yours; the digest
  `kb-template/_shared/digests/windows-shell.md` has the checks.
- **The save lock belongs to one machine.** The lock, flags and snapshots live under the workbench folder, not in the
  knowledge base, so a synced folder never holds a live lock. The same fact means two machines that save into one synced
  knowledge base do not wait for each other: save from one at a time.
- **The deep doctor tests the shipped template, not your notes.** Its retrieval and link-graph checks run on a sandbox copy
  of `kb-template/`; measure your own notes with `kb_health.py --eval` and cases you write.
- **The index can lag by up to a day** without the nightly task: `find` starts a background refresh when the last one
  is older than 24 hours, and its status shows the last refresh.
- **Online-only files are catalogued, not searched.** `find` never downloads them; keep a library on the device to
  search its content.

## Windows quirks setup works around (and you may meet by hand)
- winget configuration has no user or machine scope, so machine packages install one at a time.
- An elevated session cannot uninstall user-scope winget packages (error 0x8A15007D): uninstall them unelevated.
- A non-admin portable install adds its folder to the user `Path`; an uninstall can leave a trailing `;` behind.
- `wsl.exe` prints UTF-16LE without a byte-order mark, on stderr when piped, with doubled carriage returns.
- `setx` truncates long values (setup never uses it); a RunOnce command line is limited to 260 characters.

## Browser automation, failure hints and hidden text
- **The hint after a turn that ended in an API error needs a recent Claude Code.** The relay hooks (`StopFailure` and a
  prompt hook) are installed only from Claude Code 2.1.78, the first version with the event, and never under
  managed `allowManagedHooksOnly`. The bell comes from 2.1.141; before that the hint still arrives and the bell is ignored.
  `invalid_request`, `max_output_tokens` and `unknown` have no card, so they get the bell and no hint.
- **Some failures may never reach the failure hook.** It runs when a tool that started executing fails. The hooks reference
  says the event does not fire for calls rejected before execution: an unknown tool, input that fails validation, or a
  permission denial. Cards 30 (an edit refused because the file changed since it was read) and 32 (a command that prompts
  although each part is allowed) may therefore never produce the one-line hint. Search the cards by hand (guide 43). This was
  not tested live.
- **The issues log holds only what the failure hook sees, and only what its scanner knows to hide.** It records the same
  failures as the hint above, so the same blind spot, and not a call you interrupted. Each entry keeps the first ten error lines;
  credential-shaped values are replaced by the shared scanner (known key, token and password shapes), which cannot recognise every
  secret.
- **A key body with no BEGIN line is not recognised.** The credential scanners take a private key block whole (PEM and PuTTY) and
  most credential shapes by their value, but base64 lines of key material that lost their header look like any other base64
  (certificates, images, hashes), so they are not matched. The issues log keeps only ten lines per failure and cannot show a body
  that began before them.
- **tokensave's eight edit tools are not covered by the Edit rules.** `str_replace`, `multi_str_replace`, `insert_at`,
  `insert_at_symbol`, `replace_symbol`, `ast_grep_rewrite`, `replace_lines` and `delete_symbol` change files under the folder
  they are given. Approve them one at a time (`mcp/README.md`).
- **There is no guard hook; permission rules match command text, not intent.** A rule asks or denies when its text appears as a
  command, also in a part of a compound command. It does not see what a program does, or a command that is spelled or started
  another way:
  - aliases and functions, a `bash -c` string or a script file that holds the command, a command built in a variable;
  - launchers and wrappers: `xargs`, `find -exec`, `Start-Process`, a shim, `python` with `subprocess`;
  - git configuration tricks (an alias, or `pushInsteadOf`) that change what a plain `git push` does.

  A rule is a net for a mistake, not a boundary against an agent that is working to get around it.
- **The opt-in usage brake needs a usage reading.** Claude Code sends `rate_limits` to Pro and Max subscribers and behind
  a gateway with a spend limit; on a Team or Enterprise seat without one the hook does nothing. The reading is as old as
  the last status-line update, so a large fan-out can overshoot.
- **The ponytail hook sees the stock plugin only in settings files** (`enabledPlugins`). A plugin loaded with
  `--plugin-dir` or forced by managed settings is not seen, and the rules then arrive twice (about 700 extra tokens,
  once per context).
- **The deny on `active-context.md` covers the Edit tool only.** A write through Bash, PowerShell or an MCP tool is not stopped.
- **A managed `allowManagedPermissionRulesOnly` makes the kit's permission rules inert.** Claude Code then honours only the
  organisation's rules; the managed-policy snapshot reports it as `permissions_locked`, and the kit cannot change it.
- **The first update trusts the repository you name.** `release-source.json` ships with an empty `repo` on purpose, so the first update
  uses the repository named in your message and remembers it (`kit_repo`). The SHA-256 comes from the same release: it shows the
  download is intact, not who published it. Give the link of the release page your kit came from; release signing is deferred.
- **The hidden-text check is a screen, not a guarantee** (`plugins/workbench-core/skills/office-render/scripts/hidden_text.py`).
  It does not see text under a picture, a pattern or other text; an OCR layer that differs from its image; PDF annotations,
  form fields, attachments or XMP metadata; Word text boxes placed off the page, squeezed spacing, table-style fills,
  comments, field codes or embedded objects; or look-alike letters beyond Cyrillic and Greek. It does not scan `.pptx`,
  `.xlsx`, HTML or mail files. Instructions written in plain view pass, because they are not hidden, and a faint
  watermark is reported as hidden text. Ingest does not run it: check a file by hand before it enters the flow
  (`plugins/workbench-capture/skills/ingest/references/quarantine.md`, guide 52).

## Models and evidence
- **Business skills trigger less reliably on the smallest model.** The workbench-biz evals pass every case on the
  mid-tier model; on the small model some skills (policy Q&A, spreadsheet analysis) are not always invoked, so name
  the skill (`/workbench-biz:<skill>`) when you use the small model.
- **Quality picks rest on published benchmarks only.** The kit's own runs set cost and configuration; their quality
  observations are listed as direction-only internal rows that never rank a pick (`docs/model-routing.md`).
- **The routing table can only choose among models your organisation allows.** A row whose first model is not
  allowed falls back down its chain; SessionStart marks a fallback row with `*`.
- **The `haiku` alias reaches Haiku 5.5 only on the Anthropic API.** On Claude Platform on AWS, Bedrock, Vertex and Foundry
  the alias (`scout` uses it) and the background model still resolve to the previous small model; pin the provider's id with
  `env.ANTHROPIC_DEFAULT_HAIKU_MODEL` (`settings/SETTINGS.md`). The vendor recommends a recent Claude Code for Haiku 5.5, and the capability report checks the
  recommended minimum version.
- **Claude Code cannot turn thinking off** on Opus 5.6, Sonnet 5.6, the 5.5 models or the Fable models. Lower the effort
  instead (`docs/token-diet.md`).
- **The 5.6 models may not be available to you.** They need Claude Code 2.1.354 or later, some company plans stay on
  Opus 5.5 until an administrator allows 5.6, and Opus 5.6 needs 30-day data retention. The persona files name a family,
  so they run the newest allowed version; `settings/SETTINGS.md`, "Models", lists what to change by hand.
- **The routing table does not see a switch in the admin console.** Setup reads managed `availableModels` and
  `deniedModels` only, so SessionStart can name a model your organisation has turned off; Claude Code then substitutes.
- **On long office documents the newest top model is not always the best.** In the vendor's own results Opus 5.6 at
  maximum effort scores below Opus 5.5 on long Word, slide and spreadsheet deliverables and on a clinical-record test
  (E49 in `docs/model-routing.md`). Test your own work before you move a document agent.
- **Scripts that call the API need changes for the 5.6 models.** Thinking is always on, so a reply can start with a
  thinking block (`content[0].text` fails); a forced `tool_choice`, `temperature`, `top_p`, `top_k` and a prefill return
  400; editing an earlier turn returns 400; structured output can stop with `schema_enforcement_failed`
  (`docs/knowledge/models-and-effort.md`).
- **Scripts that call the API need changes for Haiku 5.5.** `top_k`, most `temperature` and `top_p` values, thinking
  budgets and assistant prefill are rejected; thinking counts against `max_tokens`; a safety refusal and a cut-off
  reply arrive as a normal response with a stop reason, and there is no server-side fallback; Priority Tier is not
  supported. Bug cards 61 to 64 cover these (`kb-template/_shared/bug-cards.md`).
