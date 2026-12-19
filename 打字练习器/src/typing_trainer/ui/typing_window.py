"""无边框全屏打字页、顶部 HUD、计时与事件动画。"""
from __future__ import annotations

import bisect
import math
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from ..engine import TypingEngine
from ..highlight import token_colors
from ..storage import now_iso
from . import theme as T
from .theme import style_button

if TYPE_CHECKING:
    from ..main_window import MainWindow


UNTYPED = "#617086"


def _draw_blink_mark(painter: QPainter, rect: QRectF, elapsed: float, label: str,
                     color: QColor, font: QFont) -> None:
    """字母→空→叉→空，循环出现；叉号不触及方框边界。"""
    cycle = 0.86
    phase = (elapsed % cycle) / cycle
    painter.setFont(font)
    painter.setPen(color)
    if phase < 0.24 or phase >= 0.84:
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), label)
    elif 0.36 <= phase < 0.72:
        inner = rect.adjusted(rect.width() * 0.27, rect.height() * 0.27,
                              -rect.width() * 0.27, -rect.height() * 0.27)
        pen = QPen(color, max(4.2, rect.width() * 0.075))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(inner.topLeft(), inner.bottomRight())
        painter.drawLine(inner.topRight(), inner.bottomLeft())


class ErrorOverlay(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.started = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._step)
        self.hide()

    def trigger(self) -> None:
        self.started = time.monotonic()
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.timer.start()
        self.update()

    def _step(self) -> None:
        if time.monotonic() - self.started >= 0.5:
            self.timer.stop()
            self.hide()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        elapsed = time.monotonic() - self.started
        if elapsed < 0 or elapsed >= 0.5:
            return
        fade = 1.0 - elapsed / 0.5
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        for i in range(6):
            alpha = int((50 - i * 7) * fade + 35 * fade)
            if alpha <= 0:
                continue
            pen = QPen(QColor(255, 54, 74, min(220, alpha)), 10 - i * 1.4)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(3 + i, 3 + i, -3 - i, -3 - i), 18, 18)
        p.end()


