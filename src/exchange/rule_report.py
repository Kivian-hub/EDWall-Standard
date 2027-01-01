"""Local preflight of a project workbook set and a searchable, printable review."""
import base64
from collections import Counter
from datetime import date
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from src.exchange.issued import check
from src.exchange.project_rules import compile_project
from src.i18n import language, tr


def issue_labels():
    return {"MASK": tr("Invalid tag format"), "DN": tr("Missing or invalid DN"),
            "RANGE": tr("Number outside the issued range"), "PBS": tr("Unknown project prefix"),
            "RECIPIENT": tr("Different recipient"), "DUPLICATE": tr("Repeated tag"),
            "code": tr("Code mismatch"), "unit": tr("Unit mismatch"), "classId": tr("Class mismatch"),
            "projectId": tr("Different project"), "PROJECT": tr("Different project"),
            "propertyId": tr("Different property"), "revision": tr("Different rule revision"),
            "NO_RULE": tr("No rule in effect on this date")}


def workbook(data):
    import xlsxwriter
    buf = BytesIO()
    with xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_formulas": False,
                                   "strings_to_urls": False}) as book:
        head = book.add_format(dict(bold=True, bg_color="#165343", font_color="white"))
        def table(title, header, rows):
            sheet = book.add_worksheet(title)
            sheet.write_row(0, 0, header, head)
            sheet.freeze_panes(1, 2)
            for i, row in enumerate(rows, 1):
                sheet.write_row(i, 0, row)
            sheet.autofilter(0, 0, len(rows), len(header)-1)
            sheet.set_column(0, len(header)-1, 24)
            sheet.set_landscape()
            sheet.repeat_rows(0)
            sheet.fit_to_pages(1, 0)
        labels = issue_labels()
        table(tr("Rule checks"), [tr("Document"),tr("Revision"),tr("Line ID"),tr("Tag"),tr("Date"),
              tr("Rules revision"),tr("Recipient"),"DN",tr("Unit"),tr("Confirmation"),tr("Comment"),
              tr("Source")], [[r["document"],r["documentRevision"],r["line"],r["tag"],r["date"],
              r["revision"],r["recipient"],r["dn"],r["unit"],
              tr("Requires review") if r["errors"] else tr("Rule matched"),", ".join(labels.get(e, e) for e in r["errors"]),
              r["source"]] for r in data["results"]])
        table(tr("Rules revision"), [tr("Revision"), tr("Date"), tr("Class"), tr("Unit"), "DN", tr("Number range")],
              [[v["revision"],v["effective"],v["classId"],v["unit"],", ".join(v["dn"]),", ".join(v["ranges"])]
               for v in data["E02"]["versions"]])
        table("RDL", ["ID", tr("Date"), tr("Role"), tr("Source"), tr("Link"), tr("Status"), tr("Comment"), tr("Due date")],
              data["mapping"]["changes"])
        table("PBS", ["PBS", "Area", "Unit", "System"],
              [[prefix, *parts] for prefix,parts in data["E02"]["pbs"].items()])
        lead = data.get("leading")
        if lead:
            yes = lambda v: tr("Yes") if v else tr("No")
            table(tr("Leading aggregate card"), [tr("Field"), tr("Value")], [
                [tr("Project"), lead["project"]],
                [tr("Module"), lead["module"]["id"] + " · " + lead["module"]["name"]],
                [tr("Tag"), lead["tag"]],
                [tr("Code"), lead["code"]],
                [tr("Number in tag"), lead["number"] + (" · " + lead["suffix"] if lead["suffix"] else "")],
                [tr("Class"), lead["name"] + " · " + lead["classId"] + " · " + lead["discipline"]],
                ["PBS", " · ".join([lead["pbs"][k] for k in ("prefix", "area", "unit", "system", "territory", "purpose", "technology")])],
                [tr("Plant"), lead["pbs"]["plant"]],
                [tr("Mask"), lead["rdl"]["mask"]],
                [tr("Matches RDL"), tr("Code") + " · " + yes(lead["checks"]["code"]) + " · " + tr("Number in tag") + " · " + yes(lead["checks"]["number"]) + " · " + tr("Class") + " · " + yes(lead["checks"]["class"])],
                [tr("Site belongs to the project"), yes(lead["checks"]["project"])]
            ])
        graphs = book.add_worksheet(tr("Charts"))
        graphs.set_column("A:A", 36)
        graphs.set_column("B:B", 16)
        graphs.freeze_panes(1, 0)
        mapping = data["mapping"]
        by_class = Counter()
        for item in mapping["usage"]:
            by_class[item["classId"]] += item["tags"]
        series = [
            (tr("Tags by class"), by_class.most_common(12)),
            (tr("Issues by revision"), Counter(r["documentRevision"] for r in data["results"] if r["errors"]).items()),
            (tr("Rule checks"), Counter(labels.get(e, e) for r in data["results"] for e in r["errors"]).items()),
            (tr("Change requests"), sorted(Counter(r[1][:7] for r in mapping["changes"]
                                                     if r[2] == "R07" and r[5] in ("Запрос", "Проект")).items())),
            (tr("Affected records"), Counter(r["change"] for r in data["impact"]).items()),
            (tr("Tags"), Counter({tr("Mapped"):sum(r["tags"] for r in mapping["usage"] if r["mapped"]),
                                    tr("Requires review"):sum(r["tags"] for r in mapping["usage"] if not r["mapped"])}).items())]
        for i, (title, samples) in enumerate(series):
            start = i * 18
            points = list(samples)
            graphs.write_row(start, 0, [title, tr("Total")], head)
            if not points:
                continue
            for n, pair in enumerate(points, 1):
                graphs.write_row(start + n, 0, pair)
            chart = book.add_chart({"type":"column"})
            region = [graphs.name, start + 1, 0, start + len(points), 0]
            chart.add_series({"categories":region, "values":[graphs.name, region[1], 1, region[3], 1],
                              "fill":{"color":"#16745C"}, "data_labels":{"value":True}})
            chart.set_title({"name":title})
            chart.set_legend({"none":True})
            chart.set_size({"width":550,"height":300})
            graphs.insert_chart(start, 3, chart)
        for name in ("usage", "tables", "exceptions"):
            items = data["mapping"][name]
            if items:
                header = list(dict.fromkeys(key for item in items for key in item))
                table(name, header, [[row.get(k) for k in header] for row in items])
        for name in ("impact", "collisions"):
            items = data[name]
            if items:
                table(tr("Affected records") if name == "impact" else tr("Overlaps"),
                      list(items[0]), [list(row.values()) for row in items])
    return buf.getvalue()


