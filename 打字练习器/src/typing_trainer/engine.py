"""纯 Python 的输入训练规则引擎。

界面只负责把真实时间传给 advance()，并用 active_time 绘制；全部时间边界都在
这里按有效运行时间计算。这样暂停、保存恢复和单元测试都不依赖界面定时器。
"""
from __future__ import annotations

import math
import unicodedata
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any

from .models import (
    ActiveEvent,
    InputEvent,
    OvertimeState,
    PartState,
    RouteSpec,
    Sample,
    SessionReport,
    StageReport,
    StageSpec,
    StageState,
)

EPS = 1e-7
STAGE_SECONDS = 1200.0
MAX_CHANCES = 270
# 中文输入法在中文标点状态下常提交这些字符；只在目标本身是半角代码符号时等价。
_IME_ASCII_FALLBACKS = {
    "。": ".",
    "、": ",",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "—": "-",
    "–": "-",
}


def _normalize_input_char(ch: str, target: str | None) -> str:
    """把输入法误留在全角/中文标点状态下的单字符还原为等价半角字符。

    真实中文内容（目标字符本身不是 ASCII）不做替换；目标为 ASCII 时，
    NFKC 可还原全角字母、数字、空格以及全角括号、引号、逗号等符号。
    """
    if target is None or ch == target:
        return ch
    normalized = unicodedata.normalize("NFKC", ch)
    candidate = _IME_ASCII_FALLBACKS.get(ch, normalized)
    if len(candidate) != 1:
        return ch
    if candidate == target:
        return candidate
    if target.isascii() and candidate.isascii() and candidate.isprintable():
        return candidate
    return ch


