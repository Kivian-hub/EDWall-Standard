"""User-defined extension schemas and per-class configuration data."""
import json
import re
from collections import defaultdict

from src.model.registers import EXTENSIONS, kind, fail, path, catalogue
from src.model.permissible import check, numeric
from src.model.expressions import parse
from src.model.tagging import ancestors


def size(row, field, default, high):
    value = row.get(field, str(default))
    if not re.fullmatch("[1-9][0-9]{0,3}",value) or int(value) > high:
        fail(row["Id"]+" · "+field, "Invalid size.")
    return int(value)


def validate_field(field, text, codes, seen, definition=False):
    key = field["Id"]
    mode = field.get("DataType", "String")
    if mode not in ("String", "Decimal", "Integer", "Boolean"):
        fail(key, "Unknown attribute type.")
    size(field, "Width", 1, 12)
    size(field, "Height", 1, 12)
    low, high = field.get("Low"), field.get("High")
    if low or high:
        if mode not in ("Integer","Decimal"):
            fail(key, "Invalid numeric value.")
        low, high = numeric(low,mode) if low else None, numeric(high,mode) if high else None
        if low is not None and high is not None and low > high:
            fail(key, "Minimum exceeds maximum.")
    separator = field.get("Separator") if field.get("Multiple") == "true" else None
    if field.get("Multiple") == "true" and not separator:
        fail(key, "Set a separator for multiple values.")
    if field.get("List") and field.get("Choices"):
        fail(key, "Choose one list.")
    options = codes[field["List"]] if field.get("List") else field.get("Choices","").splitlines()
    if ("List" in field and not options) or len(set(options)) != len(options) or any(not v.strip() for v in options):
        fail(key, "Enter unique codes, one per line.")
    rule = field.get("Pattern", "")
    if rule:
        parse(rule)
    if not isinstance(text, str) or "\0" in text or re.search("[\ud800-\udfff]",text):
        fail(key, "Invalid value.")
    value = text or field.get("Initial", "")
    if not definition and not value and field.get("Required") == "true":
        fail(key, "A required field is empty.")
    parts = (value.split(separator) if separator else [value]) if value else []
    row = dict(type=mode, minimum="0", maximum="unbounded", size=field.get("Size",""),
               validation="RegularExpression" if rule else "", constraint=rule)
    check(row, {}, parts)
    for v in parts:
        if options and v not in options:
            fail(key, "Code missing from dictionary.")
        norm = numeric(v, mode) if mode in ("Integer","Decimal") else v
        if low is not None and norm < low or high is not None and norm > high:
            fail(key, "Value outside range.")
        if field.get("Unique") == "true" and norm in seen:
            fail(key, "Duplicate field value.")
        seen.add(norm)


def validate(model, catalog):
    records = model.definitions
    if not any(kind(k) in EXTENSIONS for k in records):
        return {}
    codes = catalogue(records)[0]
    objects = {"class/"+obj.id for obj in catalog.classes}
    ids, uris, fields = set(), set(), defaultdict(dict)
    groups, entries, tabs = defaultdict(dict), {}, defaultdict(list)
    for k, r in records.items():
        g = kind(k)
        if g not in EXTENSIONS:
            continue
        for flag in ("Inherit", "Required", "Unique", "Multiple"):
            if r.get(flag,"false") not in ("true","false"):
                fail(k, "Use true or false.")
        if g == "namespace":
            prefix, uri = r["Id"], r.get("Uri","")
            if not re.fullmatch(r"[^\W\d][\w.-]*", prefix) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9+.-]*:\S+",uri) or uri in uris:
                fail(k, "Invalid prefix or duplicate namespace URI.")
            uris.add(uri)
        parent = {"schema":"Namespace","layout":"Schema","field":"Layout","instance":"Schema","formdata":"Instance"}.get(g)
        if parent and not r.get(parent):
            fail(k, "Reference missing or still in use.")
        if g in ("field","layout","schema"):
            identity = (g,r[parent],r.get("Parent"),r.get("Name",r["Id"]))
            if identity in ids:
                fail(k, "Duplicate code.")
            ids.add(identity)
        if g == "layout":
            mode = r.get("Mode","group")
            if mode not in ("group","table"):
                fail(k, "Invalid layout.")
            parent_key = r.get("Parent")
            if parent_key:
                p = records.get(parent_key,{})
                if (kind(parent_key)!="layout" or p.get("Schema")!=r["Schema"] or
                        p.get("Parent") or p.get("Mode")=="table"):
                    fail(k,"Invalid layout.")
            size(r, "Columns", 2, 12)
            size(r, "Rows", 100, 1000)
            groups[r["Schema"]][k] = r
        if g == "field":
            validate_field(r, "", codes, set(), definition=True)
            if size(r,"Width",1,12)>size(records[r["Layout"]],"Columns",2,12):
                fail(k,"Invalid layout.")
            fields[r["Layout"]][k] = r
        if g in ("instance","formdata") and r.get("Target") not in objects:
            fail(k, "Invalid target.")
        if g == "instance":
            for obj in catalog.classes:
                if r["Target"]=="class/"+obj.id or (r.get("Inherit")=="true" and
                        r["Target"][6:] in ancestors(catalog,obj.id)):
                    tabs[obj.id].append(k)
        if g == "formdata":
            pair = (r["Instance"], r["Target"][6:])
            if pair in entries:
                fail(k,"Duplicate code.")
            entries[pair] = r["Cells"]
    for (inst, obj), cells in entries.items():
        if inst not in tabs[obj]:
            fail(inst, "Configuration still has values outside the selected classes.")
        layout = groups[records[inst]["Schema"]]
        if not isinstance(cells,dict) or set(cells) - layout.keys():
            fail(inst,"Invalid layout.")
        seen = defaultdict(set)
        for k, group in layout.items():
            rows = cells.get(k,[{}])
            table = group.get("Mode")=="table"
            if not isinstance(rows,list) or not 1 <= len(rows) <= (size(group,"Rows",100,1000) if table else 1):
                fail(k, "Invalid occurrence count.")
            for n, row in enumerate(rows,1):
                if not isinstance(row,dict) or set(row) - fields[k].keys():
                    fail(k, "Invalid layout.")
                for uid, field in fields[k].items():
                    try:
                        validate_field(field,row.get(uid,""),codes,seen[uid])
                    except ValueError as exc:
                        raise ValueError(f"{inst} · {k} · {n} · {uid} · {exc}") from exc
    return dict(tabs)


def save(model, data):
    target, inst = data["owner"], data["key"]
    code = target+"/"+inst
    key = path("formdata",code)
    if kind(inst) != "instance" or inst not in model.definitions:
        fail(inst, "Invalid target.")
    if data.get("reset") == "yes":
        del model.definitions[key]
    else:
        model.definitions[key] = dict(Id=code,Target="class/"+target,Instance=inst,Cells=json.loads(data["cells"]))
    return inst
