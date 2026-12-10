#!/usr/bin/env python3
"""SessionEnd (opt-in, session_inbox): queue a pointer to the finished session in <ontology_dir>/inbox.md.

Author: Sergio Farfan | License: MIT | https://github.com/sergio-farfan/ontology-plugin
Plugin SessionEnd hooks get 1.5 s, so this only appends one line: no model, no transcript content. Skipped for
/resume switches, unattended sessions and sessions with fewer than 5 prompts from the person.
"""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hooklib  # noqa: E402

HEADER = ("# Ontology inbox\n\nSessions queued for /ontology:inbox, one per line: time (UTC) | folder | session id | "
          "transcript. Claude Code deletes transcripts after cleanupPeriodDays (default 30).\n\n")


def main():
    data = hooklib.read_input()
    hooklib.debug("SessionEnd", {k: data.get(k) for k in ("session_id", "reason", "cwd")})
    root = hooklib.ontology_dir()
    if not hooklib.flag("session_inbox") or not root or not hooklib.attended():
        return 0
    if data.get("reason") == "resume":
        return 0
    sid, tp = data.get("session_id"), data.get("transcript_path")
    if not sid or not tp or hooklib.user_turns(tp) < 5:
        return 0
    inbox = root / "inbox.md"
    if inbox.exists() and sid in inbox.read_text():
        return 0
    line = f"- {time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())} | {data.get('cwd', '')} | {sid} | {tp}\n"
    with open(inbox, "a") as fh:
        if fh.tell() == 0:
            fh.write(HEADER)
        fh.write(line)
    return 0


if __name__ == "__main__":
    sys.exit(hooklib.guarded(main))