class TypingEngine:
    def __init__(
        self,
        *,
        mode: str,
        language: str,
        title: str,
        route_name: str,
        stages: list[StageState],
        reserves: dict[str, str] | None = None,
        session_id: str | None = None,
        started_at: str | None = None,
        initial_chances: int = MAX_CHANCES,
    ) -> None:
        if mode not in ("training", "test"):
            raise ValueError("mode")
        self.mode = mode
        self.language = language
        self.title = title
        self.route_name = route_name
        self.stages = stages
        self.reserves = reserves or {}
        self.session_id = session_id or uuid.uuid4().hex
        self.started_at = started_at or datetime.now().astimezone().isoformat(timespec="seconds")
        self.stage_index = 0
        self.active_part = 0
        self.active_time = 0.0
        self.chances = initial_chances if mode == "test" else 0
        self.events: list[InputEvent] = []
        self.events_done: list[str] = []
        self.triggered_log: list[dict[str, Any]] = []
        self.event_active: ActiveEvent | None = None
        self.ov: OvertimeState | None = None
        self.overtime_used = 0.0
        self.finished = False
        self.result: str | None = None
        self.failure_reason = ""
        # 以下三个字段只属于当前进程，不写入存档。
        self.last_real: float | None = None
        self.paused = False
        self._history_recorded = False

    # ------------------------------------------------------------------ 构造
    @classmethod
    def for_sample(cls, sample: Sample, *, session_id: str | None = None) -> "TypingEngine":
        part = PartState(label="CODE", slot=sample.slot, text=sample.text, grace=1e12)
        stage = StageState(name="训练", parts=[part], started_at=0.0)
        return cls(
            mode="training", language=sample.language, title=sample.title,
            route_name="自由训练", stages=[stage], session_id=session_id,
        )

    @classmethod
    def for_route(
        cls,
        route: RouteSpec,
        language: str,
        pick,
        *,
        session_id: str | None = None,
    ) -> "TypingEngine":
        stages: list[StageState] = []
        reserves: dict[str, str] = {}
        for spec in route.stages:
            parts: list[PartState] = []
            for ps in spec.parts:
                sample = pick(language, ps.slot)
                if sample is None:
                    raise ValueError(f"缺少示例：{language} / {ps.slot}")
                parts.append(PartState(label=ps.label, slot=ps.slot, text=sample.text))
            if spec.event in ("event2", "event3"):
                slot = spec.replacement_slot or ("D2" if spec.event == "event2" else "D3")
                sample = pick(language, slot)
                if sample is None:
                    raise ValueError(f"缺少替换示例：{language} / {slot}")
                reserves[spec.event] = sample.text
            stages.append(StageState(
                name=spec.name, parts=parts, event=spec.event,
                replacement_slot=spec.replacement_slot,
            ))
        return cls(
            mode="test", language=language, title=route.name, route_name=route.name,
            stages=stages, reserves=reserves, session_id=session_id,
        )

    # ------------------------------------------------------------------ 时间
    def resume(self, now_real: float) -> None:
        if self.finished:
            return
        self.paused = False
        self.last_real = now_real

    def pause(self, now_real: float) -> None:
        if self.finished:
            return
        self.advance(now_real)
        self.paused = True
        self.last_real = None

    def advance(self, now_real: float) -> None:
        if self.finished or self.paused:
            return
        if self.last_real is None:
            self.last_real = now_real
            return
        dt = max(0.0, now_real - self.last_real)
        self.last_real = now_real
        if dt > 0:
            self._advance_active(dt)

    def _next_boundary(self, target: float) -> float:
        now = self.active_time
        nxt = target
        if self.mode == "test":
            stage = self.current_stage
            if self.ov is None:
                deadline = stage.started_at + STAGE_SECONDS
                if deadline > now + EPS:
                    nxt = min(nxt, deadline)
                for threshold in (300.0, 900.0):
                    point = stage.started_at + threshold
                    if point > now + EPS:
                        nxt = min(nxt, point)
            else:
                rate = max(self.ov.rate, 0.01)
                zero_at = now + max(0.0, self.ov.remaining) / rate
                if zero_at > now + EPS:
                    nxt = min(nxt, zero_at)
                if self.ov.phase in ("first", "bonus") and self.ov.next_check is not None:
                    if self.ov.next_check > now + EPS:
                        nxt = min(nxt, self.ov.next_check)
        if self.event_active is not None and self.event_active.ends_at > now + EPS:
            nxt = min(nxt, self.event_active.ends_at)
        return max(now, nxt)

    def _advance_active(self, dt: float) -> None:
        target = self.active_time + dt
        for _ in range(10000):
            if self.finished:
                break
            nxt = self._next_boundary(target)
            step = max(0.0, nxt - self.active_time)
            if self.ov is not None and step > 0:
                self.ov.remaining = max(0.0, self.ov.remaining - step * self.ov.rate)
                self.overtime_used += step
            self.active_time = nxt
            self._apply_decay()
            self._process_due()
            if self.finished or self.active_time >= target - EPS:
                break

    def _process_due(self) -> None:
        now = self.active_time
        # 1. 事件动画结束
        if self.event_active is not None and now + EPS >= self.event_active.ends_at:
            self._finish_event(self.event_active.kind)
            if self.finished:
                return
        # 2. 加时倒计时归零
        if self.ov is not None and self.ov.remaining <= EPS:
            self._expire_overtime()
            if self.finished:
                return
        # 3. 普通阶段计时耗尽
        if (self.mode == "test" and self.ov is None
                and now + EPS >= self.current_stage.started_at + STAGE_SECONDS):
            self._gate_or_fail("阶段 20 分钟计时耗尽，且未达到加时门槛")
            if self.finished:
                return
        # 4. 加时每秒检查上一秒的正确字符数，决定下一秒流速和颜色
        if (self.ov is not None and self.ov.phase in ("first", "bonus")
                and self.ov.next_check is not None and now + EPS >= self.ov.next_check):
            end = self.ov.next_check
            start = end - 1.0
            count = sum(
                1 for ev in self.events
                if ev.correct and start - EPS <= ev.time < end - EPS
            )
            if count >= 2:
                self.ov.rate = 0.5
                self.ov.color = "yellow"
            else:
                self.ov.rate = 1.0
                self.ov.color = "white"
            self.ov.next_check = end + 1.0
        # 5. 由普通倒计时经过阈值而产生的事件
        self._check_timed_events()

    # ------------------------------------------------------------------ 属性
    @property
    def current_stage(self) -> StageState:
        return self.stages[self.stage_index]

    @property
    def current_part(self) -> PartState:
        return self.current_stage.parts[self.active_part]

    def total_parts(self) -> int:
        return sum(len(st.parts) for st in self.stages)

    # ------------------------------------------------------------------ 统计
    @staticmethod
    def _counts(events: list[InputEvent]) -> tuple[int, int]:
        correct = sum(1 for ev in events if ev.correct)
        return correct, len(events) - correct

    @staticmethod
    def _accuracy(correct: int, wrong: int) -> float:
        total = correct + wrong
        return correct / total if total else 0.0

    def overall_stats(self) -> tuple[int, int, float]:
        c, w = self._counts(self.events)
        return c, w, self._accuracy(c, w)

    def window_stats(self, seconds: float = 30.0) -> tuple[int, int, float]:
        start = self.active_time - seconds
        subset = [ev for ev in self.events if ev.time >= start - EPS]
        c, w = self._counts(subset)
        return c, w, self._accuracy(c, w)

    def stage_stats(self, stage_index: int) -> tuple[int, int, float]:
        subset = [ev for ev in self.events if ev.stage == stage_index]
        c, w = self._counts(subset)
        return c, w, self._accuracy(c, w)

    def part_progress(self, part_index: int | None = None) -> float:
        part = self.current_part if part_index is None else self.current_stage.parts[part_index]
        n = len(part.text)
        if n == 0 or part.auto_passed:
            return 1.0
        if part.decaying and part.full_since is not None:
            elapsed = max(0.0, self.active_time - part.full_since - part.grace)
            return max(0.0, n - 0.002 * n * elapsed) / n
        return part.committed / n

    def remaining_stage_seconds(self) -> float:
        if self.mode != "test":
            return 0.0
        if self.ov is not None:
            return max(0.0, self.ov.remaining)
        return max(0.0, self.current_stage.started_at + STAGE_SECONDS - self.active_time)

    def countdown_state(self) -> tuple[float, str, str]:
        """返回 (秒, 颜色, 标签)。颜色是 white/yellow/red。"""
        if self.mode != "test":
            return 0.0, "white", ""
        if self.ov is None:
            return self.remaining_stage_seconds(), "white", "阶段倒计时"
        if self.ov.phase == "second":
            return self.ov.remaining, "red", "二段加时 · 1×"
        if self.ov.phase == "bonus":
            if self.ov.color == "yellow":
                return self.ov.remaining, "yellow", "事件2 奖励 · 0.5×"
            return self.ov.remaining, "yellow" if False else "white", "事件2 奖励 · 1×"
        if self.ov.color == "yellow":
            return self.ov.remaining, "yellow", "加时 · 黄色 0.5×"
        return self.ov.remaining, "white", "加时 · 白色 1×"

    # ------------------------------------------------------------------ 衰减与切换
    def _apply_decay(self) -> None:
        stage = self.current_stage
        if self.mode != "test" or len(stage.parts) < 2 or self.finished:
            return
        now = self.active_time
        for i, part in enumerate(stage.parts):
            if part.auto_passed or part.full_since is None or i == self.active_part:
                continue
            if not part.decaying:
                if now + EPS < part.full_since + part.grace:
                    continue
                part.decaying = True
            elapsed = max(0.0, now - part.full_since - part.grace)
            debt = 0.002 * len(part.text) * elapsed
            part.committed = max(0, len(part.text) - int(math.floor(debt + 1e-9)))
            if part.committed == 0:
                part.decaying = False
                part.full_since = None

    def select_part(self, index: int, now_real: float) -> None:
        if self.finished or self.mode != "test":
            return
        self.advance(now_real)
        stage = self.current_stage
        if not 0 <= index < len(stage.parts) or index == self.active_part:
            return
        target = stage.parts[index]
        if target.auto_passed:
            return
        if target.decaying:
            # 恢复输入时停止扣除，只保留已经显示出来的整数前缀。
            target.decaying = False
            target.full_since = None
        self.active_part = index

    # ------------------------------------------------------------------ 输入
    def feed_text(self, text: str, now_real: float) -> list[bool]:
        if self.finished or self.paused:
            return []
        self.advance(now_real)
        results: list[bool] = []
        for ch in text:
            if self.finished:
                break
            results.append(self._feed_char(ch))
        return results

    def _feed_char(self, ch: str) -> bool:
        now = self.active_time
        stage = self.current_stage
        part = self.current_part
        target = part.text[part.committed] if part.committed < len(part.text) else None
        ch = _normalize_input_char(ch, target)
        if target is not None and ch == target:
            part.committed += 1
            self.events.append(InputEvent(now, True, self.stage_index, part.label))
            if part.committed >= len(part.text):
                if len(stage.parts) > 1:
                    part.full_since = now
                    part.decaying = False
                self._check_stage_complete()
                return True
            self._check_events_after_input()
            return True

        # 错误输入：不推进、不插入，只留下一次错误记录。
        self.events.append(InputEvent(now, False, self.stage_index, part.label))
        if self.mode == "test":
            self.chances = max(0, self.chances - 1)
        if self.ov is not None and self.ov.phase == "second":
            c, w = self._counts(self.events[self.ov.event_start:])
            if c + w > 0 and self._accuracy(c, w) < 0.70:
                self._fail("二段加时正确率低于 70%")
                return False
        if self.mode == "test" and self.ov is None and self.chances == 0:
            self._gate_or_fail("机会耗尽，且未达到加时门槛")
        return False

    def _check_stage_complete(self) -> None:
        stage = self.current_stage
        if all(p.auto_passed or p.committed >= len(p.text) for p in stage.parts):
            self._clear_stage()

    def _clear_stage(self) -> None:
        now = self.active_time
        stage = self.current_stage
        stage.ended_at = now
        self.event_active = None
        self.ov = None
        if self.mode == "training":
            self._finish("training_complete", "")
            return
        if self.stage_index >= len(self.stages) - 1:
            self._finish("won", "")
            return
        gain = 70 if len(stage.parts) == 1 else 90
        self.chances = min(MAX_CHANCES, self.chances + gain)
        self.stage_index += 1
        self.active_part = 0
        next_stage = self.current_stage
        next_stage.started_at = now
        next_stage.ended_at = None

    def _finish(self, result: str, reason: str) -> None:
        if self.finished:
            return
        self.finished = True
        self.result = result
        self.failure_reason = reason
        self.paused = False
        self.last_real = None
        stage = self.current_stage
        if stage.ended_at is None:
            stage.ended_at = self.active_time

    def _fail(self, reason: str) -> None:
        self._finish("failed", reason)

    # ------------------------------------------------------------------ 加时
    def _gate_or_fail(self, failure_reason: str) -> None:
        if self.ov is not None or self.finished:
            return
        correct, wrong, overall = self.overall_stats()
        recent_c, recent_w, recent_acc = self.window_stats(30.0)
        if overall >= 0.60 and recent_c + recent_w >= 60 and recent_acc >= 0.75:
            self.ov = OvertimeState(
                phase="first", remaining=90.0, rate=1.0, color="white",
                phase_start=self.active_time, next_check=self.active_time + 1.0,
                event_start=len(self.events),
            )
        else:
            self._fail(failure_reason)

    def _expire_overtime(self) -> None:
        ov = self.ov
        if ov is None:
            return
        if ov.phase == "second":
            self._fail("二段加时时间耗尽，仍未完成任务")
            return
        subset = self.events[ov.event_start:]
        c, w = self._counts(subset)
        acc = self._accuracy(c, w)
        if c + w > 120 and acc >= 0.80:
            self.ov = OvertimeState(
                phase="second", remaining=30.0, rate=1.0, color="red",
                phase_start=self.active_time, next_check=None,
                event_start=len(self.events),
            )
        else:
            self._fail("第一段加时结束，输入量未超过 120 或正确率低于 80%")

    def _bonus_seconds(self) -> int:
        c, w, acc = self.overall_stats()
        cps = c / self.active_time if self.active_time > EPS else 0.0
        return int(math.floor(90.0 + acc * self.chances * cps + 0.5))

    # ------------------------------------------------------------------ 事件
    def _stage_correct_count(self) -> int:
        return sum(1 for ev in self.events if ev.correct and ev.stage == self.stage_index)

    def _check_timed_events(self) -> None:
        if self.mode != "test" or self.finished or self.ov is not None:
            return
        stage = self.current_stage
        elapsed = self.active_time - stage.started_at
        if stage.event == "event1" and "event1" not in self.events_done:
            if elapsed + EPS >= 300.0 and self._stage_correct_count() > 150:
                self._start_event("event1")
        if stage.event == "event2" and "event2" not in self.events_done:
            if elapsed + EPS >= 900.0:
                self._start_event("event2")

    def _start_event(self, kind: str) -> None:
        if kind in self.events_done or self.finished:
            return
        now = self.active_time
        stage = self.current_stage
        if kind == "event1":
            target = stage.parts[0].label
            duration = 10.0
        elif kind == "event2":
            target = stage.parts[0].label
            duration = 30.0
            total = self._bonus_seconds()
            self.ov = OvertimeState(
                phase="bonus", remaining=float(total), rate=1.0, color="white",
                phase_start=now, next_check=now + 1.0, event_start=len(self.events),
            )
        elif kind == "event3":
            target = stage.parts[0].label
            duration = 20.0
        else:
            return
        self.events_done.append(kind)
        self.triggered_log.append({
            "type": kind, "at": round(now, 3), "stage": stage.name,
        })
        self.event_active = ActiveEvent(kind, self.stage_index, target, now, now + duration)

    def _check_events_after_input(self) -> None:
        if self.mode != "test" or self.finished:
            return
        stage = self.current_stage
        elapsed = self.active_time - stage.started_at
        if (stage.event == "event1" and self.ov is None and "event1" not in self.events_done
                and elapsed + EPS >= 300.0 and self._stage_correct_count() > 150):
            self._start_event("event1")
            return
        if (stage.event == "event3" and "event3" not in self.events_done
                and self.event_active is None):
            now = self.active_time
            start = now - 20.0
            count = sum(
                1 for ev in self.events
                if ev.correct and ev.stage == self.stage_index and ev.part == "D1"
                and start - EPS <= ev.time <= now + EPS
            )
            if count >= 75:
                self._start_event("event3")

    def _finish_event(self, kind: str) -> None:
        event = self.event_active
        if event is None:
            return
        self.event_active = None
        if kind == "event1":
            stage = self.current_stage
            if stage_index_matches := (event.stage == self.stage_index):
                p = stage.parts[0]
                p.auto_passed = True
                p.committed = len(p.text)
                p.full_since = None
                p.decaying = False
                if self.active_part == 0:
                    for idx, candidate in enumerate(stage.parts):
                        if not candidate.auto_passed and candidate.committed < len(candidate.text):
                            self.active_part = idx
                            break
                self._check_stage_complete()
        elif kind == "event2":
            stage = self.current_stage
            if event.stage == self.stage_index and stage.parts:
                p = stage.parts[0]
                new_text = self.reserves.get("event2", "")
                if new_text:
                    ratio = p.committed / max(1, len(p.text))
                    keep = int(math.floor(ratio * len(new_text) + 1e-9))
                    p.text = new_text
                    p.label = "D2"
                    p.slot = stage.replacement_slot or "D2"
                    p.committed = min(keep, len(new_text) - 1)
                    p.full_since = None
                    p.decaying = False
                    p.auto_passed = False
                    p.grace = 30.0
                    self.active_part = 0
        elif kind == "event3":
            stage = self.current_stage
            if event.stage == self.stage_index and stage.parts:
                p = stage.parts[0]
                new_text = self.reserves.get("event3", "")
                if new_text:
                    p.text = new_text
                    p.label = "D3"
                    p.slot = stage.replacement_slot or "D3"
                    p.committed = 0
                    p.full_since = None
                    p.decaying = False
                    p.auto_passed = False
                    p.grace = 120.0

    # ------------------------------------------------------------------ 报告
    def build_report(self, finished_at: str | None = None) -> SessionReport:
        c, w, acc = self.overall_stats()
        used_stages: list[StageReport] = []
        for idx, stage in enumerate(self.stages[: self.stage_index + 1]):
            sc, sw, sa = self.stage_stats(idx)
            end = stage.ended_at if stage.ended_at is not None else self.active_time
            used_stages.append(StageReport(
                name=stage.name,
                cleared=(idx < self.stage_index) or self.result in ("won", "training_complete"),
                correct=sc, wrong=sw,
                seconds=max(0.0, end - stage.started_at),
                accuracy=sa,
            ))
        return SessionReport(
            session_id=self.session_id, mode=self.mode,
            result=self.result or "failed", language=self.language,
            title=self.title, route_name=self.route_name,
            started_at=self.started_at,
            finished_at=finished_at or datetime.now().astimezone().isoformat(timespec="seconds"),
            active_seconds=self.active_time, correct=c, wrong=w, accuracy=acc,
            cpm=(c / (self.active_time / 60.0)) if self.active_time > EPS else 0.0,
            chances=self.chances, overtime_seconds=self.overtime_used,
            failure_reason=self.failure_reason,
            events=[e["type"] for e in self.triggered_log],
            stages=used_stages,
        )

    # ------------------------------------------------------------------ 存档
    def snapshot_progress(self) -> float:
        total = sum(len(p.text) for st in self.stages for p in st.parts)
        if total <= 0:
            return 0.0
        done = sum(p.committed for st in self.stages for p in st.parts)
        return min(1.0, done / total)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1, "mode": self.mode, "language": self.language,
            "title": self.title, "route_name": self.route_name,
            "stages": [st.as_dict() for st in self.stages],
            "reserves": dict(self.reserves), "session_id": self.session_id,
            "started_at": self.started_at, "stage_index": self.stage_index,
            "active_part": self.active_part, "active_time": self.active_time,
            "chances": self.chances,
            "events": [ev.as_dict() for ev in self.events],
            "events_done": list(self.events_done),
            "triggered_log": list(self.triggered_log),
            "event_active": self.event_active.as_dict() if self.event_active else None,
            "ov": self.ov.as_dict() if self.ov else None,
            "overtime_used": self.overtime_used, "finished": self.finished,
            "result": self.result, "failure_reason": self.failure_reason,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TypingEngine":
        engine = cls.__new__(cls)
        engine.mode = data["mode"]
        engine.language = data["language"]
        engine.title = data["title"]
        engine.route_name = data.get("route_name", "")
        engine.stages = [StageState.from_dict(st) for st in data["stages"]]
        engine.reserves = dict(data.get("reserves", {}))
        engine.session_id = data.get("session_id", uuid.uuid4().hex)
        engine.started_at = data.get("started_at", datetime.now().astimezone().isoformat(timespec="seconds"))
        engine.stage_index = int(data.get("stage_index", 0))
        engine.active_part = int(data.get("active_part", 0))
        engine.active_time = float(data.get("active_time", 0.0))
        engine.chances = int(data.get("chances", MAX_CHANCES))
        engine.events = [InputEvent.from_dict(x) for x in data.get("events", [])]
        engine.events_done = list(data.get("events_done", []))
        engine.triggered_log = list(data.get("triggered_log", []))
        engine.event_active = ActiveEvent.from_dict(data["event_active"]) if data.get("event_active") else None
        engine.ov = OvertimeState.from_dict(data["ov"]) if data.get("ov") else None
        engine.overtime_used = float(data.get("overtime_used", 0.0))
        engine.finished = bool(data.get("finished", False))
        engine.result = data.get("result")
        engine.failure_reason = data.get("failure_reason", "")
        engine.last_real = None
        engine.paused = True
        engine._history_recorded = False
        return engine
