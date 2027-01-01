---
name: build-github-repo
description: "Create, repair or audit a GitHub repository (new repo, set up this project, repo hygiene, stale branches): README, AGENTS.md, CLAUDE.md, ignore and attribute files, licence, one check command, CI and settings. Audit mode only reports."
license: MIT
compatibility: git and the GitHub CLI (gh), signed in. Without gh, the file work still applies and settings are reported as not checked.
---

# build-github-repo

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

Pick the mode from the request. A request to "check" or "review" a repository is **audit**: change nothing.

| Mode | Changes |
|---|---|
| audit | none; one table: item, state, fix |
| create | a new local repository, then GitHub only after the user confirms name, owner and visibility |
| repair | the missing or wrong items, on a branch, as a pull request |

Ask before: creating a remote repository, changing visibility or any setting, deleting a branch, adding a licence to
work the user may not own. An organisation's repository rules come first; never create one inside an organisation without
being asked. For pull requests and Actions use the `github` skill; reasons for each item: `docs/knowledge/github-repos.md`
in the kit repository.

## The files
| File | It holds | Fails when |
|---|---|---|
| `README.md` | what it is, for whom, quick start, where to get help; relative links | a new reader cannot run it |
| `AGENTS.md` | the exact build, test and verify commands, and what cannot be seen in the code; about 100 lines, never over 200 | it describes the code, or a command in it does not run |
| `CLAUDE.md` | the line `@AGENTS.md`, plus Claude-only notes | it is a symlink (Git on Windows may check it out as text) or a second copy |
| `.gitignore` | build output, environments, `.env`, editor files | tracked files already match it: list them |
| `.gitattributes` | `* text=auto eol=lf` (and `binary` for binary types) | line ends differ between machines |
| `LICENSE` | the owner's choice; with none, nobody may reuse the work | added without asking |
| one check command | lint and tests behind one command named in `AGENTS.md` | it passes with zero tests found |
| `.github/workflows/ci.yml` | runs that same command on pull requests and the default branch, with read-only `permissions` | it runs something else than the local check |

Small private repository: README, AGENTS.md, CLAUDE.md, `.gitignore`, one check command is enough. Skip code owners,
codes of conduct and empty documentation folders unless someone asks.

## Audit commands (all read-only)
```bash
git ls-files                                   # which of the files exist, and what should not be tracked
git ls-files -ci --exclude-standard            # tracked although ignored
git ls-files --eol | grep -E 'i/crlf|i/mixed'  # line ends in the index
gh repo view --json visibility,defaultBranchRef,licenseInfo,description
gh api repos/{owner}/{repo} --jq '{delete_branch_on_merge, allow_auto_merge, security_and_analysis}'
gh api repos/{owner}/{repo}/rulesets --jq '.[].name'
gh pr list --state merged --limit 200 --json headRefName,number   # merged branches, squash merges too
git ls-remote --heads origin
```
Then run the check command from `AGENTS.md` and report its real output. A call that returns 403 or 404 is "not checked",
never "fine". Scan for credentials before anything is pushed or made public:
`"${user_config.python}" "${CLAUDE_PLUGIN_ROOT}/scripts/secretscan.py" <files>` (exit 0 is the only pass; the history
needs its own look, and a secret found there must be rotated, not only deleted).

## Settings (each one after the user agrees)
```bash
gh repo edit --delete-branch-on-merge              # the repository of this folder
gh repo edit --enable-auto-merge                  # only with a required check
gh api -X PUT repos/{owner}/{repo}/vulnerability-alerts  # Dependabot alerts, where there are dependencies
```
- Protect the default branch against force-push and deletion (a ruleset). Private repositories need a paid plan for it.
  Do not require reviews from yourself on a one-person repository.
- Secret scanning and push protection are free on public repositories; a private repository of a personal account needs a
  local scan instead.

## Branch cleanup
List merged branches (above), show the list, delete only what the user names: `git push origin --delete <branch>`, then
`git fetch --prune`. Never the default branch, a branch with an open pull request, or one with commits its merged pull
request did not have (`git log origin/<default>..origin/<branch>`, compared with the pull request's head commit).

## Done means
The check command passes locally and in CI (`gh run list --limit 3`), the audit table is shown again with what changed,
and anything not checked is named.
