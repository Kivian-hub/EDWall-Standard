"""Compile the local EPC 1.2 training profile from pinned inputs, never from client fields."""
from __future__ import annotations

import csv
from datetime import date, datetime
import io
import json
from pathlib import Path
import re

from .e22 import _is_link_or_reparse, _read_bounded_file
from .recheck import SLOTS, digest, one, parse, require, review

ROUTES = {
    "0101": "14/16", "0103": "16/05", "0302": "16/11", "0307": "16/11",
    "0401": "06/09", "0402": "09/10", "0403": "10/09", "0404": "09/06",
    "0405": "06/10", "0406": "10/06", "0407": "06/09", "0408": "09/08",
    "0409": "08/09", "0410": "09/10", "0411": "10/09", "0412": "09/23",
    "1101": "16/05", "1109": "23/14",
}
SHEETS = ("Заявки", "Требования", "Поставки", "Ревизии", "Обязательства")


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def paths(code):
    require(re.fullmatch("[A-Z][A-Z0-9]{1,11}", code), "PROJECT_CODE")
    names = {"scope.json", "mapping.json", "case/Tags.csv", "passport.json",
             "E24/manifest.json", "E24/files/data/payload.json", "E24/files/data/detail.json",
             "Handover/delta.json", "case/Supply.xlsx", "case/Calendar.csv",
             "12_EPC/Native/E04/manifest.json", "12_EPC/Native/fields.json",
             "12_EPC/Controls/descriptor.json", f"12_EPC/Controls/{code}-Tags-R02.csv",
             f"12_EPC/Controls/{code}-Properties.csv",
             "13_Audit/descriptor.json", f"13_Audit/{code}-Tags-R03.csv"}
    for version in ("inputs-3", "A2"):
        for name in ("manifest.json", "fields.json", "policy.json", "data/payload.json", "data/native.zip"):
            names.add(f"Handover/{version}/{name}")
    for folder in ("01", "03", "04", "11"):
        names.add(f"12_EPC/{folder}/descriptor.json")
        for kind in ("Register", "Fields"):
            names.add(f"12_EPC/{folder}/{code}-EPC-{folder}-{kind}.csv")
    for key in ROUTES:
        if key not in ("0103", "0401", "0412", "1101"):
            names.add(f"12_EPC/{key[:2]}/{code}-EPC-{key}-R00.pdf")
    return sorted(names)


def load(root, code, pins):
    """The offline registrar supplies an independently checked inventory."""
    root = Path(root)
    require(root.is_absolute() and root.name == code and set(pins) == set(paths(code)), "INPUT_SCOPE")
    files = {}
    for name in paths(code):
        path = root / name
        require(not any(_is_link_or_reparse(parent) for parent in path.parents), "INPUT_LINK")
        raw = _read_bounded_file(path, 16 * 1024 * 1024)
        require(digest(raw) == pins[name], "INPUT_HASH")
        files[name] = raw
    return files


def table(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";", strict=True)
    require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), "CSV_HEADER")
    rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows), "CSV_WIDTH")
    return rows


def _book(raw):
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(raw), read_only=True, keep_links=False)
    try:
        result = {}
        for name in SHEETS:
            values = iter(book[name].values)
            fields = next(values)
            require(all(fields) and len(set(fields)) == len(fields), "SHEET_HEADER")
            result[name] = [dict(zip(fields, row), _row=i) for i, row in enumerate(values, 2)]
        return result
    finally:
        book.close()


