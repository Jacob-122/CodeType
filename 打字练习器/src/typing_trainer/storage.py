"""SQLite 持久层：报告、训练/测试存档、自建示例与自定义路线。"""
from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import PartSpec, RouteSpec, Sample, SessionReport, StageSpec


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def default_db_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "typing.db"


@dataclass
class SavedRow:
    id: str
    mode: str
    language: str
    title: str
    updated_at: str
    progress: float
    payload: dict[str, Any]


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        return con

    def _init(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    language TEXT NOT NULL,
                    title TEXT NOT NULL,
                    result TEXT NOT NULL,
                    accuracy REAL NOT NULL,
                    active_seconds REAL NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS saved_sessions (
                    id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    language TEXT NOT NULL,
                    title TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    progress REAL NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS custom_samples (
                    id TEXT PRIMARY KEY,
                    language TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    title TEXT NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS custom_routes (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    # ------------------------------------------------------------------ 设置
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._connect() as con:
            row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )

    # ------------------------------------------------------------------ 报告
    def save_report(self, report: SessionReport) -> None:
        data = report.as_dict()
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO reports"
                "(id,created_at,mode,language,title,result,accuracy,active_seconds,payload) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (report.session_id, report.finished_at, report.mode, report.language,
                 report.title, report.result, report.accuracy, report.active_seconds,
                 json.dumps(data, ensure_ascii=False)),
            )

    def list_reports(self, limit: int = 200) -> list[SessionReport]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT payload FROM reports ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        result: list[SessionReport] = []
        for row in rows:
            try:
                result.append(SessionReport.from_dict(json.loads(row["payload"])))
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue
        return result

    def delete_report(self, report_id: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM reports WHERE id=?", (report_id,))

    # ------------------------------------------------------------------ 存档
    def save_snapshot(self, payload: dict[str, Any], progress: float) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO saved_sessions"
                "(id,mode,language,title,updated_at,progress,payload) VALUES(?,?,?,?,?,?,?)",
                (payload["session_id"], payload["mode"], payload["language"],
                 payload["title"], now_iso(), float(progress),
                 json.dumps(payload, ensure_ascii=False)),
            )

    def list_saved(self, mode: str | None = None) -> list[SavedRow]:
        sql = "SELECT * FROM saved_sessions"
        args: tuple[Any, ...] = ()
        if mode:
            sql += " WHERE mode=?"
            args = (mode,)
        sql += " ORDER BY updated_at DESC"
        with self._connect() as con:
            rows = con.execute(sql, args).fetchall()
        result: list[SavedRow] = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
            except json.JSONDecodeError:
                continue
            result.append(SavedRow(
                id=row["id"], mode=row["mode"], language=row["language"],
                title=row["title"], updated_at=row["updated_at"],
                progress=float(row["progress"]), payload=payload,
            ))
        return result

    def delete_saved(self, session_id: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM saved_sessions WHERE id=?", (session_id,))

    # ------------------------------------------------------------------ 自建示例
    def list_custom_samples(self) -> list[Sample]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT id,language,slot,title,text FROM custom_samples ORDER BY created_at"
            ).fetchall()
        return [
            Sample(id=r["id"], title=r["title"], language=r["language"],
                   slot=r["slot"], text=r["text"], builtin=False)
            for r in rows
        ]

    def save_custom_sample(
        self, *, sample_id: str | None, language: str, slot: str, title: str, text: str
    ) -> Sample:
        if not title.strip() or not text.strip() or not slot.strip():
            raise ValueError("标题、槽位和源码不能为空")
        normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        sample_id = sample_id or f"custom:{uuid.uuid4().hex}"
        stamp = now_iso()
        with self._connect() as con:
            old = con.execute("SELECT created_at FROM custom_samples WHERE id=?", (sample_id,)).fetchone()
            con.execute(
                "INSERT INTO custom_samples(id,language,slot,title,text,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "language=excluded.language, slot=excluded.slot, title=excluded.title, "
                "text=excluded.text, updated_at=excluded.updated_at",
                (sample_id, language, slot, title.strip(), normalized,
                 old["created_at"] if old else stamp, stamp),
            )
        return Sample(sample_id, title.strip(), language, slot, normalized, False)

    def delete_custom_sample(self, sample_id: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM custom_samples WHERE id=?", (sample_id,))

    # ------------------------------------------------------------------ 自定义路线
    def save_custom_route(
        self, *, route_id: str | None, name: str, stages: list[dict[str, Any]]
    ) -> RouteSpec:
        if not name.strip():
            raise ValueError("路线名称不能为空")
        if not stages:
            raise ValueError("至少需要一个阶段")
        route_id = route_id or f"custom-{uuid.uuid4().hex[:10]}"
        stamp = now_iso()
        payload = json.dumps(stages, ensure_ascii=False)
        with self._connect() as con:
            old = con.execute("SELECT created_at FROM custom_routes WHERE id=?", (route_id,)).fetchone()
            con.execute(
                "INSERT INTO custom_routes(id,name,payload,created_at,updated_at) "
                "VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, "
                "payload=excluded.payload, updated_at=excluded.updated_at",
                (route_id, name.strip(), payload, old["created_at"] if old else stamp, stamp),
            )
        return self._route_from_payload(route_id, name.strip(), stages)

    @staticmethod
    def _route_from_payload(route_id: str, name: str, stages: list[dict[str, Any]]) -> RouteSpec:
        specs: list[StageSpec] = []
        for raw in stages:
            parts = tuple(PartSpec(str(p["label"]), str(p["slot"])) for p in raw["parts"])
            specs.append(StageSpec(str(raw["name"]), parts, raw.get("event"),
                                   raw.get("replacement_slot")))
        return RouteSpec(route_id, name, "自定义路线", tuple(specs), False)

    def list_custom_routes(self) -> list[RouteSpec]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT id,name,payload FROM custom_routes ORDER BY created_at"
            ).fetchall()
        result: list[RouteSpec] = []
        for row in rows:
            try:
                stages = json.loads(row["payload"])
                result.append(self._route_from_payload(row["id"], row["name"], stages))
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                continue
        return result

    def delete_custom_route(self, route_id: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM custom_routes WHERE id=?", (route_id,))

    @staticmethod
    def route_to_payload(route: RouteSpec) -> list[dict[str, Any]]:
        return [
            {
                "name": stage.name,
                "parts": [{"label": p.label, "slot": p.slot} for p in stage.parts],
                "event": stage.event,
                "replacement_slot": stage.replacement_slot,
            }
            for stage in route.stages
        ]
