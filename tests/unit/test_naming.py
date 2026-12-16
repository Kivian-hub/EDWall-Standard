"""Synthetic naming templates with inherited attributes and shared elements."""
import unittest

from src.model import naming, registers, permissible
from src.model.standard import Standard, Attribute
from src.model.classes import ClassCatalog, ClassRecord, Origin
from src.i18n import using_language


def seed(m, cat, owner):
    attrs = {}
    for code, aspect, kind in (("AREA", "Plant", "String"), ("NUMBER", "Clock", "Integer"),
                               ("TRAIN", "Suffix", "String")):
        uid = m.save_attribute(Attribute(code, code, "Synthetic"))
        attrs[code] = uid
        data = dict(attr=uid, dataType=kind, minimum="0", maximum="1", roles="tag", Aspect=aspect)
        permissible.edit(m, cat, data)
        permissible.edit(m, cat, dict(data, owner=owner, Aspect=""))
    add = lambda group, code, **kw: registers.edit(m, dict(section=group, Id=code, **kw))
    tpl = add("template", "Pump", ApplicableFor="Validation Allocation")
    add("element", "Area", Source="{Plant}", Mandatory="true")
    add("element", "Dash", FixedValue="-")
    add("element", "Code", FixedValue="P+")
    add("element", "No", Source="Clock", SequenceId="FUNCTIONAL", MinNumberOfCharacters="3",
        PaddingCharacter="0", MaxNumberOfCharacters="4", TemporaryValue="999")
    add("element", "Train", Source="TRAIN", HideOnEmptyValue="true", Prefix="-")
    for i, name in enumerate(("Area", "Dash", "Code", "Dash", "No", "Train"), 1):
        add("occurrence", str(i), Template=tpl, Element="element/"+name, SortOrder=str(i),
            SequenceScope="Area, Code" if i == 5 else "")
    add("naming", "Primary", Template=tpl, Target="class/"+owner, SortOrder="2")
    return attrs


class Naming(unittest.TestCase):
    def setUp(self):
        self.cat = ClassCatalog(tuple(ClassRecord(k, role, k, k, Origin("Synthetic","1",k))
                                for k,role in (("P","tag"),("C","tag"),("D","document"))),
                                parents=(("C","P"),))
        self.model = Standard()
        self.attrs = seed(self.model, self.cat, "P")
        self.rows = self.model.definitions
        self.values = {self.attrs["AREA"]:"1140",self.attrs["NUMBER"]:"1"}

    def preview(self, sample=None):
        self.model.validate_classes(self.cat)
        return naming.inspect(self.model, self.cat, "C", "naming/Primary", self.values, sample)

    def test_values(self):
        self.assertEqual(self.preview()["example"], "1140-P+-001")
        self.assertEqual(self.preview("1140-P+-001")["verdict"], "Matches")
        self.assertIn("Block 3", self.preview("1140-PP-001")["verdict"])
        del self.values[self.attrs["NUMBER"]]
        self.values[self.attrs["TRAIN"]] = "A"
        self.assertEqual(self.preview()["example"], "1140-P+-999-A")
        self.rows["occurrence/4"]["FixedValue"] = "/"
        self.assertEqual(self.preview()["example"], "1140-P+/999-A")
        self.assertEqual(self.rows["element/Dash"]["FixedValue"], "-")
        self.rows["element/Train"].update(MinNumberOfCharacters="2",PaddingCharacter="X")
        self.assertEqual(self.preview()["example"], "1140-P+/999-AX")
        self.values.clear()
        with self.assertRaisesRegex(ValueError,"mandatory"):
            self.preview()

    def test_reorder_occurrences(self):
        self.rows["occurrence/4"]["FixedValue"] = "/"
        ids = ["occurrence/" + str(i) for i in (1,2,4,3,5,6)]
        before = self.model.encode()
        for order in (ids[:-1], ids[:-1]+[ids[0]], ids+["element/Dash"], [None], {}):
            with self.assertRaises(ValueError):
                naming.reorder(self.model,"template/Pump",order)
            self.assertEqual(self.model.encode(),before)
        naming.reorder(self.model,"template/Pump",ids)
        self.assertEqual(self.preview()["example"], "1140-/P+001")
        self.assertEqual(self.rows["element/Dash"]["FixedValue"], "-")
        self.assertEqual(self.rows["occurrence/5"]["SequenceScope"], "Area, Code")

    def test_external_number(self):
        del self.rows["element/No"]["Source"]
        self.values["occurrence/5"] = "8"
        self.assertEqual(self.preview()["example"], "1140-P+-008")
        self.values["occurrence/5"] = "X"
        with self.assertRaisesRegex(ValueError,"numeric"):
            self.preview()

    def test_scope(self):
        for invalid in ("No","Dash","Missing","Area,Area"):
            self.rows["occurrence/5"]["SequenceScope"] = invalid
            with self.assertRaisesRegex(ValueError,"scope"):
                self.preview()
        self.rows["occurrence/5"]["SequenceScope"] = "Code"
        for padding in ("","00"):
            self.rows["element/No"]["PaddingCharacter"] = padding
            with self.assertRaisesRegex(ValueError,"padding"):
                self.preview()

    def test_aspect(self):
        self.rows["property/P/"+self.attrs["TRAIN"]]["Aspect"] = "Plant"
        with self.assertRaisesRegex(ValueError,"P · Pump · Block 1"):
            self.preview()
        self.rows["element/Area"]["Source"] = "AREA"
        self.rows["property/P/"+self.attrs["TRAIN"]]["Aspect"] = "AREA"
        self.assertEqual(self.preview()["example"], "1140-P+-001")
        self.rows["element/Area"]["Source"] = "{AREA}"
        with using_language("ru"), self.assertRaisesRegex(ValueError, "обязательный|Обязательный"):
            self.preview()

    def test_purpose_and_order(self):
        self.rows["template/Second"] = dict(Id="Second", RegularExpression="^D[0-9]{3}$",ApplicableFor="Validation")
        for obj in ("D","P"):
            self.rows["naming/"+obj] = dict(Id=obj, Template="template/Second", Target="class/"+obj, SortOrder=1)
        self.rows["naming/C"] = dict(Id="C", Template="template/Pump", Target="class/C", ApplicableFor="Allocation")
        self.model.validate_classes(self.cat)
        items = naming.assignments(self.model, self.cat)
        self.assertEqual([(i["owner"],i["purpose"]) for i in items["C"]],[("P","Validation"),("C","Allocation")])
        self.assertEqual(naming.inspect(self.model,self.cat,"D","naming/D",{},"D001")["verdict"],"Matches")
        self.rows["naming/C"]["ApplicableFor"] = "None"
        self.assertEqual(naming.assignments(self.model,self.cat)["C"][1]["purpose"],"None")
        self.rows["naming/D"]["ApplicableFor"] = "Allocation"
        with self.assertRaisesRegex(ValueError, "validation only"):
            self.model.validate_classes(self.cat)

    def test_expression_override(self):
        self.rows["occurrence/3"]["RegularExpression"] = "^UP$"
        with self.assertRaisesRegex(ValueError, "anchors"):
            self.preview()
        self.rows["occurrence/3"].update(RegularExpression="UP|EM", Prefix="+")
        with self.assertRaisesRegex(ValueError, "validation only"):
            self.preview()
        self.rows["template/Pump"]["ApplicableFor"] = "Validation"
        self.assertEqual(self.preview("1140-+EM-001")["verdict"], "Matches")
