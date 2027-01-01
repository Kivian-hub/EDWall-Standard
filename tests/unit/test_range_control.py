"""Local register tests with synthetic external workbooks and named product requests."""
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import Workbook

from src.exchange.issued import digest
from src.server import authority, range_control
from src.server.access import Denied, exclusive
from src.server.service import Service


def source_files(folder, *, lead_tag=None):
    """A minimal external author set. No saved register, note or release."""
    paths = [folder / rel for rel in range_control.FILES]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)

    def xlsx(path, sheets):
        book = Workbook()
        book.remove(book.active)
        for name, rows in sheets.items():
            sheet = book.create_sheet(name)
            for row in rows:
                sheet.append(row)
        book.save(path)
        book.close()

    prefix = "01-10-CW"
    xlsx(paths[0], {
        "Проекты": [[1, "NPS"]],
        "PBS": [[1, prefix, 1, 1, 1, 1, 1, 1, "NPS"]],
        "Профиль теста": [[1, "HV", 1, "valve", "Позиция", f"A{i}", f"prop{i}", "DN · mm", 1]
                         for i in range(1, 9)],
        "Назначения": [[1, "HV", 1, "TAG", 1, 1, "valve", 1, 1, 1, "01-10-CW-HV-[0-9]{4}"]]})
    lead = lead_tag or f"{prefix}-HV-7201"
    xlsx(paths[1], {"Модули": [["ID"], ["M01", "Module", lead]],
                    "Разделы": [["Code"], ["VA", "Valve"]],
                    "Структура": [["PBS"], [prefix, "01", "10", "CW", "NPS"]]})
    start, effective = "2026-09-01", "2026-10-20"
    xlsx(paths[2], {
        "Редакции": [["Revision"], ["1.1", start, "NPS", "valve", "HV", "A3", "prop3", "mm", "80", "RG01, RG02"],
                     ["1.1a", effective, "NPS", "valve", "HV", "A3", "prop3", "mm", "80", "RG01, RG02, RG04"]],
        "Выдачи": [["ID"],
                   ["RG01", "NPS", prefix, "HV", 7001, 7099, "V01", "Выдан", "IM-01", start, "1.1"],
                   ["RG02", "NPS", prefix, "HV", 7100, 7199, "V02", "Выдан", "IM-02", start, "1.1"],
                   ["RG03", "NPS", prefix, "HV", 7090, 7109, "V02", "Запрос", "CR-01", start, "1.1"],
                   ["RG04", "NPS", prefix, "HV", 7200, 7299, "V02", "Выдан", "IM-04", effective, "1.1a"]],
        "Изменения": [["ID"],
                      ["CR-01", start, "R07", "Numbers", "RG03", "Запрос", "Extend", start],
                      ["CR-02", start, "R07", "Numbers", "RG04", "Проект", "Correct", effective],
                      ["CR-02", "2026-10-18", "R05", "Numbers", "RG04", "Согласовано", "IM-04.", effective],
                      ["CR-03", start, "R07", "Unit", "prop3", "Проект", "Unit impact", effective],
                      ["CR-04", start, "R07", "Class", "HV / NRV", "Проект", "Class impact", effective]],
        "Ведомости": [["Document"]] + [["NPS-8101", "02", effective, "1.1a", f"L{i:02}", "V02",
                                      f"NPS-{i}", f"{prefix}-HV-{7200+i}", "HV", "80", "mm"]
                                     for i in range(1, 17)]})
    paths[3].write_text(f"ID;Код;Класс;Area;Unit;System;Тег;Модуль;Раздел;Наименование;A3\n"
                        f"NPS-T1;HV;valve;01;10;CW;{lead};M01;VA;valve;80\n", encoding="utf8")
    manifest = folder / "SHA256SUMS.txt"
    manifest.write_text("".join(f"{digest(p.read_bytes())}  {p.relative_to(folder).as_posix()}\n" for p in paths),
                        encoding="utf8")
    return digest(manifest.read_bytes())


class NamedRangeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.folder = root / "NPS"
        pin = source_files(self.folder)
        self.office = self.enterContext(exclusive(root))
        self.service = Service(self.office)
        self.tokens = {s: self.office.issue("nps-" + s) for s in (*range_control.SEATS, *range_control.OFFICERS)}
        self.assertRaises(ValueError, range_control.provision, self.office.db, "NPS", self.folder, "0"*64)
        result = range_control.provision(self.office.db, "NPS", self.folder, pin)
        self.assertRaises(Denied, self.calculate)
        for grant in result["assignments"].values():
            self.post("owner", "authorize", assignment=grant)
            self.post("r17", "activate", assignment=grant)
        self.epochs = {u: self.post(u, "list")["register"]["epoch"] for u in self.tokens}

    def post(self, user, op="standard", **fields):
        return self.service.request(self.tokens[user], dict(op=op, generation=getattr(self, "epochs", {}).get(user, 1),
                                                           **fields))

    def test_leading_aggregate_card(self):
        response = self.calculate()
        card = response["dashboard"]["leading"]
        self.assertEqual(response["data"]["leading"], card)
        self.assertEqual((card["project"], card["module"]["id"], card["tag"]),
                         ("NPS", "M01", "01-10-CW-HV-7201"))
        self.assertEqual((card["code"], card["number"], card["suffix"]), ("HV", "7201", ""))
        self.assertEqual((card["name"], card["classId"], card["discipline"]),
                         ("valve", "valve", "VA"))
        self.assertEqual((card["pbs"]["prefix"], card["pbs"]["plant"]), ("01-10-CW", "NPS"))
        self.assertEqual(card["rdl"]["mask"], "01-10-CW-HV-[0-9]{4}")
        self.assertEqual(card["checks"], {"code": True, "class": True, "number": True, "project": True})
        html = base64.b64decode(response["print"]).decode("utf8")
        self.assertIn("Leading aggregate card", html)
        self.assertIn("01-10-CW-HV-7201", html)
        self.assertIn("Site belongs to the project", html)

    def test_leading_aggregate_card_reports_mismatch_without_crashing(self):
        from src.exchange.project_rules import compile_project
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            bad_tag = "01-10-CW-HV-BAD1"
            source_files(folder, lead_tag=bad_tag)
            compiled = compile_project(folder, "NPS", "1.1", "audit")
            card = compiled["leading"]
            self.assertIsNotNone(card)
            self.assertEqual(card["tag"], bad_tag)
            self.assertIs(card["checks"]["number"], False)
            self.assertIs(card["checks"]["code"], True)
            self.assertIs(card["checks"]["class"], True)
            self.assertIs(card["checks"]["project"], True)

    def calculate(self, project="NPS", user="r07"):
        return self.post(user, action="calculate_ranges", project=project)

    def act(self, seat, action, kind, **args):
        key = "NPS-" + kind
        row = self.post(seat, action="card", record=key)["rows"][0]
        args.setdefault("version", str(row["version"]))
        args.setdefault("source", row["fields"]["source"])
        return self.post(seat, action=action, record=key, **args)

    def test_only_bound_sources_and_current_epoch(self):
        self.assertFalse(self.post("r07", "list")["create"])
        self.assertRaises(Denied, self.calculate, "KOT")
        self.assertRaises(Denied, self.calculate, "NPS", "publisher")
        self.assertRaises(Denied, self.post, "r07", "projectRules", revision="1.1", project="NPS", files="[]")
        self.assertEqual(self.post("r07", action="count")["count"], 0)
        response = self.calculate()
        self.assertEqual(response["dashboard"]["impacts"], {"CR-03": 1, "CR-04": 1})
        self.assertNotIn("E02", response["data"])
        self.assertEqual(self.post("r07", action="count")["count"], 4)
        self.assertRaises(Denied, authority.configure, self.office.db, dict(assignments=[
            dict(account="nps-r07", record="NPS-Base", actions=["share"])]))
        self.post("r17", "withdraw", assignment="NPS-RDL-r07")
        self.assertRaises(Denied, self.calculate)
        self.epochs["r07"] = self.post("r07", "list")["register"]["epoch"]
        self.assertRaises(Denied, self.calculate)
        self.assertEqual(self.post("r07", action="count")["count"], 0)

    def publish(self, kind):
        self.act("r07", "prepare", kind, reason="Review")
        self.assertRaises(Denied, self.act, "r06", "review", kind, reason="No calculation")
        report = self.act("r06", "check_ranges", kind)
        self.act("r06", "review", kind, reason="Checked")
        date = report["report"]["decisionDate"]
        self.assertRaises(Denied, self.act, "r05", "approve", kind, reason="Unverified", decisionDate=date)
        self.assertEqual(self.act("r05", "check_ranges", kind)["sha256"], report["sha256"])
        self.assertRaises(Denied, self.act, "r05", "approve", kind, reason="Wrong date", decisionDate="2026-01-01")
        self.act("r05", "approve", kind, reason="Decision", decisionDate=date)
        self.assertRaises(Denied, self.act, "r07", "publish_approved", kind, reason="Self")
        self.assertRaises(Denied, self.act, "r07", "issue_range", kind)
        self.act("publisher", "publish_approved", kind, reason="Confirmed")
        return self.act("r07", "issue_range", kind)

    def test_real_return_bound_to_approved_replacement(self):
        self.calculate()
        first = self.publish("Base")
        self.act("r07", "prepare", "CR-01", reason="Numbers")
        self.assertEqual(self.act("r06", "check_ranges", "CR-01")["report"]["occupied"], 20)
        self.assertRaises(Denied, self.act, "r06", "review", "CR-01", reason="Overlaps")
        self.act("r06", "return", "CR-01", reason="Two overlaps")
        self.assertRaises(Denied, self.act, "r07", "propose_fix", "CR-01", reason="No receipt")
        reply = self.act("r07", "receive_return", "CR-01")
        token = reply["receipt"]["sha256"]
        self.assertRaises(Denied, self.act, "r07", "propose_fix", "CR-01", reason="Wrong receipt", receipt="0"*64)
        self.assertRaises(Denied, self.post, "r07", action="card", record="NPS-CR-02")
        self.act("r07", "propose_fix", "CR-01", reason="RG04", receipt=token)
        self.assertRaises(Denied, self.act, "r07", "propose_fix", "CR-01", reason="Duplicate", receipt=token)
        result = self.publish("CR-02")
        self.assertEqual(json.loads(result["document"])["versions"][-1]["ranges"], ["RG01", "RG02", "RG04"])
        self.assertEqual(first, self.act("r07", "issue_range", "Base"))
        self.assertRaises(Denied, self.post, "r05", action="share", record="NPS-CR-02",
                          field="title", recipients='["nps-r01","nps-r07"]')
        self.assertEqual(self.post("r01", action="inbox")["count"], 0)

    def test_renewal_requires_both_officers_and_a_new_key(self):
        self.calculate()
        self.publish("Base")
        grant = "NPS-RDL-r07"
        grant_args = dict(assignment=grant)
        old = self.tokens["r07"]
        before = self.epochs["r07"]
        self.post("r07", action="save", title="Previous", query="HV")
        self.post("r17", "withdraw", **grant_args)
        self.assertRaises(Denied, self.post, "owner", "authorize", **grant_args)
        for seat in ("owner", "r17", "r07"):
            self.epochs[seat] = self.post(seat, "list")["register"]["epoch"]
        self.assertRaises(Denied, self.post, "r17", "activate", **grant_args)
        self.post("owner", "authorize", **grant_args)
        self.assertRaises(Denied, self.post, "owner", "authorize", **grant_args)
        self.assertRaises(Denied, self.post, "r17", "activate", **grant_args)
        self.tokens["r07"] = self.office.issue("nps-r07", rotate=True)
        self.epochs["r07"] = self.post("r07", "list")["register"]["epoch"]
        self.assertRaises(Denied, self.calculate)
        self.post("r17", "activate", **grant_args)
        self.assertRaises(Denied, self.calculate)
        self.epochs["r07"] = self.post("r07", "list")["register"]["epoch"]
        self.assertRaises(Denied, self.service.request, old, dict(op="list"))
        self.assertRaises(Denied, self.service.request, self.tokens["r07"],
                          dict(op="standard", action="card", record="NPS-Base", generation=before))
        self.assertRaises(Denied, self.post, "r07", action="reopen", title="Previous")
        self.assertRaises(Denied, self.act, "r07", "issue_range", "Base")
        self.assertTrue(self.calculate()["simulation"])
        self.assertEqual(self.post("r07", action="export", record="NPS-Base")["count"], 1)
        self.assertRaises(Denied, self.calculate, "KOT")
