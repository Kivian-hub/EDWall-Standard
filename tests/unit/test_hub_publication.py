"""Hub consumes one immutable Standard package per published revision."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

from src.server import service


def test_rules_and_workbook_use_one_snapshot(monkeypatch):
    office = SimpleNamespace(db=None, store=Mock())
    worker = SimpleNamespace(office=office, lock=nullcontext())
    peer = Mock(config={"standard": "Project"})
    peer.queued_revision.return_value = None
    rows = {
        "Manifest": [{"package_id": "P"}], "Attributes": [], "Classes": [],
        "Requirements": [{"state": "required", "class_id": "C", "attribute_id": "A", "stage_id": "S"}],
        "ClassRules": [{"expression": "skip", "limitation": True}],
    }
    assemble = Mock(return_value=rows)
    render = Mock(return_value=b"workbook")
    latest = SimpleNamespace(state="published", generation=2, revision="R2")
    monkeypatch.setattr(service.versions, "retired", lambda *_: False)
    monkeypatch.setattr(service, "events_for", lambda *_: [latest])
    monkeypatch.setattr("src.exchange.package.package", assemble)
    monkeypatch.setattr("src.server.download.encode", render)

    send = service.Service.hub_publication(worker, peer)
    send()
    send()
    assemble.assert_called_once()
    render.assert_called_once_with(office, rows, "XLSX")
    peer.queue.assert_called_once()
    rules = peer.queue.call_args.args[0]["rules"]
    assert rules == worker.link_rules["rules"]
    assert rules["required"][0]["name"] == "A"
    assert rules["masks"] == []
