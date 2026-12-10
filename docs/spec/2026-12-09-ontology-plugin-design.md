# ontology-plugin: design spec

Author: Sergio Farfan | Date: 2026-12-09 | Status: draft, decisions of 2026-12-09 applied | Plugin version at release: 0.1.0 | Licence: MIT

## 1. Summary

A Claude Code plugin named `ontology` that turns the personal ontology now kept in `~/projects/ontology`
(`schema.yaml`, `graph.yaml`, `graphs/*.yaml`, `NOTES*.md`, `build.py`, Obsidian vault in `exports/vault/`)
into something any Claude Code session can search, use and update, with the ontology folder chosen by the user.

Nothing is recorded without the user's agreement. Typing an update command is that agreement; every automatic
part is opt-in and off by default.

Locations:
- Code: `~/projects/git/ontology-plugin`, private repo `github.com/sergio-farfan/ontology-plugin` (created 2026-12-09).
- Write-up and notes: `~/projects/ACE/blog/articles/ontology-plugin/` (blog repo `litmushorizons-blog`), created when
  the write-up starts.

### Command names

Plugin skills are always namespaced `/<plugin>:<skill>` ("Command name: `/<plugin>:<directory>`, so
`skills/review/SKILL.md` in `my-plugin` is `/my-plugin:review`", plugins/components). A space form such as
`/ontology update` is not possible in a plugin. The commands are:

| Command | Who starts it | What it does |
|---|---|---|
| `/ontology:setup` | user only | Chooses or confirms the ontology folder, prepares the Python environment, adopts an existing ontology or creates an empty one |
| `/ontology:search <terms>` | user, or Claude when the user names a known id or project | Lists matching entities with path, id, class and a one-line summary; no further action |
| `/ontology:use [task]` | user only | Loads the prior knowledge relevant to the current task, flags conflicts with the code, then does the task (the `load-context.md` prompt) |
| `/ontology:update` | user only | Records what this session learned (the `update-memory.md` prompt): merges in place, rebuilds, reports |
| `/ontology:inbox` | user only | Only when the session inbox is enabled: lists the queued sessions and records the ones the user picks |

## 2. Goals and non-goals

Goals:
1. One engine: validation, exports (JSON, DOT, INDEX.md, Obsidian vault), entity view and search, usable from the
   plugin and from a shell.
2. The ontology folder is the user's choice and holds only data; the plugin never writes outside it except its own data
   directory.
3. Consent: no write to the ontology without a typed command or a yes to a question Claude asked.
4. Safe in every kind of session, including unattended Herdr and rex-team agents: hooks never stall a session, never
   print noise outside the ontology, and do nothing until setup has run.
5. Existing data keeps working: on a copy of `~/projects/ontology` the engine writes exports byte-identical to
   `build.py` 1.2.0.

Non-goals (v0.1): an MCP server, RDF/OWL output, semantic or vector search, multi-user or team sharing, editing through
Obsidian (the vault stays generated and read-only), capture of tool calls as they happen.

## 3. Repository layout

The repo is a marketplace with one plugin in a subdirectory, so tests and docs stay out of the installed plugin.

```text
ontology-plugin/
├── .claude-plugin/marketplace.json      marketplace "ontology-plugin", one entry "ontology", source "./plugins/ontology"
├── plugins/ontology/
│   ├── .claude-plugin/plugin.json       name "ontology", version, description, author, userConfig
│   ├── skills/
│   │   ├── setup/SKILL.md
│   │   ├── search/SKILL.md
│   │   ├── use/SKILL.md
│   │   ├── update/SKILL.md
│   │   └── inbox/SKILL.md
│   ├── hooks/hooks.json                 PostToolUse rebuild, Stop prompt (opt-in), SessionEnd inbox (opt-in)
│   ├── scripts/
│   │   ├── ontology.py                  the engine (CLI below); Python >= 3.10, nothing to install
│   │   ├── vendor/yaml/                 PyYAML 6.0.4, pure-Python part, MIT licence kept beside it
│   │   ├── hook_rebuild.py              PostToolUse handler
│   │   ├── hook_stop.py                 Stop handler
│   │   └── hook_session_end.py          SessionEnd handler (standard library only, no PyYAML)
│   ├── templates/                       starter schema.yaml, graph file, README.md, ontology.yaml for a new folder
│   ├── README.md                        shown with the plugin
│   └── LICENSE                          MIT
├── tests/                               unittest suite and fixture ontologies
├── docs/spec/                           this file
├── .github/workflows/validate.yml      claude plugin validate --strict and the unit tests on every push
├── README.md, CHANGELOG.md, LICENSE (MIT), .gitignore
```

Names: the marketplace entry name and the manifest name are both `ontology` ("Keep the entry name and the manifest name
the same", create-marketplace). The install id is `ontology@ontology-plugin`. The version lives in `plugin.json`
only ("When plugin.json also sets version, plugin.json takes precedence and claude plugin validate warns").

## 4. Configuration

### userConfig (plugin.json)

| Key | type | default | Meaning |
|---|---|---|---|
| `ontology_dir` | `directory` | `~/projects/ontology` | The ontology folder |
| `ask_at_stop` | `boolean` | `false` | Stop hook may ask once per session whether to record it |
| `session_inbox` | `boolean` | `false` | SessionEnd hook queues a pointer to each finished session |

Documented behaviour this relies on:
- `type` may be `directory`; values appear in a dialog when the plugin is enabled and as rows in `/config`
  (manifest-reference, "User configuration").
- "The `claude plugin install` shell command never prompts for userConfig values", so `/ontology:setup` must handle
  an unset value: it asks, then tells the user to save the answer in `/config` (or runs
  `claude plugin configure --values-stdin` if that proves usable, see section 11).
- Hooks read the values from `CLAUDE_PLUGIN_OPTION_<KEY>`; shell-form hook commands reject `${user_config.*}`.
- Skill bodies use `${user_config.ontology_dir}` and `${CLAUDE_PLUGIN_ROOT}` inline, because "The variables aren't
  present in the environment of commands Claude runs through the Bash tool".

### Folder file `ontology.yaml`

Written by setup into the ontology folder; describes the data so the engine needs no hard-coded values:

```yaml
format: 1
schema: schema.yaml
graph_files: [graph.yaml, "graphs/*.yaml"]
default_domain: main      # domain of a graph file without a domain: key (graph.yaml today)
narratives: {main: NOTES.md, pattern: "NOTES-<domain>.md"}
exports: exports
```

### Plugin data

`${CLAUDE_PLUGIN_DATA}` (`~/.claude/plugins/data/<id>/`, kept across updates) holds
`state/` (Stop-prompt markers, one file per session id, pruned after 7 days). Nothing is written under
`${CLAUDE_PLUGIN_ROOT}`, which "changes when the plugin updates, so don't write state there".

## 5. The engine: `scripts/ontology.py`

One file, ported from `build.py` 1.2.0, driven by `ontology.yaml`. It imports the vendored PyYAML (pure Python; PyPI lists
version 6.0.4, licence MIT, Python >= 3.10), so it runs with any `python3` >= 3.10 and needs no venv, pip or network.
YAML files of this size parse in well under a second without libyaml. CLI:

```text
ontology.py --dir D validate                 validate only; exit 1 on errors; warnings for unlinked entities
ontology.py --dir D build                    validate, then write exports (graph.json, graph.dot, INDEX.md, vault/)
ontology.py --dir D show <id> [--depth N]    one entity, its attributes and its links to depth N (default 1)
ontology.py --dir D search <terms> [--domain X] [--class C] [--no-notes] [--limit N] [--json]
ontology.py --dir D init                     create a new ontology from templates/ (refuses a non-empty folder)
ontology.py --dir D adopt                    write ontology.yaml for an existing folder after checking it builds
```

Rules carried over from `build.py`: unique ids across files, known classes and relation types, endpoints must exist, no
null attribute values, no duplicate relations, export only after validation passes (a failed build leaves the last good
exports and vault in place). Vault rules: one note per entity, domain and narrative; `.obsidian/` never touched; every
generated note rewritten on each build.

Search: case-insensitive match of every term against id, label, attribute keys and values, and (unless `--no-notes`)
the narrative files. Ranking: exact id, id prefix, label, attribute, narrative line. Output per hit: `path#id`, class,
domain, label, the matching attribute or line. `--json` for use by the other skills, so `update` can check for an
existing entry before creating one.

Locking: `build` takes an exclusive `fcntl` lock on `<dir>/.ontology.lock` and waits up to 10 s, so two sessions
never write exports at the same time.

## 6. Skills

All skill bodies stay short ("Keep SKILL.md under 500 lines"; "every line is a recurring token cost") and call the
engine by its full path: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ontology.py" --dir
"${user_config.ontology_dir}" ...`.

| Skill | Frontmatter | Body |
|---|---|---|
| setup | `disable-model-invocation: true` | Resolve the folder (userConfig value, else ask, default `~/projects/ontology`). Check `python3` >= 3.10. Empty folder: `init`. Existing ontology: `adopt`, then `build`. Report the vault path and how to open it in Obsidian. Offer the permission step (section 8). Idempotent: a second run changes nothing. |
| search | model may invoke; description limited to "the user names an ontology id, or asks what is recorded about a project, system, incident or decision"; `argument-hint: [terms]`; `allowed-tools` limited to the engine's `search` and `show` | Run `search`, show the hits, stop. |
| use | `disable-model-invocation: true`, `argument-hint: [task]` | `prompts/load-context.md` as agreed, using `search` and `show` instead of reading INDEX.md, citing `path#id`; read-only; then the task. |
| update | `disable-model-invocation: true` | `prompts/update-memory.md` as agreed: read conventions, `search --json` before creating, merge in place, cite sources, label inferences, no secrets, then `build` and a short report. No second confirmation; asks only about an unresolved conflict. |
| inbox | `disable-model-invocation: true` | Only when `session_inbox` is on. List queued sessions (date, project, age); warn about any older than 25 days (transcripts are deleted after `cleanupPeriodDays`, default 30, settings-reference). The user picks; each picked transcript is read and recorded as `update` would; handled lines are removed. |

## 7. Hooks (`hooks/hooks.json`)

Every hook first checks that setup has run (`ontology.yaml` present in the configured folder) and exits 0 silently
otherwise.

### PostToolUse: rebuild

- Matcher `Write|Edit|MultiEdit`. Input: `tool_input.file_path` (hooks reference, PostToolUse input).
- Exits at once unless the path is inside `ontology_dir` and is a graph file, the schema or a narrative.
- Runs `ontology.py build`. On success: silent. On a validation error: returns `additionalContext` with the first
  errors, not `decision: block`, because an update in progress is often briefly invalid (an entity added, its relation
  not yet). `update` always runs a final `build` and reports its result.
- Not covered: edits made by `Bash` or outside Claude Code. `FileChanged` would cover those, but it watches literal
  file names and needs `watchPaths` from a SessionStart hook, so every session would watch the ontology and several
  could rebuild at once; left for a later version.

### Stop: "Record this session?" (opt-in, `ask_at_stop`)

- Input: `stop_hook_active`, `last_assistant_message`, `background_tasks`, `session_crons` (hooks reference, Stop input).
- Does nothing when: the option is off; `stop_hook_active` is true; the session's marker exists in plugin state; there
  are background tasks or crons (the session is paused, not done); the session looks non-interactive or is a child agent
  (detection to verify, section 11); fewer than 5 user turns so far (counted from the transcript).
- Otherwise writes the marker and returns `hookSpecificOutput.additionalContext`: "Ask the user once whether to record
  this session in the ontology. If yes, run /ontology:update. If no, do nothing." Claude asks with AskUserQuestion. At
  most once per session; never blocks.

### SessionEnd: inbox (opt-in, `session_inbox`)

- Input: `session_id`, `transcript_path`, `cwd`, `reason` (hooks reference, SessionEnd input).
- Budget: 1.5 s, and "Timeouts set on plugin-provided hooks don't raise the budget", so the handler uses only the
  standard library: it reads the input, checks the option, and appends one line to `<ontology_dir>/inbox.md`:
  `- 2026-12-09T23:10Z | <cwd> | <session_id> | <transcript_path>`.
- Queued only for `reason` in `prompt_input_exit`, `logout`, `other`, `clear`; not `resume`. Skipped for sessions
  with fewer than 5 user turns (a line count of the transcript, capped at 1 MB read) and for child agents (section 11).
- No transcript content is copied; the inbox is pointers only.

## 8. Permissions

The ontology folder is outside most sessions' working directory, so edits there may prompt. Options, to settle in
testing:
1. Setup offers to add the folder to `permissions.additionalDirectories` and an `Edit`/`Write` allow rule scoped to it
   in the user's `~/.claude/settings.json`, shows the exact change, and applies it only on a yes.
2. If `${user_config.ontology_dir}` substitutes inside skill frontmatter, `allowed-tools` on `update` and `inbox`
   could grant `Edit(<dir>/**)` only while those skills run.
The engine calls for `search`, `show`, `validate` and `build` are read-only or write only exports and are allowed in
the skills' `allowed-tools`.

## 9. Concurrent sessions

- `build` is serialised by the lock (section 5).
- `update` re-reads each file just before editing it and uses exact-match edits, so a concurrent change makes an edit
  fail instead of overwriting it; it then re-reads and retries once.
- If the final `build` fails on an entry this session did not touch, `update` reports it and leaves it alone.

## 10. Migration of `~/projects/ontology`

1. Back up the folder's `build.py`, `README.md` and `prompts/` to `backups/<date>-plugin/`.
2. `/ontology:setup` runs `adopt`: writes `ontology.yaml` with `default_domain: main`.
3. Acceptance: `ontology.py build` on a copy of the folder gives `graph.json`, `graph.dot`, `INDEX.md` and every vault
   note byte-identical to `build.py` 1.2.0.
4. `build.py` is replaced by a copy of the engine (with the vendored PyYAML beside it) that setup refreshes when the
   plugin is newer, so the folder works without the plugin and `python3 build.py ...` keeps working (decision 2).
5. README: the Use section names `/ontology:*` and the engine command. The skills become the only copy of the two prompts;
   `prompts/` keeps a one-line pointer to the skills (decision 3).

## 11. Verification results (Claude Code 2.1.341, 2026-12-09)

| # | Question | Result |
|---|---|---|
| 1 | Option variable name | `CLAUDE_PLUGIN_OPTION_ONTOLOGY_DIR` (upper case), seen in the hook environment after install |
| 2 | Unset option | A plugin loaded with `--plugin-dir` and never configured gets no `CLAUDE_PLUGIN_OPTION_*` at all; the hooks fall back to the manifest default. `claude plugin install` without `--config` reports "2 userConfig options not yet set" for the booleans; their default (false) applies |
| 3 | Setting the folder | `claude plugin install ... --config ontology_dir=<path>` and `claude plugin configure ontology@ontology-plugin --values-stdin` both save it ("Restart Claude Code to apply it") |
| 4 | `${user_config.ontology_dir}` in skill content | Substituted; with no saved value it is the default `~/projects/ontology`, which the engine expands. `allowed-tools` with `${CLAUDE_PLUGIN_ROOT}` let `/ontology:search` run the engine without a prompt (in auto mode) |
| 5 | Attended or not | `CLAUDE_CODE_SESSION_ATTENDED` is `1` in an interactive session and `0` in `claude -p` (entrypoint `sdk-cli`); the Stop and SessionEnd hooks act only on `1`. Herdr and rex-team children still to be observed |
| 6 | PostToolUse on update's edits | Fired for the `Write` of a new domain file; the exports and vault were rebuilt |
| 7 | End to end | `/ontology:update` on a scratch ontology recorded 9 entities and 8 relations with sources from one session; a second run on the same session changed nothing |
| 8 | Real folder | `adopt --default-domain main` and `install-engine` on `~/projects/ontology`: exports byte-identical before and after (1,559 files) |

Still open: the Stop question and the inbox in a real interactive session (unit-tested only), and the GitHub install
(needs the repo pushed and a non-prompting git credential).

### As built (differences from the sections above)

- The engine takes `--dir` anywhere on the command line; skills put the subcommand first (`ontology.py search ... --dir
  "<folder>"`) because `${user_config.*}` is not substituted inside `allowed-tools` while `${CLAUDE_PLUGIN_ROOT}` is.
  Each rule is listed quoted and unquoted, and the skills run one engine call per Bash command in the exact form.
  Section 8 option 2 is therefore not available; option 1 (setup offers the settings change) stands.
- No venv: PyYAML is vendored; `hooklib.py` holds the shared hook helpers, each hook runs inside `hooklib.guarded`.
- Shared reference for the skills: `plugins/ontology/reference/format.md`.
- `install-engine` backups go to `backups/<YYYYMMDD-HHMMSS>-plugin/` and include the old `vendor/`.
- Ids and domains must match the pattern `^[a-z0-9][a-z0-9._-]*` to the end of the string (they become vault file names).
- A session that cannot read the folder (outside its working directories, in a prompting mode) stops setup and asks for
  `/add-dir`; verified.

## 12. Testing

- Unit tests (`python3 -m unittest`): engine validation errors, exports, vault links, search ranking, `init` and
  `adopt`, the lock, and each hook handler fed recorded JSON input (inside and outside the folder, option on and off,
  marker present, `stop_hook_active` true).
- Golden test: a copy of `~/projects/ontology` in `$TMPDIR`, built with `build.py` 1.2.0 and with the engine; exports
  compared byte for byte.
- `claude plugin validate .` for the marketplace and `claude plugin validate ./plugins/ontology` for the plugin; both
  must end with "Validation passed".
- Live check with `--plugin-dir` against a scratch ontology: each command once, the rebuild hook, the Stop prompt and the
  inbox with their options on, then off.
- Install check: `claude plugin marketplace add` from the local directory, then the one-command install from GitHub. The GitHub step needs a git
  credential that works without prompting ("Claude Code runs git ... with interactive prompts turned off and relies on
  whatever credentials that machine already holds", host-marketplace); the personal-account helper in this repo is
  repo-local and the active `gh` account's token is invalid, so this step is tested separately and its setup documented.
- Review: tier 1 (shared tooling, not prod), one reviewer at medium; hooks run in every session, so the hook handlers get
  the reviewer's closest read.

## 13. Decisions (Sergio, 2026-12-09)

1. Licence: MIT, in the repo root and in `plugins/ontology/`.
2. The folder's `build.py` becomes a copy of the engine that setup refreshes.
3. The skills are the only copy of the two prompts; `prompts/` keeps a pointer.
4. The inbox is `<ontology_dir>/inbox.md`, so it stays when the plugin is uninstalled (plugin data is deleted on
   uninstall, manifest-reference).
5. Earlier: commands as in section 1; `use` runs only when typed; typed commands are consent; Stop prompt and inbox
   off by default.

## 14. Distribution

### What the docs offer (plugins/publish, read 2026-12-09)

| Route | Who can install | Updates |
|---|---|---|
| No marketplace: a folder, `.zip`, `--plugin-dir`, `--plugin-url`, or the folder under `~/.claude/skills/` | whoever gets the copy | none |
| Own marketplace: `.claude-plugin/marketplace.json` in a git repo | anyone who can clone the repo | `claude plugin update`, or auto-update, which is "off by default" for a third-party marketplace and each user can turn on |
| Anthropic's directory: submitted at claude.ai/directory/manage (paid claude.ai plan), from a public GitHub repo | claude.ai, Cowork, and Claude Code through account sync (`<name>@synced`) | yes, after each version is published |

### What the community does

- The popular plugins publish their own repo as a marketplace and give two commands: claude-mem
  (`/plugin marketplace add thedotmack/claude-mem`, then `/plugin install claude-mem`); Superpowers through its own
  `superpowers-marketplace` repo and, per some sources, also the official marketplace (search results, not verified
  further).
- Python plugins either ship a SessionStart hook that builds a venv in `${CLAUDE_PLUGIN_DATA}` with uv or pip (Gerrit
  MCP server, Trail of Bits modern-python), or avoid dependencies. Avoiding them is the most painless, hence the
  vendored PyYAML.
- OCI draw.io Architect (ours, 10 stars) ships a release tarball whose `install.sh` copies the plugin into a local
  marketplace at `~/.claude/plugins/marketplaces/local/`, then two `/plugin` commands and a restart. It works
  offline and runs a smoke test, but users get no updates and the setup has three steps; a git-hosted marketplace
  replaces all of it with one command.

### Plan

Phase 1, private (now): own marketplace in this repo.
- One command from the shell, folder included: `claude plugin install ontology --marketplace
  sergio-farfan/ontology-plugin --config ontology_dir=~/projects/ontology` (needs Claude Code v2.1.292 or later;
  `--config KEY=VALUE` per components "User configuration"). In a session: `/plugin install ontology --marketplace
  sergio-farfan/ontology-plugin` (v2.1.275 or later), then `/ontology:setup`.
- A private repo needs a git credential that works without prompting (host-marketplace). On this Mac: `gh auth login`
  as `sergio-farfan` is already done; `gh auth setup-git` with that account active makes git use it. The work
  account's token is invalid today, so that is the step to check first.
- Development: `claude --plugin-dir ./plugins/ontology` and `/reload-plugins` after edits.

Phase 2, public (when ready): make the repo public, so installs need no credentials; same one-command install for
everyone; optional auto-update; then submit to Anthropic's directory after the pre-submission checklist
(claude.com/docs/plugins/pre-submission-checklist). Some components are Claude Code-only (hooks); the directory listing
says what claude.ai and Cowork users get (platform-support table).

Release practice (plugins/publish):
- `version` in `plugin.json`, bumped on every release; otherwise `claude plugin update` reports "already at the latest
  version" and users keep the old copy. CHANGELOG entry per release.
- `claude plugin validate --strict` in CI (fails on warnings too), plus the unit tests.
- `claude plugin tag --push` creates `ontology--v<version>` tags, so an older compatible release can be served later.
- The name `ontology` is permanent; `displayName` can change, a rename needs the marketplace `renames` map.
- Marketplace name `ontology-plugin`: unlikely to collide, not reserved.
- README at the repo root and in `plugins/ontology/`: the install command first, then what is recorded and when, the
  opt-in switches, and how to uninstall (data in the ontology folder and `inbox.md` are kept).

## Sources

code.claude.com/docs/en: plugins/create, plugins/components, plugins/manifest-reference, plugins/marketplace-reference,
plugins/create-marketplace, plugins/host-marketplace, plugins/publish, plugins/security, skills, hooks (PostToolUse, Stop, FileChanged,
SessionEnd), settings-reference (`cleanupPeriodDays`), all read 2026-12-09.
