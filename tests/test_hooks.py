import json
import unittest

from helpers import Scratch, run_hook, transcript


class HookTest(unittest.TestCase):
    def setUp(self):
        self.s = Scratch()
        self.d = self.s.dir
        self.data = self.s.tmp / "data"
        self.env = {"CLAUDE_PLUGIN_OPTION_ONTOLOGY_DIR": str(self.d), "CLAUDE_PLUGIN_DATA": str(self.data),
                    "CLAUDE_CODE_SESSION_ATTENDED": "1"}
        self.tx = self.s.tmp / "t.jsonl"
        transcript(self.tx, 6)

    def tearDown(self):
        self.s.close()

    def edit(self, path):
        return {"tool_name": "Edit", "tool_input": {"file_path": str(path)}, "session_id": "s1"}

    def test_rebuild_silent_before_setup(self):
        rc, out, _ = run_hook("hook_rebuild.py", self.edit(self.d / "graphs" / "demo.yaml"), {})
        self.assertEqual((rc, out), (0, ""))
        (self.d / "ontology.yaml").unlink()
        rc, out, _ = run_hook("hook_rebuild.py", self.edit(self.d / "graphs" / "demo.yaml"), self.env)
        self.assertEqual((rc, out), (0, ""))
        self.assertFalse((self.d / "exports").exists())

    def test_option_falls_back_to_manifest_default(self):
        import hooklib
        import os
        saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("CLAUDE_PLUGIN_OPTION_")}
        try:
            self.assertEqual(hooklib.option("ontology_dir"), "~/projects/ontology")
            self.assertFalse(hooklib.flag("ask_at_stop"))
            self.assertFalse(hooklib.flag("session_inbox"))
        finally:
            os.environ.update(saved)

    def test_rebuild_ignores_unrelated_paths(self):
        for p in (self.s.tmp / "elsewhere.yaml", self.d / "exports" / "x.yaml", self.d / "README.md"):
            rc, out, _ = run_hook("hook_rebuild.py", self.edit(p), self.env)
            self.assertEqual((rc, out), (0, ""))
        self.assertFalse((self.d / "exports").exists())

    def test_rebuild_builds_on_graph_edit(self):
        rc, out, _ = run_hook("hook_rebuild.py", self.edit(self.d / "graphs" / "demo.yaml"), self.env)
        self.assertEqual((rc, out), (0, ""))
        self.assertTrue((self.d / "exports" / "vault" / "Home.md").exists())

    def test_rebuild_reports_errors_without_blocking(self):
        p = self.d / "graphs" / "demo.yaml"
        p.write_text(p.read_text() + "  - [proj-demo, uses, ghost]\n")
        rc, out, _ = run_hook("hook_rebuild.py", self.edit(p), self.env)
        self.assertEqual(rc, 0)
        doc = json.loads(out)
        self.assertNotIn("decision", doc)
        self.assertEqual(doc["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("unknown entity ghost", doc["hookSpecificOutput"]["additionalContext"])

    def stop(self, **kw):
        p = {"session_id": "s1", "transcript_path": str(self.tx), "stop_hook_active": False}
        p.update(kw)
        return p

    def test_stop_off_by_default(self):
        self.assertEqual(run_hook("hook_stop.py", self.stop(), self.env)[1], "")

    def test_stop_asks_once(self):
        env = dict(self.env, CLAUDE_PLUGIN_OPTION_ASK_AT_STOP="true")
        rc, out, _ = run_hook("hook_stop.py", self.stop(), env)
        self.assertIn("/ontology:update", json.loads(out)["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(run_hook("hook_stop.py", self.stop(), env)[1], "")

    def test_stop_skips_unattended_short_busy_and_active(self):
        env = dict(self.env, CLAUDE_PLUGIN_OPTION_ASK_AT_STOP="true")
        unattended = {k: v for k, v in env.items() if k != "CLAUDE_CODE_SESSION_ATTENDED"}
        self.assertEqual(run_hook("hook_stop.py", self.stop(session_id="a"), unattended)[1], "")
        short = self.s.tmp / "short.jsonl"
        transcript(short, 2)
        self.assertEqual(run_hook("hook_stop.py", self.stop(session_id="b", transcript_path=str(short)), env)[1], "")
        self.assertEqual(run_hook("hook_stop.py", self.stop(session_id="c", stop_hook_active=True), env)[1], "")
        self.assertEqual(run_hook("hook_stop.py", self.stop(session_id="d", background_tasks=[{"id": "t"}]), env)[1], "")
        self.assertEqual(run_hook("hook_stop.py", self.stop(session_id="e", session_crons=[{"id": "c"}]), env)[1], "")

    def end(self, **kw):
        p = {"session_id": "s1", "transcript_path": str(self.tx), "cwd": "/w/proj", "reason": "prompt_input_exit"}
        p.update(kw)
        return p

    def test_hooks_survive_unexpected_errors(self):
        env = dict(self.env, CLAUDE_PLUGIN_OPTION_SESSION_INBOX="true")
        (self.d / "inbox.md").mkdir()
        rc, out, err = run_hook("hook_session_end.py", self.end(), env)
        self.assertEqual((rc, out), (0, ""))
        self.assertNotIn("Traceback", err)

    def test_inbox_off_by_default(self):
        run_hook("hook_session_end.py", self.end(), self.env)
        self.assertFalse((self.d / "inbox.md").exists())

    def test_inbox_queues_pointer_once(self):
        env = dict(self.env, CLAUDE_PLUGIN_OPTION_SESSION_INBOX="true")
        run_hook("hook_session_end.py", self.end(), env)
        run_hook("hook_session_end.py", self.end(), env)
        text = (self.d / "inbox.md").read_text()
        self.assertTrue(text.startswith("# Ontology inbox"))
        self.assertEqual(text.count("| s1 |"), 1)
        self.assertIn("/w/proj", text)
        self.assertNotIn("prompt 0", text)

    def test_inbox_skips_resume_short_and_unattended(self):
        env = dict(self.env, CLAUDE_PLUGIN_OPTION_SESSION_INBOX="true")
        run_hook("hook_session_end.py", self.end(session_id="r", reason="resume"), env)
        short = self.s.tmp / "short.jsonl"
        transcript(short, 3)
        run_hook("hook_session_end.py", self.end(session_id="sh", transcript_path=str(short)), env)
        unattended = {k: v for k, v in env.items() if k != "CLAUDE_CODE_SESSION_ATTENDED"}
        run_hook("hook_session_end.py", self.end(session_id="u"), unattended)
        self.assertFalse((self.d / "inbox.md").exists())


if __name__ == "__main__":
    unittest.main()