def printable(data):
    """Text is selectable, including long tags. The source workbooks stay untouched."""
    policy = data["E02"]
    def h(value):
        return escape(str(value))
    captions = issue_labels()
    rows = data["results"]
    title = h(policy["projectId"]) + " · " + h(tr("Rule checks"))
    meta = " · ".join(map(h, [date.today(), policy["recipient"], policy["schema"],
                                 tr("Rules revision")+" "+ " / ".join(v["revision"] for v in policy["versions"])]))
    lead = data.get("leading")
    result = [f'<!doctype html><html lang="{language()}"><meta charset="utf-8"><title>{title}</title>',
        """<style>@page{size:A4;margin:14mm}body{font:14px Arial;color:#15372f;margin:0 auto;max-width:780px}
        section{break-before:page}h1{font-size:28px;margin-top:0}h2{font-size:19px}
        table{border-collapse:collapse;width:100%;font-size:12px}td,th{text-align:left;padding:5px 3px;
        border-bottom:1px solid #b5c7c1}th{color:#176750}strong{font-size:24px}
        p{line-height:1.42}code{font-size:11px}a{color:#145f51}
        .bar{height:9px;background:#18715a;print-color-adjust:exact;margin:4px 0 14px}
        @media screen{body{padding:28px}section{margin-top:48px}article{padding:12px;overflow-wrap:anywhere}
        article:target{background:#e4f5ef}}@media print{aside{display:none}}</style>""",
        f"<h1>{title}</h1><p>{meta}</p><p>{h(tr('Preflight only. Audit decides whether evidence is accepted.'))}</p>"]
    if lead:
        yes = lambda v: tr("Yes") if v else tr("No")
        result.append(f'<h2>{h(tr("Leading aggregate card"))} · {h(lead["tag"])}</h2>')
        for label, value in (
            (tr("Project"), lead["project"] + " · " + tr("Module") + " " + lead["module"]["id"] + " · " + lead["module"]["name"]),
            (tr("Tag"), lead["tag"] + " · " + tr("Code") + " " + lead["code"] + " · " + tr("Number in tag") + " " + lead["number"] + ((" · " + lead["suffix"]) if lead["suffix"] else "")),
            (tr("Class"), lead["name"] + " · " + lead["classId"] + " · " + lead["discipline"]),
            ("PBS", " · ".join([lead["pbs"][k] for k in ("prefix", "area", "unit", "system", "territory", "purpose", "technology")])),
            (tr("Plant"), lead["pbs"]["plant"] + " · " + tr("Site belongs to the project") + " · " + yes(lead["checks"]["project"])),
            ("RDL", lead["rdl"]["file"] + " · " + lead["rdl"]["revision"] + " · " + tr("Mask") + " · " + lead["rdl"]["mask"]),
            (tr("Matches RDL"), tr("Code") + " · " + yes(lead["checks"]["code"]) + " · " + tr("Number in tag") + " · " + yes(lead["checks"]["number"]) + " · " + tr("Class") + " · " + yes(lead["checks"]["class"])),
        ):
            result.append(f'<p><strong>{h(label)}</strong> · {h(value)}</p>')
    for revision in dict.fromkeys(r["documentRevision"] for r in rows):
        subset = [r for r in rows if r["documentRevision"] == revision]
        good = sum(not r["errors"] for r in subset)
        result.append(f'<p>{h(subset[0]["document"])} · {h(revision)} · {h(subset[0]["date"])} · '
                      f'{h(tr("Rule matched"))} <b>{good}/{len(subset)}</b></p>'
                      f'<div class="bar" style="width:{100*good/len(subset):.2f}%"></div>')
    result.append(f'<h2>{h(tr("Overlaps"))}</h2>')
    for r in data["collisions"]:
        result.append(f'<p>{h(r["left"])} / {h(r["right"])} · {r["start"]}–{r["end"]} · {r["count"]}</p>')
    result.append(f'<h2>{h(tr("Affected records"))}</h2>')
    for key, n in Counter(r["change"] for r in data["impact"]).items():
        result.append(f'<p>{h(key)} · {n}</p>')
    result.append(f'<p><a href="#review">{h(tr("Requires review"))}</a></p><code>Control.xlsx · '
                  f'{h(policy["sources"]["Control.xlsx"])}</code>')
    result.append(f'<section id="review"><h1>{h(tr("Requires review"))}</h1><p>{meta}</p><table><tr>')
    result.extend(f'<th>{h(tr(label))}</th>' for label in ("Revision","Line ID","Tag","Comment","Source"))
    result.append("</tr>")
    sources = []
    for i, r in enumerate(rows):
        if not r["errors"]:
            continue
        result.append("<tr>"+"".join("<td>"+h(v)+"</td>" for v in (
            r["documentRevision"], r["line"], r["tag"], ", ".join(captions.get(e,e) for e in r["errors"])))
            + f'<td><a href="#source-{i}">{h(r["source"])}</a></td></tr>')
        values = (r["document"], r["documentRevision"], r["date"], r["line"], r["tag"], r["delivery"],
                  r["recipient"], r["classId"], r["propertyId"], "DN " + str(r["dn"] or "—"), r["unit"],
                  r["revision"], r["source"])
        sources.append(f'<article tabindex="-1" id="source-{i}">' + " · ".join(map(h, values))
                       + f' <a href="#review">{h(tr("Requires review"))}</a></article>')
    return ("".join(result) + "</table></section><aside>" + "".join(sources) + "</aside></html>").encode("utf8")


