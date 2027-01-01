"""Import project RDL, PBS and issuance workbooks without altering the source standard."""
from pathlib import Path
import csv
import re
from collections import Counter

from src.exchange.issued import check, digest, validate, collisions, evaluate, encode


def workbook(path, index):
    from openpyxl import load_workbook
    book = load_workbook(path, data_only=True, read_only=True)
    try:
        data = {}
        for sheet in book:
            rows = [r for r in sheet.values if any(v is not None for v in r)]
            index.append(dict(file=path.name, sheet=sheet.title, rows=len(rows)))
            data[sheet.title] = rows
        return data
    finally:
        book.close()


def _build_leading_card(lead_module, lead_row, project, revision, rdl_path, rdl, classes, masks, local):
    """Build the leading aggregate card without aborting compilation on tag/RDL mismatches."""
    prefix = "-".join(lead_row[k] for k in ("Area", "Unit", "System"))
    lcode, lcid, ldiscipline = lead_row["Код"], lead_row["Класс"], lead_row["Раздел"]
    ltag = lead_row["Тег"]
    mask = masks.get((lcode, lcid), "")
    before, _, tail = ltag.rpartition("-" + lcode + "-")
    parts = re.fullmatch(r"([0-9]+)([A-Za-z]*)", tail or "")
    pbs_row = next((r for r in rdl["PBS"] if len(r) >= 9 and r[1] == prefix and r[8] == project), None)
    profile = classes.get((lcode, lcid))
    checks = {
        "code": any(c == lcode for c, _ in classes),
        "class": profile is not None,
        "number": bool(mask) and parts is not None and before == prefix
                  and re.fullmatch(mask, ltag) is not None,
        "project": prefix in local and pbs_row is not None,
    }
    module = {"id": str(lead_module[0]), "name": str(lead_module[1])}
    for slot, value in zip(("x", "y", "length", "width"), lead_module[3:7]):
        if value is not None:
            module[slot] = str(value)
    return {
        "project": project, "module": module,
        "tag": ltag, "code": lcode,
        "number": parts.group(1) if parts else "", "suffix": parts.group(2) if parts else "",
        "name": lead_row.get("Наименование", ""), "classId": lcid, "discipline": ldiscipline,
        "pbs": {"prefix": prefix, "area": lead_row["Area"], "unit": lead_row["Unit"],
                "system": lead_row["System"],
                "territory": str(pbs_row[5]) if pbs_row else "",
                "purpose": str(pbs_row[6]) if pbs_row else "",
                "technology": str(pbs_row[7]) if pbs_row else "",
                "plant": str(pbs_row[8]) if pbs_row else ""},
        "rdl": {"file": rdl_path.name, "revision": revision, "mask": mask,
                "fields": len(profile) if profile else 0},
        "checks": checks,
    }


