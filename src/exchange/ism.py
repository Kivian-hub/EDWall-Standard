"""Ordered Excel/CSV input for the ISM worksheet profile, X8–63."""
from src.i18n import tr
import base64
import binascii
from collections import Counter
from copy import deepcopy
import csv
from datetime import date, datetime
from io import BytesIO, StringIO
import json
import re
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, BadZipFile
import zlib
from xml.etree.ElementTree import ParseError

from src.model.profiles import digest

SCHEMA = {}
ROLES = ("Functional", "Physical", "Document", "General")
LABELS = "Name Description "
STATE = " Aspect Obsolete SortOrder"
FIELDS = LABELS+"Presence Discipline MinOccurs MaxOccurs UomClassId UomRequired ValidationType ValidationRule Size"
ELEMENT = LABELS+"Source Mandatory HideOnEmptyValue MaxNumberOfCharacters MinNumberOfCharacters PaddingCharacter Prefix Suffix TemporaryValue FixedValue RegularExpression"


def table(name, key, fields, required=""):
    SCHEMA["ISM "+name] = (key.split(), (key+" "+required).split(),
                          (key+" "+required+" "+fields+" _ACTION").split())


table("Extension Namespaces","Prefix",LABELS+"Type","Uri")
table("Class Library Header","Id",LABELS+"VersionDate Extends Abstract","Version")
table("Attributes","Id",FIELDS+" GroupId Concept DataType"+STATE)
for role in ROLES:
    table(role+" Classes","Id",LABELS+"Abstract LifeCycleType Extends "+
          ("DocumentType" if role=="Document" else "Discipline NamingTemplate_Id NamingTemplate_ApplicableFor")+STATE)
    table(role+" Class Attributes","Class_Id Id",FIELDS+STATE)
    table(role+" Class Naming Tpl","Class_Id Id","ApplicableFor"+STATE)
table("UoM Units","Id",LABELS+"Symbol Standard System GroupId"+STATE)
table("UoM Classes","Id",LABELS+"GroupId"+STATE)
table("UoM Class Units","Class_Id Id",STATE)
table("Enumerations","Id",LABELS+STATE)
table("N&N Elements","Id",ELEMENT+" SequenceId"+STATE)
table("N&N Templates","Id",LABELS+"ApplicableFor RegularExpression"+STATE)
table("N&N Template Elements","Template_Id Id",ELEMENT+" SequenceScope"+STATE)
table("Maturity Levels","Id",LABELS+"Presence Discipline"+STATE)
table("Life Cycle Types","Id",LABELS+"Concept MaturityLevels"+STATE)
table("Taxonomies","Id",LABELS+"Concept ClassIds"+STATE)
table("Extensions","PropertyName","TargetNode DefaultNamespacePrefix PropertyValue")
table("ANWH AssociationTypes","Id","","Name SourceRole TargetRole")
table("ANWH Classes","ClassId","Id ClassName PluralName ClassIcon Visible Hidden","ParentClassId")
table("ANWH GEICL Mappings","Concept","ParentClassId DataSetClassId DataSetParentClassId")
table("ANWH ObjectContexts","AssetId ClassId ObjectContext","AssetName AssetDescription")
table("ANWH PermissibleAssoc","FromClassId Type ToClassId","MapsToAttributeId ModelAsCharacteristic")
NAMES = {s.casefold():s for s in SCHEMA if s!="ISM Extensions"}


def cells(sheet):
    sheet.reset_dimensions()
    for number, row in enumerate(sheet.rows,1):
        if number>300000 or len(row)>1024:
            raise ValueError(tr('Sheet size exceeded.'))
        values = []
        for c in row:
            if c.data_type in ("f","e"):
                raise ValueError(tr('{0} · {1} · formula or error instead of value.').format(sheet.title, c.coordinate))
            v = c.value
            values.append("" if v is None else v.strftime("%Y.%m.%d") if isinstance(v,date)
                          else str(v).lower() if isinstance(v,bool) else str(v))
        yield values


