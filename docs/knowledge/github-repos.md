---
title: Build and keep a good repository, for people and agents
topic: repo
summary: Checklists for a one-person repository, a kit that others copy from, and private repositories - README, AGENTS.md and CLAUDE.md, manifests, tests, protection, secrets - with the measured evidence and what is noise.
when: You start or tidy a repository that other people or agents will use.
status: current
tested: 2026-12-23
evidence: none of our own; public sources with dates in the page
applies_to: [claude-code, codex, claude-web, chatgpt]
take: [plugins/workbench-core/skills/build-github-repo/SKILL.md, tools/git-credscan, tools/scrub_scan.py]
---
# Build and keep a good repository, for people and agents

## In short
- Two readers: a person who asks "what is this and how do I start", and an agent that asks "how do I build, test and check". Answer both on the first screen.
- **One** file for agents: `AGENTS.md`, about 100 lines, commands and limits only. `CLAUDE.md` holds one line, `@AGENTS.md`.
- A stale instruction is worse than none: in one study agents followed an old file against the code in 90 percent of choices.
- Keep secrets out **before** the commit. GitHub does not scan ordinary private repositories for you.
- For one person most "community files" are noise.

This page rests on public sources and on reading other repositories, checked on 2026-12-23. We have not run a controlled test of our own on it.

## What we do and why
### Checklist for every repository
| # | Do | Why |
|---|---|---|
| 1 | README: what it is, for whom, how to start. No wall of badges | it is the only page everyone opens |
| 2 | The exact build, test and check commands in `AGENTS.md` | the one thing an agent cannot see from the code |
| 3 | Correct or delete an instruction in the same commit that changes the code | stale files win over code |
| 4 | Scan for secrets before the commit (`tools/git-credscan` in this kit) | after a push only a new credential helps |
| 5 | `.gitignore` and `.gitattributes` from the first day; LF line ends for text | scripts written on Windows break on Linux, hashes differ |
| 6 | Dependabot alerts on, version-update pull requests off unless you read them | alerts are free, unread pull requests are noise |
| 7 | Block force pushes and deletion of the main branch, where your plan allows it | one wrong command cannot be taken back |
| 8 | Rules without exceptions go into a hook or a build check, not into capitals | instructions are followed most of the time, checks always |

### More, for a kit that others copy from
| # | Do | Why |
|---|---|---|
| 1 | One home per fact, links everywhere else | copies drift apart |
| 2 | File names and headings with the words a reader would search | agents often guess a path instead of reading the index |
| 3 | One generated index, one line per page. No second list by hand | hand-kept lists are wrong within weeks |
| 4 | Date, tested version, evidence and status on each page. Replaced pages say so | the reader must know what still holds |
| 5 | An update file as a numbered procedure: read the version, compare, back up, apply, check, go back | the reader has local changes |
| 6 | Show changes first, never overwrite in silence | same |
| 7 | Download by commit or by a locked release, never from the moving main branch; hash the files, not GitHub's zip | the same link must give the same bytes |
| 8 | A build check for links, JSON, home folder paths and the manifest. **A check that finds zero files must fail** | an empty run looks green |
| 9 | A changelog: newest first, dated, with what breaks and what to do | a list of commits is no changelog |
| 10 | A licence at the root | without one nobody may use it |
| 11 | Small skills with the user's own words first in the description | at most three modules beat large bundles in one test |
| 12 | Raise the plugin version with every release | users keep the old copy otherwise |

### Private repositories
- One small template: README, `AGENTS.md`, `CLAUDE.md`, `.gitignore`, one check command.
- A local secret scan before each commit. Secret scanning for private repositories of a person exists only in enterprise editions.
- Archive what is dead. Give each a one-line description.
- Do not let a model write long context files for all of them in one go (see the evidence).

### Noise for one person
CODEOWNERS, required reviews by yourself, a code of conduct, issue forms, funding files, badges, `llms.txt` (97 percent of about 38,000 such files got no request in a month), empty folders for documentation types. Topics help a public repository, but
topic names are public even on a private one.

