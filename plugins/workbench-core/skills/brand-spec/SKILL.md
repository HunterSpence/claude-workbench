---
name: brand-spec
description: "Old name: now part of ui-build. Starts its brand interview, which writes BRAND_SPEC.md."
disable-model-invocation: true
---

# brand-spec (moved)

> **In Codex** nothing fills in `CLAUDE_SKILL_DIR`, `CLAUDE_PLUGIN_ROOT` or `user_config.python`. Read them as: the folder of this
> SKILL.md, the folder two levels above it, and your Python 3.10 or later. Never look for these paths in the working directory.

This is now a part of the `ui-build` skill. Read `${CLAUDE_SKILL_DIR}/../ui-build/references/brand-spec.md` and follow it from step 0:
one question at a time, then `BRAND_SPEC.md` with locked design tokens. If that file is not there, `ui-build` is not installed beside
this skill: say so and stop.