def compile_project(root, project, revision, recipient):
    index = []
    rdl_path = root/"01_RDL"/("EDWall-RDL-" + revision + ".xlsx")
    pbs_path = root/"02_PBS/PBS.xlsx"
    control_path = root/"11_Roles/Control/Control.xlsx"
    tags_path = root/"03_Input/CSV/Tags.csv"
    sources = {p.name: digest(p.read_bytes()) for p in (rdl_path, pbs_path, control_path, tags_path)}
    rdl = workbook(rdl_path, index)
    pbs = workbook(pbs_path, index)
    control = workbook(control_path, index)
    # Preserve sheet provenance. A reference sheet does not become an executable rule.
    sections = {"Профиль теста": "fields", "Назначения": "masks", "PBS": "prefixes",
                "Проекты": "projects", "Структура": "structure", "Модули": "modules",
                "Разделы": "disciplines", "Выдачи": "ranges", "Редакции": "versions",
                "Изменения": "changes", "Ведомости": "documents"}
    for sheet in index:
        sheet["target"] = sections.get(sheet["sheet"], "reference")
    modules = {r[0]: r[1] for r in pbs["Модули"][1:]}
    lead_module = next((r for r in pbs["Модули"][1:] if len(r) > 2 and str(r[2] or "").strip()), None)
    lead_tag = str(lead_module[2]).strip() if lead_module else ""
    disciplines = {r[0]: r[1] for r in pbs["Разделы"][1:]}
    usage = Counter()
    prefixes = {r[1] for r in rdl["PBS"] if len(r) >= 9 and r[8] == project}
    check(prefixes and any(len(r)>1 and r[1] == project for r in rdl["Проекты"]), "RDL project")
    local = {}
    for prefix, area, unit, system, *rest in pbs["Структура"][1:]:
        check(prefix == "-".join([area, unit, system]) and prefix in prefixes
              and rest[-1] == project and prefix not in local, "PBS: " + prefix)
        local[prefix] = [area, unit, system]
    classes = {}
    for row in rdl["Профиль теста"]:
        if len(row) < 9 or row[4] != "Позиция":
            continue
        _, code, _, cid, _, slot, prop, label, *_ = row
        name, _, unit = label.partition(" · ")
        fields = classes.setdefault((code, cid), {})
        check(slot not in fields, "Duplicate slot " + slot)
        fields[slot] = dict(propertyId=prop, name=name, required=True, unit=unit or None)
    masks = {(r[1], r[6]): r[10] for r in rdl["Назначения"] if len(r) > 10 and r[3] == "TAG"}
    versions, ranges = [], []
    for row in control["Редакции"][1:]:
        version, when, owner, cid, code, slot, prop, unit, dn, allowed = row
        profile = classes[code, cid][slot]
        check(owner == project and profile["propertyId"] == prop and profile["unit"] == unit, "Class / DN")
        versions.append(dict(revision=version, effective=when, classId=cid, code=code, slot=slot,
                             propertyId=prop, unit=unit, dn=dn.split(", "), ranges=allowed.split(", "),
                             sourceMask=masks[code, cid]))
    check(versions[0]["revision"] == revision, "RDL revision")
    widths = set()
    for row in control["Выдачи"][1:]:
        uid, owner, prefix, code, lo, hi, target, state, decision, when, version = row
        check(owner == project and state in ("Выдан", "Запрос"), "Project or status: " + uid)
        widths.update([len(str(lo)), len(str(hi))])
        ranges.append(dict(id=uid, prefix=prefix, code=code, start=lo, end=hi, recipient=target,
                           status="issued" if state == "Выдан" else "requested", decision=decision,
                           effective=when, revision=version))
    check(len(widths) == 1, "Number width")
    policy = validate(dict(schema="edwall.standard.range/1", projectId=project, purpose="E02", recipient="Audit",
                           revision=revision, sources=sources, pbs=local, digits=widths.pop(),
                           versions=versions, ranges=ranges))
    cases = []
    for i, row in enumerate(control["Ведомости"][1:], 2):
        doc, rev, when, version, line, partner, supply, tag, code, dn, unit = row
        rule = next(v for v in versions if v["revision"] == version)
        check(doc.startswith(project+"-") and supply.startswith(project+"-"), "Line project")
        cases.append(dict(document=doc, documentRevision=rev, projectId=project, date=when, revision=version,
                          line=line, recipient=partner, delivery=supply, tag=tag, code=code, dn=dn, unit=unit,
                          pbs=tag.rpartition("-"+code+"-")[0], classId=rule["classId"],
                          propertyId=rule["propertyId"], source="Control.xlsx/Ведомости/"+str(i)))
    check(cases, "No source records")
    resolved = evaluate(policy, cases)
    good = next(cases[i] for i, r in enumerate(resolved) if not r["errors"])
    negative = [dict(row=dict(good, **{k: v}), error=e) for k,v,e in (
        ("dn", None, "DN"), ("pbs", "", "PBS"), ("recipient", "", "RECIPIENT"),
        ("classId", "", "classId"), ("revision", "", "revision"), ("projectId", "", "PROJECT"))]
    changes = control["Изменения"][1:]
    effects, exceptions = [], []
    used = set()
    seen = set()
    lead_row = None
    with tags_path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, delimiter=";"):
            uid, code, cid = row["ID"], row["Код"], row["Класс"]
            if lead_tag and row["Тег"] == lead_tag and lead_row is None:
                lead_row = row
            check(uid.startswith(project+"-") and uid not in seen, "Tag ID: " + uid)
            seen.add(uid)
            usage[code, cid] += 1
            prefix = "-".join(row[k] for k in ("Area","Unit","System"))
            if prefix not in local or not row["Тег"].startswith(prefix + "-"):
                exceptions.append(dict(id=uid, field="PBS", value=prefix))
            if (code, cid) in classes:
                used.add((code, cid))
            else:
                exceptions.append(dict(id=uid, field="class", code=code, value=cid))
            for change, _, _, _, ref, _, description, _ in changes:
                if ref in {v["propertyId"] for v in versions if v["code"] == code}:
                    kind = "unit"
                    slot = next(v["slot"] for v in versions if v["propertyId"] == ref and v["code"] == code)
                elif " / " in ref and ref.split(" / ")[0] == code:
                    kind, slot = "class", "Класс"
                else:
                    continue
                effects.append(dict(change=change, kind=kind, id=uid, tag=row["Тег"], owner=row["Раздел"],
                                    module=row["Модуль"], prefix=prefix, classId=cid, field=slot, value=row[slot],
                                    issue="missing" if not row[slot] else "review", proposal=description))
    audit = [dict(code=code, classId=cid, tags=number, mapped=(code,cid) in classes)
             for (code,cid), number in sorted(usage.items())]
    profiles = []
    for code, cid in sorted(used):
        fields = classes[code, cid]
        check(set(fields) == {f"A{i}" for i in range(1,9)}, "Slots: " + code)
        profiles.append(dict(classId=cid, code=code, fields=fields, modelRequired=True))
    handover = dict(schema="edwall.standard.requirements/1", purpose="E04", projectId=project,
                    recipient=recipient, revision=revision, packageId=project+"-E04-"+revision,
                    sources=sources, classes=profiles)
    leading = (_build_leading_card(lead_module, lead_row, project, revision, rdl_path, rdl, classes, masks, local)
               if lead_module and lead_row else None)
    return {"E02": policy, "E04": handover, "cases": cases, "results": resolved,
            "collisions": collisions(policy), "negative": negative, "impact": effects,
            "leading": leading,
            "mapping": dict(projectId=project, tables=index, modules=modules, disciplines=disciplines, usage=audit, exceptions=exceptions, tags=len(seen), changes=changes)}


def export(root, target, project, revision, recipient):
    data = compile_project(root, project, revision, recipient)
    target.mkdir(parents=True, exist_ok=False)
    for key, value in data.items():
        (target/(key+".json")).write_bytes(encode(value))
    pins = {p.name:digest(p.read_bytes()) for p in target.glob("*.json")}
    (target/"inventory.json").write_bytes(encode(pins))
    print(project, data["mapping"]["tags"], len(data["impact"]), pins)
    return data


if __name__ == "__main__":
    import sys
    export(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