class CodeCanvas(QWidget):
    def __init__(self, engine: TypingEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setMinimumWidth(420)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._font = T.mono_font(12, 450)
        self._font.setPixelSize(22)
        self._colors: tuple[str, ...] = ()
        self._cached_text = ""
        self._line_starts: list[int] = [0]
        self._max_cols = 1
        self._scroll_line = 0
        self._prepare(force=True)

    def _prepare(self, force: bool = False) -> None:
        text = self.engine.current_part.text
        if force or text != self._cached_text:
            self._cached_text = text
            self._colors = token_colors(text, self.engine.language)
            starts = [0]
            for i, ch in enumerate(text):
                if ch == "\n":
                    starts.append(i + 1)
            self._line_starts = starts
            self._max_cols = max(1, *(len(line.expandtabs(4)) for line in text.split("\n")))

    def _adapt_font(self) -> None:
        available = max(260, self.width() - (24 + 62) - 28)
        size = int(available / (self._max_cols * 0.62))
        size = max(15, min(22, size))
        if self._font.pixelSize() != size:
            self._font.setPixelSize(size)
            self.update()

    def refresh(self) -> None:
        self._prepare()
        self._adapt_font()
        fm = self._font_metrics()
        line_height = fm.lineSpacing() + 10
        top = 30
        visible = max(1, (self.height() - top * 2) // line_height)
        committed = min(self.engine.current_part.committed, len(self._cached_text))
        current_line = bisect.bisect_right(self._line_starts, committed) - 1
        desired = max(0, current_line - max(3, visible // 2))
        total_lines = len(self._line_starts)
        desired = min(desired, max(0, total_lines - visible))
        self._scroll_line = max(0, desired)
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.refresh()

    def _font_metrics(self):
        return self.fontMetrics() if False else _FontMetricsShim(self._font)

    def paintEvent(self, event) -> None:  # noqa: N802
        self._prepare()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor("#070A0E"))
        text = self._cached_text
        font = self._font
        fm = self._font_metrics()
        line_height = fm.lineSpacing() + 10
        top = 30
        gutter_width = 62
        left = 24
        baseline_offset = fm.ascent() + 5
        visible = int((self.height() - top + line_height) // line_height + 1)
        committed = min(self.engine.current_part.committed, len(text))
        for row in range(visible):
            li = self._scroll_line + row
            if li < 0 or li >= len(self._line_starts):
                break
            y_top = top + row * line_height
            line_start = self._line_starts[li]
            next_start = self._line_starts[li + 1] if li + 1 < len(self._line_starts) else len(text) + 1
            line_end = max(line_start, next_start - 1)
            has_cursor = line_start <= committed < next_start
            p.setFont(T.mono_font(10, 500))
            p.setPen(QColor("#7D8CA2" if has_cursor else "#344052"))
            p.drawText(QRectF(left, y_top, gutter_width - 12, line_height),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), str(li + 1))
            p.setFont(font)
            x = float(left + gutter_width)
            baseline = y_top + baseline_offset
            space_w = fm.horizontalAdvance(" ")
            col = 0
            i = line_start
            while i < line_end:
                ch = text[i]
                width = space_w * (4 - col % 4) if ch == "\t" else fm.horizontalAdvance(ch)
                if i == committed:
                    p.fillRect(QRectF(x - 2, y_top + 3, max(4.0, width + 4), line_height - 6),
                               QColor(59, 130, 246, 38))
                    p.setPen(QPen(QColor("#70A8FF"), 1.5))
                    p.drawLine(QPointF(x, y_top + line_height - 8),
                               QPointF(x + max(6.0, width), y_top + line_height - 8))
                color = self._colors[i] if i < committed and i < len(self._colors) else UNTYPED
                p.setPen(QColor(color))
                if ch == " ":
                    if i == committed:
                        p.setPen(QColor("#B9C9E2"))
                        p.drawText(QPointF(x + width * 0.25, baseline), "·")
                elif ch != "\t":
                    p.drawText(QPointF(x, baseline), ch)
                x += width
                col += 1
                i += 1
            # 行尾的换行符：未到光标时不可见，当前目标用柔和的 ↵ 提示。
            if committed == line_end and committed < len(text) and text[committed] == "\n":
                p.fillRect(QRectF(x - 1, y_top + 3, space_w + 4, line_height - 6),
                           QColor(59, 130, 246, 32))
                p.setPen(QColor("#7AAEFF"))
                p.setFont(T.mono_font(10, 600))
                p.drawText(QPointF(x + 3, baseline), "↵")
        p.end()


class _FontMetricsShim:
    """让 CodeCanvas 使用指定像素字体而非控件默认字体。"""
    def __init__(self, font: QFont) -> None:
        from PySide6.QtGui import QFontMetricsF
        self._fm = QFontMetricsF(font)

    def lineSpacing(self) -> float:  # noqa: N802
        return self._fm.lineSpacing()

    def horizontalAdvance(self, text: str) -> float:  # noqa: N802
        return self._fm.horizontalAdvance(text)

    def ascent(self) -> float:
        return self._fm.ascent()


class StatsPanel(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatsPanel")
        self.setFixedWidth(224)
        self.setStyleSheet(
            "QFrame#StatsPanel { background: #0E131A; border: 1px solid #1E2938; border-radius: 15px; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(19, 18, 19, 14)
        lay.setSpacing(4)
        title = QLabel("实时输入")
        title.setFont(T.ui_font(10, 700))
        title.setStyleSheet(f"color: {T.MUTED};")
        lay.addWidget(title)
        self.mode_label = QLabel("")
        self.mode_label.setStyleSheet(f"color: {T.ACCENT_HOVER}; font-weight: 700;")
        lay.addWidget(self.mode_label)
        self.title_label = QLabel("")
        self.title_label.setWordWrap(True)
        self.title_label.setFont(T.ui_font(11, 650))
        self.title_label.setStyleSheet("color: #D5DDEA;")
        lay.addWidget(self.title_label)
        lay.addSpacing(12)
        self.correct_value = self._metric(lay, "正确数", T.GREEN)
        self.wrong_value = self._metric(lay, "错误数", T.RED)
        self.accuracy_value = self._metric(lay, "正确率", T.ACCENT_HOVER)
        lay.addStretch(1)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #1E2938; border: none;")
        lay.addWidget(line)
        lay.addSpacing(8)
        self.bottom_caption = QLabel("")
        self.bottom_caption.setStyleSheet(f"color: {T.MUTED}; font-size: 12px;")
        lay.addWidget(self.bottom_caption)
        self.bottom_value = QLabel("")
        self.bottom_value.setFont(T.mono_font(22, 700))
        lay.addWidget(self.bottom_value)
        self.small_note = QLabel("")
        self.small_note.setWordWrap(True)
        self.small_note.setStyleSheet(f"color: {T.FAINT}; font-size: 11px;")
        lay.addWidget(self.small_note)

    def _metric(self, parent_layout, caption: str, color: str) -> QLabel:
        cap = QLabel(caption)
        cap.setStyleSheet(f"color: {T.MUTED}; font-size: 12px;")
        parent_layout.addWidget(cap)
        value = QLabel("0")
        value.setFont(T.mono_font(22, 700))
        value.setStyleSheet(f"color: {color};")
        parent_layout.addWidget(value)
        parent_layout.addSpacing(7)
        return value

    def refresh(self, engine: TypingEngine) -> None:
        c, w, acc = engine.overall_stats()
        self.correct_value.setText(str(c))
        self.wrong_value.setText(str(w))
        self.accuracy_value.setText(f"{acc * 100:.1f}%")
        if engine.mode == "training":
            self.mode_label.setText("训练模式 · 不限时")
            self.bottom_caption.setText("本篇进度")
            prog = engine.part_progress()
            self.bottom_value.setText(f"{prog * 100:.1f}%")
            self.small_note.setText("完成整篇源码后自动生成报告。\nEsc 可暂停并保存。")
        else:
            self.mode_label.setText(f"测试模式 · {engine.language}")
            self.bottom_caption.setText("剩余机会")
            self.bottom_value.setText(str(engine.chances))
            color = T.RED if engine.chances <= 20 else T.TEXT
            self.bottom_value.setStyleSheet(f"color: {color};")
            est = "机会耗尽时判定是否进入加时赛。"
            if engine.ov is not None:
                est = "加时中：正确率与输入窗口仍会计入判定。"
            self.small_note.setText(est + "\n暂停不计入有效时间。")
        title = engine.title
        prefix = f"{engine.language} · "
        if title.startswith(prefix):
            title = title[len(prefix):]
        self.title_label.setText(title)


def _clockwise_segments(rect: QRectF):
    cx = rect.center().x()
    return [
        (QPointF(cx, rect.top()), QPointF(rect.right(), rect.top())),
        (QPointF(rect.right(), rect.top()), QPointF(rect.right(), rect.bottom())),
        (QPointF(rect.right(), rect.bottom()), QPointF(cx, rect.bottom())),
        (QPointF(cx, rect.bottom()), QPointF(rect.left(), rect.bottom())),
        (QPointF(rect.left(), rect.bottom()), QPointF(rect.left(), rect.top())),
        (QPointF(rect.left(), rect.top()), QPointF(cx, rect.top())),
    ]


def _draw_partial_square(p: QPainter, rect: QRectF, fraction: float, color: QColor,
                         clockwise: bool = True, width: float = 4.0) -> None:
    fraction = max(0.0, min(1.0, fraction))
    if fraction <= 0:
        return
    segments = _clockwise_segments(rect)
    if not clockwise:
        segments = [(b, a) for a, b in reversed(segments)]
    total = sum(math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in segments)
    remain = total * fraction
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    path.moveTo(segments[0][0])
    for a, b in segments:
        length = math.hypot(b.x() - a.x(), b.y() - a.y())
        if remain <= 0:
            break
        if remain >= length:
            path.lineTo(b)
            remain -= length
        else:
            t = remain / length
            path.lineTo(QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t))
            remain = 0
    p.drawPath(path)


class HudWidget(QWidget):
    def __init__(self, engine: TypingEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setFixedHeight(182)
        self.setMinimumWidth(420)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        e = self.engine
        if e.mode == "training":
            p.setPen(QColor(T.MUTED))
            p.setFont(T.ui_font(11, 650))
            p.drawText(self.rect().adjusted(0, 45, 0, 0), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
                       "自由训练  ·  不限时  ·  完成即结束")
            p.end()
            return
        # 全部阶段始终显示：当前阶段的大方框带字母，其余阶段的小方框不带字母。
        small_size, small_gap = 34.0, 8.0
        large_size, large_gap = 72.0, 12.0
        stage_gap = 26.0
        y = 8.0
        stage_widths: list[float] = []
        for si, st in enumerate(e.stages):
            size = large_size if si == e.stage_index else small_size
            between = large_gap if si == e.stage_index else small_gap
            stage_widths.append(len(st.parts) * size + max(0, len(st.parts) - 1) * between)
        total_w = sum(stage_widths) + max(0, len(e.stages) - 1) * stage_gap
        x = (self.width() - total_w) / 2.0
        active_event = e.event_active if e.event_active and e.event_active.stage == e.stage_index else None
        for si, st in enumerate(e.stages):
            is_current = si == e.stage_index
            size = large_size if is_current else small_size
            between = large_gap if is_current else small_gap
            stage_x = x
            for idx, part in enumerate(st.parts):
                r = QRectF(x, y + (large_size - size) / 2.0, size, size)
                if not is_current:
                    if si < e.stage_index:
                        # 已过关阶段：绿色实心小方块，不带字母。
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(QColor("#1BC77D"))
                        p.drawRoundedRect(r, 6, 6)
                    else:
                        # 未来阶段：红色实心小方块，不带字母。
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(QColor("#FF5563"))
                        p.drawRoundedRect(r, 6, 6)
                else:
                    elapsed = (e.active_time - active_event.started_at) if active_event else -1
                    is_target = bool(active_event and part.label == active_event.part)
                    if active_event and active_event.kind == "event1" and is_target:
                        self._draw_event1_tile(p, r, part.label, elapsed)
                    elif is_target:
                        self._draw_tile(p, r, part, idx, override=True, event_kind=active_event.kind)
                        color = QColor("#F4F8FF" if active_event.kind == "event2" else "#FFD7C2")
                        _draw_blink_mark(p, r, elapsed, part.label, color, T.mono_font(22, 800))
                    else:
                        self._draw_tile(p, r, part, idx)
                x += size + between
            x = stage_x + stage_widths[si] + stage_gap

        # 顶部中间的倒计时
        remaining, color_key, caption = e.countdown_state()
        color_map = {"white": "#F5F8FF", "yellow": T.YELLOW, "red": "#FF5C65"}
        color = color_map.get(color_key, "#F5F8FF")
        box_w, box_h = 242.0, 48.0
        box = QRectF((self.width() - box_w) / 2.0, 92, box_w, box_h)
        p.setPen(QPen(QColor(color), 1.2))
        p.setBrush(QColor(11, 16, 24, 235))
        p.drawRoundedRect(box, 5, 5)
        p.setFont(T.mono_font(19, 700))
        # 统一显示为 mm:ss.cc，字体宽度稳定不跳动。
        total = max(0.0, remaining)
        mins = int(total // 60)
        secs = total - mins * 60
        text = f"{mins:02d}:{secs:05.2f}"
        p.setPen(QColor(color))
        p.drawText(box.adjusted(0, 1, 0, -1), int(Qt.AlignmentFlag.AlignCenter), text)
        p.setFont(T.ui_font(9, 650))
        caption_color = QColor(color)
        caption_color.setAlpha(190)
        p.setPen(caption_color)
        p.drawText(QRectF(0, 146, self.width(), 22),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter), caption)
        p.end()

    def _draw_tile(self, p: QPainter, r: QRectF, part, idx: int,
                   override: bool = False, event_kind: str = "") -> None:
        e = self.engine
        progress = e.part_progress(idx)
        completed = part.auto_passed or part.committed >= len(part.text)
        inner = r.adjusted(4, 4, -4, -4)
        # 本阶段方框内部始终无色：只画红/绿边框，不再用绿色填充内部。
        if override:
            accent = "#FFE2B8" if event_kind == "event2" else "#FFB39A"
            ring_progress = 1.0 if completed else max(progress, 0.08)
            _draw_partial_square(p, inner, ring_progress, QColor(accent), True, 4.4)
            return
        if progress >= 0.999:
            _draw_partial_square(p, inner, 1.0, QColor("#22D08B"), True, 4.4)
            p.setFont(T.mono_font(22, 800))
            p.setPen(QColor("#9BF2CE"))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), part.label)
            return
        if progress <= 0.5:
            red_fraction = 1.0 - progress / 0.5
            # 红色边框从顶部沿逆时针被擦除；剩余红边从顶部沿顺时针保留。
            _draw_partial_square(p, inner, red_fraction, QColor("#FF5563"), True, 4.4)
            opacity = int(230 - progress * 180)
            p.setPen(QColor(255, 125, 136, max(110, opacity)))
        else:
            green_fraction = (progress - 0.5) / 0.5
            _draw_partial_square(p, inner, green_fraction, QColor("#22D08B"), True, 4.4)
            p.setPen(QColor("#9BF2CE"))
        p.setFont(T.mono_font(22, 800))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), part.label)

    def _draw_event1_tile(self, p: QPainter, r: QRectF, label: str, elapsed: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#10151D"))
        p.drawRoundedRect(r, 8, 8)
        inner = r.adjusted(4, 4, -4, -4)
        if elapsed < 5.0:
            fill = max(0.0, min(1.0, elapsed / 5.0))
            p.setPen(QPen(QColor("#F5F8FF"), 3.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(inner.adjusted(1, 1, -1, -1), 4, 4)
            if fill > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(245, 248, 255, int(185 * fill)))
                p.drawRoundedRect(r.adjusted(5, 5, -5, -5), 5, 5)
        else:
            fill = max(0.0, min(1.0, (elapsed - 5.0) / 5.0))
            _draw_partial_square(p, inner, max(0.15, fill), QColor("#2BE09A"), True, 4.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(27, 199, 125, int(255 * fill)))
            p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 6, 6)
        _draw_blink_mark(p, r, elapsed, label, QColor("#FFFFFF"), T.mono_font(22, 800))


class PauseOverlay(QWidget):
    save_requested = Signal()
    save_exit_requested = Signal()
    exit_requested = Signal()
    resume_requested = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("PauseOverlay { background: rgba(3, 6, 10, 218); }")
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card = QFrame()
        card.setObjectName("PauseCard")
        card.setFixedWidth(500)
        card.setStyleSheet(
            "QFrame#PauseCard { background: #151B24; border: 1px solid #2B3646; border-radius: 20px; }"
        )
        v = QVBoxLayout(card)
        v.setContentsMargins(32, 28, 32, 26)
        v.setSpacing(12)
        caption = QLabel("PAUSED")
        caption.setFont(T.mono_font(10, 700))
        caption.setStyleSheet(f"color: {T.ACCENT_HOVER}; letter-spacing: 2px;")
        v.addWidget(caption)
        title = QLabel("训练已暂停")
        title.setFont(T.ui_font(24, 800))
        v.addWidget(title)
        desc = QLabel("有效时间、衰减、闪烁和统计窗口都已冻结。\n按 Esc 可继续；保存后会记录当前完整状态。")
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        v.addWidget(desc)
        v.addSpacing(8)
        save_btn = QPushButton("保存")
        self.save_btn = save_btn
        style_button(save_btn, "white-dark")
        save_btn.clicked.connect(self.save_requested)
        v.addWidget(save_btn)
        save_exit_btn = QPushButton("保存并退出")
        style_button(save_exit_btn, "blue-pill")
        save_exit_btn.setMinimumHeight(44)
        save_exit_btn.clicked.connect(self.save_exit_requested)
        v.addWidget(save_exit_btn)
        exit_btn = QPushButton("退出")
        style_button(exit_btn, "ghost-dark")
        exit_btn.clicked.connect(self.exit_requested)
        v.addWidget(exit_btn)
        self.status = QLabel("")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setStyleSheet(f"color: {T.GREEN}; font-size: 12px;")
        self.status.setMinimumHeight(18)
        v.addWidget(self.status)
        outer.addWidget(card)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        # 点击遮罩本身不关闭，避免误触丢失暂停界面。
        event.accept()


class TypingWindow(QWidget):
    session_finished = Signal(object)
    leave_requested = Signal()
    checkpoint_changed = Signal()

    def __init__(self, main: "MainWindow", engine: TypingEngine) -> None:
        super().__init__(None)
        self.main = main
        self.engine = engine
        self.setObjectName("TypingRoot")
        self.setWindowTitle("CodeType · 打字")
        # 纯 ASCII 源码直接关闭输入法接管，避免中文输入法把代码符号打成全角。
        # 自建示例若含中文则仍启用输入法，字符比较时会自动还原全角 ASCII 变体。
        self._ascii_only_source = all(
            ch.isascii()
            for stage in engine.stages
            for part in stage.parts
            for ch in part.text
        ) and all(ch.isascii() for text in engine.reserves.values() for ch in text)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, not self._ascii_only_source)
        if self._ascii_only_source:
            self.setInputMethodHints(
                Qt.InputMethodHint.ImhLatinOnly
                | Qt.InputMethodHint.ImhNoPredictiveText
                | Qt.InputMethodHint.ImhNoAutoUppercase
            )
        else:
            self.setInputMethodHints(Qt.InputMethodHint.ImhNone)
        self.setStyleSheet(f"""
            QWidget#TypingRoot {{ background: #070A0E; }}
        """)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._finished_emitted = False
        self._saved = False
        self._build()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self.error_overlay = ErrorOverlay(self)
        self.pause_overlay = PauseOverlay(self)
        self.pause_overlay.hide()
        self.pause_overlay.save_requested.connect(self._save_stay)
        self.pause_overlay.save_exit_requested.connect(self._save_exit)
        self.pause_overlay.exit_requested.connect(self._exit_without_save)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 18, 34, 24)
        root.setSpacing(4)
        header = QHBoxLayout()
        self.heading_label = QLabel("")
        self.heading_label.setFont(T.ui_font(12, 650))
        self.heading_label.setStyleSheet("color: #B9C5D7;")
        header.addWidget(self.heading_label)
        header.addStretch(1)
        esc_hint = QLabel("ESC  暂停 / 保存")
        esc_hint.setFont(T.mono_font(9, 600))
        esc_hint.setStyleSheet("color: #5E6E85;")
        header.addWidget(esc_hint)
        root.addLayout(header)
        self.hud = HudWidget(self.engine, self)
        root.addWidget(self.hud)
        body = QHBoxLayout()
        body.setSpacing(18)
        self.canvas = CodeCanvas(self.engine, self)
        body.addWidget(self.canvas, 1)
        self.stats = StatsPanel(self)
        body.addWidget(self.stats)
        root.addLayout(body, 1)

    def start_session(self) -> None:
        self.engine.resume(time.monotonic())
        if self.engine.mode == "training":
            self.heading_label.setText(f"训练   /   {self.engine.title}")
        else:
            self.heading_label.setText(f"测试   /   {self.engine.language}   /   {self.engine.title}")
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        if self._ascii_only_source:
            QApplication.inputMethod().reset()
        self._refresh()
        self.timer.start()

    def _refresh(self) -> None:
        self.canvas.refresh()
        self.stats.refresh(self.engine)
        self.hud.update()

    def _tick(self) -> None:
        if self.engine.finished:
            self._conclude()
            return
        self.engine.advance(time.monotonic())
        self._refresh()
        if self.engine.finished:
            self._conclude()

    def _conclude(self) -> None:
        if self._finished_emitted:
            return
        self._finished_emitted = True
        self.timer.stop()
        self._refresh()
        self.session_finished.emit(self.engine)

    def _feed(self, payload: str) -> None:
        if self.engine.finished or self.pause_overlay.isVisible():
            return
        now = time.monotonic()
        results = self.engine.feed_text(payload, now)
        if any(not ok for ok in results):
            self.error_overlay.trigger()
        self._refresh()
        if self.engine.finished:
            self._conclude()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()
        if key == Qt.Key.Key_Escape:
            if self.pause_overlay.isVisible():
                self._resume_from_pause()
            elif not self.engine.finished:
                self._pause()
            event.accept()
            return
        if self.pause_overlay.isVisible() or self.engine.finished:
            event.accept()
            return
        if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                | Qt.KeyboardModifier.MetaModifier):
            event.accept()
            return
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            event.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._feed("\n")
            event.accept()
            return
        if key == Qt.Key.Key_Tab:
            self._feed(self._tab_payload())
            event.accept()
            return
        text = event.text()
        if text and text not in ("\r", "\n") and text.isprintable() or (text == " "):
            self._feed(text)
        event.accept()

    def inputMethodEvent(self, event) -> None:  # noqa: N802
        text = event.commitString()
        if text and not self.pause_overlay.isVisible() and not self.engine.finished:
            self._feed(text)
        event.accept()

    def _tab_payload(self) -> str:
        part = self.engine.current_part
        idx = part.committed
        if idx >= len(part.text):
            return "\t"
        if part.text[idx] == "\t":
            return "\t"
        if part.text[idx] != " ":
            return "\t"
        line_start = part.text.rfind("\n", 0, idx) + 1
        col = idx - line_start
        want = 4 - (col % 4)
        count = 0
        while count < want and idx + count < len(part.text) and part.text[idx + count] == " ":
            count += 1
        return " " * max(1, count)

    def _pause(self) -> None:
        if self.engine.finished:
            return
        self.engine.pause(time.monotonic())
        self.pause_overlay.setGeometry(self.rect())
        self.pause_overlay.status.setText("")
        self.pause_overlay.show()
        self.pause_overlay.raise_()

    def _resume_from_pause(self) -> None:
        self.pause_overlay.hide()
        self.engine.resume(time.monotonic())
        self.timer.start()
        self.setFocus()

    def _save_snapshot(self) -> None:
        self.main.db.save_snapshot(self.engine.to_dict(), self.engine.snapshot_progress())
        self._saved = True
        self.checkpoint_changed.emit()

    def _save_stay(self) -> None:
        self._save_snapshot()
        self.pause_overlay.status.setText(f"已保存 · {now_iso()[11:16]} · 可稍后继续")

    def _save_exit(self) -> None:
        self._save_snapshot()
        self._leave()

    def _exit_without_save(self) -> None:
        if self.engine.snapshot_progress() > 0.0 and not self._saved:
            answer = QMessageBox.question(
                self, "退出当前练习？",
                "当前进度尚未保存。\n选择“是”放弃本次练习并返回主页；选择“否”继续暂停。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._leave()

    def _leave(self) -> None:
        self.timer.stop()
        self.pause_overlay.hide()
        self.error_overlay.hide()
        self.close()
        self.leave_requested.emit()

    def closeEvent(self, event) -> None:  # noqa: N802
        # 由 _leave 主动退出；别的关闭路径也先停止计时。
        self.timer.stop()
        super().closeEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "error_overlay"):
            self.error_overlay.setGeometry(self.rect())
        if hasattr(self, "pause_overlay"):
            self.pause_overlay.setGeometry(self.rect())
