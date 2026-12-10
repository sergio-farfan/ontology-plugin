---
name: use
description: Load what the ontology records about the current task, then do the task.
disable-model-invocation: true
argument-hint: "[task]"
allowed-tools: Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py search *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" show *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py show *)
---

# Use the ontology for the current task

Run each engine call as its own Bash command, exactly in the form shown (quotes included): no `cd`, no `;`, `&&`, pipes or loops, so it runs without a permission prompt.

The task: $ARGUMENTS. If that is empty and no task has been described in this session, ask for it before searching.
The ontology stays unchanged during this lookup. Engine and format: `${CLAUDE_PLUGIN_ROOT}/reference/format.md`.

1. Identify the project and the specific question or change. Collect search clues: repository name, components, file
   paths, symbols, domain terms, people.
2. Search: `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search <clue> --dir "${user_config.ontology_dir}"` for each clue and its aliases. Open the most relevant hits with `show <id>
   --depth 2` and follow links when they explain a dependency, a decision or a constraint that affects this task.
3. Pull forward what would change the approach: prior decisions and their rationale, project conventions, known failure
   modes, verified fixes, open questions. Include personal preferences only when they apply to this task.
4. Check claims about the current implementation against the project files before relying on them. Where the code and
   a recorded decision differ, flag it and keep intended and observed behaviour apart.
5. Give a brief **Relevant context** note: each point with its implication for this task and its `path#id` reference.
   If nothing relevant turns up, say so in one sentence.

Then do the task requested, whether an explanation, a plan or an implementation. Ask a follow-up only if a missing
detail blocks real progress.
