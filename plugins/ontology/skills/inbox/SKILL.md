---
name: inbox
description: Record queued sessions from the ontology inbox, the ones the person picks.
disable-model-invocation: true
allowed-tools: Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" search *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py search *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" show *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py show *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" validate *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py validate *) Bash(python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" build *) Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py build *)
---

# Work through the ontology inbox

Run each engine call as its own Bash command, exactly in the form shown (quotes included): no `cd`, no `;`, `&&`, pipes or loops, so it runs without a permission prompt.

The inbox is `${user_config.ontology_dir}/inbox.md`: one line per finished session (time, folder, session id,
transcript path), written by the SessionEnd hook when `session_inbox` is on. If it is missing or empty, say so and stop.

1. List the queued sessions with their age. Flag any whose transcript is missing, and any older than 25 days: Claude
   Code deletes transcripts after `cleanupPeriodDays` (default 30).
2. Ask which to record (all, some, or none) and which to drop.
3. For each picked session, read its transcript (JSON lines; the person's prompts and Claude's replies carry the
   substance; skim tool output only where a fact depends on it) and record it exactly as `/ontology:update` does,
   following `${CLAUDE_PLUGIN_ROOT}/skills/update/SKILL.md` sections 1 to 3, with "session <id>, <date>" as the
   source.
4. Remove the handled and dropped lines from `inbox.md`; keep the header and every other line.
5. Report per session: recorded (with the ids touched), dropped, or skipped and why.
