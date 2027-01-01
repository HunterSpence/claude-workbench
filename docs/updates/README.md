# Older update instructions

These are the sections that `UPDATE.md` held before 2026-12-23, word for word. **For a new update use [UPDATE.md](../../UPDATE.md).** They
stay here for two reasons: to see what an earlier update changed on a machine, and to undo it. Their downloads are pinned to a commit
or a tag.

**Since 2027-01-01 those commits and tags are gone:** the public history starts again at 0.5.0. What you need still works: the two sections marked
"still works" with a download (token leak, model) fall back to `main`, where the files and their SHA-256 are unchanged. Undoing an old section needs no
download. Anything else: take the same path through [UPDATE.md](../../UPDATE.md).

| Section | State | Use it today when |
|---|---|---|
| [2026-12-22: Opus 5.6 and Sonnet 5.6](2026-12-22-models-5-6.md) | replaced | you want to undo it |
| [2026-12-02: Windows kernel token leak](2026-12-02-windows-token-leak.md) | still works | Windows 11 memory grows until a reboot, and Microsoft's fix KB5132057 is not installed |
| [2026-11-29: Rust porting and stack upkeep](2026-11-29-rust-port-and-stack-upkeep.md) | replaced | you want to undo it |
| [2026-11-10: research tiers and Fable](2026-11-10-research-tiers-and-fable.md) | replaced | you want to undo it |
| [Meaning-search model](meaning-search-model.md) | still works | `find` says `mode keyword` because huggingface.co is blocked |
| [0.3.6: knowledge files and ponytail](0.3.6-knowledge-files-and-ponytail.md) | its settings still work, its downloads do not | you want the ponytail plugin settings (the explainer PDFs are in `kb-template/_shared/digests/`); its "Rules" part also belongs to the other sections |
