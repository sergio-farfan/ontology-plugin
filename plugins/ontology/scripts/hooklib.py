"""Shared helpers for the ontology plugin hooks. Standard library only.

Author: Sergio Farfan | License: MIT | https://github.com/sergio-farfan/ontology-plugin
Every hook exits 0 and prints nothing unless it has something for Claude: a hook must never get in a session's way.
"""
import json
import os
import pathlib
import sys
import time


def read_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def manifest_default(key):
    """The userConfig default from plugin.json; Claude Code exports no variable for an option never saved."""
    try:
        cfg = json.loads((pathlib.Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json").read_text())
        return str(cfg["userConfig"][key].get("default", ""))
    except (OSError, ValueError, KeyError):
        return ""


def option(key, default=None):
    """userConfig value as the hook sees it: CLAUDE_PLUGIN_OPTION_<KEY>, else the manifest default."""
    for name in (f"CLAUDE_PLUGIN_OPTION_{key.upper()}", f"CLAUDE_PLUGIN_OPTION_{key}"):
        if name in os.environ:
            return os.environ[name]
    return manifest_default(key) if default is None else default


def flag(key):
    return option(key).strip().lower() in ("1", "true", "yes", "on")


def ontology_dir():
    """The configured ontology folder, or None when setup has not run (no ontology.yaml there)."""
    raw = option("ontology_dir").strip()
    if not raw:
        return None
    d = pathlib.Path(os.path.expanduser(raw)).resolve()
    return d if (d / "ontology.yaml").is_file() else None


def attended():
    """True in a session a person is watching. Claude Code sets CLAUDE_CODE_SESSION_ATTENDED=1 there."""
    return os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "1"


def state_dir():
    base = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not base:
        return None
    d = pathlib.Path(base) / "state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def prune_state(d, days=7):
    cutoff = time.time() - days * 86400
    for p in d.glob("*.asked"):
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
        except OSError:
            pass


def user_turns(transcript_path, stop_at=5, max_bytes=4 * 1024 * 1024):
    """Count the person's own prompts in a transcript, stopping early at stop_at."""
    n, read = 0, 0
    try:
        with open(os.path.expanduser(transcript_path), "rb") as fh:
            for raw in fh:
                read += len(raw)
                if read > max_bytes:
                    break
                if b'"type":"user"' not in raw and b'"type": "user"' not in raw:
                    continue
                try:
                    entry = json.loads(raw)
                except ValueError:
                    continue
                if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
                    continue
                content = (entry.get("message") or {}).get("content")
                if isinstance(content, str):
                    human = bool(content.strip()) and not content.lstrip().startswith("<")
                elif isinstance(content, list):
                    kinds = {c.get("type") for c in content if isinstance(c, dict)}
                    human = "text" in kinds and "tool_result" not in kinds
                else:
                    human = False
                if human:
                    n += 1
                    if n >= stop_at:
                        break
    except OSError:
        return 0
    return n


def guarded(main):
    """Run a hook's main; any unexpected error ends the hook quietly with exit 0."""
    try:
        return main() or 0
    except Exception:
        return 0


def debug(event, payload):
    """With ONTOLOGY_PLUGIN_DEBUG=1, record what a hook saw (input keys and relevant environment) for verification."""
    if os.environ.get("ONTOLOGY_PLUGIN_DEBUG") != "1":
        return
    d = state_dir()
    if not d:
        return
    env = {k: v for k, v in os.environ.items() if k.startswith(("CLAUDE_PLUGIN_", "CLAUDE_CODE_SESSION", "CLAUDE_CODE_ENTRYPOINT"))}
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event, "input": payload, "env": env}
    with open(d / "debug.jsonl", "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
