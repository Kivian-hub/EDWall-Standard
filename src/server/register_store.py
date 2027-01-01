"""Shared invariants and persistence helpers for the Standard publication register."""
from datetime import datetime, timezone
import json

from src.server.access import Denied

STEPS = {
    "prepare": ("draft", "review", {"R07"}),
    "review": ("review", "reviewed", {"R02", "R06", "R16"}),
    "return": ("review", "returned", {"R02", "R06", "R16"}),
    "approve": ("reviewed", "approved", {"R05"}),
    "publish_approved": ("approved", "published", {"R07"}),
}


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def require(ok):
    if not ok:
        raise Denied


def now():
    return datetime.now(timezone.utc).isoformat()


def record_for(db, key):
    row = db.execute("SELECT scope,status,payload,version FROM standards WHERE id=?", (key,)).fetchone()
    require(row)
    return json.loads(row[0]), row[1], json.loads(row[2]), row[3]


def history(db, key):
    return [dict(actor=a, action=b, previous=c, status=d, reason=e, time=f) for a,b,c,d,e,f in
            db.execute("""SELECT actor,action,before,after,reason,at FROM decisions
                          WHERE object=? ORDER BY seq""", (key,))]
