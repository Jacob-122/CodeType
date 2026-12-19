"""主页：三栏折叠、路线选择、开始卡片和最近报告。"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from ..content import SLOT_TITLES, ContentBook
from ..models import RouteSpec, Sample, SessionReport
from . import theme as T
from .theme import style_button

if TYPE_CHECKING:
    from ..main_window import MainWindow


class ResumeButton(QPushButton):
    """白色续做卡片：文字、进度条一体绘制。"""

    def __init__(self, mode: str, title: str, progress: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.mode = mode
        self.title_text = title
        self.progress = max(0.0, min(1.0, progress))
        self.hover = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(76)
        self.setMinimumWidth(360)
        self.setToolTip("从上次保存的字符位置、计时和阶段状态继续")

    def enterEvent(self, event) -> None:  # noqa: N802
        self.hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0, 0, -1, -1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF" if self.hover else "#F5F7FA"))
        p.drawRoundedRect(rect, 13, 13)
        label = "继续测试" if self.mode == "test" else "继续训练"
        f = T.ui_font(10, 700)
        p.setFont(f)
        p.setPen(QColor("#5B6474"))
        fm = p.fontMetrics()
        p.drawText(QRectF(18, 9, 200, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), label)
        p.setFont(T.ui_font(12, 750))
        p.setPen(QColor("#0E131B"))
        soft = p.fontMetrics().elidedText(self.title_text, Qt.TextElideMode.ElideRight, int(rect.width() - 104))
        p.drawText(QRectF(18, 28, rect.width() - 100, 24),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), soft)
        p.setFont(T.mono_font(12, 700))
        p.setPen(QColor("#0E131B"))
        p.drawText(QRectF(rect.width() - 82, 28, 64, 24),
                   int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                   f"{self.progress * 100:.0f}%")
        track = QRectF(18, 58, rect.width() - 36, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#D8DEE7"))
        p.drawRoundedRect(track, 2.5, 2.5)
        p.setBrush(QColor("#111827"))
        fill = QRectF(track)
        fill.setWidth(track.width() * self.progress)
        p.drawRoundedRect(fill, 2.5, 2.5)
        p.end()


class CollapsiblePanel(QFrame):
    def __init__(self, title: str, expanded_width: int | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Surface")
        self.title = title
        self.expanded_width = expanded_width
        self.collapsed = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(10)
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 0, 0)
        self.title_label = QLabel(title)
        self.title_label.setFont(T.ui_font(12, 700))
        self.title_label.setStyleSheet(f"color: {T.MUTED};")
        self.toggle_btn = QPushButton("‹")
        self.toggle_btn.setObjectName("Ghost")
        self.toggle_btn.setFixedSize(32, 30)
        self.toggle_btn.setToolTip("折叠此栏")
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.setStyleSheet(
            f"QPushButton {{ font-size: 22px; padding: 0; color: {T.MUTED}; "
            f"background: transparent; border: none; }} "
            f"QPushButton:hover {{ color: {T.TEXT}; background: {T.CARD}; }}"
        )
        self.toggle_btn.clicked.connect(self.toggle)
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.toggle_btn)
        outer.addLayout(header)
        self.body = QWidget()
        self.body.setStyleSheet("background: transparent;")
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(10)
        outer.addWidget(self.body, 1)
        self._panel_layout = outer
        self._apply_width()

    def _apply_width(self) -> None:
        if self.collapsed:
            self.setMinimumWidth(52)
            self.setMaximumWidth(52)
        elif self.expanded_width is not None:
            self.setMinimumWidth(self.expanded_width)
            self.setMaximumWidth(self.expanded_width)
        else:
            self.setMinimumWidth(420)
            self.setMaximumWidth(16777215)

    def toggle(self) -> None:
        self.collapsed = not self.collapsed
        self.body.setVisible(not self.collapsed)
        self.title_label.setVisible(not self.collapsed)
        self.toggle_btn.setText("›" if self.collapsed else "‹")
        self.toggle_btn.setToolTip("展开此栏" if self.collapsed else "折叠此栏")
        layout = self._panel_layout
        if self.collapsed:
            layout.setContentsMargins(10, 12, 10, 14)
        else:
            layout.setContentsMargins(14, 12, 14, 14)
        self._apply_width()
        self.updateGeometry()


class RouteCard(QPushButton):
    def __init__(self, route: RouteSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.route = route
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(f"""
            QPushButton {{
                text-align: left; background: {T.CARD}; color: {T.TEXT};
                border: 1px solid {T.BORDER}; border-radius: 11px;
                padding: 8px 12px; font-weight: 600;
            }}
            QPushButton:hover {{ background: {T.CARD_2}; border-color: {T.BORDER_LIGHT}; }}
            QPushButton:checked {{ background: #172A45; border: 1px solid {T.ACCENT}; color: white; }}
            QPushButton:disabled {{ background: #121720; color: {T.FAINT}; border-color: #202834; }}
        """)
        self.update_text(None)

    def update_text(self, missing: list[str] | None) -> None:
        stages = " → ".join(stage.name for stage in self.route.stages)
        if missing:
            self.setText(f"{self.route.name}\n缺少示例：{'、'.join(missing)}")
            self.setEnabled(False)
            self.setToolTip("请先在设置 → 示例管理中添加对应语言槽位的示例。")
        else:
            self.setText(f"{self.route.name}\n{stages}")
            self.setEnabled(True)
            self.setToolTip(f"{self.route.subtitle}\n点击选择路线")


class HomePage(QWidget):
    settings_requested = Signal()
    history_requested = Signal()
    start_test_requested = Signal()
    start_training_requested = Signal()
    continue_requested = Signal(str)

    def __init__(self, main: "MainWindow", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.main = main
        self.book: ContentBook | None = None
        self.route_cards: dict[str, RouteCard] = {}
        self._group: QButtonGroup | None = None
        self.saved_rows = []
        self._build()
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        self.training_combo.currentIndexChanged.connect(self._on_training_changed)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 24)
        root.setSpacing(16)
        top = QHBoxLayout()
        top.setSpacing(12)
        logo = QLabel(">_")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(42, 42)
        logo.setFont(T.mono_font(14, 800))
        logo.setStyleSheet(
            f"background: {T.ACCENT}; color: white; border-radius: 12px; padding: 0; "
            "font-family: Consolas; font-size: 17px; font-weight: 800;"
        )
        names = QVBoxLayout()
        names.setSpacing(0)
        title = QLabel("CodeType")
        title.setFont(T.ui_font(16, 800))
        names.addWidget(title)
        top.addWidget(logo)
        top.addLayout(names)
        top.addStretch(1)
        self.language_combo = QComboBox()
        self.language_combo.setMinimumWidth(148)
        self.language_combo.setToolTip("选择编程语言")
        T.polish_combo(self.language_combo)
        top.addWidget(self.language_combo)
        settings_btn = QPushButton("设置")
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setToolTip("历史记录、自建示例、自定义难度")
        settings_btn.clicked.connect(self.settings_requested)
        top.addWidget(settings_btn)
        root.addLayout(top)

        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(10)
        root.addWidget(self.split, 1)

        self.left = CollapsiblePanel("内容库", 344)
        self.center = CollapsiblePanel("开始训练", None)
        self.right = CollapsiblePanel("测试报告", 368)
        self.split.addWidget(self.left)
        self.split.addWidget(self.center)
        self.split.addWidget(self.right)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setStretchFactor(2, 0)
        self.split.setSizes([344, 632, 368])

        self._build_left()
        self._build_center()
        self._build_right()

    def _section(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionLabel")
        return label

    def _build_left(self) -> None:
        lay = self.left.body_layout
        language_label = self._section("编程语言")
        lay.addWidget(language_label)
        lay.addWidget(self.language_combo)
        lay.addSpacing(4)
        lay.addWidget(self._section("测试路线"))
        self.routes_widget = QWidget()
        self.routes_layout = QVBoxLayout(self.routes_widget)
        self.routes_layout.setContentsMargins(0, 0, 0, 0)
        self.routes_layout.setSpacing(7)
        lay.addWidget(self.routes_widget)
        lay.addSpacing(6)
        lay.addWidget(self._section("训练片段"))
        self.training_combo = QComboBox()
        self.training_combo.setToolTip("训练模式只练这一篇源码，不限时、不扣机会")
        T.polish_combo(self.training_combo)
        lay.addWidget(self.training_combo)
        lay.addStretch(1)

    def _build_center(self) -> None:
        lay = self.center.body_layout
        lay.setContentsMargins(18, 12, 18, 12)
        lay.addStretch(2)
        hero = QLabel("把代码，\n敲成肌肉记忆。")
        hero.setStyleSheet(f"color: {T.TEXT};")
        hero.setFont(T.ui_font(32, 800))
        lay.addWidget(hero)
        lay.addSpacing(10)
        self.selection_info = QLabel("")
        self.selection_info.setWordWrap(True)
        self.selection_info.setStyleSheet(
            f"background: #111923; border: 1px solid {T.BORDER}; border-radius: 10px; "
            f"padding: 11px 13px; color: #BFCADD;"
        )
        lay.addWidget(self.selection_info)
        lay.addSpacing(10)
        self.start_test_btn = QPushButton("开始测试")
        style_button(self.start_test_btn, "primary")
        self.start_test_btn.setFixedHeight(100)
        self.start_test_btn.setMinimumWidth(380)
        self.start_test_btn.setMaximumWidth(580)
        self.start_test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_test_btn.clicked.connect(self.start_test_requested)
        lay.addWidget(self.start_test_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        self.test_resume_host = QVBoxLayout()
        self.test_resume_host.setSpacing(6)
        lay.addLayout(self.test_resume_host)
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {T.BORDER}; border: none;")
        divider.setMaximumWidth(540)
        lay.addSpacing(8)
        lay.addWidget(divider, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(4)
        self.start_training_btn = QPushButton("开始训练")
        style_button(self.start_training_btn, "white")
        self.start_training_btn.setFixedHeight(64)
        self.start_training_btn.setFixedWidth(390)
        self.start_training_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_training_btn.clicked.connect(self.start_training_requested)
        lay.addWidget(self.start_training_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        self.train_resume_host = QVBoxLayout()
        self.train_resume_host.setSpacing(8)
        lay.addLayout(self.train_resume_host)
        lay.addStretch(3)

    def _build_right(self) -> None:
        lay = self.right.body_layout
        self.report_host = QVBoxLayout()
        self.report_host.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self.report_host)
        lay.addStretch(1)
        self.history_btn = QPushButton("查看全部记录")
        self.history_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_btn.clicked.connect(self.history_requested)
        lay.addWidget(self.history_btn)

    # ------------------------------------------------------------------ 数据刷新
    def set_book(
        self,
        book: ContentBook,
        *,
        last_language: str = "Python",
        last_route: str = "preset2",
        saved_rows: list | None = None,
        reports: list[SessionReport] | None = None,
        preserve: bool = False,
    ) -> None:
        old_lang = self.language_combo.currentText() if preserve else ""
        old_route = self.selected_route().id if preserve and self.selected_route() else ""
        self.book = book
        self.saved_rows = saved_rows or []
        languages = book.available_languages()
        self.language_combo.blockSignals(True)
        self.language_combo.clear()
        self.language_combo.addItems(languages)
        target_lang = old_lang or last_language
        idx = self.language_combo.findText(target_lang)
        if idx >= 0:
            self.language_combo.setCurrentIndex(idx)
        self.language_combo.blockSignals(False)
        self._rebuild_routes(preferred=old_route or last_route)
        self._rebuild_training()
        self._rebuild_resumes()
        self.show_latest_report(reports[-1] if reports else None)
        self._update_selection_info()

    def _rebuild_routes(self, preferred: str = "preset2") -> None:
        assert self.book is not None
        while self.routes_layout.count():
            item = self.routes_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.route_cards.clear()
        if self._group is not None:
            self._group.deleteLater()
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        language = self.language_combo.currentText() or "Python"
        checked: RouteCard | None = None
        for route in self.book.routes:
            card = RouteCard(route)
            missing: list[str] = []
            for stage in route.stages:
                for part in stage.parts:
                    if self.book.pick(language, part.slot) is None and part.slot not in missing:
                        missing.append(part.slot)
                if stage.event == "event2":
                    slot = stage.replacement_slot or "D2"
                    if self.book.pick(language, slot) is None and slot not in missing:
                        missing.append(slot)
                if stage.event == "event3":
                    slot = stage.replacement_slot or "D3"
                    if self.book.pick(language, slot) is None and slot not in missing:
                        missing.append(slot)
            card.update_text(missing)
            self.routes_layout.addWidget(card)
            self.route_cards[route.id] = card
            self._group.addButton(card)
            card.toggled.connect(self._on_choice_changed)
            if route.id == preferred and not missing:
                checked = card
        if checked is None:
            for card in self.route_cards.values():
                if card.isEnabled():
                    checked = card
                    break
        if checked is not None:
            checked.setChecked(True)
        else:
            self._on_choice_changed()

    def _rebuild_training(self) -> None:
        assert self.book is not None
        old = self.training_combo.currentData()
        language = self.language_combo.currentText()
        self.training_combo.blockSignals(True)
        self.training_combo.clear()
        samples = [s for s in self.book.all_samples() if s.language == language]
        # 自定义示例在前，方便用户立即看到并使用它们。
        samples.sort(key=lambda s: (s.builtin,))
        for sample in samples:
            tag = "自建" if not sample.builtin else SLOT_TITLES.get(sample.slot, sample.slot)
            short_title = sample.title
            prefix = f"{language} · "
            if short_title.startswith(prefix):
                short_title = short_title[len(prefix):]
            if not sample.builtin:
                short_title = f"{short_title}（{tag}）"
            self.training_combo.addItem(f"{sample.slot} · {short_title} · {sample.length}字", sample.id)
        idx = self.training_combo.findData(old)
        if idx >= 0:
            self.training_combo.setCurrentIndex(idx)
        self.training_combo.blockSignals(False)

    def _rebuild_resumes(self) -> None:
        for host in (self.train_resume_host, self.test_resume_host):
            while host.count():
                item = host.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        training = [r for r in self.saved_rows if r.mode == "training"]
        tests = [r for r in self.saved_rows if r.mode == "test"]
        if training:
            row = training[0]
            btn = ResumeButton(row.mode, row.title, row.progress)
            btn.clicked.connect(lambda checked=False, rid=row.id: self.continue_requested.emit(rid))
            self.train_resume_host.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
        if tests:
            row = tests[0]
            btn = ResumeButton(row.mode, row.title, row.progress)
            btn.clicked.connect(lambda checked=False, rid=row.id: self.continue_requested.emit(rid))
            self.test_resume_host.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)

    def _on_choice_changed(self, *args) -> None:
        self._update_selection_info()
        if hasattr(self, "route_changed_cb") and self.route_changed_cb:
            route = self.selected_route()
            if route is not None:
                self.route_changed_cb(route.id)

    def _on_language_changed(self, *args) -> None:
        if self.book is None:
            return
        self._rebuild_routes(preferred="preset2")
        self._rebuild_training()
        self._rebuild_resumes()
        self._update_selection_info()
        if hasattr(self, "language_changed_cb") and self.language_changed_cb:
            self.language_changed_cb(self.language_combo.currentText())

    def _on_training_changed(self, *args) -> None:
        self._update_selection_info()

    def selected_route(self) -> RouteSpec | None:
        for card in self.route_cards.values():
            if card.isChecked():
                return card.route
        return None

    def selected_sample(self) -> Sample | None:
        if self.book is None:
            return None
        sample_id = self.training_combo.currentData()
        for sample in self.book.all_samples():
            if sample.id == sample_id:
                return sample
        return None

    def _update_selection_info(self) -> None:
        language = self.language_combo.currentText() or "未选择"
        route = self.selected_route()
        if route is None:
            route_text = "当前语言没有完整可用的测试路线"
        else:
            route_text = route.name.split(" · ", 1)[-1]
        sample = self.selected_sample()
        sample_text = sample.title if sample else "暂无训练示例"
        self.selection_info.setText(
            f"语言  {language}     测试  {route_text}\n训练  {sample_text}"
        )

    # ------------------------------------------------------------------ 最近报告
    def show_latest_report(self, report: SessionReport | None) -> None:
        while self.report_host.count():
            item = self.report_host.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if report is None:
            empty = QWidget()
            v = QVBoxLayout(empty)
            v.setContentsMargins(14, 62, 14, 30)
            v.setSpacing(8)
            glyph = QLabel("⌁")
            glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            glyph.setStyleSheet(f"color: {T.BORDER_LIGHT};")
            glyph.setFont(T.mono_font(36, 700))
            v.addWidget(glyph)
            title = QLabel("还没有报告")
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            title.setFont(T.ui_font(14, 700))
            v.addWidget(title)
            self.report_host.addWidget(empty)
            return
        card = QFrame()
        card.setObjectName("Card")
        card.setStyleSheet(
            f"QFrame#Card {{ background: {T.CARD}; border: 1px solid {T.BORDER}; border-radius: 14px; }}"
        )
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 15, 16, 15)
        v.setSpacing(9)
        head = QHBoxLayout()
        badge = QLabel(report.result_label)
        color = {"won": T.GREEN, "failed": T.RED, "training_complete": T.ACCENT}.get(report.result, T.MUTED)
        badge.setStyleSheet(
            f"color: {color}; background: #0F1720; border: 1px solid {color}; "
            "border-radius: 8px; padding: 3px 9px; font-weight: 700;"
        )
        mode = QLabel(f"{report.mode_label} · {report.language}")
        mode.setObjectName("Muted")
        head.addWidget(badge)
        head.addStretch(1)
        head.addWidget(mode)
        v.addLayout(head)
        title = QLabel(report.title)
        title.setFont(T.ui_font(14, 750))
        title.setWordWrap(True)
        v.addWidget(title)
        date_text = report.finished_at.replace("T", " ")[:16]
        stamp = QLabel(date_text)
        stamp.setObjectName("Faint")
        v.addWidget(stamp)
        metrics = QHBoxLayout()
        for value, caption, tone in (
            (f"{report.accuracy * 100:.1f}%", "正确率", T.TEXT),
            (f"{report.cpm:.0f}", "字符/分", T.TEXT),
            (f"{report.active_seconds / 60:.1f}", "分钟", T.TEXT),
        ):
            block = QVBoxLayout()
            val = QLabel(value)
            val.setFont(T.mono_font(17, 700))
            val.setStyleSheet(f"color: {tone};")
            cap = QLabel(caption)
            cap.setObjectName("Faint")
            block.addWidget(val)
            block.addWidget(cap)
            metrics.addLayout(block)
        v.addLayout(metrics)
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {T.BORDER};")
        v.addWidget(div)
        for st in report.stages[:4]:
            row = QHBoxLayout()
            name = QLabel(st.name)
            name.setFont(T.mono_font(10, 600))
            detail = QLabel(
                f"{'已过关' if st.cleared else '未完成'}  ·  正确率 {st.accuracy * 100:.0f}%"
            )
            detail.setObjectName("Muted")
            row.addWidget(name)
            row.addStretch(1)
            row.addWidget(detail)
            v.addLayout(row)
        self.report_host.addWidget(card)
