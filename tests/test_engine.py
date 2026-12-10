import json
import subprocess
import sys
import unittest

from helpers import SCRIPTS, Scratch, ontology


def cli(d, *args):
    r = subprocess.run([sys.executable, "-I", str(SCRIPTS / "ontology.py"), "--dir", str(d), *args], capture_output=True, text=True)
    return r.returncode, r.stdout


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.s = Scratch()
        self.d = self.s.dir

    def tearDown(self):
        self.s.close()

    def test_init_refuses_non_empty(self):
        self.assertTrue(ontology.init(self.d).startswith("refused"))

    def test_build_writes_exports_and_vault(self):
        rc, out = cli(self.d, "build")
        self.assertEqual(rc, 0, out)
        self.assertIn("OK: 4 entities, 3 relations, domains demo", out)
        ex = self.d / "exports"
        g = json.loads((ex / "graph.json").read_text())
        self.assertEqual(len(g["nodes"]), 4)
        self.assertTrue((ex / "vault" / "entities" / "dec-use-yaml.md").exists())
        note = (ex / "vault" / "notes" / "notes-demo.md").read_text()
        self.assertIn("[[dec-use-yaml]]", note)
        self.assertIn("Narrative: [[notes-demo|NOTES-demo.md]]", (ex / "vault" / "domains" / "domain-demo.md").read_text())

    def test_obsidian_settings_survive_rebuild(self):
        cli(self.d, "build")
        cfg = self.d / "exports" / "vault" / ".obsidian"
        cfg.mkdir()
        (cfg / "graph.json").write_text("{}")
        cli(self.d, "build")
        self.assertTrue((cfg / "graph.json").exists())

    def test_validation_errors_block_export(self):
        cli(self.d, "build")
        before = (self.d / "exports" / "graph.json").read_text()
        p = self.d / "graphs" / "demo.yaml"
        p.write_text(p.read_text() + "  - [dec-use-yaml, chooses, missing-id]\n  - [proj-demo, invented_rel, sergio]\n")
        rc, out = cli(self.d, "build")
        self.assertEqual(rc, 1)
        self.assertIn("unknown entity missing-id", out)
        self.assertIn("unknown type invented_rel", out)
        self.assertEqual(before, (self.d / "exports" / "graph.json").read_text())

    def test_null_attribute_and_duplicate_id(self):
        p = self.d / "graphs" / "demo.yaml"
        p.write_text(p.read_text().replace("attrs: {role: architect}", "attrs: {role: a, b}"))
        (self.d / "graphs" / "other.yaml").write_text("domain: other\nentities:\n  - {id: sergio, class: Person, label: Dup}\n")
        rc, out = cli(self.d, "validate")
        self.assertEqual(rc, 1)
        self.assertIn("attribute b is null", out)
        self.assertIn("duplicate id sergio", out)

    def test_unlinked_warning(self):
        p = self.d / "graphs" / "demo.yaml"
        p.write_text(p.read_text().replace("relations:", "  - {id: lonely, class: Concept, label: Lonely}\nrelations:"))
        rc, out = cli(self.d, "build")
        self.assertEqual(rc, 0)
        self.assertIn("WARNING: lonely has no relation", out)

    def test_search_ranks_id_first_and_reads_notes(self):
        rc, out = cli(self.d, "search", "dec-use-yaml")
        self.assertEqual(rc, 0)
        self.assertTrue(out.splitlines()[0].startswith("graphs/demo.yaml#dec-use-yaml"))
        rc, out = cli(self.d, "search", "sqlite")
        self.assertIn("graphs/demo.yaml#opt-sqlite", out)
        self.assertIn("NOTES-demo.md:3", out)
        rc, out = cli(self.d, "search", "sqlite", "--no-notes")
        self.assertNotIn("NOTES-demo.md", out)
        rc, out = cli(self.d, "search", "comma", "--json")
        hits = json.loads(out)
        self.assertEqual(hits[0]["id"], "proj-demo")
        self.assertIn("goal", hits[0]["match"])
        rc, out = cli(self.d, "search", "yaml", "--class", "Option")
        self.assertEqual(out.strip(), "no match")

    def test_show_depth(self):
        rc, out = cli(self.d, "show", "opt-sqlite")
        self.assertIn("<- rejects Keep the graph in YAML (2026-12-09) [dec-use-yaml]", out)
        self.assertNotIn("Sergio Farfan (Person", out)
        rc, out = cli(self.d, "show", "opt-sqlite", "--depth", "2")
        self.assertIn("[graphs/demo.yaml#dec-use-yaml]", out)
        self.assertIn("-> decided_by Sergio Farfan [sergio]", out)
        rc, out = cli(self.d, "show", "nope")
        self.assertIn("no entity nope", out)

    def test_adopt_needs_default_domain(self):
        d = self.s.tmp / "legacy"
        (d / "graphs").mkdir(parents=True)
        (d / "schema.yaml").write_text((self.d / "schema.yaml").read_text())
        (d / "graph.yaml").write_text("entities:\n  - {id: a, class: Concept, label: A}\n  - {id: b, class: Concept, label: B}\nrelations:\n  - [a, related_to, b]\n")
        (d / "NOTES.md").write_text("About \x60a\x60.\n")
        rc, out = cli(d, "adopt")
        self.assertEqual(rc, 1)
        self.assertIn("graph.yaml", out)
        rc, out = cli(d, "adopt", "--default-domain", "first")
        self.assertEqual(rc, 0, out)
        rc, out = cli(d, "build")
        self.assertIn("domains first", out)
        self.assertTrue((d / "exports" / "vault" / "notes" / "notes-first.md").exists())

    def test_install_engine_and_legacy_cli(self):
        old = self.d / "build.py"
        old.write_text("# old build.py 1.2.0\n")
        self.assertIn("installed engine", ontology.install_engine(self.d))
        self.assertTrue(list((self.d / "backups").glob("*-plugin/build.py")))
        self.assertTrue((self.d / "vendor" / "yaml" / "__init__.py").exists())
        self.assertIn("nothing to do", ontology.install_engine(self.d))
        r = subprocess.run([sys.executable, "-I", str(old), "dec-use-yaml"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Keep the graph in YAML (2026-12-09) (Decision, domain demo)", r.stdout)
        r = subprocess.run([sys.executable, "-I", str(old), "--domain", "demo"], capture_output=True, text=True)
        self.assertIn("Decision: dec-use-yaml", r.stdout)

    def test_unsafe_ids_and_domains_rejected(self):
        cli(self.d, "build")
        (self.d / "graphs" / "bad.yaml").write_text("domain: ../up\nentities:\n  - {id: ../../escape, class: Concept, label: X}\n")
        rc, out = cli(self.d, "build")
        self.assertEqual(rc, 1)
        self.assertIn("id '../../escape'", out)
        self.assertIn("domain '../up'", out)
        self.assertFalse((self.d / "exports" / "escape.md").exists())
        self.assertFalse((self.d / "escape.md").exists())

    def test_shape_errors_are_validation_errors(self):
        (self.d / "graphs" / "bad.yaml").write_text("domain: bad\nentities:\n  - {id: x, label: no class}\n  - just-a-string\nrelations:\n  - not-a-list\n")
        (self.d / "graphs" / "list.yaml").write_text("- a\n- b\n")
        rc, out = cli(self.d, "validate")
        self.assertEqual(rc, 1)
        self.assertIn("entity needs id, class and label", out)
        self.assertIn("relation needs 3 items", out)
        self.assertIn("list.yaml: not a mapping", out)
        self.assertNotIn("Traceback", out)

    def test_dir_anywhere(self):
        import subprocess, sys
        r = subprocess.run([sys.executable, "-I", str(SCRIPTS / "ontology.py"), "search", "sqlite", "--no-notes", "--dir", str(self.d)], capture_output=True, text=True)
        self.assertIn("graphs/demo.yaml#opt-sqlite", r.stdout)
        rc, out = cli(self.d, "validate")
        self.assertEqual(rc, 0)

    def test_cli_usage_errors(self):
        rc, out = cli(self.d, "show", "opt-sqlite", "--depth")
        self.assertEqual(rc, 2)
        self.assertIn("--depth needs a value", out)
        rc, out = cli(self.d, "show", "opt-sqlite", "--depth", "x")
        self.assertEqual(rc, 2)
        rc, out = cli(self.d, "search", "yaml", "--domain")
        self.assertEqual(rc, 2)
        self.assertIn("--domain needs a value", out)

    def test_install_engine_keeps_vendor_and_backups(self):
        (self.d / "build.py").write_text("# old\n")
        (self.d / "vendor").mkdir()
        (self.d / "vendor" / "mine.txt").write_text("keep me")
        ontology.install_engine(self.d)
        bks = list((self.d / "backups").glob("*-plugin"))
        self.assertEqual(len(bks), 1)
        self.assertEqual((bks[0] / "vendor" / "mine.txt").read_text(), "keep me")
        self.assertEqual((bks[0] / "build.py").read_text(), "# old\n")
        import shutil
        import time
        shutil.rmtree(self.d / "vendor")
        time.sleep(1.1)
        self.assertIn("installed engine", ontology.install_engine(self.d))
        self.assertEqual(len(list((self.d / "backups").glob("*-plugin"))), 2)
        self.assertTrue((self.d / "vendor" / "yaml" / "__init__.py").exists())

    def test_lock_times_out(self):
        o = ontology.Ontology(self.d)
        with o.lock():
            with self.assertRaises(TimeoutError):
                with ontology.Ontology(self.d).lock(wait=0.3):
                    pass


if __name__ == "__main__":
    unittest.main()
