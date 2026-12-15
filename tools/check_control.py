"""Check only the synthetic DEMO-02 example, without importing Soma."""

import json
import re


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate fixture key: {key!r}")
        result[key] = value
    return result


def check_control(read, patterns, examples):
    def load(name):
        return json.loads(read(f"tests/fixtures/control/{name}.json"), object_pairs_hook=unique_keys)

    def expect(actual, wanted, label):
        if actual != wanted:
            raise ValueError(f"DEMO-02 {label}: got {actual!r}, expected {wanted!r}")

    project, expected = load("project"), load("expected")
    expect(project["synthetic"] is True, True, "synthetic marker")
    expect(project["id"], expected["project"], "project")
    expect(project["revisions"], {"R1": {"UNIT.length": 4}, "R2": {"UNIT.length": 5}},
           "only UNIT.length may change")
    classes = project["classes"]
    roles = {key: role for role, keys in expected["classesByRole"].items() for key in keys}
    expect({k: c["role"] for k, c in classes.items()}, roles, "class roles")
    expect([classes[key]["code"] for key in ("T-PUMP", "E-PUMP")], ["PUMP", "PUMP"], "shared code")
    expect(project["relations"], [{"position": "T-PUMP", "installedEquipment": "E-PUMP"}], "link")
    attrs = project["attributes"]
    expect(attrs["FLOW"]["unit"], expected["flowUnit"], "flow unit")
    expect(sorted(project["lists"][attrs["DESIGN"]["list"]]), expected["designCodes"], "design codes")
    expect(attrs["DESIGN"]["type"], "text", "design type")

    def rows(group, field):
        result = {}
        for row in project[group]:
            key = row["class"], row[field], row["stage"]
            if key in result or key[0] not in classes or key[2] not in project["stages"]:
                raise ValueError(f"Duplicate or unknown {group} entry: {key}")
            if key[1] not in (classes if field == "document" else attrs):
                raise ValueError(f"Unknown {field}: {key[1]}")
            if row["source"] not in project["sources"]:
                raise ValueError(f"Unknown source: {row['source']}")
            result[key] = row["state"], row["source"]
        return result

    def compare(data, group):
        expect(sorted([*k, *v] for k, v in data.items()), sorted(expected[group]), group)

    base = rows("requirements", "attribute")
    changes = rows("overrides", "attribute")
    rd = ("T-PUMP", "FLOW", "RD")
    expect(base[rd], ("optional", "BASE"), "original RD requirement")
    expect(changes, {rd: ("required", "PROJECT")}, "project override")
    compare({**base, **changes}, "effective")
    compare(rows("documents", "document"), "documents")

    rule = project["rule"]
    order = ["unit", "dash", "type", "dash", "number", "suffix"]
    expect(rule["order"], order, "rule order")
    expect(project["blocks"], {
        "unit": {"attribute": "UNIT"}, "dash": {"regex": "-"},
        "type": {"attribute": "TYPE"}, "number": {"attribute": "SEQ"},
        "suffix": {"regex": "[A-Z]?"},
    }, "block sources")
    expect(sorted(set(classes) - set(rule["assignments"])), sorted(expected["withoutRule"]), "no rule")
    labels = {"T-PUMP": "Насос", "T-MOTOR": "Электродвигатель"}
    expect(set(rule["assignments"]), set(labels), "assigned classes")
    expect(attrs["SEQ"]["length"], 3, "sequence width")
    for key, code in [("T-PUMP", "UP"), ("T-MOTOR", "EM")]:
        expect(rule["assignments"][key], {"UNIT": True, "TYPE": code, "SEQ": True}, key)

    # Cross-check the hand-written answers against the independent TAGGING examples.
    answers = {(rev, key): expr for rev, group in expected["patterns"].items()
               for key, expr in group.items()}
    expect({f"{rev} {labels[key]}": expr for (rev, key), expr in answers.items()},
           {name: regex.pattern for name, regex in patterns.items()}, "TAGGING expressions")
    cases = expected["tagCases"]
    for tag, label in examples:
        pair = cases[tag]
        expect("—" if pair is None else f"{pair[0]} {labels[pair[1]]}", label, repr(tag))
    expect(len(cases), 17, "tag case count")
    for tag, pair in cases.items():
        matches = [list(key) for key, expr in answers.items() if re.fullmatch(expr, tag)]
        expect(matches, [] if pair is None else [pair], repr(tag))
    print(f"DEMO-02 fixture only: {len(classes)} classes, {len(base)} requirements, "
          f"{len(cases) * len(answers)} regex comparisons including TAGGING")
