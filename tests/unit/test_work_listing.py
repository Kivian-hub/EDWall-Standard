"""Only the visible project summaries should be read for the project list."""
from contextlib import closing
import sqlite3
from types import SimpleNamespace

from src.server import work


def test_batched_listing_and_single_status_agree():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE work(project TEXT PRIMARY KEY, owner TEXT, base INTEGER,
                              generation INTEGER, previous BLOB, started TEXT, saved TEXT);
            CREATE TABLE work_steps(project TEXT, direction TEXT);
            CREATE TABLE retired(project TEXT PRIMARY KEY);
            INSERT INTO work VALUES ('P400','A',3,4,NULL,'start','end');
            INSERT INTO work VALUES ('P401','B',2,3,X'01','first','last');
            INSERT INTO work_steps VALUES ('P400','redo');
            INSERT INTO work_steps VALUES ('P401','undo');
            INSERT INTO retired VALUES ('P401'),('P402'),('private');
        """)
        queries = []
        db.set_trace_callback(queries.append)
        assert work.listing(db, []) == {}
        keys = [f"P{i}" for i in range(805)]
        summary = work.listing(db, keys)
        assert len(queries) == 3
        assert set(summary) == set(keys)
        assert summary["P400"] == (dict(owner="A", generation=4), False)
        assert summary["P401"] == (dict(owner="B", generation=3), True)
        assert summary["P402"] == (None, True)
        assert summary["P403"] == (None, False)
        office = SimpleNamespace(db=db)
        assert work.status(office, "P400") == dict(redo=True, owner="A", base=3,
                                                  generation=4, started="start", saved="end", undo=False)
        assert work.status(office, "P401")["redo"] is False
        assert work.status(office, "P403") is None
        assert len(queries) == 6
