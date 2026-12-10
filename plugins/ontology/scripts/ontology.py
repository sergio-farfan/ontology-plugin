#!/usr/bin/env python3
"""
================================================================================
 Title        : Ontology engine - validate, export, show, search
 File         : ontology.py (in the ontology-plugin) / build.py (copy in an ontology folder)
 Author       : Sergio Farfan
 Version      : 2.0.0
 Created      : 2026-10-16 (as build.py 1.0.0)
 Updated      : 2026-12-09 (2.0.0: plugin engine - ontology.yaml config, subcommands show/search/init/adopt/
                install-engine, build lock, vendored PyYAML; exports byte-identical to build.py 1.2.0)
 License      : MIT
 Runtime      : Python >= 3.10; PyYAML vendored in vendor/ next to this file
 Repository   : https://github.com/sergio-farfan/ontology-plugin
================================================================================
An ontology folder holds schema.yaml (classes and relation types), graph files with entities and
[subject, relation, object] triples, optional NOTES*.md narratives, and ontology.yaml describing the layout.
build validates everything together and writes exports/graph.json, graph.dot, INDEX.md and the Obsidian
vault exports/vault/. Exit 1 on any validation error; nothing is exported then.

Usage (--dir D may come anywhere; it defaults to the folder this file is in):
        ontology.py [--dir D] build | validate
        ontology.py [--dir D] show <id> [--depth N]
        ontology.py [--dir D] search <terms...> [--domain X] [--class C] [--no-notes] [--limit N] [--json]
        ontology.py [--dir D] init | adopt [--default-domain X] | install-engine | version
Legacy (build.py 1.x):  build.py | build.py <id> | build.py --domain <name>
--dir defaults to the folder this file is in.
"""
import contextlib
import fnmatch
import json
import pathlib
import re
import shutil
import sys
import time
from collections import defaultdict, deque

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vendor"))
import yaml  # noqa: E402  (vendored PyYAML)

ENGINE_VERSION = "2.0.0"
CONFIG = "ontology.yaml"
DEFAULTS = {"format": 1, "schema": "schema.yaml", "graph_files": ["graph.yaml", "graphs/*.yaml"],
            "default_domain": "general", "narratives": {"pattern": "NOTES-<domain>.md"}, "exports": "exports"}
SUBCOMMANDS = {"build", "validate", "show", "search", "init", "adopt", "install-engine", "version"}
SAFE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]*$")  # ids and domains become file names in the vault
VAULT_DIRS = ("entities", "domains", "notes")  # generated; .obsidian/ (Obsidian's own settings) is never touched


