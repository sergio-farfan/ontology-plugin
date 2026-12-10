# Changelog

## 0.1.0 - 2026-12-09

First version.
- Engine `scripts/ontology.py` 2.0.0: validate, build (graph.json, graph.dot, INDEX.md, Obsidian vault), show with
  depth, search, init, adopt, install-engine; build lock; PyYAML 6.0.4 vendored. Exports byte-identical to build.py 1.2.0.
- Skills: setup, search, use, update, inbox.
- Hooks: PostToolUse rebuild (always on, folder only), Stop question (opt-in), SessionEnd inbox (opt-in).
