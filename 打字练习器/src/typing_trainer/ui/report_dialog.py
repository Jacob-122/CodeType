"""完整报告弹窗。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from ..models import SessionReport
from . import theme as T
from .theme import style_button


EVENT_NAMES = {
    "event1": "事件1 · C1 自动过关",
    "event2": "事件2 · D1 替换为 D2",
    "event3": "事件3 · D1 替换为 D3",
}


class ReportDialog(QDialog):
    def __init__(self, report: SessionReport, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.report = report
        self.setWindowTitle("训练报告")
        self.setModal(True)
        self.resize(780, 760)
        self.setMinimumSize(680, 620)
        self.setStyleSheet(f"QDialog {{ background: {T.BG}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 22)
        root.setSpacing(14)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        v = QVBoxLayout(content)
        v.setContentsMargins(4, 4, 10, 8)
        v.setSpacing(14)
        result_color = {
            "won": T.GREEN, "failed": T.RED, "training_complete": T.ACCENT,
        }.get(report.result, T.TEXT)
        badge = QLabel(f"{report.mode_label}报告")
        badge.setStyleSheet(f"color: {result_color}; font-weight: 700;")
        v.addWidget(badge)
        title = QLabel(report.result_label)
        title.setFont(T.ui_font(31, 800))
        title.setStyleSheet(f"color: {result_color};")
        v.addWidget(title)
        display_title = report.title
        prefix = f"{report.language} · "
        if display_title.startswith(prefix):
            display_title = display_title[len(prefix):]
        subtitle = QLabel(f"{report.language}  ·  {display_title}")
        subtitle.setFont(T.ui_font(15, 700))
        subtitle.setWordWrap(True)
        v.addWidget(subtitle)
        date = QLabel(report.finished_at.replace("T", " ")[:19])
        date.setObjectName("Muted")
        v.addWidget(date)

        metrics = QFrame()
        metrics.setObjectName("Card")
        grid = QGridLayout(metrics)
        grid.setContentsMargins(18, 16, 18, 16)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        items = [
            ("正确率", f"{report.accuracy * 100:.1f}%"),
            ("平均速度", f"{report.cpm:.1f} 字符/分"),
            ("有效用时", _fmt_duration(report.active_seconds)),
            ("正确字符", str(report.correct)),
            ("错误次数", str(report.wrong)),
            ("剩余机会", str(report.chances) if report.mode == "test" else "—"),
            ("加时用时", _fmt_duration(report.overtime_seconds)),
            ("路线", report.route_name),
        ]
        for idx, (cap, value) in enumerate(items):
            r, c = divmod(idx, 4)
            block = QWidget()
            bv = QVBoxLayout(block)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(3)
            cv = QLabel(cap)
            cv.setObjectName("Muted")
            cv.setStyleSheet(f"color: {T.MUTED}; font-size: 12px;")
            val = QLabel(value)
            val.setStyleSheet(f"color: {T.TEXT}; font-size: 16px; font-weight: 750;")
            val.setWordWrap(True)
            bv.addWidget(cv)
            bv.addWidget(val)
            grid.addWidget(block, r, c)
        v.addWidget(metrics)

        heading = QLabel("阶段明细")
        heading.setFont(T.ui_font(15, 750))
        v.addWidget(heading)
        for st in report.stages:
            row = QFrame()
            row.setObjectName("Card")
            h = QHBoxLayout(row)
            h.setContentsMargins(14, 10, 14, 10)
            name = QLabel(st.name)
            name.setFont(T.mono_font(12, 700))
            name.setMinimumWidth(120)
            status = QLabel("已过关" if st.cleared else "未完成")
            status.setStyleSheet(f"color: {T.GREEN if st.cleared else T.RED}; font-weight: 700;")
            detail = QLabel(
                f"用时 {_fmt_duration(st.seconds)}   ·   正确 {st.correct}   ·   "
                f"错误 {st.wrong}   ·   正确率 {st.accuracy * 100:.1f}%"
            )
            detail.setObjectName("Muted")
            h.addWidget(name)
            h.addWidget(status)
            h.addStretch(1)
            h.addWidget(detail)
            v.addWidget(row)

        events = QLabel(
            "触发事件：" + ("、".join(EVENT_NAMES.get(x, x) for x in report.events) if report.events else "无")
        )
        events.setWordWrap(True)
        events.setStyleSheet(f"color: #B9C7DA; padding: 6px 2px;")
        v.addWidget(events)
        note = QLabel("报告与统计数据已保存到历史记录。")
        note.setObjectName("Faint")
        v.addWidget(note)
        v.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)
        close_btn = QPushButton("返回主页")
        style_button(close_btn, "blue-pill")
        close_btn.setMinimumHeight(42)
        close_btn.setMinimumWidth(160)
        close_btn.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)


def _fmt_duration(seconds: float) -> str:
    seconds = max(0.0, seconds)
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:04.1f}" if m else f"{s:.1f} 秒"
