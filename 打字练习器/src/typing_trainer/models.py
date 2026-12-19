"""跨规则、存储和界面使用的数据模型。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    language: str
    slot: str
    text: str
    builtin: bool = False

    @property
    def length(self) -> int:
        return len(self.text)


@dataclass(frozen=True)
class PartSpec:
    label: str
    slot: str


@dataclass(frozen=True)
class StageSpec:
    name: str
    parts: tuple[PartSpec, ...]
    event: str | None = None
    replacement_slot: str | None = None


@dataclass(frozen=True)
class RouteSpec:
    id: str
    name: str
    subtitle: str
    stages: tuple[StageSpec, ...]
    builtin: bool = False

    @property
    def signature(self) -> str:
        return "".join(s.name for s in self.stages)


@dataclass
class PartState:
    label: str
    slot: str
    text: str
    committed: int = 0
    full_since: float | None = None
    decaying: bool = False
    grace: float = 30.0
    auto_passed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PartState":
        return cls(**data)


@dataclass
class StageState:
    name: str
    parts: list[PartState]
    event: str | None = None
    replacement_slot: str | None = None
    started_at: float = 0.0
    ended_at: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "parts": [p.as_dict() for p in self.parts],
            "event": self.event,
            "replacement_slot": self.replacement_slot,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StageState":
        return cls(
            name=data["name"],
            parts=[PartState.from_dict(p) for p in data["parts"]],
            event=data.get("event"),
            replacement_slot=data.get("replacement_slot"),
            started_at=data.get("started_at", 0.0),
            ended_at=data.get("ended_at"),
        )


@dataclass
class OvertimeState:
    phase: str  # first / bonus / second
    remaining: float
    rate: float = 1.0
    color: str = "white"
    phase_start: float = 0.0
    next_check: float | None = None
    event_start: int = 0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OvertimeState":
        return cls(**data)


@dataclass
class InputEvent:
    time: float
    correct: bool
    stage: int
    part: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InputEvent":
        return cls(**data)


@dataclass
class ActiveEvent:
    kind: str  # event1 / event2 / event3
    stage: int
    part: str
    started_at: float
    ends_at: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActiveEvent":
        return cls(**data)


@dataclass
class StageReport:
    name: str
    cleared: bool
    correct: int
    wrong: int
    seconds: float
    accuracy: float


@dataclass
class SessionReport:
    session_id: str
    mode: str
    result: str
    language: str
    title: str
    route_name: str
    started_at: str
    finished_at: str
    active_seconds: float
    correct: int
    wrong: int
    accuracy: float
    cpm: float
    chances: int
    overtime_seconds: float
    failure_reason: str
    events: list[str]
    stages: list[StageReport] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["stages"] = [asdict(s) for s in self.stages]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionReport":
        raw = dict(data)
        raw["stages"] = [StageReport(**s) for s in raw.get("stages", [])]
        return cls(**raw)

    @property
    def result_label(self) -> str:
        return {
            "won": "胜利",
            "failed": "失败",
            "training_complete": "训练完成",
        }.get(self.result, self.result)

    @property
    def mode_label(self) -> str:
        return "测试" if self.mode == "test" else "训练"
