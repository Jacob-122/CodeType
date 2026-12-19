from __future__ import annotations

import math

import pytest

from typing_trainer.engine import TypingEngine
from typing_trainer.models import OvertimeState, PartState, RouteSpec, Sample, StageSpec, StageState


def make_engine(
    stages: list[tuple[str, tuple[tuple[str, str], ...], str | None]],
    *,
    mode: str = "test",
    reserves: dict[str, str] | None = None,
    chances: int = 270,
) -> TypingEngine:
    states = []
    for name, parts, event in stages:
        states.append(StageState(
            name=name,
            parts=[PartState(label=label, slot=label, text=text) for label, text in parts],
            event=event,
        ))
    engine = TypingEngine(
        mode=mode, language="Python", title="测试", route_name="测试路线",
        stages=states, reserves=reserves, initial_chances=chances,
    )
    engine.resume(0.0)
    return engine


def test_training_wrong_then_complete() -> None:
    engine = make_engine([("训练", (("CODE", "abc"),), None)], mode="training")
    assert engine.feed_text("ax", 0.0) == [True, False]
    assert engine.current_part.committed == 1
    assert engine.chances == 0
    assert engine.feed_text("bc", 0.0) == [True, True]
    assert engine.finished and engine.result == "training_complete"
    report = engine.build_report()
    assert report.correct == 3 and report.wrong == 1
    assert report.accuracy == pytest.approx(0.75)


def test_gate_at_zero_uses_overall_and_recent_window() -> None:
    engine = make_engine([("A", (("A", "a" * 100),), None)], chances=2)
    engine.feed_text("a" * 60, 0.0)
    engine.feed_text("xx", 0.0)
    assert not engine.finished
    assert engine.ov is not None and engine.ov.phase == "first"
    assert engine.ov.remaining == pytest.approx(90.0)
    assert engine.chances == 0


def test_gate_fails_when_recent_activity_is_old() -> None:
    engine = make_engine([("A", (("A", "a" * 100),), None)], chances=1)
    engine.feed_text("a" * 60, 0.0)
    engine.advance(31.0)
    engine.feed_text("x", 31.0)
    assert engine.finished and engine.result == "failed"
    assert "机会耗尽" in engine.failure_reason


def test_overtime_colour_and_rate_switch_each_second() -> None:
    engine = make_engine([("A", (("A", "a" * 150),), None)], chances=2)
    engine.feed_text("a" * 60, 0.0)
    engine.feed_text("xx", 0.0)
    engine.advance(1.0)  # 上一秒正确字符充足 -> 下一秒黄色 0.5x
    assert engine.ov is not None
    assert engine.ov.rate == 0.5 and engine.ov.color == "yellow"
    assert engine.ov.remaining == pytest.approx(89.0)
    engine.advance(2.0)  # 上一秒没有输入 -> 回到白色 1x
    assert engine.ov.rate == 1.0 and engine.ov.color == "white"
    assert engine.ov.remaining == pytest.approx(88.5)


def test_timeout_also_uses_gate() -> None:
    engine = make_engine([("A", (("A", "a" * 100),), None)], chances=270)
    engine.advance(1199.0)
    engine.feed_text("a" * 60, 1199.0)
    engine.advance(1200.0)
    assert not engine.finished
    assert engine.ov is not None
    assert engine.ov.remaining == pytest.approx(90.0)


def test_timeout_without_recent_input_fails() -> None:
    engine = make_engine([("A", (("A", "a" * 100),), None)])
    engine.feed_text("a" * 60, 0.0)
    engine.advance(1200.0)
    assert engine.finished and engine.result == "failed"
    assert "计时耗尽" in engine.failure_reason


