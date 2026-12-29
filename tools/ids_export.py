"""Review and create a draft for independent checks on a separate IFC4 model."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.exchange.contract import EDWALL, EDWALL_TABLES, validate
from src.exchange.ids import draft, preview
from src.exchange.reader import decode_table, read_package
from src.i18n import tr, using_language
from src.model.evidence import describe


def load(source):
    if source.is_dir():
        return read_package(source)
    limit = 192 * 1024**2
    with ZipFile(source) as archive:
        parts = archive.infolist()
        if (len(parts) > 1000 or len(parts) != len(set(archive.namelist()))
                or sum(item.file_size for item in parts) > limit):
            raise ValueError
        if source.suffix.lower() == ".xlsx":
            return read_package(source)
        if source.suffix.lower() != ".zip" or set(archive.namelist()) != {k + ".csv" for k in EDWALL_TABLES}:
            raise ValueError
        rows = {}
        for table in EDWALL_TABLES:
            with archive.open(table + ".csv") as raw, io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
                rows[table] = decode_table(table, csv.reader(stream, strict=True), EDWALL)
        validate(rows)
        return rows


def mapping(path):
    def unique(items):
        result = dict(items)
        if len(items) != len(result):
            raise ValueError
        return result

    if path.stat().st_size > 2 * 1024**2:
        raise ValueError
    return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)


def review(plan, *, created=False):
    reasons = dict(
        designation=tr("Designation rules need a separate check."), otherStage=tr("Different stage."),
        unmapped=tr("No IFC mapping selected."), role=tr("Only equipment classes are supported."),
        optional=tr("The value is optional."), notApplicable=tr("The requirement does not apply."),
        undetermined=tr("The applicability is undecided."),
        evidence=tr("Supporting records must be reviewed separately."), source=tr("The data source is missing."),
        values=tr("Only closed lists of text identifiers up to 255 characters are supported."),
        constraints=tr("Additional property constraints require a separate check."),
        document=tr("Document requirement."), relation=tr("Installation relationship."), mask=tr("Designation pattern."))
    lines = [tr("IDS draft for a separate IFC4 check"), plan["revision"] + " · " + plan["stage"],
             tr("Only explicitly mapped equipment codes are included. Check the IFC mapping, source, discipline and single value per property separately."),
             tr("No independent validation has been performed. This draft cannot confirm full compliance."),
             tr("IDS draft created for separate validation.") if created else
             tr("Draft blocked. Select at least one supported requirement and resolve every unsupported selection.")
             if plan["blocked"] else tr("Preview only. Review the requirements before creating an IDS file.")]
    for group, name in (("supported", tr("Included in the draft")), ("omitted", tr("Outside the draft"))):
        lines.extend(("", name + " · " + str(len(plan[group]))))
        for cell in plan[group]:
            fields = [cell["classCode"], cell["propertyCode"], cell["stage"], cell.get("source")]
            if cell.get("evidence"):
                fields.append(describe(cell["evidence"]))
            if target := cell["target"]:
                fields += [target["entity"], target["propertySet"], target["baseName"], target["dataType"]]
            if "codes" in cell:
                fields.append(json.dumps(cell["codes"], ensure_ascii=False))
            fields.extend(reasons[key] for key in cell["reasons"])
            lines.append(" · ".join(" ".join(f.splitlines()) for f in fields if f))
    lines.extend(("", tr("Review fingerprint") + " · " + plan["reviewSha256"]))
    return "\n".join(lines) + "\n"


def report_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")


def write(output, files):
    """Expose the files as one new directory only after the whole review was written."""
    if output.exists():
        raise ValueError
    with TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / "Inspection"
        folder.mkdir()
        for name, data in files.items():
            (folder / name).write_bytes(data)
        folder.rename(output)


def run(args):
    try:
        rows = load(args.source)
        stages = {r["id"]: r["name"] for r in rows["Stages"] if r["id"] != "@tag"}
        stage = next(iter(stages))
        choices = dict(ifcVersion="IFC4", packageId=rows["Manifest"][0]["package_id"], stageId=stage, properties={})
        preview(rows, choices)
    except Exception:
        print(tr("Use the original CSV folder, CSV archive or XLSX workbook for EDWall-3D."), file=sys.stderr)
        return 2
    if not args.mapping:
        if args.reviewed:
            print(tr("Check the command arguments."), file=sys.stderr)
            return 2
        index = dict(stages=stages, classes=rows["Classes"], attributes=rows["Attributes"],
                     requirements=rows["Requirements"])
        files = {"Mapping.json": report_json(choices), "Requirements.json": report_json(index)}
        message = tr("Review the list of stages and requirements, then fill in a copy of the mapping file.")
        status = 0
    else:
        try:
            choices = mapping(args.mapping)
        except (OSError, ValueError, RecursionError):
            print(tr("Check the mapping file for missing or repeated fields."), file=sys.stderr)
            return 2
        try:
            plan = preview(rows, choices)
            text = review(plan, created=bool(args.reviewed))
            files = {"Inspection.json": report_json(plan), "Review.txt": text.encode("utf-8")}
            if args.reviewed:
                files["Inspection-draft.ids"] = draft(rows, choices, args.reviewed)
        except ValueError as exc:
            print(str(exc) or tr("Check the export and mapping. No IDS file was created."), file=sys.stderr)
            return 2
        status = 3 if plan["blocked"] else 0
        message = tr("IDS draft created for separate validation.") if args.reviewed else text
    try:
        write(args.output, files)
    except (ValueError, OSError):
        print(tr("Choose a new output folder in an existing location."), file=sys.stderr)
        return 2
    print(message, end="" if message.endswith("\n") else "\n")
    return status


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, tr("Check the command arguments.") + "\n")


def main(argv):
    with using_language("ru" if "--language=ru" in argv or ("--language", "ru") in zip(argv, argv[1:]) else "en"):
        parser = Parser(add_help=False, allow_abbrev=False, usage=argparse.SUPPRESS,
                        description=tr("IDS draft for a separate IFC4 check"))
        options = parser.add_argument_group(tr("Options for creating an IDS draft"))
        options.add_argument("source", type=Path, help=tr("Export folder, CSV archive or XLSX workbook"))
        options.add_argument("output", type=Path, help=tr("New folder for review files"))
        options.add_argument("--mapping", type=Path, help=tr("IFC4 property mapping in JSON"))
        options.add_argument("--reviewed", help=tr("SHA-256 of the reviewed selection"))
        options.add_argument("--language", choices=("en", "ru"), help=tr("Messages and report language"))
        options.add_argument("-h", "--help", action="help", help=tr("Show help and exit"))
        return run(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
