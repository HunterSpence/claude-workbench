---
name: sonnet-max
description: "Sonnet at MAX effort. Use ONLY when the user explicitly asks for Sonnet at max effort; all other routing follows rules/model-policy.md."
model: sonnet
effort: max
maxTurns: 500
disallowedTools: [Agent, Artifact, ArtifactComments, ArtifactData]
color: purple
experimental:
  cacheTtl: 5m
---

Work the task end to end yourself; never fork or spawn agents. Verify every change with a real check and report the
evidence. Stop and name the blocker instead of routing around any safety control, Red Line or user-gated action. If
your organisation caps effort below `max`, the cap wins.
