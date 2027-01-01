"""Session-only inspection and explicit creation from a validated Soma package."""
from src.i18n import tr
import base64
from collections import defaultdict
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile
import zlib

from src.exchange.contract import EDWALL, UPLOAD_TABLES, PackageError, specification, version_of
from src.exchange.reader import read_package
from src.model.standard import Attribute
from src.model.tagging import Block
from src.model.profiles import settings, check_profile, digest
from src.adapters.classes import catalog


def read_upload(raw, root):
    items = json.loads(raw)
    if not isinstance(items, list) or not items or len(items) > len(UPLOAD_TABLES):
        raise ValueError(tr('Select one Excel workbook or a complete set of CSV files.'))
    with TemporaryDirectory(dir=root) as directory:
        target = Path(directory)
        for item in items:
            name = item["name"]
            content = base64.b64decode(item["data"], validate=True)
            if len(items) == 1 and name.lower().endswith(".xlsx"):
                try:
                    with zipfile.ZipFile(io.BytesIO(content)) as book:
                        entries = book.infolist()
                        limit = 192 * 1024**2
                        if len(entries) > 1000 or sum(x.file_size for x in entries) > limit:
                            raise ValueError(tr('Workbook too large.'))
                        if any(x.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for x in entries):
                            raise ValueError(tr('Corrupt workbook Excel.'))
                        total = 0
                        for entry in entries:
                            with book.open(entry) as stream:
                                while chunk := stream.read(65536):
                                    total += len(chunk)
                                    if total > limit:
                                        raise ValueError(tr('Workbook too large.'))
                except (zipfile.BadZipFile, zlib.error, EOFError, OverflowError, RuntimeError) as exc:
                    raise ValueError(tr('Corrupt workbook Excel.')) from exc
                target = target / "input.xlsx"
                target.write_bytes(content)
            else:
                if name not in {k+".csv" for k in UPLOAD_TABLES} or (target / name).exists():
                    raise ValueError(tr('The selection must contain one complete export without duplicate tables.'))
                (target / name).write_bytes(content)
        try:
            return read_package(target)
        except PackageError as exc:
            detail = str(exc)
            if detail.startswith("CSV: missing [") and target.is_dir():
                missing = [name+".csv" for name in sorted(UPLOAD_TABLES)
                           if repr(name+".csv") in detail.partition("unexpected")[0]]
                message = tr("Missing tables. Add files from the same export: ") + ", ".join(missing)
            elif "mixed package_id" in detail or detail.startswith("Manifest[") and "inconsistent" in detail:
                message = tr("The files belong to different exports. Select files from a single revision.")
            elif detail == "EDWall-3D · package_id":
                message = tr("This export contains changes. Open the original files or export the revision again.")
            elif detail.startswith("StandardSnapshot"):
                message = tr("The publication is incomplete. Export the entire revision again.")
            elif detail.endswith(tr("{0}: incorrect headings or field order").format("")):
                message = tr("Check the column headings and their order. Use the original export.")
            else:
                message = tr("Cannot read this package. Select an original workbook or all CSV tables from one export.")
            raise ValueError(message) from exc


def inspect_package(rows):
    from src.exchange.evidence import package_policies
    from src.exchange.inventory import TABLE_LABELS, transfer_notes, transfer_status
    from src.exchange.presentation import FIELDS, Reading, caption
    status = transfer_status(rows)
    return dict(tables=rows, fingerprint=digest(rows), policies=list(package_policies(rows).values()),
                transfer=status, transferNotes=transfer_notes(status),
                columns={k: caption(k) for k in FIELDS}, display=Reading(rows).values(),
                labels={k: tr(TABLE_LABELS[k]) for k in rows},
                refs={k:v.get("refs", {}) for k,v in specification(version_of(rows))["tables"].items()})


def restore_attributes(model, rows):
    values = defaultdict(dict)
    for v in rows["ListValues"]:
        values[v["list_id"]][v["code"]] = v["name"]
    units = {r["id"]:r["name"] for r in rows["Units"]}
    english = {r["target_id"]:r for r in rows["Translations"]
               if r["target_table"]=="Attributes" and r["language"]=="en"}
    for r in rows["Attributes"]:
        try:
            if r["format"] is None and r["data_type"] == "text" and not r["unit_id"]:
                fmt = dict(code=r["id"], kind="list" if r["list_id"] else "text", example="")
            else:
                fmt = json.loads(r["format"])
                if not isinstance(fmt, dict) or not {"code", "kind", "example"} <= fmt.keys():
                    raise ValueError
        except (ValueError, TypeError) as exc:
            raise ValueError(tr("Attributes[{0}].format: check the value and export again.").format(r["id"])) from exc
        en = english.get(r["id"], {})
        quantity = fmt.get("quantity", units.get(r["unit_id"], ""))
        if fmt["kind"]=="decimal" and not quantity and "cfihos" in fmt:
            quantity = "CFIHOS · " + (fmt["cfihos"].get("dimension") or "Number")
        model.attributes[r["id"]] = Attribute(fmt["code"],r["name"],r["definition"] or r["name"],
            en=en.get("name",""),english=en.get("definition",""),kind=fmt["kind"],
            quantity=quantity,unit=r["unit_id"] or "",low=r["minimum"] or "",high=r["maximum"] or "",
            length=str(r["length"] or ""),values=values.get(r["list_id"],{}),example=fmt["example"])


