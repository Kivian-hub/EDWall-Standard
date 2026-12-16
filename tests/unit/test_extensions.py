"""Synthetic configuration schemas and instances."""
import json
import unittest

from src.model import extensions, registers
from src.model.standard import Standard
from src.model.classes import ClassCatalog, ClassRecord, Origin


def seed(m, catalog, owner, activate=True):
    def add(section, code, **kw):
        return registers.edit(m,dict(section=section,Id=code,**kw))
    ns = add("namespace","plant",Uri="urn:demo:plant")
    schema = add("schema","Basis", Namespace=ns, Version="1")
    group = add("layout","General",Schema=schema)
    sub = add("layout","Data",Schema=schema,Parent=group)
    add("field","Type",Layout=sub,Choices="A\nB",Initial="A",Name="Code",Width="2")
    rows = add("layout","Items",Schema=schema,Mode="table",Rows="3")
    add("field","Ref",Layout=rows,Required="true",Unique="true",Pattern="[A-Z][0-9]{2}")
    add("field","Sizes",Layout=rows,Multiple="true",Separator=",",DataType="Integer",Low="1",High="10")
    if activate:
        add("instance","Equipment",Schema=schema,Target="class/"+owner,Inherit="true")
        add("instance","Project",Schema=schema,Target="class/"+owner)
    m.validate_classes(catalog)


def next_schema(model):
    for k, row in list(model.definitions.items()):
        if k == "schema/Basis" or k.startswith(("layout/", "field/")):
            copy = dict(row, Id=row["Id"]+"V2", Name=row.get("Name", row["Id"]))
            if k == "schema/Basis":
                copy.update(Name="Revised", Version="2")
            for prop in ("Schema","Layout","Parent"):
                if prop in copy:
                    copy[prop] += "V2"
            model.definitions[k+"V2"] = copy


class Extensions(unittest.TestCase):
    def setUp(self):
        self.cat = ClassCatalog(tuple(ClassRecord(k,"tag",k,k,Origin("Synthetic","1",k))
                                for k in "PCX"),parents=(("C","P"),))
        self.m = Standard()
        seed(self.m,self.cat,"P")
        self.rows = self.m.definitions

    def save(self, items, obj="C", inst="Equipment"):
        data = dict(key="instance/"+inst,owner=obj,cells=json.dumps({"layout/Items":items}))
        extensions.save(self.m,data)
        self.m.validate_classes(self.cat)

    def test_migration_and_field_scope(self):
        self.rows["field/Sizes"]["Inherit"] = "false"
        self.save([{"field/Ref":"A01"}])
        with self.assertRaises(ValueError):
            self.save([{"field/Ref":"A01","field/Sizes":"1"}])
        self.save([{"field/Ref":"A01"}])
        self.save([{"field/Ref":"B02","field/Sizes":"1,2"}], "P")
        next_schema(self.m)
        migrate = lambda: extensions.migrate(self.m, "instance/Equipment", "schema/BasisV2")
        self.rows["field/SizesV2"]["Name"] = "Unknown"
        before = self.m.encode()
        with self.assertRaisesRegex(ValueError,"matching field"):
            migrate()
        self.assertEqual(self.m.encode(),before)
        self.rows["field/SizesV2"]["Name"] = "Sizes"
        migrate()
        self.m.validate_classes(self.cat)
        self.assertEqual(self.rows["instance/Project"]["Schema"],"schema/Basis")
        self.assertEqual(self.rows[registers.path("formdata","P/instance/Equipment")]["Cells"]["layout/ItemsV2"][0],
                         {"field/RefV2":"B02","field/SizesV2":"1,2"})

    def test_non_inherited_requirement(self):
        from src.model.policy import configuration
        self.rows["field/Ref"]["Inherit"] = "false"
        issues = list(configuration(self.m, self.cat))
        self.assertEqual([obj for obj, _ in issues], ["P", "P"])

    def test_designer(self):
        layout = {"layout/General":[], "layout/Data":[["field/Type","1","1"]],
                  "layout/Items":[["field/Sizes","2","3"],["field/Ref","1","1"]]}
        extensions.design(self.m,"schema/Basis",layout)
        self.m.validate_classes(self.cat)
        self.assertEqual(self.rows["field/Sizes"]["SortOrder"],1)
        self.assertEqual(self.rows["field/Sizes"]["Height"],"3")
        for invalid in ([], [["field/Ref","1","1"]]*2, [["field/Type","1","1"]],
                        [["field/Sizes","3","1"],["field/Ref","1","1"]]):
            with self.assertRaises(ValueError):
                extensions.design(self.m,"schema/Basis",dict(layout, **{"layout/Items":invalid}))

    def test_activation(self):
        empty = Standard()
        seed(empty,self.cat,"P",False)
        self.assertFalse(extensions.validate(empty,self.cat))
        active = extensions.validate(self.m,self.cat)
        self.assertEqual(active,{"P":["instance/Equipment","instance/Project"],"C":["instance/Equipment"]})
        self.save([{"field/Ref":"X01","field/Sizes":"1,10"}])
        self.save([{"field/Ref":"B09"}],"P","Project")
        self.save([{"field/Ref":"A02"}],"P","Equipment")
        restored = Standard.decode(self.m.encode())
        restored.validate_classes(self.cat)
        self.assertEqual(restored.definitions,self.rows)
        self.rows["instance/Equipment"]["Inherit"]="false"
        with self.assertRaisesRegex(ValueError,"outside"):
            self.m.validate_classes(self.cat)
        extensions.save(self.m,dict(owner="C",key="instance/Equipment",reset="yes"))
        self.m.validate_classes(self.cat)

    def test_module(self):
        from src.model import policy
        issues = policy.evaluate(self.m,self.cat)
        self.assertEqual(len([r for r in issues if r["field"]=="configuration"]),3)
        policy.edit(self.m,dict(policy.DEFAULT,configuration="off"))
        self.assertFalse([r for r in policy.evaluate(self.m,self.cat) if r["field"]=="configuration"])

    def test_bad_data(self):
        ok = {"field/Ref":"A01"}
        for items in ([{}], [ok,ok], [{"field/Ref":"x01"}], [dict(ok, **{"field/Sizes":"0,10"})],
                      [dict(ok, **{"field/Sizes":"1,11"})], [ok]*4, [{"field/Type":"A"}]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.save(items)
        self.save([ok])
        self.rows["field/Sizes"]["Separator"] = ""
        with self.assertRaisesRegex(ValueError,"separator"):
            self.m.validate_classes(self.cat)

    def test_namespace_and_layout(self):
        ns=registers.edit(self.m,dict(section="namespace",Id="site",Uri="urn:demo:site"))
        schema=registers.edit(self.m,dict(section="schema",Id="Site",Namespace=ns))
        group=registers.edit(self.m,dict(section="layout",Id="Site",Schema=schema))
        registers.edit(self.m,dict(section="field",Id="SiteType",Name="Code",Layout=group))
        self.m.validate_classes(self.cat)
        for prefix in ("2Plant","a b","a:b"):
            self.rows[ns]["Id"]=prefix
            with self.assertRaisesRegex(ValueError,"prefix"):
                self.m.validate_classes(self.cat)
        self.rows[ns]["Id"]="site"
        self.rows["layout/General"]["Parent"]="layout/Data"
        with self.assertRaisesRegex(ValueError,"layout"):
            self.m.validate_classes(self.cat)
