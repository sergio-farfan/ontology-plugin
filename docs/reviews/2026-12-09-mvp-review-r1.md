# Review of the ontology plugin MVP, round 1

Tier 1 (shared tooling, not prod): one reviewer at medium on the whole repository, 2026-12-09. The table would also
allow reading this as tier 2 (shared, large or complex: one reviewer at high); a rerun at high is the operator's call. Rules:
~/.claude/rules/code-review.md. No round 2: the one major (R1-1) is fixed in under 15 lines and pinned by a test that
reproduces the reviewer's case.

## Findings (reviewer)

Counts: blocker 0, major 1, minor 5, nit 0; new 6, pre-existing 0

Tests: 22 pass; claude plugin validate --strict passes (only ICON_MISSING advisory). Hooks, lock and export-after-failure gate checked: fine (build returns before export on errs; hooks exit 0, are gated on ontology.yaml, and write only to the folder and CLAUDE_PLUGIN_DATA).

R1-1 major, new, scripts/ontology.py:197,206,209 (validate 104-112). Entity ids are never checked as safe file names, but export_vault writes vault/entities/<id>.md. Repro in a scratch copy: id "../../../escape" built OK and wrote <folder>/escape.md, outside the vault; more ../ leaves the ontology folder, and the PostToolUse hook runs this build automatically on every yaml edit. Also at: domain names (domain-<dom>.md, notes-<dom>.md, line 206/209) and the nodes in graph.dot. Fix: in validate() reject ids not matching ^[a-z0-9][a-z0-9._-]*$ (the pattern _ids_to_links already assumes) and domains with / or ..; keep the check before any export.

R1-2 minor, new, plugins/ontology/skills/search/SKILL.md:5 (also use/SKILL.md:6, update/SKILL.md:5, inbox/SKILL.md:5). allowed-tools is Bash(python3 -I ".../ontology.py" *), so the model-invocable, "read-only" search skill pre-approves init, adopt, install-engine and build with no prompt. Spec says only typed commands write. Fix: scope search and use to "... --dir * search *" and "... --dir * show *" (or --dir "*" search/show); only update/setup get build.

R1-3 minor, new, scripts/ontology.py:384-385. install_engine does shutil.rmtree(root/"vendor") with no backup. Repro: folder with build.py (old) and vendor/mine.txt: backup held build.py only, mine.txt was deleted. Fix: copy vendor into the backup dir before removing.

R1-4 minor, new, scripts/ontology.py:381,386-388. (a) The backup dir is dated per day, so a second upgrade the same day overwrites the first backup (the user's original build.py); use a time stamp or do not overwrite. (b) build.py is copied before vendor/; a failing copytree leaves a new build.py with a missing or old vendor. Also "nothing to do" at line 379 is reported when vendor/ is missing. Fix: copy vendor first, check it exists in the nothing-to-do test.

R1-5 minor, new, scripts/ontology.py:428. show <id> --depth with no value (and non-integer) gives an IndexError/ValueError traceback; a flag missing its value in search (434, e.g. "--domain" last) is silently taken as a search term. Same class: yaml shape errors (entity without id/class/label, relation not a list, line 362 non-mapping graph file) raise KeyError/AttributeError from validate() and adopt() instead of a validation error. Hooks catch it; the CLI gives tracebacks. Fix: wrap main in a handler that prints "error: ..." and exits 1; validate shape in validate().

R1-6 minor, new, scripts/hook_session_end.py:29,32-38 and hook_stop.py:23-39, hook_rebuild.py:41. Unlike the rebuild build() call, these have no top-level guard: an OSError (inbox write, state dir) or ImportError of ontology gives a traceback and exit 1 (non-blocking, but a hook error notice in every session). user_turns() also rescans the whole transcript (up to 64 MB, json.loads per tool_result line) on every Stop for sessions under 5 prompts and may exceed the 1.5 s SessionEnd budget (docs: SessionEnd hooks share 1.5 s), so the inbox line is silently lost. Fix: wrap each main in try/except Exception: return 0, and cap the scan (for example the first 4 MB).

Verdict: changes needed (R1-1 major open).

## Dispositions

| ID | Severity | Origin | Round | Disposition |
|---|---|---|---|---|
| R1-1 | major | new | 1 | fixed in this change (`scripts/ontology.py`: `SAFE_NAME` check of ids and domains in `validate()`, before any export; test `test_unsafe_ids_and_domains_rejected`) |
| R1-2 | minor | new | 1 | fixed in this change (skills: `allowed-tools` limited to `search`/`show`, plus `validate`/`build` for update and inbox; the engine takes `--dir` anywhere so the rules can name the subcommand; each rule in quoted and unquoted form, and the skills run each engine call on its own in the exact form; verified in `claude -p --permission-mode default`: `/ontology:search` (3 runs) and `/ontology:use` ran with no denial. `${user_config.*}` is not substituted inside `allowed-tools`, `${CLAUDE_PLUGIN_ROOT}` is) |
| R1-3 | minor | new | 1 | fixed in this change (`install_engine`: old `vendor/` moved into the backup; test `test_install_engine_keeps_vendor_and_backups`) |
| R1-4 | minor | new | 1 | fixed in this change (backups dated to the second and never overwritten; `vendor/` staged before the swap; "nothing to do" also requires `vendor/yaml`) |
| R1-5 | minor | new | 1 | fixed in this change (shape errors are validation errors; `--depth`, `--domain`, `--limit`, `--dir` without a value give a usage error, exit 2; other errors exit 1 without a traceback; tests `test_shape_errors_are_validation_errors`, `test_cli_usage_errors`) |
| R1-6 | minor | new | 1 | fixed in this change (`hooklib.guarded` around every hook main; transcript scan capped at 4 MB; test `test_hooks_survive_unexpected_errors`) |
