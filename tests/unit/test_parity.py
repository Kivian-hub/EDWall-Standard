"""The browser and the exporter must resolve inheritance to the same records."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.adapters.projects import ProjectStore
from src.adapters.revisions import publication
from src.demo import publish, station
from src.exchange.package import Package
from src.model.expressions import UNIVERSAL, Fragment

ROOT = Path(__file__).resolve().parents[2]
GROUPS = ("requirements", "documents")


def matches(patterns, samples):
    return [[bool(re.fullmatch(p, s)) for s in samples] for p in patterns]


def node(source, data):
    executable = shutil.which("node")
    if not executable:
        raise RuntimeError(
            "Node.js is required for browser tests. Install Node.js 24, add node to PATH "
            "and rerun the suite. See CONTRIBUTING.md."
        )
    root = ROOT / ".local/tmp"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        script, payload = Path(tmp) / "check.cjs", Path(tmp) / "data.json"
        script.write_text(source, encoding="utf-8")
        payload.write_text(json.dumps(data), encoding="utf-8")
        done = subprocess.run([executable, str(script), str(payload)], cwd=ROOT,
                              capture_output=True, check=True)
    return json.loads(done.stdout.decode("utf-8"))


MATCHES = """
const data = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const out = data.patterns.map(p => data.samples.map(s => new RegExp('^(?:' + p + ')$').test(s)));
process.stdout.write(JSON.stringify(out));
"""


def browser(model, parents, classes):
    source = (ROOT / "src/server/studio.js").read_text(encoding="utf-8")
    parts = ["let M, parents;", re.search(r"^const entries = .*$", source, re.M)[0]]
    for name in ("lineage", "effective"):
        parts.append(re.search(r"^function " + name + r"\([\s\S]*?^}", source, re.M)[0])
    parts.append("""
const data = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
M = data.model; parents = data.parents;
const out = {};
for (const group of data.groups) for (const obj of data.classes)
    out[group + '/' + obj] = [...effective(group, obj)].map(([suffix, r]) => [suffix, r.id, r.owner, r.value]);
process.stdout.write(JSON.stringify(out));
""")
    return node("\n".join(parts), dict(model=json.loads(model.encode()), parents=parents,
                                       classes=classes, groups=GROUPS))


def exporter(pack, group, classes):
    rows = pack.expanded(getattr(pack.model, group))
    result = {group + "/" + obj: [] for obj in classes}
    for key, row in rows.items():
        obj, suffix = key.split("/", 1)
        if obj not in classes:
            continue
        owner = row.get("inherited", obj)
        value = {k: v for k, v in row.items() if k != "inherited"}
        result[group + "/" + obj].append([suffix, owner + "/" + suffix, owner, value])
    return result


class Inheritance(unittest.TestCase):
    def setUp(self):
        root = ROOT / ".local/tmp"
        root.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(tmp.cleanup)
        self.store = ProjectStore(tmp.name)
        self.p = publish(self.store, station(self.store))
        self.snapshot = publication(self.store, self.p.id, "R1")

    def test_browser_matches_exporter(self):
        classes = [c.id for c in self.snapshot.catalog.classes]
        parents = dict(self.snapshot.catalog.parents)
        for propagate in (False, True):
            with self.subTest(propagate=propagate):
                self.snapshot.model.basis["propagate"] = propagate
                pack = Package(self.snapshot, "SQL")
                left = browser(self.snapshot.model, parents, classes)
                right = exporter(pack, "requirements", classes) | exporter(pack, "documents", classes)
                self.assertEqual({k: sorted(map(json.dumps, v)) for k, v in left.items()},
                                 {k: sorted(map(json.dumps, v)) for k, v in right.items()})
                self.assertTrue(any(v for v in right.values()))

    def test_inherited_records_appear_only_when_enabled(self):
        child = next(c.id for c in self.snapshot.catalog.classes
                     if c.id in dict(self.snapshot.catalog.parents))
        pack = Package(self.snapshot, "SQL")
        self.snapshot.model.basis["propagate"] = False
        self.assertEqual(exporter(pack, "requirements", [child])["requirements/" + child], [])
        self.snapshot.model.basis["propagate"] = True
        rows = exporter(pack, "requirements", [child])["requirements/" + child]
        self.assertTrue(rows)
        self.assertTrue(all(owner != child for _, _, owner, _ in rows))

    def test_exported_masks_agree(self):
        pack = Package(self.snapshot, "Synapse")
        patterns = [mask.expression for _, _, mask in pack.masks.values()]
        samples = set()
        for _, _, mask in pack.masks.values():
            text = mask.example
            samples.update((text, text[:-1], text + "A", "X" + text, text.lower(),
                            text.replace("A", "А")))
        samples = sorted(samples)
        self.assertEqual(matches(patterns, samples), node(MATCHES, dict(patterns=patterns, samples=samples)))


class Expressions(unittest.TestCase):
    """Python and ECMAScript disagree on shorthands, so the exported form must not carry them."""

    PATTERNS = ("[0-9]{4}", r"\d{4}", r"\w{3}", r"\s", r"[\s\S]{3}", "[A-Z]?", "P+",
                r"[\dA-F]{2}", r"\S{2}", r"\D", "[0-9]{3}[A-Z]?")
    # Cyrillic letters and Arabic-Indic digits separate Python \w and \d from the browser ones.
    SAMPLES = ("1140", "01140", "абв", "ГД", "١١٤٠", "abc", "A1_", " ", "\t", "\n",
               "a\nb", "A", "", "P+", "PP", "1F", "ab", "12", "x y", "001A", "001AA", "001А")

    def test_exported_forms_agree(self):
        patterns = [Fragment(p).expression for p in self.PATTERNS]
        self.assertFalse(any(re.search(r"\\[dDwWsS]", p.replace(UNIVERSAL, "")) for p in patterns))
        self.assertEqual(matches(patterns, list(self.SAMPLES)),
                         node(MATCHES, dict(patterns=patterns, samples=list(self.SAMPLES))))
