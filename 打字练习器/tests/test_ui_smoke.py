from __future__ import annotations

from PySide6.QtCore import Qt

from typing_trainer.content import ContentBook, builtin_routes, builtin_samples
from typing_trainer.engine import TypingEngine
from typing_trainer.models import PartState, Sample, StageState
from typing_trainer.ui.report_dialog import ReportDialog
from typing_trainer.ui.settings_dialog import SettingsDialog
from typing_trainer.ui.typing_window import TypingWindow


def _small_engine(text: str = "abc", mode: str = "training") -> tuple[TypingEngine, Sample]:
    sample = Sample("test:abc", "短示例", "Python", "A", text)
    engine = TypingEngine.for_sample(sample)
    engine.resume(0.0)
    return engine, sample


def test_home_builds_collapses_and_switches_language(qapp, main_window) -> None:
    home = main_window.home
    assert home.language_combo.count() >= 4
    assert len(home.route_cards) == 5
    assert home.selected_sample() is not None
    home.left.toggle()
    assert home.left.collapsed and home.left.maximumWidth() == 52
    home.left.toggle()
    assert not home.left.collapsed and home.left.body.isHidden() is False
    idx = home.language_combo.findText("Java")
    home.language_combo.setCurrentIndex(idx)
    qapp.processEvents()
    assert home.selected_route() is not None
    assert home.selected_sample().language == "Java"


def test_typing_feed_error_overlay_and_finish(qapp, main_window) -> None:
    engine, _ = _small_engine("abc")
    window = TypingWindow(main_window, engine)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(1280, 800)
    window.show()
    qapp.processEvents()
    finished: list[TypingEngine] = []
    window.session_finished.connect(finished.append)
    window._feed("x")
    qapp.processEvents()
    assert engine.overall_stats() == (0, 1, 0.0)
    assert not window.error_overlay.isHidden()
    window.error_overlay.started -= 1.0
    window.error_overlay._step()
    assert window.error_overlay.isHidden()
    window._feed("abc")
    assert engine.finished and engine.result == "training_complete"
    assert finished == [engine]
    window.close()


def test_pause_save_snapshot_and_restore(qapp, main_window) -> None:
    engine, _ = _small_engine("abcdef")
    window = TypingWindow(main_window, engine)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(1280, 800)
    window.show()
    qapp.processEvents()
    window._feed("ab")
    window._pause()
    qapp.processEvents()
    assert engine.paused and window.pause_overlay.isVisible()
    window._save_snapshot()
    rows = main_window.db.list_saved("training")
    assert len(rows) == 1
    restored = TypingEngine.from_dict(rows[0].payload)
    assert restored.current_part.committed == 2
    restored.resume(0.0)
    restored.feed_text("cdef", 0.0)
    assert restored.finished
    window.pause_overlay.hide()
    window.close()


def test_resume_button_repaints_with_progress(qapp, main_window) -> None:
    from typing_trainer.ui.home import ResumeButton

    button = ResumeButton("training", "Python · 示例标题很长很长很长很长", 0.375)
    button.resize(360, 76)
    pixmap = button.grab()
    assert not pixmap.isNull()
    assert button.progress == 0.375


def test_report_and_settings_dialogs_construct(qapp, main_window) -> None:
    engine, _ = _small_engine("ab")
    engine.feed_text("ab", 0.0)
    report = engine.build_report("2026-01-01T12:00:00+08:00")
    main_window.db.save_report(report)
    report_dialog = ReportDialog(report, main_window)
    assert report_dialog.report.result == "training_complete"
    report_dialog.close()
    settings = SettingsDialog(main_window, main_window)
    assert settings.tabs.count() == 3
    assert settings.history_list.count() == 1
    settings._new_sample()
    settings.sample_title.setText("我的 Python")
    settings.sample_language.setCurrentText("Python")
    settings.sample_slot.setCurrentText("A")
    settings.sample_text.setPlainText("print('hello')")
    settings._save_sample()
    assert len(main_window.db.list_custom_samples()) == 1
    settings._new_route()
    settings.route_name.setText("单段路线")
    settings._save_route()
    assert len(main_window.db.list_custom_routes()) == 1
    settings.close()