class Ontology:
    def __init__(self, root):
        self.root = pathlib.Path(root).expanduser().resolve()
        cfg = dict(DEFAULTS)
        cf = self.root / CONFIG
        if cf.exists():
            cfg.update(yaml.safe_load(cf.read_text()) or {})
        self.cfg = cfg
        self.out = self.root / cfg["exports"]
        self.vault = self.out / "vault"

    # ------------------------------------------------------------------ loading
    def graph_paths(self):
        seen, paths = set(), []
        for pat in self.cfg["graph_files"]:
            hits = sorted(self.root.glob(pat)) if any(c in pat for c in "*?[") else [self.root / pat]
            for p in hits:
                if p.exists() and p not in seen:
                    seen.add(p)
                    paths.append(p)
        return paths

    def narrative_paths(self):
        """domain -> narrative file; explicit entries in narratives win over the pattern."""
        nar = dict(self.cfg.get("narratives") or {})
        pattern = nar.pop("pattern", "NOTES-<domain>.md")
        pre, _, post = pattern.partition("<domain>")
        found = {}
        for p in self.root.glob(pre + "*" + post):
            dom = p.name[len(pre):len(p.name) - len(post)] if post else p.name[len(pre):]
            if dom:
                found[dom] = p
        for dom, name in nar.items():
            found[dom] = self.root / name
        return found

    def load(self):
        schema = yaml.safe_load((self.root / self.cfg["schema"]).read_text())
        merged = {"entities": [], "relations": []}
        merged["shape_errors"] = []
        for f in self.graph_paths():
            g = yaml.safe_load(f.read_text()) or {}
            if not isinstance(g, dict):
                merged["shape_errors"].append(f"{f.name}: not a mapping with domain, entities and relations")
                continue
            dom = str(g.get("domain", self.cfg["default_domain"]))
            rel = f.relative_to(self.root).as_posix()
            for e in g.get("entities") or []:
                if not isinstance(e, dict) or not all(k in e for k in ("id", "class", "label")):
                    merged["shape_errors"].append(f"{f.name}: entity needs id, class and label: {e}")
                    continue
                merged["entities"].append(dict(e, id=str(e["id"]), domain=dom, file=f.name, path=rel))
            for r in g.get("relations") or []:
                merged["relations"].append((r, dom))
        return schema, merged

    # --------------------------------------------------------------- validation
    @staticmethod
    def validate(schema, graph):
        errs = list(graph.get("shape_errors") or [])
        if not isinstance(schema, dict) or not isinstance(schema.get("classes"), dict) or not isinstance(schema.get("relations"), dict):
            return {}, [], errs + ["schema: needs classes: and relations: mappings"]
        classes, rtypes = set(schema["classes"]), set(schema["relations"])
        ents = {}
        for dom in sorted({e["domain"] for e in graph["entities"]}):
            if not SAFE_NAME.match(dom):
                errs.append(f"domain {dom!r}: use lowercase letters, digits, '.', '_' and '-' only")
        for e in graph["entities"]:
            if not SAFE_NAME.match(e["id"]):
                errs.append(f"id {e['id']!r}: use lowercase letters, digits, '.', '_' and '-' only, starting with a letter or digit")
                continue
            if e["id"] in ents:
                errs.append(f"duplicate id {e['id']} ({ents[e['id']]['file']} and {e['file']})")
            if e["class"] not in classes:
                errs.append(f"{e['id']}: unknown class {e['class']}")
            for k, v in (e.get("attrs") or {}).items():
                if v is None:
                    errs.append(f"{e['id']}: attribute {k} is null (unquoted comma or colon in a flow mapping?)")
            ents[e["id"]] = e
        edges = []
        for r, _dom in graph["relations"]:
            if not isinstance(r, list) or len(r) != 3:
                errs.append(f"relation needs 3 items: {r}")
                continue
            s, p, o = r
            for x in (s, o):
                if x not in ents:
                    errs.append(f"relation {r}: unknown entity {x}")
            if p not in rtypes:
                errs.append(f"relation {r}: unknown type {p}")
            edges.append((s, p, o))
        if len(set(edges)) != len(edges):
            errs.append("duplicate relations present")
        return ents, edges, errs

    def check(self):
        schema, graph = self.load()
        return self.validate(schema, graph)

    # ------------------------------------------------------------------ exports
    @contextlib.contextmanager
    def lock(self, wait=10.0):
        import fcntl
        fh = open(self.root / ".ontology.lock", "w")
        deadline = time.time() + wait
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() > deadline:
                    fh.close()
                    raise TimeoutError("another build holds .ontology.lock")
                time.sleep(0.1)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
            fh.close()

    def export(self, ents, edges):
        out = self.out
        out.mkdir(exist_ok=True)
        nodes = [{"id": i, "class": e["class"], "label": e["label"], "domain": e["domain"], "attrs": e.get("attrs", {})} for i, e in ents.items()]
        (out / "graph.json").write_text(json.dumps({"nodes": nodes, "edges": [{"s": s, "p": p, "o": o} for s, p, o in edges]}, indent=1, default=str) + "\n")
        dot = ["digraph ontology {", "  rankdir=LR; node [shape=box, fontname=Arial, fontsize=10]; edge [fontname=Arial, fontsize=8];"]
        for i, e in ents.items():
            lbl = e["label"].replace('"', "'")
            dot.append(f'  "{i}" [label="{lbl}\\n({e["class"]})"];')
        for s, p, o in edges:
            dot.append(f'  "{s}" -> "{o}" [label="{p}"];')
        dot.append("}")
        (out / "graph.dot").write_text("\n".join(dot) + "\n")
        out_by, in_by = _adjacency(edges)
        by_dom = _by_domain(ents)
        md = ["# Ontology index", "", f"{len(ents)} entities, {len(edges)} relations in {len(by_dom)} domains. Generated by build.py from graph.yaml and graphs/*.yaml - do not edit.", ""]
        for d in sorted(by_dom):
            md.append(f"# Domain {d} ({sum(len(v) for v in by_dom[d].values())} entities)")
            md.append("")
            for c in sorted(by_dom[d]):
                md.extend(_class_section(c, by_dom[d][c], ents, out_by, in_by))
        (out / "INDEX.md").write_text("\n".join(md))

    def export_vault(self, ents, edges):
        """Write an Obsidian vault: one note per entity, one per domain, the narratives with links, and Home."""
        vault = self.vault
        for sub in VAULT_DIRS:
            d = vault / sub
            d.mkdir(parents=True, exist_ok=True)
            for old in d.glob("*.md"):
                old.unlink()
        out_by, in_by = _adjacency(edges)
        for i, e in ents.items():
            fm = ["---", f"id: {i}", f"class: {e['class']}", f"domain: {e['domain']}", f"source: {json.dumps(e['file'])}",
                  f"aliases: [{json.dumps(str(e['label']))}]", f"tags: [class/{e['class']}, domain/{e['domain']}]", "---"]
            body = [f"# {e['label']}", "", f"{e['class']} in [[domain-{e['domain']}|{e['domain']}]], defined in `{e['file']}` as `{i}`.", ""]
            attrs = e.get("attrs") or {}
            if attrs:
                body += ["## Attributes", ""] + [f"- **{k}**: {v}" for k, v in attrs.items()] + [""]
            if out_by[i]:
                body += ["## Links out", ""] + [f"- {p} {_link(o, ents)}" for p, o in sorted(out_by[i])] + [""]
            if in_by[i]:
                body += ["## Links in", ""] + [f"- {_link(s, ents)} {p} this" for p, s in sorted(in_by[i])] + [""]
            (vault / "entities" / f"{i}.md").write_text("\n".join(fm + body))
        by_dom = _by_domain(ents)
        notes = self.narrative_paths()
        for dom, classes in by_dom.items():
            md = ["---", "tags: [domain-index]", "---", f"# Domain {dom}", ""]
            if dom in notes and notes[dom].exists():
                md += [f"Narrative: [[notes-{dom}|{notes[dom].name}]]", ""]
            for c in sorted(classes):
                md += [f"## {c}", ""] + [f"- {_link(i, ents)}" for i in sorted(classes[c])] + [""]
            (vault / "domains" / f"domain-{dom}.md").write_text("\n".join(md))
        for dom, path in notes.items():
            if path.exists():
                (vault / "notes" / f"notes-{dom}.md").write_text(_ids_to_links(path.read_text(), ents))
        home = ["# Ontology", "", f"{len(ents)} entities, {len(edges)} relations. Generated by build.py - do not edit here:",
                "edit graph.yaml, graphs/*.yaml or NOTES*.md and run build.py; every note in this vault is rewritten.", "", "## Domains", ""]
        home += [f"- [[domain-{d}|{d}]] ({sum(len(v) for v in by_dom[d].values())} entities)" for d in sorted(by_dom)]
        (vault / "Home.md").write_text("\n".join(home) + "\n")

    def build(self):
        """Validate, then export under the lock. Returns (ents, edges, errs, warnings)."""
        with self.lock():
            ents, edges, errs = self.check()
            if errs:
                return ents, edges, errs, []
            self.export(ents, edges)
            self.export_vault(ents, edges)
        linked = {x for s, _p, o in edges for x in (s, o)}
        return ents, edges, [], [f"WARNING: {i} has no relation" for i in sorted(set(ents) - linked)]

    # ------------------------------------------------------------- show/search
    def show(self, ents, edges, eid, depth=1):
        if eid not in ents:
            return f"no entity {eid}"
        lines, seen, queue = [], {eid}, deque([(eid, 0)])
        while queue:
            cur, d = queue.popleft()
            e = ents[cur]
            if lines:
                lines.append("")
            lines.append(f"{e['label']} ({e['class']}, domain {e['domain']})" + (f" [{e['path']}#{cur}]" if depth > 1 else ""))
            for k, v in (e.get("attrs") or {}).items():
                lines.append(f"  {k}: {v}")
            for s, p, o in edges:
                if s == cur:
                    lines.append(f"  -> {p} {ents[o]['label']} [{o}]")
                if o == cur:
                    lines.append(f"  <- {p} {ents[s]['label']} [{s}]")
                if d + 1 < depth:
                    nxt = o if s == cur else s if o == cur else None
                    if nxt and nxt not in seen:
                        seen.add(nxt)
                        queue.append((nxt, d + 1))
        return "\n".join(lines)

    def search(self, ents, terms, domain=None, cls=None, notes=True, limit=20):
        terms = [t.lower() for t in terms if t.strip()]
        hits = []
        for i, e in ents.items():
            if (domain and e["domain"] != domain) or (cls and e["class"] != cls):
                continue
            attrs = e.get("attrs") or {}
            fields = {"id": i.lower(), "label": str(e["label"]).lower(),
                      "attrs": " ".join(f"{k} {v}" for k, v in attrs.items()).lower()}
            hay = " ".join(fields.values()) + " " + e["class"].lower() + " " + e["domain"].lower()
            if not all(t in hay for t in terms):
                continue
            score, match = 0, ""
            for t in terms:
                if fields["id"] == t:
                    score += 100
                elif fields["id"].startswith(t):
                    score += 60
                elif t in fields["id"]:
                    score += 40
                if t in fields["label"]:
                    score += 30
                if t in fields["attrs"]:
                    score += 10
                    match = match or next((f"{k}: {v}" for k, v in attrs.items() if t in f"{k} {v}".lower()), "")
            hits.append({"score": score, "ref": f"{e['path']}#{i}", "id": i, "class": e["class"], "domain": e["domain"],
                         "label": e["label"], "match": str(match)[:160]})
        if notes and (not cls):
            for dom, path in self.narrative_paths().items():
                if (domain and dom != domain) or not path.exists():
                    continue
                for n, line in enumerate(path.read_text().splitlines(), 1):
                    low = line.lower()
                    if terms and all(t in low for t in terms):
                        hits.append({"score": 5, "ref": f"{path.name}:{n}", "id": None, "class": "Narrative", "domain": dom,
                                     "label": path.name, "match": line.strip()[:160]})
        hits.sort(key=lambda h: (-h["score"], h["ref"]))
        return hits[:limit] if limit else hits