def sources(raw):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    queue = json.loads(raw)
    if not isinstance(queue,list) or not 1<=len(queue)<=128:
        raise ValueError(tr('Select one to 128 sources.'))
    size = 0
    for index, item in enumerate(queue,1):
        name = item["name"]
        label = f"{index} · {name}"
        try:
            stream = BytesIO(base64.b64decode(item["data"], validate=True))
            if name.lower().endswith(".csv"):
                size += stream.getbuffer().nbytes
                if size > 192*1024**2:
                    raise ValueError(tr('Workbook size limit exceeded.'))
                rows = csv.reader(StringIO(stream.getvalue().decode("utf-8-sig"),newline=""),strict=True)
                yield label,unquote(name[:-4],errors="strict"),rows
            elif name.lower().endswith(".xlsx"):
                with ZipFile(stream) as z:
                    entries = z.infolist()
                    limit = 192 * 1024**2
                    if size + sum(f.file_size for f in entries) > limit or len(entries) > 1500:
                        raise ValueError(tr('Workbook size limit exceeded.'))
                    if any(f.compress_type not in (ZIP_STORED, ZIP_DEFLATED) for f in entries):
                        raise ValueError(tr('Corrupt workbook Excel.'))
                    for entry in entries:
                        with z.open(entry) as member:
                            while chunk := member.read(65536):
                                size += len(chunk)
                                if size > limit:
                                    raise ValueError(tr('Workbook size limit exceeded.'))
                book = load_workbook(stream,read_only=True,data_only=False,keep_links=False)
                try:
                    for sheet in book.worksheets:
                        yield label,sheet.title,cells(sheet)
                finally:
                    book.close()
            else:
                raise ValueError(tr('Only supported formats Excel (.xlsx) and CSV.'))
        except (BadZipFile,InvalidFileException,ParseError,KeyError,IndexError,ValueError,csv.Error,
                zlib.error,UnicodeError,EOFError,OverflowError,binascii.Error) as exc:
            raise ValueError(tr('{0} · read error · {1}').format(label, exc)) from exc


def column(title, allowed):
    normal = title.casefold()
    if normal in allowed:
        return allowed[normal]
    for prefix in ("Name","Description","Presence","Discipline","DataSetClassId","DataSetParentClassId"):
        if prefix.casefold() in allowed and normal.startswith(prefix.casefold()+" "):
            suffix = title[len(prefix)+1:]
            if prefix in ("Name","Description"):
                if not re.fullmatch("[a-zA-Z]{2}-[a-zA-Z]{2}",suffix):
                    return None
                suffix = suffix[:2].lower()+"-"+suffix[3:].upper()
            if suffix:
                return prefix+" "+suffix
    if ":" in title and title.split(":",1)[0]:
        return title
    return None


def checked_rows(rows, place):
    try:
        yield from rows
    except (csv.Error,ParseError,BadZipFile,zlib.error,UnicodeError,EOFError,OverflowError) as exc:
        raise ValueError(f"{place} · {exc}") from exc


