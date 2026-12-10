#!/usr/bin/env python3
"""PostToolUse (Write|Edit|MultiEdit): rebuild the ontology exports after an edit inside the ontology folder.

Author: Sergio Farfan | License: MIT | https://github.com/sergio-farfan/ontology-plugin
Silent on success and for every path outside the folder. A failed build leaves the last good exports in place and
tells Claude the first errors as additionalContext; it never blocks, because an update in progress is often briefly
invalid. /ontology:update runs the final build and reports it.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hooklib  # noqa: E402


def relevant(path, root):
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    if rel.parts and rel.parts[0] in ("exports", "backups", ".obsidian"):
        return False
    return path.suffix in (".yaml", ".yml") or (path.name.startswith("NOTES") and path.suffix == ".md")


def main():
    data = hooklib.read_input()
    hooklib.debug("PostToolUse", {k: data.get(k) for k in ("tool_name", "cwd", "session_id")})
    root = hooklib.ontology_dir()
    if not root:
        return 0
    ti = data.get("tool_input") or {}
    fp = ti.get("file_path") or ti.get("notebook_path")
    if not fp:
        return 0
    path = pathlib.Path(fp).expanduser().resolve()
    if not relevant(path, root):
        return 0
    import ontology  # noqa: E402  (loaded only when the edit is ours)
    try:
        _e, _d, errs, _w = ontology.Ontology(root).build()
    except Exception as exc:  # a hook must never break the session
        errs = [f"build could not run: {exc}"]
    if errs:
        msg = (f"Ontology build failed after this edit to {path.name}; exports are unchanged. First errors: "
               + "; ".join(errs[:5]) + (f" (+{len(errs) - 5} more)" if len(errs) > 5 else "")
               + ". Fix them if this edit caused them; an update still in progress will be checked by its final build.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
    return 0


if __name__ == "__main__":
    sys.exit(hooklib.guarded(main))
