"""Conversion retains all cells, including identity and provenance."""
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from src.exchange.files import save
from src.exchange.package import package
from src.server.access import exclusive
from src.server.service import Service, Conflict
from src.demo import station
from tests.integration.workbook import read_xlsx
from tests.unit.test_csv import read_csv
from src.demo import publish


def upload(path):
    sources = [path] if path.is_file() else sorted(path.glob("*.csv"))
    return json.dumps([dict(name=p.name,data=base64.b64encode(p.read_bytes()).decode()) for p in sources])


class Conversion(unittest.TestCase):
    def test_round_trip(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))
        office = self.enterContext(exclusive(root))
        token = office.issue("owner")
        office.set_role("owner","Creator")
        svc = Service(office)
        store = office.store
        project = publish(store,station(store))
        source = package(store,project.id,"R1","Synapse")
        office.grant(project.id,"owner","editor")
        for fmt in ("CSV","XLSX"):
            path = save(source,root/("original.xlsx" if fmt=="XLSX" else "original"),fmt)
            files = upload(path)
            fingerprint = svc.request(token,dict(op="viewFile",files=files))["fingerprint"]
            for dest in ("CSV","XLSX"):
                args = dict(op="convertFile",files=files,format=dest,fingerprint=fingerprint)
                with self.assertRaises(Conflict):
                    svc.request(token,dict(args,fingerprint="stale"))
                raw = svc.request(token,args)
                out = root/(fmt+"-"+dest)
                if dest == "CSV":
                    with ZipFile(io.BytesIO(raw)) as bundle:
                        bundle.extractall(out)
                    actual = read_csv(out)
                else:
                    out = out.with_suffix(".xlsx")
                    out.write_bytes(raw)
                    actual = read_xlsx(out)
                self.assertEqual(actual,source)
                result = svc.request(token,dict(op="viewFile",files=upload(out)))
                self.assertEqual(result["fingerprint"],fingerprint)
                key = svc.request(token,dict(op="copyFile",files=upload(out),fingerprint=fingerprint,
                                             name=fmt+" to "+dest,code=""))["id"]
                model = store.read_standard(key)
                self.assertEqual(model.rules,store.read_standard(project.id).rules)
                self.assertEqual(model.documents,store.read_standard(project.id).documents)
                self.assertEqual(model.profiles,{"Synapse":store.read_standard(project.id).profiles["Synapse"]})
        self.assertEqual(package(store,project.id,"R1","Synapse"),source)
        with self.assertRaises(ValueError):
            svc.request(token,dict(args,files=json.dumps(json.loads(upload(root/"CSV-CSV"))[:-1])))