def test_hud_paints_event_animations(qapp, main_window) -> None:
    # 事件1
    e1 = TypingEngine(
        mode="test", language="Python", title="事件1", route_name="测试",
        stages=[StageState("C", [PartState("C1", "C1", "a" * 160), PartState("C2", "C2", "bbbb")],
                           event="event1")],
    )
    e1.resume(0.0)
    e1.feed_text("a" * 160, 0.0)
    e1.advance(301.0)
    # 事件2
    e2 = TypingEngine(
        mode="test", language="JavaScript", title="事件2", route_name="测试",
        stages=[StageState("D", [PartState("D1", "D1", "a" * 400)], event="event2",
                           replacement_slot="D2")], reserves={"event2": "b" * 200},
    )
    e2.resume(0.0)
    e2.feed_text("a" * 100, 0.0)
    e2.advance(902.0)
    # 事件3
    e3 = TypingEngine(
        mode="test", language="Java", title="事件3", route_name="测试",
        stages=[StageState("D", [PartState("D1", "D1", "a" * 200), PartState("D2", "D2", "b" * 100)],
                           event="event3", replacement_slot="D3")], reserves={"event3": "c" * 80},
    )
    e3.resume(0.0)
    e3.feed_text("a" * 75, 0.0)
    for engine in (e1, e2, e3):
        window = TypingWindow(main_window, engine)
        window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        window.resize(1360, 820)
        window.show()
        qapp.processEvents()
        window._refresh()
        app_pix = window.grab()
        assert not app_pix.isNull()
        window.close()


def test_tab_indentation_and_unicode_input(qapp, main_window) -> None:
    sample = Sample("test:indent", "缩进示例", "Python", "A", "if True:\n    x = 1\n")
    engine = TypingEngine.for_sample(sample)
    engine.resume(0.0)
    window = TypingWindow(main_window, engine)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(1200, 760)
    window.show()
    qapp.processEvents()
    window._feed("if True:\n")
    assert engine.current_part.committed == 9
    assert window._tab_payload() == "    "
    window._feed(window._tab_payload())
    assert engine.current_part.committed == 13
    window._feed("x = 1\n")
    assert engine.finished and engine.result == "training_complete"
    window.close()

    chinese = Sample("test:cn", "中文示例", "Python", "A", "你好，世界")
    engine2 = TypingEngine.for_sample(chinese)
    engine2.resume(0.0)
    window2 = TypingWindow(main_window, engine2)
    window2.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window2.resize(1200, 760)
    window2.show()
    qapp.processEvents()
    window2._feed("你好，世界")
    assert engine2.finished and engine2.overall_stats()[0] == 5
    assert not window2.grab().isNull()
    window2.close()


def test_main_controller_training_save_exit_resume_and_finish(qapp, tmp_path, monkeypatch) -> None:
    from PySide6.QtTest import QTest
    import typing_trainer.main_window as mw

    monkeypatch.setattr(mw.ReportDialog, "exec", lambda self: 0)
    main = mw.MainWindow(tmp_path / "flow.db")
    try:
        main.start_training()
        QTest.qWait(30)
        window = main.typing
        assert window is not None
        sample = main.home.selected_sample()
        window._feed(sample.text[:8])
        window._pause()
        window._save_exit()
        QTest.qWait(30)
        assert main.typing is None
        saved = main.db.list_saved("training")
        assert len(saved) == 1 and saved[0].progress > 0
        main.continue_session(saved[0].id)
        QTest.qWait(30)
        window = main.typing
        assert window is not None and window.engine.current_part.committed == 8
        window._feed(sample.text[8:])
        QTest.qWait(120)
        assert main.typing is None
        reports = main.db.list_reports()
        assert len(reports) == 1 and reports[0].result == "training_complete"
        assert main.db.list_saved("training") == []
    finally:
        if main.typing is not None:
            main.typing.close()
        main.close()


def test_main_controller_test_victory_and_report(qapp, tmp_path, monkeypatch) -> None:
    from PySide6.QtTest import QTest
    import typing_trainer.main_window as mw

    monkeypatch.setattr(mw.ReportDialog, "exec", lambda self: 0)
    main = mw.MainWindow(tmp_path / "route.db")
    try:
        # 默认选中路线②；在 t≈0 快速输入完每个部分的全部源码。
        route_card = main.home.route_cards["preset1"]
        route_card.setChecked(True)
        qapp.processEvents()
        main.start_test()
        QTest.qWait(30)
        window = main.typing
        assert window is not None and window.engine.mode == "test"
        for _ in range(3):
            stage = window.engine.current_stage
            assert len(stage.parts) == 1
            window._feed(stage.parts[0].text)
        QTest.qWait(120)
        assert main.typing is None
        reports = main.db.list_reports()
        assert len(reports) == 1 and reports[0].mode == "test" and reports[0].result == "won"
        assert len(reports[0].stages) == 3 and all(s.cleared for s in reports[0].stages)
    finally:
        if main.typing is not None:
            main.typing.close()
        main.close()
