"""Materialise a resolved snapshot in the caller's transaction, keeping retired identities."""
from dataclasses import fields
import json

from src.adapters import classes
from src.i18n import tr
from src.model.composition import check_links
from src.model.profiles import targets
from src.model.standard import Standard


def materialise(model, writer, rows, author, reason):
    writer._draft()
    db = writer._db
    if any(c["role"] == "general" for c in rows["classes"].values()):
        writer.enable_general()
    current = {c.id: c for c in classes.catalog(db).classes}
    db.execute("DELETE FROM installation")
    db.execute("DELETE FROM class_parent")
    for key in current.keys() - rows["classes"].keys():
        db.execute("UPDATE class_record SET retired=1 WHERE id=?", (key,))
        writer._event("retire", key)
    for key, item in rows["classes"].items():
        origin = item["origin"]
        identity = (item["role"], item["code"], origin["source"], origin["version"], origin["record_id"])
        found = db.execute("""SELECT role,code,source,version,record_id FROM class_record
                              WHERE id=?""", (key,)).fetchone()
        name = (item.get("change") or {}).get("name", item["original_name"])
        if not found:
            db.execute("""INSERT INTO class_record(id,role,code,source,version,record_id,original_name)
                          VALUES(?,?,?,?,?,?,?)""", (key, *identity, item["original_name"]))
            writer._event("compose", key)
            if item.get("change"):
                writer.rename(key, name, author, reason)
        else:
            if found != identity:
                raise ValueError(tr("Class identity conflict: ") + item["code"])
            if key not in current:
                db.execute("UPDATE class_record SET retired=0 WHERE id=?", (key,))
            if key not in current or current[key].name != name:
                writer.rename(key, name, author, reason)
    db.executemany("INSERT INTO class_parent VALUES(?,?)", rows["parents"].items())
    for key, r in rows["relations"].items():
        o = r["origin"]
        db.execute("""INSERT INTO installation(id,tag_id,equipment_id,source,version,record_id)
                      VALUES(?,?,?,?,?,?)""", (key,r["tag_id"],r["equipment_id"],o["source"],o["version"],o["record_id"]))
    merged = Standard.decode(json.dumps({f.name: rows[f.name] for f in fields(model)}))
    for f in fields(model):
        setattr(model, f.name, getattr(merged, f.name))
    catalog = classes.catalog(db)
    check_links(model, catalog)
    available = targets(model, catalog)
    if any(p["mappings"].keys() - available.keys() for p in model.profiles.values()):
        raise ValueError(tr("Remove the export profile mapping first."))
