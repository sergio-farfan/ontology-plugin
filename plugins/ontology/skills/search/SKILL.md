---
name: search
description: Search the personal ontology for what is recorded. Use when the user names an ontology id (inc-, dec-, f-, oi- and similar) or asks what is recorded or known about a project, system, incident, decision or person.
argument-hint: "[terms]"
allowed-tools: Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py search *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" show *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py show *)
---

# Search the ontology

Run each engine call as its own Bash command, exactly in the form shown (quotes included): no `cd`, no `;`, `&&`, pipes or loops, so it runs without a permission prompt.

Run `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search $ARGUMENTS --dir "${user_config.ontology_dir}"`; with no terms, ask for them first. Add `--domain` or `--class` when the person
names one.

Show the hits as they come (`path#id`, class, domain, label, the matching attribute or line), at most 20. When one
hit clearly answers the question, also run `show <id>` and give its attributes and links. That is the whole task:
the search is read-only and ends with the results.
