# Extra skills: there to take, never listed by default

No plugin loads these, so they cost no context until you copy one. Take one at a time.

1. Read its `SKILL.md`. Look whether you already have a skill of that name.
2. Copy the folder to `<Claude config dir>/skills/<name>/` (or a project's `.claude/skills/<name>/`).
3. Start a new session and check that `/<name>` is in the menu. Undo: delete the folder you copied.

| Skill | What it does | Needs |
|---|---|---|
| `speed-audit` | make something faster: measure, fix the biggest share, prove the same behaviour | |
| `rust-port` | port a hot function to Rust with verification gates | Rust |
| `batch-review` | bulk review passes through the Message Batches API | an organisation API key |
| `ctx-agent-history-search` | search earlier coding sessions | the `ctx` tool |
| `pc-checkup` | read-only health check of a Windows PC (for disk and hardware: `laptop-audit` in the plugin) | Windows |
| `mission` | finish a whole job without you: workers, checkers, and a script that says when it is done | subagents, bash |

`batch-review` and `mission` carry their own tests (`python -m unittest discover -s extras/skills/<name>/scripts`).
