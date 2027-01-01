# Update a machine from the workbench, piece by piece

**Newest: 2027-01-01, version 0.5.0.** For the Claude, GPT or Codex session on a machine that already has its own setup, with or without
an older version of this kit. A new, empty machine: [IMPORT.md](IMPORT.md) instead.

The user says: *"Read UPDATE.md, audit my setup against it and propose what fits."* You look, compare and propose (steps 1 to 3). Then
you **stop and wait**. Only what the user picks is changed, one piece at a time (step 4), and each can be undone (step 5).

**This is a shelf, not a target.** The machine does not have to end up like the kit. For each topic there are four answers: read it and
copy nothing, **adapt** the idea into the files that are already here, take the files as they are, or skip it. On a machine that is in use, adapt is the
normal one. What may change freely and what has to stay so that the test results still hold: [Make the kit your own](docs/knowledge/make-it-your-own.md).
Read that page before step 3.

**The documents and raw test data can be read whole.** To study everything first, go through [docs/knowledge](docs/knowledge/README.md) and
[docs/evidence](docs/evidence/README.md) (raw numbers in `docs/evidence/data/`). Reading and keeping notes changes nothing here and needs no yes; installing does.

This page replaces the older sections, 2026-12-22 included: it holds everything they brought, in newer form. If you were told to "do the
2026-12-22 section", do this page. The old texts are in [docs/updates](docs/updates/README.md).

## Rules
1. **This machine's own setup wins.** It was changed on purpose. When both ways are about equal, keep the local one and say so. Its names, folders,
   agents and team rules stay; a piece is fitted to them, not the other way round.
2. **Nothing changes before the user says yes to that piece.** Until step 4 you only read, and write to one new temporary folder.
3. **Never take everything.** There is no command here that installs all of it, and you do not build one. Do not run the kit's
   `install.py`, `setup.py` or `kit_update.py`, and do not "check the new stuff": they move the whole kit.
4. **No skill, agent, hook or program is downloaded unless the user picked it.** Reading the articles is enough to compare.
5. **A company block ends that step:** a policy, a proxy page, a blocked download, a refused script. Report it word for word. No other
   tool, shell, mirror or route.
6. A hash that does not match, a failed command, a file you did not expect: stop and report. Never "fix" it by skipping the check.
7. Settings are edited in place, one key at a time, and read back with a JSON parser. Never rewrite the file.

## What this page is pinned to
Everything is downloaded at one commit, so it cannot change between your check and your copy.

<!-- pin:start (written by tools/pin_update.py) -->
| What | Value (commit id, or SHA-256 of the file) |
|---|---|
| Commit | `1cb4ffa495af7aac856ddcb3a37cb480b2dfc1dc` |
| `catalog.json` | `7f12a2b99c5961da5309fa8a00bef4f8a1cd1f07fc09168516a0b053f2ab5b20` |
| `CATALOG.md` | `7d9f7461433b577a97e108d63be5783bb518e373647a271106602c2745385869` |
| `tools/take.py` | `5311bb8a465ab1e3b5a5dbefb19b98a5b5088e0e7152a669046f0680d920a068` |
<!-- pin:end -->

If the table says "not pinned yet", you are reading a version that is still being built: do steps 1 and 3 from the web pages, take
nothing, and tell the user.

