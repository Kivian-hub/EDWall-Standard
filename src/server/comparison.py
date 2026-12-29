"""Read two exchange packages or a package and a local snapshot without adding a project."""
from collections import defaultdict
from types import SimpleNamespace

from src.i18n import tr
from src.adapters.revisions import publication
from src.exchange.contract import EDWALL
from src.exchange.evidence import package_policies
from src.exchange.package import Package
from src.exchange.presentation import describe_changes
from src.exchange.viewer import read_upload
from src.model.profiles import digest
from src.server.editor import differences, fields_changed


def indexed(package):
    # The snapshot is serialized in chunks. Sources already carries its verified checksum.
    return {group: {row["id"]: {k:v for k,v in row.items() if k != "package_id"} for row in rows}
            for group, rows in package.items() if group not in ("Manifest", "Schema", "StandardSnapshot")}


def compare_packages(left, right):
    a, b = indexed(left), indexed(right)
    rows = []
    previous, current = package_policies(left), package_policies(right)
    for key in sorted(previous.keys() | current.keys()):
        old, new = previous.get(key, {}), current.get(key, {})
        if old.get("value") == new.get("value"):
            continue
        kind = "added" if not old else "removed" if not new else "changed"
        rows.append(dict(group="evidencePolicy", key=key, title=(new or old)["title"], flags=[kind],
                         fields=[dict(path=[tr("Supporting records")], before=old.get("value", "—"),
                                      after=new.get("value", "—"))]))
    for group, items in sorted(differences(a,b).items()):
        for key, change in sorted(items.items()):
            old, new = change["before"], change["after"]
            kind = "added" if old is None else "removed" if new is None else "changed"
            flags = [kind]
            if kind == "changed":
                if old.get("role") != new.get("role"):
                    flags.append("role")
                if old.get("name") != new.get("name"):
                    flags.append("rename")
            rows.append(dict(group=group, key=key, title=(new or old).get("name",""),
                             flags=flags, fields=list(fields_changed(old,new))))
    for group in ("Classes","Attributes","Rules","Blocks"):
        names = defaultdict(set)
        for source in (a,b):
            for key, item in source[group].items():
                names[item["name"].casefold()].add(key)
        for name, keys in sorted(names.items()):
            if len(keys)>1 and (keys & a[group].keys()) != (keys & b[group].keys()) and (
                    keys & a[group].keys()) and (keys & b[group].keys()):
                rows.append(dict(group=group,key="",title=name,flags=["homonym"],fields=[
                    dict(path=["id"],before=sorted(keys & a[group].keys()),after=sorted(keys & b[group].keys()))]))
    return dict(rows=rows, sources=[dict(project=h["project_id"],revision=h["revision"],profile=h["profile"],
                                        checksum=digest(p)) for p in (left,right) for h in p["Manifest"][:1]])


def compare(office, store, project, data):
    left = read_upload(data["files"],office.root)
    target = data["against"]
    manifest = left["Manifest"][0]
    if target == "file":
        right = read_upload(data["other"],office.root)
    else:
        if target:
            snapshot = publication(store,project.id,target)
        else:
            if manifest["schema_version"] == EDWALL:
                raise ValueError(tr('Select a published revision.'))
            model, catalog = store.read_standard(project.id), store.read_classes(project.id)
            snapshot = SimpleNamespace(project=project.id, model=model, catalog=catalog,
                                       event=SimpleNamespace(revision="draft"),
                                       checksum=digest([project.id,project.generation,model.encode()]))
        right = Package(snapshot, manifest["profile"], manifest["schema_version"]).assemble()
    return describe_changes(compare_packages(left, right), left, right)
