"""Optional server connection to a single local Hub. No dependency on a running Hub."""
from contextlib import closing
from hashlib import sha256
import http.client
import json
import logging
import os
from pathlib import Path
import sqlite3
from threading import Event, Thread
from time import time

LOG = logging.getLogger(__name__)
LIMIT = 64 * 1024 * 1024
PART = 4 * 1024 * 1024
MAX_BYTES = 512 * 1024 * 1024


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def publication(raw, previous, base):
    """Send just the new rows when both histories extend the acknowledged version."""
    if raw is None:
        return None
    item = json.loads(raw)
    if not previous:
        return item
    old = json.loads(previous[0])
    offsets = {}
    for key in ("events", "editions"):
        prefix = old.get(key, [])
        if item.get(key, [])[:len(prefix)] != prefix:
            return item
        offsets[key] = len(prefix)
    return dict(append=base, events=item["events"][offsets["events"]:],
                editions=item.get("editions", [])[offsets["editions"]:])


def connect(module, project=None, scope=None):
    path = os.environ.get("EDWALL_HUB_CONFIG")
    if not path:
        return None
    p = Path(path).resolve(strict=True)
    config = json.loads(p.read_bytes())
    if (config["module"] != module or type(config["port"]) is not int or
            not 1 <= config["port"] <= 65535 or (project is not None and config["project"] != project)
            or (scope is not None and config["scope"] != scope)):
        raise ValueError("Check the Hub module, project and scope.")
    return Peer(p.parent,config)