def _adjacency(edges):
    out_by, in_by = defaultdict(list), defaultdict(list)
    for s, p, o in edges:
        out_by[s].append((p, o))
        in_by[o].append((p, s))
    return out_by, in_by


def _by_domain(ents):
    by_dom = defaultdict(lambda: defaultdict(list))
    for i, e in ents.items():
        by_dom[e["domain"]][e["class"]].append(i)
    return by_dom


def _class_section(c, ids, ents, out_by, in_by):
    md = [f"## {c}", ""]
    for i in sorted(ids):
        e = ents[i]
        attrs = "; ".join(f"{k}: {v}" for k, v in (e.get("attrs") or {}).items())
        md.append(f"- **{e['label']}** (`{i}`)" + (f" - {attrs}" if attrs else ""))
        for p, o in sorted(out_by[i]):
            md.append(f"  - {p} -> {ents[o]['label']} (`{o}`)")
        for p, s in sorted(in_by[i]):
            md.append(f"  - <- {p} {ents[s]['label']} (`{s}`)")
    md.append("")
    return md


def _link(i, ents):
    return f"[[{i}|{ents[i]['label']}]]"


def _ids_to_links(text, ents):
    """Turn inline-code ids into [[id]] links outside fenced code blocks, for ids that exist."""
    out, fenced = [], False
    tick = chr(96)
    pat = re.compile(tick + r"([a-z0-9][a-z0-9._-]*)" + tick)
    for line in text.splitlines():
        if line.lstrip().startswith(tick * 3):
            fenced = not fenced
        if not fenced:
            line = pat.sub(lambda m: f"[[{m.group(1)}]]" if m.group(1) in ents else m.group(0), line)
        out.append(line)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------- init/adopt/install
