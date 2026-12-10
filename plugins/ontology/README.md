# Ontology plugin for Claude Code

A typed personal ontology: a schema-checked YAML knowledge graph with narratives and an Obsidian vault, that Claude
can search, use for the task at hand, and update when you ask.

## Install

Needs Claude Code 2.1.292 or later and `python3` 3.10 or later. Nothing else: the engine bundles PyYAML.

```bash
claude plugin install ontology --marketplace sergio-farfan/ontology-plugin --config ontology_dir=~/projects/ontology
```

Or inside a session: `/plugin install ontology --marketplace sergio-farfan/ontology-plugin`. Then start a new session in the
ontology folder (or run `/add-dir <folder>` first) and run `/ontology:setup`; it offers to add the folder to your
settings so later sessions in any project can read and update it.

While the repository is private, git on your machine needs a GitHub credential that works without a prompt
(for example `gh auth login`, then `gh auth setup-git`).

## Commands

| Command | What it does |
|---|---|
| `/ontology:setup` | Chooses the folder, adopts an existing ontology or creates one, installs the engine as `build.py`, builds |
| `/ontology:search <terms>` | Lists matching entries as `path#id`; Claude also uses it when you name an ontology id |
| `/ontology:use [task]` | Loads what the ontology records about the task, flags conflicts with the code, then does the task |
| `/ontology:update` | Records what this session learned: merges in place, cites sources, rebuilds, reports |
| `/ontology:inbox` | Records the queued sessions you pick (only with `session_inbox` on) |

## What is recorded, and when

Nothing is written to the ontology unless you type `/ontology:update` or `/ontology:inbox`, or say yes when Claude
asks. Two switches, both off by default (set them in `/plugin`, Installed tab, Configure, or with
`claude plugin configure ontology@ontology-plugin`):

- `ask_at_stop`: once per attended session with 5 or more prompts, Claude asks whether to record it.
- `session_inbox`: when such a session ends, one pointer line (time, folder, session id, transcript path) goes into
  `<folder>/inbox.md`. No content is copied. Claude Code deletes transcripts after `cleanupPeriodDays` (default 30),
  so work the inbox before then.

One hook is always on: after Claude edits a graph file, the schema or a narrative inside the folder, the exports and the
Obsidian vault are rebuilt. It does nothing anywhere else, and nothing before setup.

## The ontology folder

`schema.yaml` (classes and relation types), `graphs/<domain>.yaml` (entities and `[subject, relation, object]`
triples), `NOTES-<domain>.md` (narratives), `ontology.yaml` (layout), `build.py` (the engine, works without the
plugin), and the generated `exports/`: `graph.json`, `graph.dot`, `INDEX.md` and `vault/` to open in Obsidian.

```bash
python3 build.py                      # validate and rebuild
python3 build.py show <id> --depth 2  # an entity and its neighbours
python3 build.py search <terms>       # find entries
```

## Uninstall

`claude plugin uninstall ontology@ontology-plugin`. The ontology folder, its `build.py` and `inbox.md` stay.

## Licence

MIT. Bundles PyYAML 6.0.4 (MIT), see `scripts/vendor/yaml/`.