def test_decay_grace_fraction_and_resume() -> None:
    engine = make_engine([("B", (("B1", "a" * 100), ("B2", "b" * 100)), None)])
    engine.feed_text("a" * 100, 0.0)
    engine.select_part(1, 0.0)
    engine.advance(30.0)
    assert engine.current_stage.parts[0].decaying
    assert engine.current_stage.parts[0].committed == 100
    engine.advance(35.0)  # 衰减 5 秒 = 扣 1 个字符
    assert engine.current_stage.parts[0].committed == 99
    assert engine.part_progress(0) == pytest.approx(0.99)
    engine.select_part(0, 35.0)
    assert not engine.current_stage.parts[0].decaying
    assert engine.current_part.committed == 99
    engine.advance(100.0)  # 恢复输入后停止扣除
    assert engine.current_part.committed == 99
    assert engine.feed_text("a", 100.0) == [True]
    assert engine.current_part.committed == 100


def test_decay_can_reduce_to_zero_and_recompletion_restarts_grace() -> None:
    engine = make_engine([("B", (("B1", "a" * 100), ("B2", "b" * 100)), None)])
    engine.feed_text("a" * 100, 0.0)
    engine.select_part(1, 0.0)
    engine.advance(30.0 + 500.0)
    assert engine.current_stage.parts[0].committed == 0
    assert not engine.current_stage.parts[0].decaying
    engine.select_part(0, 530.0)
    assert engine.current_part.committed == 0


def test_both_parts_clear_and_single_part_refills() -> None:
    route = [("A", (("A", "a" * 2),), None), ("B", (("B", "b" * 2),), None)]
    engine = make_engine(route, chances=100)
    engine.feed_text("aa", 0.0)
    assert engine.chances == 170 and engine.stage_index == 1
    engine.feed_text("bb", 0.0)
    assert engine.finished and engine.result == "won"
    # 最后一段直接胜利，不再结算过关补员。
    assert engine.chances == 170


def test_event1_autopasses_c1_at_ten_seconds() -> None:
    engine = make_engine([("C", (("C1", "a" * 160), ("C2", "b" * 5)), "event1")])
    engine.feed_text("a" * 160, 0.0)
    engine.advance(300.0)
    assert engine.event_active is not None and engine.event_active.kind == "event1"
    engine.advance(310.0)
    assert engine.current_stage.parts[0].auto_passed
    assert engine.active_part == 1
    engine.feed_text("bbbbb", 310.0)
    assert engine.finished and engine.result == "won"


def test_event1_needs_strictly_more_than_150_and_time_gate() -> None:
    engine = make_engine([("C", (("C1", "a" * 160), ("C2", "b" * 5)), "event1")])
    engine.feed_text("a" * 150, 0.0)
    engine.advance(300.0)
    assert engine.event_active is None
    engine.feed_text("a", 300.0)  # 第 151 个正确字符
    assert engine.event_active is not None


def test_event2_bonus_formula_swap_and_progress_carry() -> None:
    reserve = "b" * 200
    engine = make_engine([
        ("D", (("D1", "a" * 400),), "event2"),
    ], reserves={"event2": reserve})
    engine.feed_text("a" * 100, 0.0)
    engine.advance(900.0)
    assert engine.event_active is not None and engine.event_active.kind == "event2"
    assert engine.ov is not None and engine.ov.phase == "bonus"
    expected = int(math.floor(90 + 1.0 * 270 * (100 / 900.0) + 0.5))
    assert engine.ov.remaining == pytest.approx(float(expected))
    engine.feed_text("a" * 100, 900.0)
    engine.advance(930.0)
    part = engine.current_stage.parts[0]
    assert engine.event_active is None
    assert part.label == "D2" and part.text == reserve
    assert part.committed == 100  # 200/400 的进度映射到新的 200 字符
    assert engine.ov is not None and engine.ov.phase == "bonus"
    engine.feed_text("b" * 100, 930.0)
    assert engine.finished and engine.result == "won"


def test_event2_cancelled_if_original_finishes_during_blink() -> None:
    engine = make_engine([("D", (("D1", "a" * 400),), "event2")], reserves={"event2": "b" * 200})
    engine.feed_text("a" * 100, 0.0)
    engine.advance(900.0)
    assert engine.event_active is not None
    engine.feed_text("a" * 300, 900.0)
    assert engine.finished and engine.result == "won"
    assert engine.event_active is None and engine.ov is None