def _sources(files, code, tag):
    rows, refs = {}, {}
    for folder, scope in (("12_EPC/01", "EPC01"), ("12_EPC/03", "EPC03"), ("12_EPC/04", "EPC04"),
                          ("12_EPC/11", "EPC11"), ("12_EPC/Controls", "CTRL"), ("13_Audit", "R03-CHECK")):
        descriptor = parse(files[folder + "/descriptor.json"])
        require(descriptor["format"] == "audit-source-1" and descriptor["project"] == code
                and descriptor["supplier"] == "EPC" and descriptor["stage"] == "CHECK"
                and descriptor["scope"] == scope
                and descriptor["revision"] == ("03" if folder == "13_Audit" else "00"), "DESCRIPTOR")
        for name, raw in files.items():
            if name.startswith(folder + "/") and not name.endswith("descriptor.json"):
                src = one(descriptor["files"], path=name.split("/")[-1])
                require(src["sha256"] == digest(raw) and src["bytes"] == len(raw)
                        and src["action"] == "add", "SOURCE_HASH")
        if not scope.startswith("EPC"):
            continue
        prefix = folder + "/" + code + "-EPC-" + folder[-2:]
        register = table(files[prefix + "-Register.csv"])
        fields = table(files[prefix + "-Fields.csv"])
        for key, route in ROUTES.items():
            if not key.startswith(folder[-2:]):
                continue
            identifier = f"{code}-EPC-{key}"
            entry = one(register, ID=identifier)
            require(entry["Проект"] == code and entry["Тег"] == tag and
                    (entry["Отправитель"][:3], entry["Получатель"][:3])
                    == tuple("R" + role for role in route.split("/")), "REGISTER_SCOPE")
            if key in ("0103", "0401", "0412", "1101"):
                require(entry["Образец"] == ("Calendar.csv" if key == "1101" else "Supply.xlsx"),
                        "REGISTER_LINK")
                continue
            name = identifier + "-R00.pdf"
            require(entry["Образец"] == name, "DOCUMENT")
            refs[key] = dict(document=name, page=1, sha256=digest(files[folder + "/" + name]))
            part = [r for r in fields if r["Код обмена"] == key[:2] + "." + key[2:]]
            require(part and len(set(r["Поле"] for r in part)) == len(part), "FIELD_SET")
            for i, r in enumerate(part, 1):
                require(r["Тег"] == tag and r["Документ"] == name and r["Лист"] == "1"
                        and r["ID"] == f"{identifier}-{i:02}", "FIELD_ADDRESS")
            rows[key] = {r["Поле"]: r["Значение"] for r in part}
    return rows, refs


def applicable(terms, kind, due):
    """Select a single effective condition per document at its contractual due date."""
    date.fromisoformat(due)
    eligible = [x for x in terms if x["code"] == kind and x["effective"] <= due]
    require(eligible, "NO_EFFECTIVE_TERM")
    return one(eligible, effective=max(x["effective"] for x in eligible))


def _day(value):
    require(isinstance(value, datetime), "CONTRACT_DATE")
    return value.date().isoformat()


def _contract(book, line):
    contract, supplier = line["Договор"], line["Поставщик"]
    terms = []
    for r in book["Требования"]:
        if r["Договор"] != contract:
            continue
        require(r["Поставщик"] == supplier and r["Формат"] == "PDF"
                and all(r[k] for k in ("Критерий", "Обязательство", "Срок")), "TERM_SCOPE")
        terms.append(dict(code=r["Код"], revision=r["Редакция"], effective=_day(r["Действует с"]),
                          format=r["Формат"], criterion=r["Критерий"], document=r["Обязательство"],
                          dueRule=r["Срок"], row=r["_row"]))
    require(len(terms) == 4 and {(t["code"], t["revision"]) for t in terms}
            == {("OP", "00"), ("OP", "01"), ("PS", "00"), ("EX", "00")}, "TERM_SET")
    obligations = [r for r in book["Обязательства"] if r["Строка"] == line["Строка"]]
    require(len(obligations) == 3, "OBLIGATION_COUNT")
    selected = []
    for kind in ("PS", "OP", "EX"):
        row = one(obligations, Код=kind)
        due = _day(row["Срок"])
        term = applicable(terms, kind, due)
        require(all(line[k] == row[k] for k in ("Договор", "Поставщик", "Пакет"))
                and term["revision"] == row["Редакция условия"]
                and (kind != "PS" or _day(line["План паспорта"]) == due), "OBLIGATION_SCOPE")
        selected.append(dict(code=kind, revision=term["revision"], termRow=term["row"], due=due,
                             obligationRow=row["_row"]))
    return terms, selected


