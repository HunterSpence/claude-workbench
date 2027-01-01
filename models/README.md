# The embedding model file

This folder is about document search, not about Claude or GPT models. Those are in the [catalog](../CATALOG.md#models-effort-and-routing).

`find-embedding-model.zip` (about 61 MB) is the small public model that the `find` skill uses to search by meaning: a quantised export
of bge-small-en-v1.5, MIT licence, with its notice inside. You need it only where huggingface.co is blocked. Otherwise the skill
downloads the same files itself. How to import it: [the model section](../docs/updates/meaning-search-model.md).