class Peer:
    def __init__(self, folder, config):
        self.config = config
        self.projects = []
        self.path = folder/"exchange.sqlite3"
        self.stop, self.wake = Event(), Event()
        self.worker = None
        self.online = False
        self.error = ""
        self.last = 0
        self.binding = encode([config[k] for k in ("module","installation","project","scope")])
        with closing(self.db()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS state(
                id INTEGER PRIMARY KEY, binding TEXT NOT NULL, version INTEGER NOT NULL,
                sent TEXT NOT NULL, pending TEXT, stamp TEXT)""")
            db.execute("CREATE TABLE IF NOT EXISTS acknowledged(id INTEGER PRIMARY KEY,version INTEGER,body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS received(source TEXT PRIMARY KEY,version INTEGER,stamp TEXT,data TEXT)")
            db.execute("INSERT OR IGNORE INTO state VALUES(1,?,0,'',NULL,NULL)",(self.binding,))
            if db.execute("SELECT binding FROM state WHERE id=1").fetchone()[0] != self.binding:
                raise ValueError("Use a separate Hub connection directory for each project.")

    def db(self):
        return sqlite3.connect(self.path, timeout=5)

    def queued_revision(self):
        with closing(self.db()) as db:
            return db.execute("SELECT stamp FROM state").fetchone()[0]

    def queue(self, item, stamp=None):
        raw = encode(item)
        payload = raw.encode()
        if len(payload) > MAX_BYTES-4096:
            raise ValueError("Project data exceeds the Hub exchange limit.")
        with closing(self.db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            sent,pending = db.execute("SELECT sent,pending FROM state").fetchone()
            if pending == raw or (pending is None and sha256(payload).hexdigest() == sent):
                return
            del payload
            if self.config["module"] == "Standard":
                db.execute("UPDATE state SET pending=?, stamp=?", (raw, stamp))
            else:
                db.execute("UPDATE state SET pending=?", (raw,))
        self.wake.set()

    def received(self, source):
        with closing(self.db()) as db:
            row = db.execute("SELECT version,stamp,data FROM received WHERE source=?",(source,)).fetchone()
        return dict(version=row[0],at=row[1],data=json.loads(row[2])) if row else None

    def status(self):
        return dict(online=self.online, last=self.last, problem=self.error,projects=self.projects,
                    id=self.config["installation"],scope=self.config["scope"])

    def _transfer(self, message):
        import base64
        binding={k:message[k] for k in ("installation","scope","project")}
        raw=encode(message).encode()
        if len(raw)>MAX_BYTES:
            raise ValueError("Project transfer exceeds the total size limit")
        if len(raw)<=PART:
            reply=self._post(dict(**message,transfer="stream"))
            if reply is None and self._status==400:
                reply=self._post(message)
        else:
            token=sha256(raw).hexdigest()
            def push(mode,index=0,body=b""):
                reply=self._post(dict(**binding,transfer=mode,part=index,token=token,
                                      payload=base64.b64encode(body).decode()))
                if mode!="finish" and (not reply or reply.get("token")!=token):
                    raise OSError("Interrupted project transfer")
                return reply
            start=push("position")["position"]
            if type(start) is not int or not 0<=start<=(len(raw)+PART-1)//PART:
                raise ValueError("Invalid transfer position")
            for i in range(start*PART,len(raw),PART):
                if self.stop.is_set() or push("write",i//PART,raw[i:i+PART])["position"]!=i//PART+1:
                    raise OSError("Interrupted project transfer")
            reply=push("finish",(len(raw)+PART-1)//PART)
        if not reply or "parts" not in reply:
            return reply
        count,token,size=reply["parts"],reply["token"],reply["size"]
        if type(size) is not int or not 0<size<=MAX_BYTES or count!=(size+PART-1)//PART:
            raise ValueError("Invalid project transfer size")
        body=bytearray()
        for i in range(count):
            if self.stop.is_set():
                raise OSError("Stopped project transfer")
            block=self._post(dict(**binding,transfer="read",part=i,token=token,payload=""))
            if not block or block["token"]!=token or block["part"]!=i:
                raise OSError("Interrupted project download")
            piece=base64.b64decode(block["payload"],validate=True)
            if len(piece)!=min(PART,size-len(body)):
                raise ValueError("Incomplete project transfer")
            body.extend(piece)
        if sha256(body).hexdigest()!=token:
            raise ValueError("Project transfer checksum mismatch")
        decoded=json.loads(body)
        decoded["projects"]=reply.get("projects",[])
        return decoded

    def _post(self, message):
        if self.config.get("host"):
            import ssl
            context=ssl.create_default_context()
            if self.config.get("ca"):
                context.load_verify_locations(cadata=self.config["ca"])
            conn=http.client.HTTPSConnection(self.config["host"],self.config["port"],timeout=15,context=context)
        else:
            conn=http.client.HTTPConnection("127.0.0.1",self.config["port"],timeout=5)
        try:
            conn.request("POST","/api/project-sync",encode(message).encode(),
                         {"Authorization":"Bearer "+self.config["key"],"Content-Type":"application/json"})
            response = conn.getresponse()
            self._status=response.status
            if response.status != 200:
                self.error = "conflict" if response.status == 409 else "unavailable"
                self.online = False
                return
            content = response.read(2*LIMIT+1)
            if len(content) > 2*LIMIT:
                raise ValueError("Hub response too large")
            return json.loads(content)
        finally:
            conn.close()

    def exchange(self, receive_only=False):
        with closing(self.db()) as db:
            # Polling without a publication must not load a previous full register.
            state = "SELECT version,NULL FROM state" if receive_only else "SELECT version,pending FROM state"
            base, raw = db.execute(state).fetchone()
            seen = dict(db.execute("SELECT source,version FROM received"))
            previous = None
            if raw and self.config["module"] == "Audit":
                previous = db.execute("SELECT body FROM acknowledged WHERE id=1 AND version=?", (base,)).fetchone()
        message = {k:self.config[k] for k in ("installation","project","scope")}
        message.update(base=base, seen=seen, publish=publication(raw, previous, base), incremental=True)
        del previous
        result=self._transfer(message)
        if result is None:
            return
        if result["installation"] != self.config["installation"] or result["version"] < base:
            raise ValueError("Hub identity or version changed")
        with closing(self.db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for source,entry in result["incoming"].items():
                if type(entry["version"]) is not int or entry["version"] <= seen.get(source,0):
                    raise ValueError("Hub version conflict")
                delta=entry["data"]
                if source=="Audit" and "append" in delta:
                    saved=db.execute("SELECT version,data FROM received WHERE source='Audit'").fetchone()
                    if not saved or saved[0]!=delta["append"]:
                        raise ValueError("Review version changed")
                    updated=json.loads(saved[1])
                    for key in ("events","editions"):
                        if delta[key]:
                            updated.setdefault(key,[]).extend(delta[key])
                    entry["data"]=updated
                db.execute("INSERT OR REPLACE INTO received VALUES(?,?,?,?)",
                           (source,entry["version"],entry["at"],encode(entry["data"])))
            if raw is not None:
                if self.config["module"]=="Audit":
                    db.execute("INSERT OR REPLACE INTO acknowledged VALUES(1,?,?)",(result["version"],raw))
                db.execute("UPDATE state SET version=?, sent=?, pending=CASE WHEN pending=? THEN NULL ELSE pending END",
                           (result["version"],sha256(raw.encode()).hexdigest(),raw))
        self.projects=result.get("projects",[])
        self.last = time()
        self.online, self.error = True,""

    def start(self, source=None, refresh=None):
        def run():
            while not self.stop.is_set():
                problem = ""
                try:
                    if source:
                        item = source()
                        if item is not None:
                            self.queue(item)
                except Exception:
                    problem="publication"
                    LOG.exception("Local publication delayed. Receiving project updates.")
                try:
                    self.wake.clear()
                    try:
                        if problem:
                            self.exchange(receive_only=True)
                        else:
                            self.exchange()
                            if self.error=="conflict":
                                problem=self.error
                                self.exchange(receive_only=True)
                    except ValueError:
                        problem="publication"
                        LOG.exception("Invalid publication. Receiving project updates.")
                        self.exchange(receive_only=True)
                    if refresh:
                        refresh(self)
                    if problem and self.online:
                        self.error=problem
                except (OSError, http.client.HTTPException):
                    self.online, self.error = False,"unavailable"
                except Exception:
                    self.online, self.error = False,"invalid"
                    LOG.exception("Local project synchronization failed")
                self.wake.wait(3 if self.online else 6)
        self.worker = Thread(target=run,daemon=True,name="Hub exchange")
        self.worker.start()

    def close(self):
        self.stop.set()
        self.wake.set()
        if self.worker:
            self.worker.join(12)