def merge(raw, base, decisions=None):
    if decisions is None:
        decisions = {}
    if not isinstance(decisions, dict) or any(v not in ("earlier", "incoming") for v in decisions.values()):
        raise ValueError(tr("Invalid queue decision."))
    writes, conflicts = {}, []

    def choose(name, ident, field, prior, value, source):
        old, previous = prior
        token = digest([name,ident,field,old,previous,value,source])
        choice = decisions.get(token, "")
        conflicts.append(dict(token=token, sheet=name, key=list(ident), field=field, earlier=old,
                              previous=previous, incoming=value, source=source, choice=choice))
        return choice == "incoming"
    tables = deepcopy(base)
    totals, changes, warnings, errors = Counter(), [], [], []
    positions = {}
    for source, sheet, rows in sources(raw):
        name = NAMES.get(sheet.casefold())
        if sheet.casefold().startswith("ism extensions ") and sheet[15:]:
            name = "ISM Extensions"
        place = f"{source} · {sheet}"
        if not name:
            warnings.append(place+tr(' · unknown sheet skipped'))
            continue
        key, required, fields = SCHEMA[name]
        if name=="ISM Extensions":
            name = "ISM Extensions "+sheet[15:]
        allowed = {v.casefold():v for v in fields}
        try:
            titles = next(rows,[])
        except (csv.Error,ParseError) as exc:
            raise ValueError(f"{place} · {exc}") from exc
        headers = [column(t,allowed) for t in titles]
        for title,h in zip(titles,headers):
            if title and not h:
                warnings.append(tr('{0} · {1} · column skipped').format(place, title))
        missing = [h for h in required if h not in headers]
        repeats = [h for h,n in Counter(headers).items() if n>1 and h]
        if missing or repeats:
            errors.append(tr('{0} · row 1 · missing {1}, duplicate {2}').format(place, missing, repeats))
            continue
        records = tables.get(name,[])
        def identity(row):
            if name.startswith("ISM Extensions "):
                return (row["TargetNode"], row.get("DefaultNamespacePrefix", ""), row["PropertyName"])
            return tuple(row[h] for h in key)
        lookup = {identity(r):r for r in records}
        occurrence = Counter()
        repeated = name=="ISM N&N Template Elements" or name.startswith("ISM Extensions ")
        previous = {}
        copies = {}
        if repeated:
            for record in records:
                copies.setdefault(identity(record), []).append(record)
        for pos, row in enumerate(checked_rows(rows,place),2):
            where = tr('{0} · record {1}').format(place, pos)
            if len(row)>len(headers) and any(row[len(headers):]):
                errors.append(where+tr(' · data beyond headings'))
                continue
            fields = {h:v for h,v in zip(headers,row) if h and v!=""}
            action = fields.pop("_ACTION","").casefold()
            if action in ("ignore","note") or not fields and not action:
                totals["skip"]+=1
                continue
            if action not in ("","delete"):
                errors.append(where+" · _ACTION · "+action)
                continue
            absent = [k for k in (key if action else required) if not fields.get(k)]
            if absent:
                errors.append(where+tr(' · fill in ')+", ".join(absent))
                continue
            if name.startswith("ISM Extensions "):
                for k in ("TargetNode","DefaultNamespacePrefix"):
                    if k in fields:
                        previous[k]=fields[k]
                fields = {**previous,**fields}
                if "TargetNode" not in fields:
                    errors.append(where+tr(' · specify TargetNode'))
                    continue
            ident = identity(fields)
            if "{null}" in ident and name!="ISM Maturity Levels":
                errors.append(where+tr(' · cannot clear key'))
                continue
            i = occurrence[ident] if repeated else 0
            if repeated:
                occurrence[ident] += 1
            matches = copies.get(ident, ())
            old = (matches[i] if i < len(matches) else None) if repeated else lookup.get(ident)
            address = (name, ident, i)
            source_id = f"{source} · {sheet} · {pos}"
            prior = writes.setdefault(address, {})
            incoming = "delete" if action else "update"
            if "_ACTION" in prior and prior["_ACTION"][0] != incoming:
                if not choose(name, ident, "_ACTION", prior["_ACTION"], incoming, source_id):
                    totals["skip"] += 1
                    continue
                prior.clear()
            prior["_ACTION"] = (incoming, source_id)
            if not action:
                for h, v in list(fields.items()):
                    if h in key:
                        continue
                    if h in prior and prior[h][0] != v:
                        if not choose(name, ident, h, prior[h], v, source_id):
                            fields.pop(h)
                            continue
                    prior[h] = (v, source_id)
            new = dict(old or {})
            for h,v in fields.items():
                if v=="{null}" and h not in key:
                    if h in required:
                        errors.append(where+tr(' · cannot clear ')+h)
                    if h in new:
                        totals["clear"]+=1
                    new.pop(h,None)
                else:
                    new[h]=v
            if action:
                kind = "delete" if old else "skip"
                if old:
                    records.pop(next(i for i,r in enumerate(records) if r is old))
                    lookup.pop(ident,None)
                new={}
            elif old is None:
                kind="add"
                tables[name] = records
                records.append(new)
                lookup[ident]=new
            else:
                kind="update" if old!=new else "skip"
            totals[kind]+=1
            if len(changes)<2000:
                changes.append(dict(source=source,sheet=sheet,row=pos,kind=kind,key=list(ident),
                                    before=dict(old or {}),after=new.copy(),columns=fields))
            if old and not action:
                old.clear()
                old.update(new)
            positions[name,ident]=where
    if not totals and not errors:
        errors.append(tr('No recognised records ISM.'))
    errors.extend(validate(tables,positions))
    unresolved = [c for c in conflicts if not c["choice"]]
    if unresolved:
        errors.insert(0, tr("Resolve competing source values and validate again."))
    expired = bool(decisions.keys() - {c["token"] for c in conflicts})
    if expired:
        errors.insert(0, tr("Queue decisions expired. Review the conflicts again."))
    return tables, dict(counts=dict(totals), rows=changes, warnings=warnings[:200], errors=errors[:200],
                        conflicts=(unresolved or conflicts)[:200], conflictCount=len(conflicts), expired=expired,
                        fingerprint=digest([raw,base,decisions]), total=sum(totals.values())-totals["clear"])