### What was measured about files for agents
| Study | Result |
|---|---|
| [ETH, 2602.11988](https://arxiv.org/abs/2602.11988) (2026-09) | no general gain in success, cost up by more than 20 percent. Overviews of the code did not help |
| [2601.20404](https://arxiv.org/abs/2601.20404) (2026-03) | with `AGENTS.md`: median run time 28.6 percent lower, 16.6 percent fewer output tokens |
| [2607.27250](https://arxiv.org/abs/2607.27250) (2026-07) | no measurable effect on correctness in Claude Code or Codex |
| [2610.30571](https://arxiv.org/abs/2610.30571) (2026-10) | 90.1 percent of choices followed a stale file over the code. One sentence, "the code wins", turned that around: 4.2 to 91.4 percent |
| [SkillsBench, 2602.12670](https://arxiv.org/abs/2602.12670) (2026-06) | curated skills +16.6 points; at most three modules beat complete bundles |
| [Vercel](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals) (2026-01, the maker's own test) | an 8 KB index in `AGENTS.md`: 100 percent passed. The same as a skill: 53 percent, 79 when told to use it |

**Our reading.** The studies disagree on whether the file helps. They agree on what hurts: old statements, many instructions at once, and prose about things the code already shows. So: short, commands, limits, and the sentence "if this file and the code disagree, the code is right; tell me".

## How it works inside
**`AGENTS.md`, a start of 15 lines:**
```markdown
# <name>: <what it does, one sentence>

If this file and the code disagree, the code is right. Say so and fix this file.

## Commands
- Install: `npm ci`
- Test: `npm test` (2 minutes; one file: `npm test -- path/to/file`)
- Check before a commit: `npm run lint && npm test`

## Limits
- Never write to `data/`. Never change `migrations/` that are merged; add a new one.
- Ask before adding a dependency.

## Not visible in the code
- `legacy/` still runs in production until March. Do not clean it up.
```
**`CLAUDE.md`:** the single line `@AGENTS.md`. Claude Code from 2.1.277 reads `AGENTS.md` by itself, but only when no `CLAUDE.md` or `CLAUDE.local.md` exists there or above; the one line works in every case. On Windows do not use a symbolic link: git may write it out as a text file.

**Sizes to stay under:** `CLAUDE.md` 200 lines (Anthropic's advice), Codex reads 32 KiB of `AGENTS.md` files together, `SKILL.md` 500 lines, a skill description 1,536 characters. Rules for one folder go into a rule file with `paths:`; `@` imports order the text but save nothing.

**A manifest for a kit:** path, SHA-256, version, target for each file. The reader's script stops at the first hash that does not match. `.gitattributes` with `eol=lf` keeps the hashes the same on Windows.

**Good examples, read on 2026-12-23**
| Repository | Worth copying | Weak |
|---|---|---|
| [obra/superpowers](https://github.com/obra/superpowers) | tagged releases, one file that lists every place of the version number | release notes of 134 KB |
| [wshobson/agents](https://github.com/wshobson/agents) | `AGENTS.md` as a map under about 150 lines, checks for dead links and drift | `CLAUDE.md` is a symbolic link; no releases |
| [trailofbits/skills](https://github.com/trailofbits/skills) | `CLAUDE.md` with one line; a check that forces version changes and forbids home paths | no releases |
| [trailofbits/claude-code-config](https://github.com/trailofbits/claude-code-config) | an installer that looks for what is already there | no licence, no changelog |

## When it fits, when it does not
| Repository | Take |
|---|---|
| A script for yourself | README of five lines, `.gitignore`, the secret scan |
| A tool a few colleagues use | the first checklist |
| A company repository | the company's template wins. Propose the `AGENTS.md` block as a pull request |
| A kit or template | both checklists |
| A large product | the first checklist and owners per folder; then required reviews do make sense |

## Take only this piece
The skill `build-github-repo` does this with you (audit, create or repair). By hand:
1. **See what is there:** `git ls-files | Select-String -Pattern 'AGENTS|CLAUDE|README|LICENSE|gitattributes'`. Read the present agent file first; it may be owned by a team.
2. **Test the commands** in it. Delete every one that fails or repair it.
3. **Cut** what the code shows: folder trees, lists of functions, framework names.
4. **Add the sentence** "the code is right" and the limits nobody can guess.
5. **Move** the text to `AGENTS.md`, leave `@AGENTS.md` in `CLAUDE.md`.
6. **Check:** in a new session ask "which command runs the tests here, and what must you never change?" Expected: your two answers, without a search through the code.
7. **Undo:** `git revert` of that commit.

## With GPT / Codex
Codex reads `AGENTS.md` from the root down to the current folder and joins them, up to 32 KiB. That is the reason for making `AGENTS.md` the home and `CLAUDE.md` the pointer.

## Tried and dropped
| Idea | Result |
|---|---|
| Two hand-kept copies, one per tool | they differed after a few weeks |
| Newest work as a dated section at the end of a long update file | readers met the old steps first. An index with a status per page replaced it |
| Notes copied under new names on the reader's machine | the links between them broke |

## Known limits
- The rankings are our judgment. The studies used other tasks and older models than yours.
- We did not check which protection rules each GitHub plan allows; rulesets on private repositories need a paid plan.

## Sources
GitHub Docs, all read 2026-12-23: [About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes),
[Best practices](https://docs.github.com/en/repositories/creating-and-managing-repositories/best-practices-for-repositories),
[Secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning),
[Rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets),
[Licensing](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository),
[Permanent links](https://docs.github.com/en/repositories/working-with-files/using-files/getting-permanent-links-to-files).
Claude Code Docs: [Memory](https://code.claude.com/docs/en/memory), [Best practices](https://code.claude.com/docs/en/best-practices), [Skills](https://code.claude.com/docs/en/skills). Codex: [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
OpenAI: [Harness engineering](https://openai.com/index/harness-engineering/) (one large `AGENTS.md` failed; about 100 lines as a map). [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). [Ahrefs on llms.txt](https://ahrefs.com/blog/llmstxt-study/).