def _position(files, proof):
    code = proof["projectCode"]
    prefix = f"12_EPC/Controls/{code}-"
    require(digest(files["12_EPC/Native/E04/manifest.json"]) == proof["current"]["manifestSha256"]
            and digest(files["12_EPC/Native/fields.json"]) == proof["fieldsSha256"], "NATIVE_BINDING")
    previous = one(table(files[prefix + "Tags-R02.csv"]), ID=proof["objectId"])
    current = one(table(files[f"13_Audit/{code}-Tags-R03.csv"]), ID=proof["objectId"])
    require(previous["Редакция"] == "02" and current["Редакция"] == "03"
            and all(previous[k] == current[k] for k in previous if k not in (*SLOTS, "Редакция"))
            and (current["Код"], current["Класс"], current["Тег"])
            == (proof["sourceCode"], proof["classId"], proof["tag"]), "R03_SCOPE")
    props = table(files[prefix + "Properties.csv"])
    filled = []
    for value in proof["history"]:
        slot = value["slot"]
        prop = one(props, ID=proof["objectId"] + "-" + slot)
        require(prop["Пакет"] == proof["ds"] and prop["Позиция"] == proof["objectId"]
                and prop["Поле"] == slot and prop["ID поля"] == value["propertyId"]
                and prop["Тег"] == current["Тег"] and prop["Номер"] == value["document"]
                and prop["Редакция"] == value["edition"] and prop["Лист"] == str(value["page"])
                and prop["Решение"] == (value["correctionId"] or "")
                and (not value["unit"] or prop["Свойство и единица"].endswith(" · " + value["unit"]))
                and prop["Значение"] == current[slot] == value["value"]
                and previous[slot] in ("", current[slot]), "R03_VALUE")
        if not previous[slot]:
            filled.append(slot)
    return current, filled


def _design(files, proof, tag, rows):
    scope = one(table(files["case/Calendar.csv"]), Пакет=proof["ds"])
    design, transfer = rows["0307"], rows["1109"]
    zone = "-".join(tag[k] for k in ("Area", "Unit", "System")) + "/" + tag["Модуль"]
    require(design["Номер"] == proof["projectCode"] + "-SUB-D01"
            and design["Подрядчик"] == scope["Подрядчик"] == "A" and design["Модуль"] == tag["Модуль"]
            and rows["0302"]["Зона"] == zone and scope["Версия DS"] == "02"
            and transfer["Пакет"] == proof["ds"] and transfer["Получатель"] == "R14"
            and transfer["Выдача"] == date.fromisoformat(scope["Факт выдачи"]).strftime("%d.%m.%Y")
            and rows["0101"]["Состав"].startswith("7 ") and "семь реестров CSV" in rows["0302"]["Выдача"]
            and "B" in transfer["Ограничение"], "DESIGN_SCOPE")
    return dict(contract=design["Номер"], contractor="A", recipient="R14", package=proof["ds"],
                edition="02", zone=zone, effective=scope["Срез на"], planned=scope["План выдачи"],
                delivered=scope["Факт выдачи"], key=design["Ключ передачи"], response=design["Ответ"],
                sourceRule=rows["0101"]["Критерий"], frequency=rows["0302"]["Периодичность"],
                formats=rows["0302"]["Выдача"], exclusions=transfer["Ограничение"],
                calendarSha256=digest(files["case/Calendar.csv"]))