def init(root):
    root = pathlib.Path(root).expanduser().resolve()
    if root.exists() and any(p for p in root.iterdir() if p.name not in (".DS_Store", ".obsidian")):
        return f"refused: {root} is not empty (use adopt for an existing ontology)"
    tpl = HERE.parent / "templates"
    if not (HERE.parent / ".claude-plugin" / "plugin.json").exists() or not (tpl / CONFIG).exists():
        return "refused: init runs from the ontology plugin, whose templates/ this engine copy does not have"
    root.mkdir(parents=True, exist_ok=True)
    for f in tpl.rglob("*"):
        if f.is_file():
            dest = root / f.relative_to(tpl)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    return f"created {root}"


def adopt(root, default_domain=None):
    root = pathlib.Path(root).expanduser().resolve()
    if (root / CONFIG).exists():
        return 0, f"{root / CONFIG} exists; nothing to do"
    if not (root / "schema.yaml").exists():
        return 1, f"{root} has no schema.yaml; use init for a new ontology"
    patterns = [p for p in ("graph.yaml", "graphs/*.yaml") if list(root.glob(p))]
    no_domain = []
    for p in patterns:
        for f in sorted(root.glob(p)):
            g = yaml.safe_load(f.read_text()) or {}
            if not isinstance(g, dict) or "domain" not in g:
                no_domain.append(f.name)
    if no_domain and not default_domain:
        return 1, f"these graph files have no domain: key, pass --default-domain: {', '.join(no_domain)}"
    cfg = {"format": 1, "schema": "schema.yaml", "graph_files": patterns, "default_domain": default_domain or "general",
           "narratives": {"pattern": "NOTES-<domain>.md"}, "exports": "exports"}
    if (root / "NOTES.md").exists() and default_domain:
        cfg["narratives"] = {default_domain: "NOTES.md", "pattern": "NOTES-<domain>.md"}
    (root / CONFIG).write_text("# Layout of this ontology folder, read by the ontology engine (build.py / ontology-plugin)\n" + yaml.safe_dump(cfg, sort_keys=False))
    return 0, f"wrote {root / CONFIG}"


