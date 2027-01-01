# Model ids and prices (generated)

**Which model for which work, effort, company rules and API changes: [models and effort](knowledge/models-and-effort.md).** This
page holds only the two tables that the kit's own scripts and tests read. Both are written from `settings/model-evidence.json`
(key `prices`) and `settings/model-routing.json` (key `provider_ids`) by `py -3 tools/test_models_doc.py --render`. Edit the
JSON, never the tables. The routing data with its evidence rows is in [model routing](model-routing.md).

## Ids per provider

<!-- begin:ids -->
| Model | Claude API | Bedrock | Google Cloud | Foundry |
|---|---|---|---|---|
| `claude-opus-5-6` | `claude-opus-5-6` | `global.anthropic.claude-opus-5-6` | `claude-opus-5-6` | `claude-opus-5-6` |
| `claude-sonnet-5-6` | `claude-sonnet-5-6` | `global.anthropic.claude-sonnet-5-6` | `claude-sonnet-5-6` | `claude-sonnet-5-6` |
| `claude-haiku-5-5` | `claude-haiku-5-5` | `anthropic.claude-haiku-5-5` | `claude-haiku-5-5` | `claude-haiku-5-5` |
| `claude-fable-5-2` | `claude-fable-5-2` | `global.anthropic.claude-fable-5-2` | `claude-fable-5-2` | `claude-fable-5-2` |
| `claude-opus-5-5` | `claude-opus-5-5` | `anthropic.claude-opus-5-5` | `claude-opus-5-5` | `claude-opus-5-5` |
| `claude-sonnet-5-5` | `claude-sonnet-5-5` | `anthropic.claude-sonnet-5-5` | `claude-sonnet-5-5` | `claude-sonnet-5-5` |
| `claude-fable-5-1` | `claude-fable-5-1` | `anthropic.claude-fable-5-1` | `claude-fable-5-1` | `claude-fable-5-1` |
<!-- end:ids -->

## Prices

US dollars per million tokens at the vendor's list price. Cache write is the five-minute write; the one-hour write costs twice the
input price.

<!-- begin:prices -->
| Model | Input | Output | Cache write (5 min) | Cache read |
|---|---|---|---|---|
| `claude-fable-5-1` | $10 | $50 | $12.50 | $0.25 |
| `claude-fable-5-2` | $8 | $40 | $10 | $0.20 |
| `claude-opus-5-6` | $4 | $20 | $5 | $0.20 |
| `claude-opus-5-5` | $4 | $20 | $5 | $0.20 |
| `claude-sonnet-5-6` | $2 | $10 | $2.50 | $0.10 |
| `claude-sonnet-5-5` | $2 | $10 | $2.50 | $0.10 |
| `claude-haiku-5-5`, prompt up to 100K tokens | $0.10 | $0.50 | $0.125 | $0.01 |
| `claude-haiku-5-5`, prompt over 100K tokens | $0.50 | $2.50 | $0.625 | $0.05 |
<!-- end:prices -->