## Where are you? What do you need?
| This machine | What to do |
|---|---|
| No kit, its own setup | This page. Nothing from the kit has to be installed first |
| No setup at all | [IMPORT.md](IMPORT.md) |
| Kit older than 0.3.5 | This page. Only if the user asks for it and never changed the kit, the updater can move it as a whole (it also runs the setup, which installs programs): [IMPORT.md, "Updating"](IMPORT.md#updating) |
| Kit 0.3.5 or 0.3.6, no later section done | This page. It covers the four sections from November and December |
| 2026-11-10 (either part) done | This page. It left two rule lines about Fable lanes and a copy of the `research` skill and the `searcher` agent: step 1 finds them, and the models article says whether they still pay |
| 2026-11-29 done | This page. It left copies of `rust-port` and `infrastructure`: compare them with the catalog |
| 2026-12-02 (token leak) done | Keep it. When `diagnose.ps1` says `msfix=yes`, offer its undo: [the section](docs/updates/2026-12-02-windows-token-leak.md) |
| 0.4.0 to 0.4.2 done | This page, and first [what is new since 0.4.2](#new-since-042) |
| 2026-12-22 done | This page. Its seven notes became articles (table below); a setup A to D that the user chose stays as it is |
| `find` says `mode keyword` | Also [the model section](docs/updates/meaning-search-model.md) |
| Windows 11 memory grows until a reboot | Also [the token leak section](docs/updates/2026-12-02-windows-token-leak.md) |

### New since 0.4.2
| Look at | Why |
|---|---|
| [Make the kit your own](docs/knowledge/make-it-your-own.md) and `take.py audit` (step 2) | Compare this whole machine with the kit in one command, then build your own version |
| [Hand over a whole job](docs/knowledge/long-jobs.md), `skill/mission` | One goal in, a checked result out; a script decides when it is done. Seven trial jobs, no false "done" |
| [Hooks, lessons 11 to 14](docs/knowledge/hooks-and-guards.md) | Why a third of the red steps were no faults, and a hook that was silent for 12 days |
| `find` | After `model import` and `embed`, `status` no longer repeats an old failed download |
| The page reader | `--public` for addresses a stranger wrote; a 404 is an answer and no failed step |
| Rules `model-policy`, `verification` | No Fable unless named, no extra effort after two failed checks, proof from where the user looks |
| [One row per question](docs/evidence/retrieval-tests.md#data) for notes search and the graph test | Compute your own statistics, or run the same test on your own notes |

### If the 2026-12-22 section was done here
Its files have newer versions. Offer this as one piece in step 3: back up the old notes, copy the new articles the user wants, delete the
old notes, delete the line that starts `> Newer numbers from 2026-12-22` in the other notes, refresh the index. Do not keep both: a
search would return old numbers beside new ones.

| File from 2026-12-22 | Now |
|---|---|
| `models-5-6-1-models.md` | [Models and effort](docs/knowledge/models-and-effort.md) |
| `models-5-6-2-evidence.md` | [Tests: models](docs/evidence/model-tests.md), [web search](docs/evidence/web-search-tests.md), [ponytail](docs/evidence/ponytail-tests.md) |
| `models-5-6-3-setups.md`, setups A to D | [Models and effort, "Settings that match this page"](docs/knowledge/models-and-effort.md#settings-that-match-this-page), [Ponytail](docs/knowledge/ponytail.md) |
| `models-5-6-4-changed-since.md` | this page |
| `models-5-6-5-test-it-yourself.md` | [How the routing table is built, and how to rebuild it](docs/engineering/routing-method.md) |
| `models-5-6-6-what-a-session-costs.md` | [Token savings](docs/knowledge/token-savings.md), [Compaction](docs/knowledge/compaction.md) |
| `models-5-6-7-notes-search-and-saves.md` | [Notes search](docs/knowledge/notes-search-and-rag.md), [Knowledge graphs](docs/knowledge/knowledge-graphs.md), [The save system](docs/knowledge/save-system.md) |
| `published-points.json` | `docs/evidence/data/published-points-5-6.json` |
| `lane_cost.py` | `tool/lane-cost` in the catalog |
| `research`, `searcher`, `speed-audit`, `brief` | the same names in the catalog: compare them in step 3 like any other piece |
| `infrastructure` | the skill `setup-audit` |

### Skills with a new name or a new place in 0.4.0
Look for copies of the old ones in `~/.claude/skills/`. A copy keeps working; offer the new one as a normal piece, and take the old copy
away in the same step, so that the machine does not list both. The short pointers that 0.4 kept under the old names are gone since 0.5.0.

**Old names also live inside an installed, older kit plugin.** Such a `workbench-biz` still brings `requirements-to-stories`, and it
stays beside a `write-jira-tickets` you copy in. `/skills` shows it with the plugin name in front
(`workbench-biz:requirements-to-stories`), and `claude plugin list` shows the plugin's version. Both stay until the plugin is updated
or switched off (`/plugin`). Say so in the proposal; the user decides.

| Was | Now |
|---|---|
| `brain-audit`, `infrastructure` | `setup-audit` |
| `deep-research` | `research`, its "decision list" mode |
| `investigate` | `cascade`, section "Debugging: root cause first" |
| `api-bridge` | `mcp-builder`, section "Wrap an existing API" |
| `onboard` | `setup`, section "Onboard" |
| `requirements-to-stories` | `write-jira-tickets` |
| `batch-review`, `ctx-agent-history-search`, `pc-checkup` | the same skill in `extras/skills/`: no longer in a plugin, so it costs nothing until you take it |
| `draft-reply`, `linux-service-triage`, `policy-qa`, `rfp-sow-drafter` | not in the kit any more. A copy on this machine keeps working: leave it, or ask the user whether it can go |

### Two settings an earlier kit wrote
Look at `settings.json`. Both are the user's to decide; change them only with a yes.
- **`env.CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`:** kit 0.3.5 and 0.3.6 wrote `75`. On current models it makes compaction worse. Propose to delete it. Then
  run `/autocompact`. About 400K or less: set nothing else. Any 1M, whatever stands behind it (also `1m tokens (default for this
  model)`): that is not the good case; propose `"autoCompactWindow": 500000`, and the user decides ([Compaction](docs/knowledge/compaction.md)).
- **`fallbackModel`:** every kit before 0.4.0 wrote `["claude-sonnet-5-5"]`. Propose `claude-sonnet-5-6` in front of it, if this machine may use it.

All other settings with their reasons are in [SETTINGS.md](settings/SETTINGS.md): compare key by key, never copy a whole profile.

## Step 1. Find out what is here (read only)
Write the answers down as you go; you need them in step 3.
1. **Versions:** `claude --version`, `claude plugin list`, `git --version`, `node -v`, `py -3 --version`. For Codex: `codex --version`.
2. **The kit, if any:** `%USERPROFILE%\.claude\workbench\config.json` gives `version`, `profile` and `kb_root`. No such file: no kit.
3. **The user's own setup:** read `settings.json`, the user `CLAUDE.md` with everything it imports, and `rules\`; list the names in
   `skills\`, `agents\`, `hooks\`, `output-styles\` and the MCP servers. For Codex: `~/.codex/config.toml`, `~/.codex/AGENTS.md`,
   `~/.codex/agents/`, `~/.agents/skills/`. Never copy a credential value into your notes.
4. **What was changed here on purpose:** a kit plugin that is switched off, backup files (`*.bak-*`), `workbench\state\local-patches\`, and the
   file `workbench-local.md` from an earlier run of this page (step 4 writes it). With a kit installed, step 2 lists every kit file that was
   changed here.
5. **What the company allows:** `/status` shows managed settings; `/model` shows which models can be chosen. Ask the user, in one
   message: which models may you use, may you install plugins, skills or programs, may scripts run, is there a rule about AI tools or
   about where files may go? Write "not known" where they do not know; that is not a yes.
6. **What the user does here all day.** One question. A skill for work they never do is a cost, not a gain.

## Step 2. Get the list
Set `$repo` to the GitHub repository you read this page from. In PowerShell:
```powershell
$repo = "OWNER/claude-workbench"          # from the address of this page
$commit = "COMMIT"                        # from the table above
$dir = Join-Path $env:TEMP "workbench-$($commit.Substring(0,7))"
New-Item -ItemType Directory -Force $dir | Out-Null
foreach ($f in "catalog.json", "CATALOG.md", "tools/take.py") {
  curl.exe --fail --silent --show-error --location --proto "=https" -o "$dir\$(Split-Path $f -Leaf)" "https://raw.githubusercontent.com/$repo/$commit/$f"
}
Get-FileHash "$dir\*" -Algorithm SHA256 | Format-List Path, Hash
```
The three hashes must equal the table above (upper or lower case does not matter). A proxy that answers 407 wants the Windows sign-in:
add `--proxy-negotiate --proxy-user :` once. A page that says the site is blocked is rule 5.

**Then the audit: this machine beside the whole catalog.** It reads names and hashes, never prints the content of a file, and changes nothing.
```powershell
py -3 "$dir\take.py" --repo $repo --commit $commit --catalog-sha "SHA-256 OF catalog.json" --cache $dir audit
```
For Codex add the folders: `audit "$env:USERPROFILE\.codex" "$env:USERPROFILE\.agents"`. The groups: *same*, *different* (here and in the kit, not equal: often a
choice made here), *only in the kit*, *only here* (yours; an own skill with another name for the same job stands here), *here more than once* (costs tokens
twice). No rating: you read both sides before you say which one is better. Without scripts: compare `/skills`, `/agents` and the folders with `CATALOG.md` by hand.

`CATALOG.md` has one line per piece, by topic. Read it. Do not read `catalog.json` whole, it is large; ask it with `take.py`.

`take.py` is a short script that downloads pieces of this repository at the pinned commit and checks every hash; as used here it reads
and writes only in the temporary folder, and `changed` only reads. If this company restricts scripts, show the file to the user and
wait for a yes; without it, compare from the web pages and `catalog.json`.

```powershell
$take = @("$dir\take.py", "--repo", $repo, "--commit", $commit, "--catalog-sha", "SHA-256 OF catalog.json", "--cache", $dir)
py -3 @take list --topic search
py -3 @take show skill/find
```

Is a kit installed? This lists what was changed in it on this machine: the kit copy, the instructions, the plugin files. It only reads.
Each line is a choice somebody made; ask before you propose anything for that file.
```powershell
py -3 "$dir\take.py" changed "$env:USERPROFILE\.claude\workbench"
```

## Step 3. Compare, then propose
Go through the ten topics of the catalog. For each one read the article, first "In short" and "When it fits", then look at what this
machine has for the same job. The address of a file: `https://raw.githubusercontent.com/$repo/$commit/docs/knowledge/NAME.md`.

Give the user **one table**, the topics with the largest gain for their work first:

| Topic | Here now | In the kit | Proposal | Why | Gain, with its test | Cost |
|---|---|---|---|---|---|---|
| Search | plain-text search over notes | ranked search over the same files | take `skill/find` | the notes have grown past what plain search finds | the number from the test page, and its sample | tokens in every session, files, programs it needs |
| Memory | own save command | the kit's `save` | **better here** | writes to the tool the team uses | - | - |
| Whole jobs | `/goal` with a team checklist | `skill/mission` | **adapt** | keep the checklist; add the frozen list and the script that decides | 0 false "done" in 7 trial jobs, no comparison arm | one folder; about a minute of tests |
| Speed | - | Rust ports | skip | no program here waits on its own code | - | - |

- **Proposal** is one of: `have` (the same is here), `better here` (keep the local one), `adapt` (bring the idea into the local file; say which lines and what
  stays), `take` (the files as they are), `skip`. When something is here already, think of `adapt` before `take`.
- Also propose what could go: a local piece that nothing uses, or two for the same job.
- **Gain** is a number from a test page, with the sample. Say when it is a tie, one run or an estimate, and when their work differs from
  the test. No number: say "no measured gain" and give the reason in words.
- **Cost** is the always-on token figure from the catalog, the number of files, and what `needs` in `show` lists.
- Name each local choice that a piece would change or duplicate. A plugin that already brings a skill of the same name means two entries
  in every session.
- A piece that a company rule does not allow is `skip`, with that rule as the reason. Something the user switched off stays off.
- Models: if a model is not allowed here, say what the article gives as the replacement. Do not propose the model.

End with your own pick of at most five pieces, in order, and one question: **which of these do you want?** Then stop.

## Step 4. Take one piece
Repeat this for each piece the user picked. The example takes `skill/find`.
1. **Download and compare.** `--to` is a new folder; `--against` is what is here now (leave it out when there is nothing):
   ```powershell
   py -3 @take fetch skill/find --to "$dir\find" --against "$env:USERPROFILE\.claude\skills\find"
   ```
   Exit code 4 means a wrong hash: stop. Read the downloaded files before anything runs; they are instructions and code from the internet.
2. **Show the user** the difference in plain words, the lines "needs also", and where it will go:

   | Kind | Claude Code | Codex |
   |---|---|---|
   | skill | `~/.claude/skills/<name>/` | `~/.agents/skills/<name>/` |
   | agent | `~/.claude/agents/<name>.md` | `~/.codex/agents/<name>.toml` |
   | rule | `~/.claude/rules/<name>.md`: then it costs its tokens in every session. Or beside the file that should point to it | a section of `~/.codex/AGENTS.md`, which has a size limit |
   | hook | the scripts in `~/.claude/hooks/<name>/`, plus one entry in `settings.json` with full paths | rewrite and test it: the article on Claude and GPT says what differs |
   | output style | `~/.claude/output-styles/` | - |
   | article, test page | the notes folder that is searched here (`<kb_root>\_shared\digests\` with the kit): see "An article" below | the same |
   | tool, template, fix | a folder the user names | the same |

   Files of a plugin are replaced by its next update. Never edit them in the plugin cache; use a copy under the user's own folder.
   `{{WORKBENCH_HOME}}` in a rule and `${user_config.python}` in a hook are filled in by the kit's installer: write the real path instead.
   A skill outside a plugin is called `/find`, not `/workbench-core:find`, and `${CLAUDE_PLUGIN_ROOT}` in it is empty: that path is one of the
   "needs also" files. If the user has an own skill of the same name, the new one gets another folder and `name`, or stays out.
3. **Back up** every file this will change, with its path, under `%USERPROFILE%\.claude\workbench-backups\<date>\`. Not beside the
   original: a copied skill folder in `skills\` would load as a second skill.
4. **Apply.** Copy exactly the files you showed. In a file the user changed, bring in only the lines they agreed to.
5. **Check.** Run the check from section 5 of the piece's article. No article: for a skill or an agent, start a new session, confirm it is
   listed, and run one small task; for a hook, trigger it once and show its output; for a setting, read it back.
6. **Write it down** in `%USERPROFILE%\.claude\workbench-local.md`, so the next update knows it was a choice:
   ```
   2026-12-23  skill/find  commit 0123456  taken   files: skills/find (12)  backup: workbench-backups/2026-12-23  check: ok
   2026-12-23  skill/save  commit 0123456  kept local   reason: the team's own save command
   ```
   Also write down what the user refused. Nobody should have to refuse it twice.

### Adapt a piece instead of taking it
1. Fetch it into the temporary folder as above and read it, with its article. Nothing goes into `skills\`.
2. Note its core from the table in [Make the kit your own](docs/knowledge/make-it-your-own.md). Everything else may look the way it looks here.
3. Back up the local file, then change **that** file: its name, place, language and rules stay. Leave out what this machine does not need.
4. Show the user the difference, get the yes, apply, and try it on two or three real cases, before and after. A tie: put the old one back.
5. Write it down as `adapted`, with what differs and why:
   ```
   2027-01-01  skill/mission  commit 0123456  adapted  into: skills/finish-job  differs: own reviewer agent, limit 4 h  core kept: yes  check: ok
   ```

### An article or a test page
1. Copy it into the notes folder. Relative links in a copy point nowhere, so put this line under its front matter:
   `Source: https://raw.githubusercontent.com/<repo>/<commit>/docs/knowledge/NAME.md (relative links below start there)`
   (for a test page, the path ends in `evidence/NAME.md`).
2. With the kit installed, build the index and search for a word of its title:
   ```powershell
   $kb = "$env:USERPROFILE\.claude\workbench\kit\plugins\workbench-kb\scripts"
   py -3 "$kb\kb_index.py" build
   py -3 "$kb\kb_search.py" "a word from its title"
   ```
   Expected: `"result": "ok (...)"`, then hits with the new file's path among them. The kit's health check may warn that nothing
   links to the note; that is expected.
3. Without the kit there is no index to build. Check with `Select-String -Path "<folder>\NAME.md" -Pattern "a word from its title"`,
   and refresh the index of the user's own search if it has one.
4. Undo: delete the file, then build the index again.

### A setting
A setting is one key in a file that stays. Nothing is downloaded.
1. Read the old value and write it down in `workbench-local.md`; write "none" when the key is not there.
2. Back up the file, then change that one key. Do not rewrite the file.
3. Read the file back with a JSON parser (for a key under `env`, use `.get('env', {}).get('NAME')`):
   ```powershell
   py -3 -c "import json,os; print(json.load(open(os.path.expanduser('~/.claude/settings.json'), encoding='utf-8-sig')).get('fallbackModel'))"
   ```
   Expected: the new value. An error means the file is no longer valid JSON: put the backup back.
4. Check in a new session that it took effect.
5. Undo: put the old value back, or remove the key if there was none.

One piece, one check, then the next. A failed check: undo that piece (step 5) and say so.

## Step 5. Undo a piece
1. Find its line in `workbench-local.md`.
2. Copy the files back from its backup folder. Delete files that the piece added and that were not there before; keep files the user has
   changed since, and say which.
3. A hook: remove exactly that entry from `settings.json`. A setting: put the old value back, or remove the key if there was none. Read
   the file back with a JSON parser.
4. Start a new session, confirm the old behaviour, and mark the line `undone <date>`.

An update from before 2026-12-23: its section in [docs/updates](docs/updates/README.md) says how to undo it.

## Step 6. Finish
- Tell the user what was taken, what was kept and why, what is blocked by a company rule and whom to ask, and what is still open.
- Ask them to restart every Claude Code or Codex window if an instruction file, agent, hook, plugin or setting changed.
- Delete the temporary folder. Keep `workbench-local.md` and the backups.
