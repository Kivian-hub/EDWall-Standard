"""Regression tests for ST-H1, ST-H2, ST-H4, ST-M1, ST-M3, and ST-M4."""
import base64
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import zipfile

from src.adapters import cfihos
from src.demo import station
from src.exchange import e22, files, ism, proposals, viewer
from src.server import cancel, catalogue, extras, launch, service as srv, versions
from src.server.access import Denied, exclusive


class SecurityFixesTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(__file__).resolve().parents[2] / ".local/tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=tmp)))

    def test_st_h1_reviewer_denied_on_draft_extras_and_mutations_respect_retire_and_lock(self):
        office = self.enterContext(exclusive(self.home))
        project = station(office.store)
        svc = srv.Service(office)
        editor_tok = office.issue("editor1")
        editor2_tok = office.issue("editor2")
        reviewer_tok = office.issue("rev1")
        office.grant(project.id, "editor1", "editor")
        office.grant(project.id, "editor2", "editor")
        office.grant(project.id, "rev1", "reviewer")

        # Reviewer cannot read draft project via extras endpoints.
        for op in ("totals", "attachments", "jobs"):
            with self.assertRaises(Denied):
                svc.request(reviewer_tok, dict(op=op, project=project.id))
        with self.assertRaises(Denied):
            svc.request(reviewer_tok, dict(op="attachment", project=project.id, id="missing"))

        # Editor1 takes checkout lock -> editor2 cannot attach/detach/jobStart.
        svc.request(editor_tok, dict(op="take", project=project.id, generation=project.generation, reason="work"))
        for req in (
            dict(op="attach", project=project.id, name="a.txt", content="hi"),
            dict(op="detach", project=project.id, id="x"),
            dict(op="jobStart", project=project.id, kind="totals"),
        ):
            with self.assertRaises(Denied):
                svc.request(editor2_tok, req)
        svc.request(editor_tok, dict(op="discard", project=project.id, generation=project.generation, reason="done"))

        # Retired project blocks attach/detach/jobStart for editor.
        with mock.patch.object(versions, "retired", return_value=True):
            for req in (
                dict(op="attach", project=project.id, name="a.txt", content="hi"),
                dict(op="detach", project=project.id, id="x"),
                dict(op="jobStart", project=project.id, kind="totals"),
            ):
                with self.assertRaises(Denied):
                    svc.request(editor_tok, req)

    def test_st_h1_attachment_and_job_limits(self):
        office = self.enterContext(exclusive(self.home))
        project = station(office.store)
        with mock.patch.object(extras, "ATTACHMENT_COUNT_LIMIT", 2):
            extras.add_attachment(office, project.id, "u", dict(name="1.txt", content="a"))
            extras.add_attachment(office, project.id, "u", dict(name="2.txt", content="b"))
            with self.assertRaises(ValueError):
                extras.add_attachment(office, project.id, "u", dict(name="3.txt", content="c"))

        with mock.patch.object(extras, "ATTACHMENT_TOTAL_BYTES_LIMIT", 10):
            with self.assertRaises(ValueError):
                extras.add_attachment(office, project.id, "u", dict(name="big.txt", content="1234567890"))

        svc = srv.Service(office)
        with mock.patch.object(extras._JOB_SLOTS, "acquire", return_value=False):
            with self.assertRaises(ValueError):
                extras.start_job(svc, "tok", project.id, "u", dict(kind="totals"))

    def test_st_h2_cfihos_bounded_zip_and_ism_exceptions(self):
        # _BoundedZip rejects actual inflated bytes exceeding the limit even if header is small.
        buf_big = io.BytesIO()
        with zipfile.ZipFile(buf_big, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("part.xml", b"x" * 200000)
        with zipfile.ZipFile(io.BytesIO(buf_big.getvalue())) as raw_book:
            bounded = cfihos._BoundedZip(raw_book, limit=100000)
            with self.assertRaises(ValueError):
                bounded.read("part.xml")

        # Corrupt deflate stream in ism.sources raises ValueError (not zlib.error).
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/workbook.xml", b"<workbook/>" * 50)
        corrupt = bytearray(buf.getvalue())
        lhf = corrupt.find(b"PK\x03\x04")
        name_len = struct.unpack_from("<H", corrupt, lhf + 26)[0]
        extra_len = struct.unpack_from("<H", corrupt, lhf + 28)[0]
        data_pos = lhf + 30 + name_len + extra_len
        corrupt[data_pos] ^= 0xFF
        raw = json.dumps([dict(name="bad.xlsx", data=base64.b64encode(bytes(corrupt)).decode())])
        with self.assertRaises(ValueError):
            list(ism.sources(raw))

        # Invalid UTF-8 CSV in ism.sources raises ValueError (not UnicodeError).
        bad_csv = json.dumps([dict(name="bad.csv", data=base64.b64encode(b"\xff\xfe\x00").decode())])
        with self.assertRaises(ValueError):
            list(ism.sources(bad_csv))

        # Corrupt deflate stream in viewer.read_upload raises ValueError.
        with self.assertRaises(ValueError):
            viewer.read_upload(raw, self.home)

    def test_st_h4_proposals_and_e22_hardening(self):
        inbox = proposals.ProposalInbox()
        # Invalid JSON, non-dict JSON, oversized manifest all raise IntakeRejected.
        for bad in (b"{not-json", b"[1,2,3]", b"{" + b" " * (proposals.MAX_MANIFEST_BYTES + 1) + b"}"):
            with self.assertRaises(e22.IntakeRejected):
                inbox.accept(bad, {}, project_id="PS-01", training=True)

        # Partial payload missing subjectId/actorId/changes should not raise KeyError.
        manifest = json.dumps({
            "kind": "proposal",
            "producer": "edwall-audit",
            "profileVersion": "0.1.0",
            "purpose": "E22",
        }).encode("utf-8")
        checked = SimpleNamespace(
            project_id="PS-01", package_id="PKG-1", revision="R1", kind="proposal",
            purpose="E22", manifest_sha256="a" * 64, inputs=(), partial=True, synthetic=True,
        )
        profile = SimpleNamespace(recipient="Standard", state="accepted")
        fake_contracts = (lambda *a, **kw: checked, lambda *a, **kw: profile)
        with mock.patch.object(proposals, "_contracts", return_value=fake_contracts):
            res = inbox.accept(manifest, {"data/payload.json": b"{}"}, project_id="PS-01", training=True)
        self.assertIsNone(res["receipt"]["subjectId"])
        self.assertIsNone(res["receipt"]["actorId"])
        self.assertEqual(res["receipt"]["changeCount"], 0)

        e22_inbox = e22.E22Inbox()
        with mock.patch.object(e22, "_contracts", return_value=fake_contracts):
            res2 = e22_inbox.accept(manifest, {"data/payload.json": b"{}"}, project_id="PS-01", training=True)
        self.assertIsNone(res2["receipt"]["subjectId"])
        self.assertIsNone(res2["receipt"]["actorId"])
        self.assertEqual(res2["receipt"]["changeCount"], 0)

        # read_wire rejects symlinks/reparse points and oversized files.
        wire = self.home / "wire"
        (wire / "files").mkdir(parents=True)
        (wire / "manifest.json").write_bytes(b"{}")
        (wire / "files" / "big.bin").write_bytes(b"0123456789abcdef")
        with mock.patch.object(e22, "MAX_WIRE_FILE_BYTES", 8):
            with self.assertRaises(ValueError):
                e22.read_wire(wire)
        with mock.patch.object(e22, "_is_link_or_reparse", return_value=True):
            with self.assertRaises(ValueError):
                e22.read_wire(wire)

    def test_st_m1_cancel_and_launch_use_compare_digest(self):
        c = cancel.Cancellations()
        event = c.begin("secret-token", "req-1")
        self.assertIsNotNone(event)
        with self.assertRaises(ValueError):
            c.cancel("wrong-token", "req-1")
        with self.assertRaises(ValueError):
            c.cancel(None, "req-1")
        with mock.patch.object(cancel.secrets, "compare_digest", wraps=cancel.secrets.compare_digest) as cmp_spy:
            self.assertTrue(c.cancel("secret-token", "req-1"))
            self.assertGreaterEqual(cmp_spy.call_count, 1)
        c.end("req-1")

        office = self.enterContext(exclusive(self.home))
        office.issue("editor")
        svc = srv.Service(office)
        login = launch.LocalLogin(svc, office, roles=("editor",))
        nonce = login.ticket("editor")
        with mock.patch.object(launch.secrets, "compare_digest", wraps=launch.secrets.compare_digest) as cmp_spy:
            with self.assertRaises(Denied):
                login.request("wrong", {"op": "redeem"})
            redeemed = login.request(nonce, {"op": "redeem"})
            self.assertEqual(redeemed["token"], login.tokens["editor"])
            login.authorize_upload(redeemed["token"])
            with self.assertRaises(Denied):
                login.authorize_upload("bad-token")
            self.assertGreaterEqual(cmp_spy.call_count, 3)

    def test_st_m3_join_unknown_user_and_move_conflicting_place_permissions(self):
        office = self.enterContext(exclusive(self.home))
        project = station(office.store)
        db = office.db
        office.issue("admin")
        office.issue("alice")
        office.grant(project.id, "admin", "editor")
        with db:
            db.execute("INSERT INTO capacities VALUES('admin','Administrator')")
        catalogue.admin(db, "admin", dict(op="team", title="Designers"), office)
        team_id = db.execute("SELECT id FROM teams WHERE title='Designers'").fetchone()[0]

        # ST-M3a: joining a nonexistent user raises ValueError, not IntegrityError.
        with self.assertRaises(ValueError):
            catalogue.admin(db, "admin", dict(op="join", team=team_id, name="ghost"), office)
        # Valid user still joins cleanly.
        catalogue.admin(db, "admin", dict(op="join", team=team_id, name="alice"), office)
        self.assertEqual(db.execute("SELECT name FROM members WHERE team=?", (team_id,)).fetchall(), [("alice",)])

        # ST-M3b: move with conflicting destination place_permissions succeeds without IntegrityError.
        src_folder = catalogue.catalogue(office, "admin", {project.id}, "Administrator",
                                         dict(op="folder", folder="public", title="Src"))["id"]
        dst_folder = catalogue.catalogue(office, "admin", {project.id}, "Administrator",
                                         dict(op="folder", folder="public", title="Dst"))["id"]
        catalogue.catalogue(office, "admin", {project.id}, "Administrator",
                            dict(op="link", folder=src_folder, project=project.id))
        with db:
            db.execute("INSERT INTO place_permissions VALUES(?,?,?,?,?,?,?)",
                       (src_folder, project.id, "alice", "browse", "deny", "admin", "t1"))
            db.execute("INSERT INTO place_permissions VALUES(?,?,?,?,?,?,?)",
                       (dst_folder, project.id, "alice", "browse", "allow", "admin", "t0"))
            db.execute("INSERT INTO place_permissions VALUES(?,?,?,?,?,?,?)",
                       (dst_folder, project.id, "admin", "browse", "allow", "admin", "t0"))
        catalogue.catalogue(office, "admin", {project.id}, "Administrator",
                            dict(op="move", folder=dst_folder, source=src_folder, project=project.id))
        moved = db.execute(
            "SELECT decision FROM place_permissions WHERE folder=? AND project=? AND subject='alice' AND capability='browse'",
            (dst_folder, project.id),
        ).fetchone()
        self.assertEqual(moved, ("deny",))

    def test_st_m4_xlsx_cr_escape_preserves_double_escaped_tokens(self):
        from tests.fixtures.demo_package import sample

        data = sample()
        # Inject literal double-escaped token and real CR in a text cell.
        data["Classes"][0]["definition"] = "a\rb _x000D_ _x005F_x000D_ _x005F_x005F_x000D_"
        out = self.home / "cr_escape"
        files.write_xlsx(data, out, lambda n, name: None)
        with zipfile.ZipFile(out) as zf:
            xml = zf.read("xl/sharedStrings.xml")
        self.assertIn(b"a&#13;b", xml)
        self.assertIn(b"_x005F_x000D_", xml)
        self.assertIn(b"_x005F_x005F_x000D_", xml)
        self.assertNotIn(b"_x005F_&#13;", xml)
        self.assertNotIn(b"_x005F_x005F_&#13;", xml)


if __name__ == "__main__":
    unittest.main()
