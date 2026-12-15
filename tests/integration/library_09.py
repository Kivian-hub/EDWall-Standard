"""Independently reconcile a real local SQLite snapshot with XLSX using openpyxl."""

import json
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".local/qa/01/lib"))

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, range_boundaries

SCHEMA = ROOT / "schemas/cfihos/2.0.0"


def read_original(db, profile, rules):
    source = ROOT / ".local/sources/cfihos-2.0" / profile["files"]["C-ST-001"]["file"]
    result = {}
    total = populated = 0
    with closing(load_workbook(source, read_only=True)) as book:
        for sheet, spec in profile["tables"].items():
            start, header, end, last = range_boundaries(spec["range"])
            letters = [get_column_letter(i) for i in range(start, end + 1)]
            content = book[sheet].iter_rows(min_row=header + 1, max_row=last, min_col=start,
                                             max_col=end, values_only=True)
            original = {n: [None if v is None else str(v) for v in values]
                        for n, values in enumerate(content, header + 1) if any(v is not None for v in values)}
            assert len(original) == spec["rows"], sheet
            indexed, keys = {}, set()
            status_col = [f[0] for f in spec["fields"]].index("status")
            for uid, line, raw, status, key in db.execute(
                "SELECT uid,source_row,raw,status,source_key FROM record WHERE sheet=?", (sheet,)
            ):
                cells = original.pop(line)
                assert cells == json.loads(raw), (sheet, line)
                total += len(cells)
                populated += sum(v is not None for v in cells)
                assert status == cells[status_col], (sheet, line)
                fields = dict(zip(letters, cells))
                expected = tuple(fields[x] for x in rules[sheet]["key"])
                assert expected not in keys and tuple(json.loads(key)) == expected, (sheet, line)
                keys.add(expected)
                indexed[uid] = fields
            assert not original and len(indexed) == len(keys) == spec["rows"], sheet
            result[sheet] = indexed
    assert (total, populated) == (614212, 480175)
    print("All 614212 cells including nulls, physical coordinates, status and keys agree.")
    return result


def verify_links(db, rules, data):
    actual = {(src, col, n): dst for src, col, n, dst in db.execute("SELECT * FROM link")}
    issues = {(src, col, n): (kind, dst) for src, col, n, kind, dst in db.execute(
        "SELECT src,field,part,kind,candidate FROM issue WHERE part>0")}
    counts = Counter()
    for sheet, spec in rules.items():
        for link in spec.get("links", []):
            lookup, folded = defaultdict(list), defaultdict(list)
            for dst, row in data[link["target"]].items():
                if any(row[k] != v for k, v in link.get("where", {}).items()):
                    continue
                target = tuple(row[x] for x in link["to"])
                if all(target):
                    lookup[target].append(dst)
                    folded[tuple(" ".join(s.casefold().split()) for s in target)].append(dst)
            for uid, row in data[sheet].items():
                col = link["from"]
                values = tuple(row[k] for k in col)
                if not any(values):
                    continue
                parts = [(v.strip(),) for v in values[0].split(";")] if "split" in link else [values]
                for n, part in enumerate(parts, 1):
                    k = uid, col, n
                    if len(lookup[part]) == 1:
                        assert actual.pop(k) == lookup[part][0], (sheet, col, part)
                        counts["exact"] += 1
                    else:
                        kind, dst = issues.pop(k)
                        matches = folded[tuple(" ".join((s or "").casefold().split()) for s in part)]
                        if not matches:
                            assert kind == "missing" and dst is None
                        else:
                            assert kind == "candidate" and matches == [dst]
                        counts[kind] += 1
    assert not actual and not issues
    assert counts == {"exact": 116621, "candidate": 1600, "missing": 20}, counts
    print("All links and unmatched references agree:", dict(counts))


def check_classes(db, data):
    tag = {r["A"] for r in data["tag class"].values()}
    unit = {r["A"] for r in data["equipment class"].values()}
    assert len(tag & unit) == 923
    parents = {}
    for row in data["tag or equipment class"].values():
        assert (row["F"] == "yes") == (row["B"] in tag)
        assert (row["G"] == "yes") == (row["B"] in unit)
        parents[row["C"]] = row["D"]
    for name in parents:
        seen = set()
        while name:
            assert name not in seen
            seen.add(name)
            name = parents[name]
    assert db.execute("""SELECT role,count(*),count(distinct code) FROM classes
                       GROUP BY role ORDER BY role""").fetchall() == [
        ("document", 457, 457), ("equipment", 942, 942), ("tag", 961, 961)]
    assert db.execute("""SELECT count(*) FROM record r
        JOIN link a ON r.uid=a.src AND a.field='A' JOIN classes t ON a.dst=t.uid AND t.role='tag'
        JOIN link b ON r.uid=b.src AND b.field='B' JOIN classes e ON b.dst=e.uid AND e.role='equipment'
        WHERE r.sheet='tag equipment class relationshi'""").fetchone() == (1057,)
    print("Role flags, hierarchy, unique class codes and all 1057 tag-equipment pairs OK.")


def run(root):
    profile = json.loads((SCHEMA / "profile.json").read_text(encoding="utf8"))
    rules = json.loads((SCHEMA / "keys.json").read_text(encoding="utf8"))
    with closing(sqlite3.connect(root.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT count(*) FROM record").fetchone() == (56877,)
        assert db.execute("SELECT count(*) FROM record WHERE status='TERMINATED'").fetchone() == (4581,)
        assert dict(db.execute("SELECT kind,count(*) FROM issue GROUP BY kind")) == {
            "blank_identifier": 3363, "blank_mandatory": 9331, "unconfirmed_pair": 11,
            "candidate": 1600, "missing": 20}
        assert {k: json.loads(v) for k, v in db.execute("SELECT * FROM manifest")} == {
            "profile": profile, "keys": rules}
        data = read_original(db, profile, rules)
        verify_links(db, rules, data)
        check_classes(db, data)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    run(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / ".local/library/cfihos-2.0.0.sqlite")
