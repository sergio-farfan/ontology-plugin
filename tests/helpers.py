"""Test helpers: a scratch ontology built from the plugin templates, and a hook runner."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "ontology"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
import ontology  # noqa: E402

GRAPH = """domain: demo
entities:
  - {id: proj-demo, class: Project, label: Demo project, attrs: {goal: "show the engine, with a comma"}}
  - {id: dec-use-yaml, class: Decision, label: Keep the graph in YAML (2026-12-09), attrs: {why: readable diffs}}
  - {id: opt-sqlite, class: Option, label: SQLite store}
  - {id: sergio, class: Person, label: Sergio Farfan, attrs: {role: architect}}
relations:
  - [dec-use-yaml, concerns, proj-demo]
  - [dec-use-yaml, rejects, opt-sqlite]
  - [dec-use-yaml, decided_by, sergio]
"""


class Scratch:
    def __init__(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="onto-test-"))
        self.dir = self.tmp / "onto"
        ontology.init(self.dir)
        (self.dir / "graphs" / "demo.yaml").write_text(GRAPH)
        (self.dir / "NOTES-demo.md").write_text("# Demo\n\nWe chose \x60dec-use-yaml\x60 over SQLite.\n")

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def run_hook(name, payload, env_extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_PLUGIN_", "CLAUDE_CODE_SESSION_ATTENDED"))}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", str(SCRIPTS / name)], input=json.dumps(payload), capture_output=True,
                       text=True, env=env, timeout=60)
    return r.returncode, r.stdout, r.stderr


def transcript(path, prompts):
    with open(path, "w") as fh:
        for i in range(prompts):
            fh.write(json.dumps({"type": "user", "message": {"role": "user", "content": f"prompt {i}"}}) + "\n")
            fh.write(json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]}}) + "\n")
            fh.write(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}}) + "\n")