def validate(tables, positions):
    ids = {name:{r.get("Id") for r in rows} for name,rows in tables.items()}
    for name,rows in tables.items():
        fields = SCHEMA.get(name,SCHEMA["ISM Extensions"])[0]
        if name.endswith(" Classes") and "Id" in fields:
            parents = {row["Id"]: row.get("Extends") for row in rows}
            checked = set()
            for start in parents:
                chain = set()
                current = start
                while current in parents and current not in checked:
                    if current in chain:
                        yield tr('Hierarchy cycle: ') + name + " · " + current
                        break
                    chain.add(current)
                    current = parents[current]
                checked.update(chain)
        for row in rows:
            key = tuple(row[k] for k in fields)
            place = positions.get((name,key),name+" · "+"/".join(key))
            def missing(field, target):
                if row.get(field) and row[field] not in ids.get("ISM "+target,set()):
                    return tr('{0} · {1} · {2} · missing record in ISM {3}').format(place, field, row[field], target)
            refs = {"UomClassId":"UoM Classes","NamingTemplate_Id":"N&N Templates",
                    "LifeCycleType":"Life Cycle Types"}
            if "Class_Id" in fields:
                role = name.split()[1]
                refs.update(Class_Id=role+" Classes",Id="Attributes" if name.endswith("Attributes")
                            else "UoM Units" if role=="UoM" else "N&N Templates")
            if "Template_Id" in fields:
                refs.update(Template_Id="N&N Templates",Id="N&N Elements")
            if name.endswith(" Classes") and not row.get("Extends","").startswith("ISM_ROOT_"):
                refs["Extends"]=name[4:]
            for field,target in refs.items():
                error = missing(field,target)
                if error:
                    yield error
            for k in ("Abstract","Obsolete","UomRequired","Mandatory","HideOnEmptyValue"):
                if k in row and row[k].lower() not in ("true","false"):
                    yield tr('{0} · {1} · {2} · expected true or false').format(place, k, row[k])
            for k in ("SortOrder","MinOccurs","MaxOccurs"):
                if k in row and not (k=="MaxOccurs" and row[k]=="unbounded") and not re.fullmatch(
                        r"-?\d+" if k=="SortOrder" else r"\d+",row[k]):
                    yield tr('{0} · {1} · {2} · expected integer').format(place, k, row[k])
            if name=="ISM Class Library Header":
                if not re.fullmatch(r"\d+(?:\.\d+){0,3}",row["Version"]):
                    yield place+" · Version · "+row["Version"]
                if "VersionDate" in row:
                    try:
                        datetime.strptime(row["VersionDate"],"%Y.%m.%d")
                    except ValueError:
                        yield place+" · VersionDate · "+row["VersionDate"]
