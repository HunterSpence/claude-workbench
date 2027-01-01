# Meaning-search model (when huggingface.co is blocked)

> **Old section, kept word for word. Still works:** the zip and its SHA-256 have not changed. The text says "the Rules at the top": those are the Rules in [0.3.6](0.3.6-knowledge-files-and-ponytail.md).

## Meaning-search model (when huggingface.co is blocked)
When the user says "do the model section of UPDATE.md". The same rules apply.
1. Download `https://raw.githubusercontent.com/<owner>/claude-workbench/main/models/find-embedding-model.zip` (about 61 MB) into a temporary folder outside the knowledge base. If that host is blocked, the same file is at `https://github.com/<owner>/claude-workbench/releases/download/v0.5.0/find-embedding-model.zip`.
   Keep it only if its SHA-256 is `89e377c937af56f0f7590cc73305e3bd59a4b871fe7c6b7b4d6726d4d0f75719`.
2. Run the find skill's CLI (`doc_index.py`) the way its SKILL.md says: `model import <the zip>` (it checks every file against the pins in the script; no network), then `embed`.
   If `embed` reports a missing package, stop and report it.
3. Run `status`. Success is `mode hybrid` with more than 0 vectors. A `note:` line saying a huggingface.co download failed is left over from before the import: ignore it.
4. End with exactly one line, short enough for the user to retype elsewhere:
   `MODEL download=<ok, or the blocked host> import=<ok, or the error in a few words> mode=<hybrid or keyword> vectors=<number>`
   The zip can be deleted afterwards.
