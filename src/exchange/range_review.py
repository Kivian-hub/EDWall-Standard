"""Project-specific RDL review. Never edit a live standard or use precomputed decisions."""
from collections import Counter
from datetime import date, timedelta
from . import issued


def fingerprint(value):
    return issued.digest(issued.encode(value))


def one(items, **keys):
    matches = [item for item in items if all(item[k] == v for k, v in keys.items())]
    issued.check(len(matches) == 1, "Missing or ambiguous RDL reference")
    return matches[0]


def analyse(data):
    policy = issued.validate(data["E02"])
    code = policy["projectId"]
    current = one(policy["versions"], revision="1.1")
    next_rule = one(policy["versions"], revision="1.1a")
    issued.check(len(policy["versions"]) == 2 and current["code"] == "HV"
                 and current["ranges"] == ["RG01", "RG02"]
                 and next_rule["ranges"] == current["ranges"] + ["RG04"]
                 and dict(current, revision="1.1a", ranges=next_rule["ranges"],
                          effective=next_rule["effective"]) == next_rule, "Unrelated rule change")
    parts = {r["id"]: r for r in policy["ranges"]}
    issued.check(len(parts) == 4 and set(parts) == {"RG01", "RG02", "RG03", "RG04"}, "Range set")
    request, fix = parts["RG03"], parts["RG04"]
    conflicts = issued.collisions(policy)
    issued.check(request["status"] == "requested" and request["decision"] == "CR-01"
                 and request["recipient"] == fix["recipient"] == "V02"
                 and request["prefix"] == fix["prefix"] and fix["effective"] == next_rule["effective"]
                 and fix["decision"] == "IM-04" and len(conflicts) == 2
                 and {x["left"] for x in conflicts} == set(current["ranges"])
                 and all(x["right"] == "RG03" for x in conflicts), "Range conflicts")
    changes = data["mapping"]["changes"]
    proposals = {r[0]: r for r in changes if r[2] == "R07" and r[5] in ("Запрос", "Проект")}
    approvals = [r for r in changes if r[0] == "CR-02" and r[2] == "R05" and r[4] == "RG04"]
    issued.check(len(approvals) == 1 and approvals[0][5] == "Согласовано"
                 and approvals[0][6].startswith(fix["decision"] + ".")
                 and proposals["CR-01"][4] == request["id"] and proposals["CR-02"][4] == fix["id"]
                 and approvals[0][7] == fix["effective"]
                 and issued.day(proposals["CR-02"][1]) <= issued.day(approvals[0][1]) <= fix["effective"],
                 "Decision and effective date")
    sample = one(data["cases"], line="L14", documentRevision="02")
    days = []
    for offset, rule in ((-1, current), (0, next_rule), (1, next_rule)):
        day = (date.fromisoformat(fix["effective"]) + timedelta(days=offset)).isoformat()
        item = dict(sample, revision=rule["revision"], date=day)
        days.append(dict(date=day, revision=rule["revision"], errors=issued.assess(policy, item)))
    issued.check([row["errors"] for row in days] == [["RANGE"], [], []], "L14 boundary")
    results = issued.evaluate(policy, data["cases"])
    last = [r for r in results if r["documentRevision"] == "02"]
    issued.check(len(last) == 16 and all(not r["errors"] for r in last), "Final document check")
    original = issued.validate(dict(policy, versions=[current], ranges=[parts[k] for k in current["ranges"]]))
    base = dict(title=f"{code} · HV · 1.1", E02=original, rule=current, effective=current["effective"],
                decision="IM-01 / IM-02", decisionDate=current["effective"])
    pending = dict(title=f"{code} · CR-01 · RG03", request=request, overlap=conflicts,
                   proposal=proposals["CR-01"], baseSha256=fingerprint(original))
    corrected = dict(title=f"{code} · HV · CR-02 · RG04 · 1.1a", E02=policy, rule=next_rule, request=fix,
                     effective=fix["effective"], decision=fix["decision"], decisionDate=approvals[0][1],
                     proposal=proposals["CR-02"], baseSha256=fingerprint(original), boundary=days)
    records = {"Base": base, "CR-01": pending, "CR-02": corrected}
    for cr in ("CR-03", "CR-04"):
        effects = [r for r in data["impact"] if r["change"] == cr]
        issued.check(effects and len(effects) == len({r["id"] for r in effects})
                     and all(r["id"].startswith(code + "-") and r["owner"] and r["module"]
                             for r in effects), "Impact scope")
        records[cr] = dict(title=f"{code} · {cr} · {proposals[cr][4]}", proposal=proposals[cr],
                           impact=effects, count=len(effects), changesApplied=False,
                           owners=dict(Counter(r["owner"] + "/" + r["module"] for r in effects)))
    return records


def assessment(data, records, kind):
    """Only the requested business view. Release of the E02 bytes is a separate operation."""
    candidate = records[kind]
    results = data["results"]
    report = dict(project=data["E02"]["projectId"], record=kind,
                  sources=data["E02"]["sources"], proposal=candidate.get("proposal"),
                  changesApplied=False)
    if kind in ("CR-03", "CR-04"):
        report.update(impact=candidate["impact"], count=candidate["count"], owners=candidate["owners"])
    elif kind == "CR-01":
        report.update(request=candidate["request"], collisions=candidate["overlap"],
                      occupied=sum(x["count"] for x in candidate["overlap"]))
    else:
        policy = candidate["E02"]
        report.update(rule=candidate["rule"], ranges=policy["ranges"], decision=candidate["decision"],
                      decisionDate=candidate["decisionDate"], collisions=issued.collisions(policy),
                      effective=candidate["effective"], digest=fingerprint(policy))
        if kind == "CR-02":
            report.update(boundary=candidate["boundary"], replacement=candidate["request"],
                          overlapsWithReplacement=[c for c in report["collisions"]
                                                   if "RG04" in (c["left"], c["right"])],
                          results=results, checked=len(results),
                          finalPassed=sum(r["documentRevision"] == "02" and not r["errors"]
                                          for r in results))
    return report


def dashboard(data, records):
    """Compute all figures in Standard, never in a browser driver."""
    mapping = data["mapping"]
    tags = mapping["tags"]
    mapped = sum(x["tags"] for x in mapping["usage"] if x["mapped"])
    by_rule = Counter(e for row in data["results"] for e in row["errors"])
    return dict(project=data["E02"]["projectId"], tags=tags, mapped=mapped,
                mappingPercent=round(100 * mapped / tags, 2),
                classes=data["E04"]["classes"],
                usage=[dict(r, percent=round(100 * r["tags"] / tags, 2)) for r in mapping["usage"]],
                errorsByRule=dict(by_rule), revisions=data["E02"]["versions"],
                ranges=data["E02"]["ranges"], changes=mapping["changes"],
                changesByMonth=dict(Counter(row[1][:7] for row in mapping["changes"] if row[2] == "R07"
                                              and row[5] in ("Запрос", "Проект"))),
                byRevision={rev:sum(bool(row["errors"]) for row in data["results"]
                                    if row["documentRevision"] == rev)
                            for rev in sorted({r["documentRevision"] for r in data["results"]})},
                missingByChange={k:sum(r["issue"] == "missing" for r in records[k]["impact"])
                                 for k in ("CR-03", "CR-04")},
                leading=data.get("leading"),
                boundary=records["CR-02"]["boundary"],
                impacts={k:records[k]["count"] for k in ("CR-03", "CR-04")})
