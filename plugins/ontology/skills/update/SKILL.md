---
name: update
description: Record what this session learned in the ontology - merge in place, cite sources, rebuild, report.
disable-model-invocation: true
allowed-tools: Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py search *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" show *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py show *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" validate *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py validate *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" build *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py build *)
---

# Update the ontology from this session

Run each engine call as its own Bash command, exactly in the form shown (quotes included): no `cd`, no `;`, `&&`, pipes or loops, so it runs without a permission prompt.

Typing this command is the person's consent: write the updates, then report. Ask only about a conflict you cannot
resolve from the evidence. Read `${CLAUDE_PLUGIN_ROOT}/reference/format.md` first, then the folder's own
`schema.yaml`, `ontology.yaml` and the graph file of the domain this session belongs to.

## 1. Find what is worth keeping

Durable information from the conversation and from files or outputs actually examined this session, when evidence
supports it:

- **Entities and concepts**: projects, components, tools, people, domain terms; say what each means in this project's
  context when the name alone is ambiguous.
- **Relationships**: specific, directional links, reusing the schema's relation types.
- **Decisions**: what was chosen, why, the alternatives considered, and what would justify revisiting it.
- **Working knowledge**: verified fixes, constraints, recurring workflows, preferences the person stated; scoped to
  their project.
- **Open work**: consequential unresolved questions, blockers, agreed next steps; proposed work kept apart from done work.

Leave out credentials and secrets, unnecessary personal details, raw conversation, and transient debugging noise.

## 2. Merge

- Pick the domain: the existing domain file this work belongs to, or a new `graphs/<domain>.yaml` (and, when there is
  a story to tell, `NOTES-<domain>.md`) for a new area of work.
- Before creating any entity, run `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search <name> --json --dir "${user_config.ontology_dir}"` for its name, aliases and project. Update an existing
  entry in place, keeping its id and aliases.
- Each important addition or change gets a compact `source`. Label inference. When new evidence conflicts with an entry,
  record the discrepancy; mark an older decision superseded (`supersedes`) only when the evidence shows it changed, and
  keep its rationale.
- Re-read a file just before editing it and edit with exact matches, so a concurrent change by another session makes
  the edit fail instead of overwriting it; then re-read and retry once.
- New classes or relation types go into `schema.yaml` first, only when nothing existing fits.

## 3. Verify

Run `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" build --dir "${user_config.ontology_dir}"`. Done means: it prints `OK:`, no warning names an entity you added, every relation you added
points at an existing id, and running this command again on the same session would add nothing. If an error is in an
entry this session did not touch, report it and leave it alone.

## 4. Report

Briefly: what changed (entities added or updated by id, relations added), the files touched, and any unresolved
conflict that needs the person. If the session added nothing durable, change nothing and say so.