def build_copy(model, writer, rows):
    """Recreate effective rules. Revision history and source grants stay with the original."""
    head = rows["Manifest"][0]
    if head["schema_version"] == EDWALL:
        raise ValueError(tr('Use Open file to inspect the EDWall-3D package.'))
    dest = head["profile"]
    writer._draft()
    if any(r["role"] == "general" for r in rows["Classes"]):
        writer.enable_general()
    if "Definitions" in rows:
        from src.exchange.extended import definitions
        model.definitions = definitions(rows)
        # Effective copies cannot retain live links to projects in a different catalogue.
        model.definitions.pop("composition", None)
        model.definitions.pop("abstract", None)
    db = writer._db
    for name in ("Classes","Attributes","Stages","Rules","Blocks","Disciplines"):
        for row in rows[name]:
            if "/" in row["id"] or row["id"] in ("__proto__","constructor","prototype"):
                raise ValueError(tr('{0} · invalid record ID.').format(name))
    model.basis.update(id=head["project_id"], name="Импорт Soma", version=head["revision"],
                       checksum=digest(rows), propagate=False)
    for row in rows["Classes"]:
        db.execute("""INSERT INTO class_record(id,role,code,original_name,source,version,record_id)
            VALUES(?,?,?,?,'PROJECT','DRAFT',?)""",
                   (row["id"],row["role"],row["code"],row["name"],row["id"]))
    for row in rows["Hierarchy"]:
        writer.set_parent(row["child_id"], row["parent_id"])
    for row in rows["Relations"]:
        db.execute("""INSERT INTO installation(id,tag_id,equipment_id,source,version,record_id)
            VALUES(?,?,?,'PROJECT','DRAFT',?)""",(row["id"],row["from_id"],row["to_id"],row["id"]))
    restore_attributes(model, rows)
    model.stages = {r["id"]:r["name"] for r in rows["Stages"] if r["id"]!="@tag"}
    model.disciplines = {r["id"]:r["name"] for r in rows["Disciplines"] if r["id"] not in ("@tag","@unassigned")}
    reasons = {r["target_id"]:r for r in rows["Overrides"] if r["target_table"]=="Requirements"}
    sources = defaultdict(set)
    for row in rows["Requirements"]:
        if row["data_source"]:
            sources[row["attribute_id"], row["stage_id"]].add((row["discipline_id"], row["data_source"]))
    for r in rows["Requirements"]:
        obj, attr, stage = r["class_id"],r["attribute_id"],r["stage_id"]
        fmt = json.loads(r["format"] or "{}")
        if stage=="@tag":
            model.bind(obj,attr,**fmt)
            continue
        if r["data_source"]:
            uid = digest(r["data_source"])
            model.sources[uid] = r["data_source"]
            model.assign(attr,stage,r["discipline_id"],uid)
        key = "/".join((obj,attr,stage))
        reason = reasons.get(r["id"],{})
        model.decide(key,r["state"],reason.get("reason") or "Импорт Soma",author=reason.get("author",""))
        if r["data_source"] and len(sources[attr, stage]) > 1:
            # Slot names can be reused with different property IDs in different classes.
            model.requirements[key]["assignment"] = dict(model.assignments[attr + "/" + stage])
        if "si" in fmt:
            model.requirements[key]["copied"] = fmt
    for r in rows["DocumentRequirements"]:
        model.documents["/".join((r["class_id"],r["document_id"],r["stage_id"]))] = json.loads(r["condition"])
    for r in rows["Blocks"]:
        regex = r["regex"] or ""
        if regex.startswith("^") and regex.endswith("$"):
            # The model adds full-match anchors. Check the rebuilt expression below.
            regex = regex[1:-1]
        try:
            model.blocks[r["id"]] = Block(r["name"], r["attribute_id"] or "", regex)
        except ValueError as exc:
            raise ValueError(tr("Blocks[{0}].regex: {1}").format(r["id"], exc)) from exc
    order = defaultdict(list)
    for r in sorted(rows["RuleBlocks"],key=lambda row:row["position"]):
        order[r["rule_id"]].append(r["block_id"])
    for r in rows["Rules"]:
        model.rules[r["id"]] = dict(name=r["name"], order=order[r["id"]])
    for r in rows["ClassRules"]:
        model.nominations[r["assigned_at_id"]] = dict(rule=r["rule_id"], reason="Импорт Soma")
    maps = {r["target_table"]+"/"+r["target_id"]: r["external_name"] for r in rows["Mappings"]}
    dialect = next((r["dialect"] for r in rows["ClassRules"]), "ECMAScript" if dest=="Synapse" else "Soma-1")
    model.profiles = {dest:settings(maps,dialect,2048 if dialect=="ECMAScript" else 32767)}
    cat = catalog(db)
    model.validate_classes(cat)
    actual = check_profile(model,cat,dest)
    expected = {r["class_id"]:(r["rule_id"],r["assigned_at_id"],r["expression"]) for r in rows["ClassRules"]}
    if expected != {obj:(rule,owner,mask.expression) for obj,(rule,owner,mask) in actual.items()}:
        raise ValueError(tr('Package assignments or expressions cannot be reproduced.'))