def install_engine(root):
    """Copy this engine and its vendored PyYAML into the folder as build.py + vendor/.

    An older build.py and the existing vendor/ are moved to backups/<time>-plugin/ first; vendor/ is staged before
    the swap, so a failed copy leaves the old engine working."""
    root = pathlib.Path(root).expanduser().resolve()
    target = root / "build.py"
    if target.exists():
        m = re.search(r'ENGINE_VERSION = "([0-9.]+)"', target.read_text())
        if m and _ver(m.group(1)) >= _ver(ENGINE_VERSION) and (root / "vendor" / "yaml" / "__init__.py").exists():
            return f"build.py is engine {m.group(1)}; nothing to do"
    if pathlib.Path(__file__).resolve() == target:
        return "this is the folder's own engine; run install-engine from the plugin"
    bk = None
    if target.exists() or (root / "vendor").exists():
        bk = root / "backups" / (time.strftime("%Y%m%d-%H%M%S") + "-plugin")
        bk.mkdir(parents=True, exist_ok=False)
    staged = root / ".vendor-new"
    if staged.exists():
        shutil.rmtree(staged)
    shutil.copytree(HERE / "vendor", staged, ignore=shutil.ignore_patterns("__pycache__"))
    if target.exists():
        shutil.copy2(target, bk / "build.py")
    if (root / "vendor").exists():
        shutil.move(str(root / "vendor"), str(bk / "vendor"))
    shutil.move(str(staged), str(root / "vendor"))
    shutil.copy2(pathlib.Path(__file__).resolve(), target)
    return f"installed engine {ENGINE_VERSION} as {target}" + (f"; previous build.py and vendor/ in {bk}" if bk else "")


