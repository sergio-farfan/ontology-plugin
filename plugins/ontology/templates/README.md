# Ontology

A machine-checked knowledge graph: entities with stable ids, typed relations between them, and a narrative per domain.

| Path | What it is |
|---|---|
| `schema.yaml` | The classes and relation types; the build rejects anything not listed |
| `graphs/<domain>.yaml` | One file per domain: `domain:`, `entities:`, `relations:` |
| `NOTES-<domain>.md` | Optional narrative per domain; inline-code ids become links in the vault |
| `ontology.yaml` | The folder layout, read by the engine |
| `build.py` | The engine (copied in by the ontology plugin): validate, export, show, search |
| `exports/` | Generated: graph.json, graph.dot, INDEX.md, vault/ (open in Obsidian) |
| `inbox.md` | Optional queue of finished sessions to record, written by the plugin when the inbox is on |

```bash
python3 build.py                     # validate and regenerate exports
python3 build.py show <id> --depth 2 # an entity and its neighbours
python3 build.py search <terms>      # find entries
```

Conventions: ids are stable (rename the label, never the id); prefer a specific relation type over related_to; quote
attribute values that contain a comma, colon or #; dates in UTC; mark inferences as such; never store secrets.