def test_event3_replaces_d1_with_d3_and_keeps_d2() -> None:
    reserve = "c" * 50
    engine = make_engine([
        ("D", (("D1", "a" * 200), ("D2", "b" * 10)), "event3"),
    ], reserves={"event3": reserve})
    engine.feed_text("a" * 75, 0.0)
    assert engine.event_active is not None and engine.event_active.kind == "event3"
    engine.advance(20.0)
    first, second = engine.current_stage.parts
    assert engine.event_active is None
    assert first.label == "D3" and first.text == reserve and first.committed == 0
    assert first.grace == 120.0
    assert second.label == "D2" and second.committed == 0
    engine.feed_text("c" * 50, 20.0)
    # D3 先完成，D2 还没完成，因此 D3 有 120 秒保存期。
    assert engine.active_part == 0 and first.committed == 50
    engine.select_part(1, 20.0)
    engine.advance(139.0)
    assert first.committed == 50
    engine.advance(145.0)  # 超过 120 秒 5 秒 -> 100*? 50 的 0.2% = 0.1 字符/秒，累计 0.5
    assert first.committed in (49, 50)
    engine.advance(1000.0)  # 足够久，进度应归零
    assert first.committed == 0
    engine.select_part(0, 1000.0)
    engine.feed_text("c" * 50, 1000.0)
    engine.select_part(1, 1000.0)
    engine.feed_text("b" * 10, 1000.0)
    assert engine.finished and engine.result == "won"


def test_second_overtime_requires_strict_gt_120_and_80_percent() -> None:
    engine = make_engine([("A", (("A", "a" * 300),), None)], chances=2)
    engine.feed_text("a" * 60, 0.0)
    engine.feed_text("xx", 0.0)
    assert engine.ov is not None
    # 直接构造第一段加时的统计样本，验证结束判定公式。
    engine.ov.event_start = len(engine.events)
    engine.ov.phase_start = 0.0
    engine.events.clear()
    engine.feed_text("a" * 120, 0.0)
    engine.ov.event_start = 0
    engine._expire_overtime()
    assert engine.finished and engine.result == "failed"


def test_second_overtime_started_and_low_accuracy_fails() -> None:
    engine = make_engine([("A", (("A", "a" * 500),), None)], chances=2)
    engine.feed_text("a" * 60, 0.0)
    engine.feed_text("xx", 0.0)
    assert engine.ov is not None
    engine.events.clear()
    engine.feed_text("a" * 121, 0.0)
    engine.ov.event_start = 0  # 让这段输入全部属于加时统计
    engine._expire_overtime()
    assert engine.ov is not None and engine.ov.phase == "second"
    assert engine.ov.remaining == 30.0 and engine.ov.color == "red"
    # 二段累计错误拉低到 70% 以下时立即失败。
    engine.feed_text("x" * 52, 1.0)
    assert engine.finished and engine.result == "failed"
    assert "70%" in engine.failure_reason


def test_pause_resume_roundtrip_preserves_state() -> None:
    engine = make_engine([("A", (("A", "a" * 10),), None)])
    engine.feed_text("aaa", 0.0)
    engine.pause(2.5)
    data = engine.to_dict()
    restored = TypingEngine.from_dict(data)
    restored.resume(100.0)
    restored.advance(101.0)
    assert restored.current_part.committed == 3
    assert restored.active_time == pytest.approx(3.5)
    assert restored.feed_text("a" * 7, 101.0) == [True] * 7
    assert restored.finished and restored.result == "won"


def test_builtin_route_sample_lookup_and_report_fields() -> None:
    from typing_trainer.content import ContentBook, builtin_routes, builtin_samples

    book = ContentBook(builtin_samples(), builtin_routes(), [])
    route = builtin_routes()[2]
    picked = book.route_samples(route, "Python")
    assert picked is not None
    engine = TypingEngine.for_route(route, "Python", book.pick)
    assert len(engine.stages) == 4
    assert engine.chances == 270
    report = engine.build_report()
    assert report.mode_label == "测试"
    assert report.stages and report.stages[0].name == "A"