def _ver(v):
    return tuple(int(x) for x in v.split("."))


# ---------------------------------------------------------------------- CLI
class UsageError(Exception):
    pass


def _value(argv, flag, default=None):
    if flag not in argv:
        return default
    i = argv.index(flag)
    if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
        raise UsageError(f"{flag} needs a value")
    return argv[i + 1]


def main(argv):
    try:
        return _main(argv)
    except UsageError as exc:
        print(f"usage error: {exc}")
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        print(f"error: {type(exc).__name__}: {exc}")
        return 1


def _main(argv):
    root = HERE
    if "--dir" in argv:
        i = argv.index("--dir")
        if i + 1 >= len(argv):
            raise UsageError("--dir needs a value")
        root, argv = pathlib.Path(argv[i + 1]), argv[:i] + argv[i + 2:]
    cmd = argv[0] if argv and argv[0] in SUBCOMMANDS else None
    if cmd == "version":
        print(ENGINE_VERSION)
        return 0
    if cmd == "init":
        msg = init(root)
        print(msg)
        return 1 if msg.startswith("refused") else 0
    if cmd == "adopt":
        dd = _value(argv, "--default-domain")
        rc, msg = adopt(root, dd)
        print(msg)
        return rc
    if cmd == "install-engine":
        print(install_engine(root))
        return 0
    onto = Ontology(root)
    if cmd in ("show", "search"):
        ents, edges, errs = onto.check()
        if errs:
            print("\n".join(errs))
            return 1
        if cmd == "show":
            if len(argv) < 2:
                print("usage: show <id> [--depth N]")
                return 2
            raw = _value(argv, "--depth", "1")
            if not raw.isdigit() or int(raw) < 1:
                raise UsageError("--depth needs a whole number of 1 or more")
            depth = int(raw)
            print(onto.show(ents, edges, argv[1], depth))
            return 0
        args, opts, i = [], {"--domain": None, "--class": None, "--limit": "20"}, 1
        while i < len(argv):
            if argv[i] in opts:
                opts[argv[i]] = _value(argv[i:], argv[i])
                i += 2
            elif argv[i] in ("--no-notes", "--json"):
                opts[argv[i]] = True
                i += 1
            else:
                args.append(argv[i])
                i += 1
        if not str(opts["--limit"]).isdigit():
            raise UsageError("--limit needs a whole number")
        hits = onto.search(ents, args, opts["--domain"], opts["--class"], not opts.get("--no-notes"), int(opts["--limit"]))
        if opts.get("--json"):
            print(json.dumps(hits, indent=1, default=str))
        elif not hits:
            print("no match")
        else:
            for h in hits:
                print(f"{h['ref']}  [{h['class']}, {h['domain']}]  {h['label']}" + (f"  - {h['match']}" if h["match"] else ""))
        return 0
    if cmd == "validate":
        ents, edges, errs = onto.check()
        if errs:
            print("\n".join(errs))
            return 1
        print(f"OK: {len(ents)} entities, {len(edges)} relations")
        return 0
    # build (explicit, or legacy build.py forms)
    ents, edges, errs, warns = onto.build()
    if errs:
        print("\n".join(errs))
        return 1
    for w in warns:
        print(w)
    doms = sorted({e["domain"] for e in ents.values()})
    print(f"OK: {len(ents)} entities, {len(edges)} relations, domains {', '.join(doms)} -> {onto.out}")
    if cmd is None:
        if argv[:1] == ["--domain"] and len(argv) == 2:
            by_class = defaultdict(list)
            for i, e in ents.items():
                if e["domain"] == argv[1]:
                    by_class[e["class"]].append(i)
            if not by_class:
                print(f"no domain {argv[1]}")
            for c in sorted(by_class):
                print(f"{c}: " + ", ".join(sorted(by_class[c])))
        elif len(argv) == 1:
            print(onto.show(ents, edges, argv[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
