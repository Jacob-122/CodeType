from __future__ import annotations

from typing_trainer.content import ContentBook, builtin_routes, builtin_samples
from typing_trainer.engine import TypingEngine
from typing_trainer.models import PartState, StageSpec
from typing_trainer.storage import Database


def test_custom_samples_crud_and_normalization(tmp_path) -> None:
    db = Database(tmp_path / "test.db")
    sample = db.save_custom_sample(
        sample_id=None, language="Python", slot="A", title="  我的示例  ",
        text="print('hi')\r\n\r\n",
    )
    assert sample.title == "我的示例"
    assert sample.text == "print('hi')"
    assert not sample.builtin
    assert [x.id for x in db.list_custom_samples()] == [sample.id]
    updated = db.save_custom_sample(
        sample_id=sample.id, language="Go", slot="C", title="改名", text="package main\n",
    )
    assert updated.id == sample.id and updated.language == "Go" and updated.slot == "C"
    assert len(db.list_custom_samples()) == 1
    db.delete_custom_sample(sample.id)
    assert db.list_custom_samples() == []


def test_custom_route_roundtrip(tmp_path) -> None:
    db = Database(tmp_path / "test.db")
    stages = [
        {"name": "A", "parts": [{"label": "A", "slot": "A"}], "event": None},
        {"name": "C1·C2", "parts": [{"label": "C1", "slot": "C1"}, {"label": "C2", "slot": "C2"}],
         "event": "event1", "replacement_slot": None},
        {"name": "D1", "parts": [{"label": "D1", "slot": "D1"}], "event": "event2",
         "replacement_slot": "D2"},
    ]
    saved = db.save_custom_route(route_id=None, name="我的路线", stages=stages)
    assert saved.id.startswith("custom-")
    loaded = db.list_custom_routes()
    assert len(loaded) == 1
    assert loaded[0].name == "我的路线"
    assert [s.event for s in loaded[0].stages] == [None, "event1", "event2"]
    assert db.route_to_payload(loaded[0])[1]["parts"][0]["label"] == "C1"
    db.delete_custom_route(saved.id)
    assert db.list_custom_routes() == []


def test_saved_session_report_and_settings(tmp_path) -> None:
    db = Database(tmp_path / "test.db")
    route = builtin_routes()[0]
    book = ContentBook(builtin_samples(), builtin_routes(), [])
    engine = TypingEngine.for_route(route, "Python", book.pick)
    engine.resume(0.0)
    engine.feed_text(engine.current_part.text[:10], 0.0)
    db.save_snapshot(engine.to_dict(), engine.snapshot_progress())
    rows = db.list_saved("test")
    assert len(rows) == 1 and rows[0].progress > 0
    restored = TypingEngine.from_dict(rows[0].payload)
    assert restored.current_part.committed == 10
    db.delete_saved(engine.session_id)
    assert db.list_saved() == []
    report = engine.build_report("2026-01-01T00:00:00+08:00")
    db.save_report(report)
    reports = db.list_reports()
    assert len(reports) == 1 and reports[0].session_id == report.session_id
    assert reports[0].language == "Python"
    db.set_setting("last_language", "Java")
    assert db.get_setting("last_language") == "Java"
    db.delete_report(report.session_id)
    assert db.list_reports() == []