def compile_case(files, project, code):
    """Return dossier, contract review and a narrowly typed technical projection."""
    proof = review(files, project, code)
    rows, refs = _sources(files, code, proof["tag"])
    tag, filled = _position(files, proof)
    design = _design(files, proof, tag, rows)
    book = _book(files["case/Supply.xlsx"])
    line = one(book["Поставки"], Строка=rows["0409"]["Строка"])
    request = one(book["Заявки"], Заявка=line["Заявка"])
    require(line["ID"] == proof["objectId"] and line["Тег"] == proof["tag"]
            and line["Модуль"] == tag["Модуль"] and line["Договор"] == code + "-CT-01"
            and line["Поставщик"] == rows["0409"]["Поставщик"] == "V01"
            and line["Пакет"] == rows["0402"]["Лот"] == code + "-PK-" + tag["Модуль"]
            and line["Заявка"] == rows["0409"]["Заявка"] == code + "-RQ-" + tag["Модуль"]
            and line["Строка"] == rows["0405"]["Строка"] == code + "-S001"
            and rows["0402"]["Позиция"] == "Строка " + line["Строка"]
            and all(line[k] == request[k] for k in ("Модуль", "Поставщик", "Договор", "Пакет")),
            "LINE_SCOPE")
    terms, selected = _contract(book, line)
    supply = one(book["Ревизии"], Строка=line["Строка"], Тип="PS", Редакция="00")
    model = supply["Модель"]
    require(re.fullmatch("[A-Z]{1,6}-[0-9]{1,6}", model)
            and all(line[k] == supply[k] for k in ("Тег", "Поставщик", "Пакет", "Изделие"))
            and model == rows["0403"]["Исполнение"] == rows["0407"]["Исполнение"]
            and rows["0409"]["Ограничение"] == "Только согласованное исполнение " + model
            and rows["0410"]["Изделие"] == model + ", 1 шт."
            and rows["0410"]["Пакет"] == line["Пакет"] and rows["0410"]["Договор"] == line["Договор"]
            and re.fullmatch(code + "-PO-[0-9]{4}", line["Заказ"])
            and rows["0411"]["Заказ"] == line["Заказ"] + line["Покупка"].strftime(" от %d.%m.%Y")
            and rows["0411"]["Паспорт в реестре"] == line["План паспорта"].strftime("План %d.%m.%Y"),
            "ORDER_SCOPE")
    target = one(proof["history"], correctionId=code + "-TD01")
    nominal = target["value"] + " " + target["unit"]
    offered = rows["0403"]["Заявленный номинал"]
    require(re.fullmatch(r"[0-9]{1,6}(?:[.,][0-9]{1,4})? " + re.escape(target["unit"]), offered)
            and offered != nominal and offered == rows["0404"]["Получено"] == rows["0405"]["Ответ завода"]
            and nominal == rows["0402"]["Техническая часть"] == rows["0404"]["Требуется"]
            == rows["0405"]["Требование"] == rows["0406"]["Подтверждено"]
            == rows["0407"]["Номинал"] == rows["0410"]["Исполнение"]
            and rows["0404"]["Показатель"] == rows["0406"]["Показатель"]
            and rows["0404"]["Подтверждение"] == "Опросный лист " + target["document"]
            and rows["0407"]["Позиция"] == proof["objectId"], "NOMINAL")
    require(rows["0403"]["Поставщик"].split(",")[0] == "V01"
            and rows["0403"]["Исключение"] == "Требуется уточнение параметра " + target["slot"]
            and rows["0403"]["Результат"].startswith("Редакция предложения 00.")
            and rows["0404"]["Статус"] == "Открыто отклонение DEV-04"
            and rows["0406"]["Предложение"] == "Редакция 01 вместо 00"
            and rows["0407"]["Отклонение"] == "DEV-04, учтён ответ V01 ред. 01", "PROPOSAL_REVISION")
    # Never copy a complete register row, commercial PDF, workbook or free-form supplier answer.
    scope = dict(projectCode=code, projectId=project, supplier="V01", contract=line["Договор"],
                 module=tag["Модуль"], discipline=tag["Раздел"], package=line["Пакет"],
                 line=line["Строка"], objectId=line["ID"], tag=proof["tag"], revision="01")
    product = dict(scope, schema="edwall.standard.technical/1", training=True,
                   change="DEV-04", request=line["Заявка"], order=line["Заказ"], model=model,
                   approval="04.07", standard=proof["current"], fieldsSha256=proof["fieldsSha256"],
                   slot=target["slot"], propertyId=target["propertyId"], unit=target["unit"],
                   proposals=[dict(revision="00", value=offered.split(" ")[0], exchange="04.03"),
                              dict(revision="01", value=target["value"], exchange="04.06")],
                   approvedValue=target["value"], replyDue=datetime.strptime(
                       rows["0405"]["Срок"], "%d.%m.%Y").date().isoformat(),
                   obligations=selected, via="EPC", recipient="R06",
                   references={key: refs[key] for key in ("0402", "0404", "0405", "0406", "0407", "0410")})
    requirements = dict(scope, schema="edwall.standard.requirements/1", training=True, design=design,
                        references={key: refs[key] for key in ("0101", "0302", "0307", "1109")},
                        terms=terms, obligations=selected, supplyRow=line["_row"], requestRow=request["_row"],
                        supplySha256=digest(files["case/Supply.xlsx"]), route="EPC",
                        audit=dict(edition="03", previous="02", filled=filled, checked=list(SLOTS),
                                   sha256=digest(files[f"13_Audit/{code}-Tags-R03.csv"])),
                        technicalSha256=digest(encode(product)))
    return proof, requirements, product