def _check_workbook(raw, *, budget=192 * 1024**2):
    """Check every member, including its CRC, before openpyxl sees the upload."""
    with ZipFile(BytesIO(raw)) as archive:
        items = archive.infolist()
        check(len(items) <= 1000 and sum(entry.file_size for entry in items) <= budget,
              tr("Workbook too large."))
        check(len({entry.filename for entry in items}) == len(items),
              tr("Check project, worksheet names and the RDL field mapping."))
        for entry in items:
            size = 0
            with archive.open(entry) as member:
                while chunk := member.read(min(65536, budget + 1)):
                    budget -= len(chunk)
                    size += len(chunk)
                    check(budget >= 0, tr("Workbook too large."))
            check(size == entry.file_size, tr("Check project, worksheet names and the RDL field mapping."))


def from_files(root, request):
    project, revision = request["project"], request["revision"]
    check(re.fullmatch("[A-Za-z0-9_-]{1,60}", project) and re.fullmatch(r"\d{1,4}\.\d{1,4}", revision),
          tr("Check project and rules revision."))
    targets = (f"01_RDL/EDWall-RDL-{revision}.xlsx", "02_PBS/PBS.xlsx",
               "11_Roles/Control/Control.xlsx", "03_Input/CSV/Tags.csv")
    with TemporaryDirectory(dir=root) as temp:
        pending = {Path(t).name:Path(temp)/t for t in targets}
        try:
            for file in json.loads(request["files"]):
                name = file["name"]
                check(name in pending, tr("Select the four original files from one project."))
                path = pending.pop(name)
                raw = base64.b64decode(file["data"], validate=True)
                if path.suffix == ".xlsx":
                    _check_workbook(raw)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            check(not pending, tr("Missing files: ") + ", ".join(pending))
            data = compile_project(Path(temp), project, revision, "Handover")
        except (KeyError, IndexError, StopIteration, BadZipFile) as exc:
            raise ValueError(tr("Check project, worksheet names and the RDL field mapping.")) from exc
    return data


def upload(root, request):
    data = from_files(root, request)
    return dict(data=data, labels=issue_labels(), excel=base64.b64encode(workbook(data)).decode(),
                print=base64.b64encode(printable(data)).decode())
