#!/usr/bin/env python3
"""Stop (opt-in, ask_at_stop): once per session, have Claude ask whether to record the session in the ontology.

Author: Sergio Farfan | License: MIT | https://github.com/sergio-farfan/ontology-plugin
Asks only in an attended session with at least 5 prompts from the person, no background work and no scheduled
wakeups, when the hook is not already continuing a stop, and only once (a marker in the plugin data folder).
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hooklib  # noqa: E402

ASK = ("Before you finish: ask the person once, in one short question, whether to record this session in their "
       "ontology. If they say yes, run /ontology:update. If they say no or do not answer, do nothing more about it.")


def main():
    data = hooklib.read_input()
    hooklib.debug("Stop", {k: data.get(k) for k in ("session_id", "stop_hook_active", "permission_mode", "cwd")})
    if not hooklib.flag("ask_at_stop") or not hooklib.ontology_dir() or not hooklib.attended():
        return 0
    if data.get("stop_hook_active") or data.get("background_tasks") or data.get("session_crons"):
        return 0
    sid = str(data.get("session_id") or "")
    state = hooklib.state_dir()
    if not sid or not state:
        return 0
    marker = state / f"{sid}.asked"
    if marker.exists():
        return 0
    if hooklib.user_turns(data.get("transcript_path") or "") < 5:
        return 0
    hooklib.prune_state(state)
    marker.write_text("asked\n")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": ASK}}))
    return 0


if __name__ == "__main__":
    sys.exit(hooklib.guarded(main))
