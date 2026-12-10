---
name: setup
description: Set up or check the ontology folder - choose it, adopt an existing ontology or create one, install the engine and build.
disable-model-invocation: true
---

# Set up the ontology

The configured folder is `${user_config.ontology_dir}`. Format reference: `${CLAUDE_PLUGIN_ROOT}/reference/format.md`.
Running setup twice changes nothing the second time; finish every step, then report.

The folder may be outside this session's working directories, so reading it can be refused. Then tell the person to
run `/add-dir <folder>` (or start the session in the folder) and run `/ontology:setup` again, and stop.

1. **Folder.** If the value above is empty or not a path, ask the person for the folder (default
   `~/projects/ontology`) and save it:
   `echo '{"ontology_dir":"<folder>"}' | claude plugin configure ontology@ontology-plugin --values-stdin`,
   then tell them to start a new session, because the value is read when a session starts. Stop there.
2. **Python.** `python3 --version` must be 3.10 or later; if not, say so and stop.
3. **Classify the folder** (the engine expands `~` itself; in shell commands write the absolute path):
   - missing or empty: `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" --dir "<folder>" init`
   - has `ontology.yaml`: already set up
   - has `schema.yaml` but no `ontology.yaml`: `... --dir "<folder>" adopt`. If it answers that some graph files
     have no `domain:` key, read those files' header comments and the folder README, propose a domain name, ask the
     person, then run `adopt --default-domain <name>`
   - anything else: show what is there and ask before touching it
4. **Engine copy.** `... --dir "<folder>" install-engine` copies the engine into the folder as `build.py` with
   `vendor/`, backing up an older `build.py` under `backups/`, so the folder works without the plugin.
5. **Build.** `... --dir "<folder>" build`. It must print `OK:`; on errors show them and stop.
6. **Permissions.** `/ontology:update` edits files in the folder. Unless the folder is inside the current project,
   offer to add it to `~/.claude/settings.json`: `permissions.additionalDirectories` gets the absolute path, and
   `permissions.allow` gets `Edit(//<absolute path>/**)` and `Write(//<absolute path>/**)` (two leading slashes mean
   an absolute path). Show the exact change, apply it only on a yes, and keep every existing entry.
7. **Report** in a few lines: the folder, entity and relation counts, warnings, the Obsidian vault
   (`<folder>/exports/vault`: Obsidian, Open folder as vault), and the two opt-in switches (set in `/plugin`, Installed tab, Configure) for this
   plugin, both off unless the person turned them on: `ask_at_stop` (Claude asks once at the end of a longer session
   whether to record it) and `session_inbox` (finished sessions are queued in `inbox.md` for `/ontology:inbox`).
