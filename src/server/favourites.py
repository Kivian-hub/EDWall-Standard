"""User-owned lists, scoped to a single authorised standard."""
from src.i18n import tr
import json


def favourites(db, user, project, data):
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS favourites(
            user TEXT NOT NULL REFERENCES users(name), project TEXT NOT NULL,
            version INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(user, project)) STRICT""")
        row = db.execute("SELECT version,body FROM favourites WHERE user=? AND project=?",
                         (user, project)).fetchone()
        version, body = row if row else (0, json.dumps({tr("Main"): []}))
        if "lists" in data:
            if str(version) != data.get("version"):
                raise ValueError(tr('Favourites changed in another window. Refresh the model.'))
            lists = json.loads(data["lists"])
            if not isinstance(lists, dict) or not 1 <= len(lists) <= 100:
                raise ValueError(tr('Keep between 1 to 100 lists.'))
            for name, items in lists.items():
                if not name.strip() or len(name) > 80 or not isinstance(items, list) or any(
                        not isinstance(i, str) or len(i) > 256 for i in items) or len(set(items)) != len(items):
                    raise ValueError(tr('Check favourites name and contents.'))
            body = json.dumps(lists, ensure_ascii=False)
            version += 1
            db.execute("INSERT OR REPLACE INTO favourites VALUES(?,?,?,?)",
                       (user, project, version, body))
        return dict(version=str(version), lists=json.loads(body))
