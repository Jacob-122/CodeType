"""设置：历史、示例管理与自定义难度。"""
from __future__ import annotations

import html
import re
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QVBoxLayout, QWidget,
)

from ..content import LANGUAGES, OPTIONAL_LANGUAGES, SLOT_RANGES, SLOT_TITLES
from ..models import SessionReport
from . import theme as T
from .theme import style_button

if TYPE_CHECKING:
    from ..main_window import MainWindow


class SettingsDialog(QDialog):
    data_changed = Signal()
    continue_requested = Signal(str)

    def __init__(self, main: "MainWindow", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.main = main
        self.db = main.db
        self.setWindowTitle("设置")
        self.setModal(True)
        self.resize(1040, 760)
        self.setMinimumSize(900, 650)
        self.setStyleSheet(f"QDialog {{ background: {T.BG}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)
        heading = QHBoxLayout()
        title = QLabel("设置")
        title.setFont(T.ui_font(22, 800))
        heading.addWidget(title)
        sub = QLabel("记录、示例和难度都只保存在本机。")
        sub.setObjectName("Muted")
        heading.addSpacing(12)
        heading.addWidget(sub)
        heading.addStretch(1)
        root.addLayout(heading)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._history_tab(), "历史记录")
        self.tabs.addTab(self._samples_tab(), "示例管理")
        self.tabs.addTab(self._routes_tab(), "自定义难度")
        root.addWidget(self.tabs, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self.refresh_history()
        self.refresh_samples()
        self.refresh_routes()
        self.tabs.currentChanged.connect(self._tab_changed)

    def _tab_changed(self, index: int) -> None:
        if index == 0:
            self.refresh_history()
        elif index == 1:
            self.refresh_samples()
        else:
            self.refresh_routes()

    # ------------------------------------------------------------------ 历史
    def _history_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.history_list = QListWidget()
        self.history_list.setMinimumWidth(300)
        self.history_list.currentRowChanged.connect(self._show_history)
        split.addWidget(self.history_list)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.history_html = QTextBrowser()
        self.history_html.setOpenExternalLinks(False)
        rv.addWidget(self.history_html, 1)
        buttons = QHBoxLayout()
        self.history_resume = QPushButton("继续所选存档")
        style_button(self.history_resume, "blue-pill")
        self.history_resume.clicked.connect(self._resume_selected)
        self.history_delete = QPushButton("删除所选")
        style_button(self.history_delete, "danger")
        self.history_delete.clicked.connect(self._delete_selected)
        buttons.addWidget(self.history_resume)
        buttons.addWidget(self.history_delete)
        buttons.addStretch(1)
        rv.addLayout(buttons)
        split.addWidget(right)
        split.setSizes([340, 620])
        lay.addWidget(split, 1)
        return tab

    def refresh_history(self) -> None:
        self.history_rows: list[tuple[str, str]] = []
        self.history_list.blockSignals(True)
        self.history_list.clear()
        for row in self.db.list_saved():
            self.history_rows.append(("saved", row.id))
            item = QListWidgetItem(f"存档  ·  {row.title}\n{row.progress * 100:.1f}%  ·  {row.updated_at.replace('T', ' ')[:16]}")
            self.history_list.addItem(item)
        for report in self.db.list_reports():
            self.history_rows.append(("report", report.session_id))
            item = QListWidgetItem(
                f"{report.result_label}  ·  {report.title}\n"
                f"{report.mode_label}  ·  正确率 {report.accuracy * 100:.1f}%  ·  "
                f"{report.finished_at.replace('T', ' ')[:16]}"
            )
            self.history_list.addItem(item)
        self.history_list.blockSignals(False)
        if self.history_rows:
            self.history_list.setCurrentRow(0)
            self._show_history(0)
        else:
            self.history_html.setHtml(
                f"<div style='color:{T.MUTED}; padding:30px;'>还没有保存的进度或完成的报告。</div>"
            )
            self.history_resume.setEnabled(False)
            self.history_delete.setEnabled(False)

    def _current_history_kind(self) -> tuple[str, str] | None:
        row = self.history_list.currentRow()
        if 0 <= row < len(self.history_rows):
            return self.history_rows[row]
        return None

    def _show_history(self, row: int) -> None:
        if not (0 <= row < len(self.history_rows)):
            return
        kind, ident = self.history_rows[row]
        if kind == "saved":
            saved = next((r for r in self.db.list_saved() if r.id == ident), None)
            if saved is None:
                return
            payload = saved.payload
            engine_stage = ""
            try:
                engine = self.main.engine_from_snapshot(payload)
                st = engine.current_stage
                engine_stage = f"<p>当前位置：<b>{html.escape(st.name)}</b>，"
                engine_stage += f"已输入 {engine.current_part.committed}/{len(engine.current_part.text)} 字符；"
                if engine.ov:
                    engine_stage += f"加时剩余 {engine.ov.remaining:.1f} 秒"
                else:
                    engine_stage += f"阶段剩余 {engine.remaining_stage_seconds() / 60:.1f} 分钟"
                engine_stage += "。</p>"
            except Exception:
                pass
            self.history_html.setHtml(
                f"<div style='color:{T.TEXT}; font-family:Microsoft YaHei UI; font-size:14px;'>"
                f"<h2 style='margin:0 0 8px 0;'>{html.escape(saved.title)}</h2>"
                f"<p style='color:{T.MUTED};'>{'测试' if saved.mode == 'test' else '训练'}存档 · "
                f"{html.escape(saved.language)} · 最近保存 {html.escape(saved.updated_at.replace('T',' ')[:19])}</p>"
                f"<p>整场进度：<b>{saved.progress * 100:.1f}%</b></p>{engine_stage}"
                f"<p style='color:{T.MUTED};'>保存包含输入前缀、阶段、机会、计时、衰减、事件与加时状态。"
                "点击“继续所选存档”会关闭设置并恢复练习。</p></div>"
            )
            self.history_resume.setEnabled(True)
        else:
            report = next((r for r in self.db.list_reports() if r.session_id == ident), None)
            if report is None:
                return
            self.history_html.setHtml(self._report_html(report))
            self.history_resume.setEnabled(False)
        self.history_delete.setEnabled(True)

    @staticmethod
    def _report_html(report: SessionReport) -> str:
        color = {"won": T.GREEN, "failed": T.RED, "training_complete": T.ACCENT}.get(report.result, T.TEXT)
        rows = ""
        for st in report.stages:
            sc = T.GREEN if st.cleared else T.RED
            rows += (
                f"<tr><td style='padding:5px 12px 5px 0;'><b>{html.escape(st.name)}</b></td>"
                f"<td style='color:{sc}; padding-right:12px;'>{'已过关' if st.cleared else '未完成'}</td>"
                f"<td style='color:{T.MUTED};'>{st.correct} 正确 / {st.wrong} 错误 · "
                f"{st.seconds:.1f} 秒 · {st.accuracy * 100:.1f}%</td></tr>"
            )
        events = "、".join(report.events) if report.events else "无"
        return (
            f"<div style='font-family:Microsoft YaHei UI; font-size:14px; color:{T.TEXT};'>"
            f"<p style='color:{T.MUTED}; margin-bottom:2px;'>{report.mode_label}报告</p>"
            f"<h2 style='color:{color}; margin:0 0 6px 0;'>{report.result_label} · {html.escape(report.title)}</h2>"
            f"<p style='color:{T.MUTED};'>{html.escape(report.language)} · "
            f"{html.escape(report.finished_at.replace('T',' ')[:19])}</p>"
            f"<table cellspacing='0' cellpadding='3'><tr>"
            f"<td style='padding-right:18px;'><b>{report.accuracy * 100:.1f}%</b><br><span style='color:{T.MUTED};'>正确率</span></td>"
            f"<td style='padding-right:18px;'><b>{report.cpm:.1f}</b><br><span style='color:{T.MUTED};'>字符/分</span></td>"
            f"<td style='padding-right:18px;'><b>{report.active_seconds:.1f}s</b><br><span style='color:{T.MUTED};'>有效用时</span></td>"
            f"<td><b>{report.correct}/{report.wrong}</b><br><span style='color:{T.MUTED};'>正确/错误</span></td>"
            f"</tr></table><br><table cellspacing='0' cellpadding='3'>{rows}</table>"
            f"<p style='color:{T.MUTED};'>触发事件：{html.escape(str(events))}<br>"
            f"剩余机会：{report.chances} · 加时用时：{report.overtime_seconds:.1f} 秒</p></div>"
        )

    def _resume_selected(self) -> None:
        current = self._current_history_kind()
        if current and current[0] == "saved":
            self.accept()
            self.continue_requested.emit(current[1])

    def _delete_selected(self) -> None:
        current = self._current_history_kind()
        if not current:
            return
        kind, ident = current
        text = "这条存档" if kind == "saved" else "这条报告"
        answer = QMessageBox.question(self, "删除记录？", f"确定永久删除{text}吗？此操作不可撤销。",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if kind == "saved":
            self.db.delete_saved(ident)
        else:
            self.db.delete_report(ident)
        self.refresh_history()
        self.data_changed.emit()

    # ------------------------------------------------------------------ 示例
    def _samples_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel("自建示例"))
        self.sample_list = QListWidget()
        self.sample_list.currentItemChanged.connect(self._load_selected_sample)
        lv.addWidget(self.sample_list, 1)
        new_btn = QPushButton("新建空白示例")
        new_btn.clicked.connect(self._new_sample)
        lv.addWidget(new_btn)
        split.addWidget(left)
        form_host = QWidget()
        form = QFormLayout(form_host)
        form.setContentsMargins(12, 0, 0, 0)
        form.setSpacing(8)
        self.sample_title = QLineEdit()
        self.sample_title.setPlaceholderText("例如：我的 Python 练习")
        self.sample_language = QComboBox()
        self.sample_language.setEditable(True)
        self.sample_language.addItems(LANGUAGES + OPTIONAL_LANGUAGES)
        T.polish_combo(self.sample_language)
        self.sample_slot = QComboBox()
        self.sample_slot.setEditable(True)
        self.sample_slot.addItems(list(SLOT_RANGES.keys()))
        T.polish_combo(self.sample_slot)
        self.sample_text = QPlainTextEdit()
        self.sample_text.setFont(T.mono_font(11))
        self.sample_text.setPlaceholderText("在此粘贴或输入示例源码……")
        self.sample_text.textChanged.connect(self._update_sample_count)
        self.sample_count = QLabel("0 字符")
        self.sample_count.setObjectName("Muted")
        self.sample_note = QLabel("")
        self.sample_note.setObjectName("Muted")
        self.sample_note.setWordWrap(True)
        form.addRow("标题", self.sample_title)
        form.addRow("语言", self.sample_language)
        form.addRow("难度槽位", self.sample_slot)
        form.addRow("源码", self.sample_text)
        form.addRow("字数", self.sample_count)
        form.addRow("", self.sample_note)
        btns = QHBoxLayout()
        self.sample_save_btn = QPushButton("保存示例")
        style_button(self.sample_save_btn, "blue-pill")
        self.sample_save_btn.clicked.connect(self._save_sample)
        self.sample_delete_btn = QPushButton("删除所选")
        style_button(self.sample_delete_btn, "danger")
        self.sample_delete_btn.clicked.connect(self._delete_sample)
        btns.addWidget(self.sample_save_btn)
        btns.addWidget(self.sample_delete_btn)
        btns.addStretch(1)
        form.addRow("", btns)
        split.addWidget(form_host)
        split.setSizes([280, 680])
        lay.addWidget(split, 1)
        note = QLabel(
            "内置示例只读。保存同语言、同槽位的自建示例后，它会优先用于测试和训练。"
            "语言除内置四种外，还支持 TypeScript、Go、Rust（选择对应英文名）。"
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        lay.addWidget(note)
        return tab

    def refresh_samples(self) -> None:
        self._custom_samples = self.db.list_custom_samples()
        self.sample_list.blockSignals(True)
        self.sample_list.clear()
        for sample in self._custom_samples:
            item = QListWidgetItem(f"{sample.title}\n{sample.language} · {sample.slot} · {len(sample.text)} 字")
            item.setData(Qt.ItemDataRole.UserRole, sample.id)
            self.sample_list.addItem(item)
        self.sample_list.blockSignals(False)
        if self._custom_samples:
            self.sample_list.setCurrentRow(0)
        else:
            self._clear_sample_form()

    def _selected_sample(self):
        item = self.sample_list.currentItem()
        if item is None:
            return None
        ident = item.data(Qt.ItemDataRole.UserRole)
        return next((s for s in self._custom_samples if s.id == ident), None)

    def _clear_sample_form(self) -> None:
        self._sample_id: str | None = None
        self.sample_title.clear()
        self.sample_text.clear()
        self.sample_language.setCurrentText("Python")
        self.sample_slot.setCurrentText("A")
        self._update_sample_count()

    def _new_sample(self) -> None:
        self.sample_list.clearSelection()
        self.sample_list.setCurrentItem(None)
        self._clear_sample_form()
        self.sample_title.setFocus()

    def _load_selected_sample(self, current, previous=None) -> None:
        sample = self._selected_sample()
        if sample is None:
            return
        self._sample_id = sample.id
        self.sample_title.setText(sample.title)
        self.sample_language.setCurrentText(sample.language)
        self.sample_slot.setCurrentText(sample.slot)
        self.sample_text.setPlainText(sample.text)
        self._update_sample_count()

    def _update_sample_count(self) -> None:
        text = self.sample_text.toPlainText().replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        self.sample_count.setText(f"{len(text)} 字符")
        self.sample_note.setText("")
        ranges = SLOT_RANGES.get(self.sample_slot.currentText().strip())
        if ranges and text:
            lo, hi = ranges
            if lo <= len(text) <= hi:
                self.sample_note.setStyleSheet(f"color: {T.GREEN};")
                self.sample_note.setText(f"位于 {self.sample_slot.currentText()} 的参考范围 {lo}–{hi} 字符内。")
            else:
                self.sample_note.setStyleSheet(f"color: {T.YELLOW};")
                self.sample_note.setText(f"参考范围是 {lo}–{hi} 字符；自建示例仍可保存，但不会强制截断。")
        else:
            self.sample_note.setStyleSheet(f"color: {T.MUTED};")

    def _save_sample(self) -> None:
        text = self.sample_text.toPlainText()
        if not text.strip():
            QMessageBox.information(self, "源码为空", "请先输入或粘贴要练习的源码。")
            return
        try:
            saved = self.db.save_custom_sample(
                sample_id=getattr(self, "_sample_id", None),
                language=self.sample_language.currentText().strip(),
                slot=self.sample_slot.currentText().strip(),
                title=self.sample_title.text(),
                text=text,
            )
        except ValueError as exc:
            QMessageBox.warning(self, "无法保存", str(exc))
            return
        self._sample_id = saved.id
        self.refresh_samples()
        for idx in range(self.sample_list.count()):
            item = self.sample_list.item(idx)
            if item.data(Qt.ItemDataRole.UserRole) == saved.id:
                self.sample_list.setCurrentRow(idx)
                break
        self.data_changed.emit()
        self.sample_note.setStyleSheet(f"color: {T.GREEN};")
        self.sample_note.setText("已保存。新示例已在主页的对应语言与槽位中生效。")

    def _delete_sample(self) -> None:
        sample = self._selected_sample()
        if sample is None:
            return
        answer = QMessageBox.question(self, "删除示例？", f"确定删除“{sample.title}”吗？",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_custom_sample(sample.id)
        self.refresh_samples()
        self.data_changed.emit()

    # ------------------------------------------------------------------ 路线
    def _routes_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel("自定义路线"))
        self.route_list = QListWidget()
        self.route_list.currentItemChanged.connect(self._load_selected_route)
        lv.addWidget(self.route_list, 1)
        buttons = QHBoxLayout()
        new_btn = QPushButton("新建路线")
        new_btn.clicked.connect(self._new_route)
        self.route_delete_btn = QPushButton("删除")
        style_button(self.route_delete_btn, "danger")
        self.route_delete_btn.clicked.connect(self._delete_route)
        buttons.addWidget(new_btn)
        buttons.addWidget(self.route_delete_btn)
        lv.addLayout(buttons)
        split.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(12, 0, 0, 0)
        rv.setSpacing(8)
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("路线名称"))
        self.route_name = QLineEdit()
        self.route_name.setPlaceholderText("例如：我的冲刺路线")
        name_row.addWidget(self.route_name, 1)
        rv.addLayout(name_row)
        self.route_table = QTableWidget(0, 3)
        self.route_table.setHorizontalHeaderLabels(["阶段名", "部分（逗号分隔，最多两个）", "事件"])
        self.route_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.route_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.route_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.route_table.verticalHeader().setVisible(False)
        self.route_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.route_table.setMinimumHeight(210)
        rv.addWidget(self.route_table, 1)
        row_buttons = QHBoxLayout()
        add_stage = QPushButton("添加阶段")
        add_stage.clicked.connect(lambda: self._add_stage_row())
        remove_stage = QPushButton("删除所选阶段")
        remove_stage.clicked.connect(self._remove_stage_row)
        row_buttons.addWidget(add_stage)
        row_buttons.addWidget(remove_stage)
        row_buttons.addStretch(1)
        save_route = QPushButton("保存路线")
        style_button(save_route, "blue-pill")
        save_route.clicked.connect(self._save_route)
        row_buttons.addWidget(save_route)
        rv.addLayout(row_buttons)
        self.route_status = QLabel("")
        self.route_status.setStyleSheet(f"color: {T.GREEN}; font-size: 12px;")
        rv.addWidget(self.route_status)
        help_text = QLabel(
            "每个阶段填 1–2 个部分名称，例如 B1,B2；程序按名称找同语言、同槽位的示例。\n"
            "事件1：适合两部分 C1,C2，动画结束后自动通过第一部分。\n"
            "事件2：适合单个 D1，并需同语言槽位 D2 作为替换内容。\n"
            "事件3：适合 D1,D2 两部分，并需同语言槽位 D3 替换第一部分。\n"
            "自建路线固定每阶段 20 分钟，沿用机会、衰减与加时规则；请确保所选语言具备所需示例。"
        )
        help_text.setObjectName("Muted")
        help_text.setWordWrap(True)
        rv.addWidget(help_text)
        split.addWidget(right)
        split.setSizes([240, 720])
        lay.addWidget(split, 1)
        return tab

    def refresh_routes(self) -> None:
        self._custom_routes = self.db.list_custom_routes()
        self.route_list.blockSignals(True)
        self.route_list.clear()
        for route in self._custom_routes:
            item = QListWidgetItem(f"{route.name}\n{' → '.join(s.name for s in route.stages)}")
            item.setData(Qt.ItemDataRole.UserRole, route.id)
            self.route_list.addItem(item)
        self.route_list.blockSignals(False)
        if self._custom_routes:
            self.route_list.setCurrentRow(0)
        else:
            self._route_id = None
            self.route_name.clear()
            self.route_table.setRowCount(0)
            self._add_stage_row("A", "A")

    def _selected_route(self):
        item = self.route_list.currentItem()
        if item is None:
            return None
        ident = item.data(Qt.ItemDataRole.UserRole)
        return next((r for r in self._custom_routes if r.id == ident), None)

    def _new_route(self) -> None:
        self.route_list.clearSelection()
        self.route_list.setCurrentItem(None)
        self._route_id = None
        self.route_name.clear()
        self.route_table.setRowCount(0)
        self._add_stage_row("A", "A")
        self.route_name.setFocus()

    def _add_stage_row(self, name: str = "", parts: str = "") -> None:
        row = self.route_table.rowCount()
        self.route_table.insertRow(row)
        self.route_table.setItem(row, 0, QTableWidgetItem(name))
        self.route_table.setItem(row, 1, QTableWidgetItem(parts))
        combo = QComboBox()
        for text, value in (
            ("无", None), ("事件1 · C1 自动过关", "event1"),
            ("事件2 · D1→D2", "event2"), ("事件3 · D1→D3", "event3"),
        ):
            combo.addItem(text, value)
        T.polish_combo(combo)
        self.route_table.setCellWidget(row, 2, combo)

    def _remove_stage_row(self) -> None:
        row = self.route_table.currentRow()
        if row < 0:
            row = self.route_table.rowCount() - 1
        if row >= 0:
            self.route_table.removeRow(row)

    def _load_selected_route(self, current, previous=None) -> None:
        route = self._selected_route()
        if route is None:
            return
        self._route_id = route.id
        self.route_name.setText(route.name)
        self.route_table.setRowCount(0)
        for stage in route.stages:
            row = self.route_table.rowCount()
            self._add_stage_row(stage.name, ",".join(p.label for p in stage.parts))
            combo = self.route_table.cellWidget(row, 2)
            idx = combo.findData(stage.event)
            combo.setCurrentIndex(max(0, idx))

    def _save_route(self) -> None:
        name = self.route_name.text().strip()
        if not name:
            QMessageBox.information(self, "缺少名称", "请先给自定义路线起一个名称。")
            return
        if self.route_table.rowCount() == 0:
            QMessageBox.information(self, "缺少阶段", "至少添加一个阶段。")
            return
        stages: list[dict] = []
        for row in range(self.route_table.rowCount()):
            name_item = self.route_table.item(row, 0)
            parts_item = self.route_table.item(row, 1)
            stage_name = name_item.text().strip() if name_item else ""
            raw = parts_item.text().strip() if parts_item else ""
            labels = [x.strip() for x in re.split(r"[,，、·\s]+", raw) if x.strip()]
            if not labels or len(labels) > 2:
                QMessageBox.warning(self, "部分数量不正确", f"第 {row + 1} 个阶段必须填写 1 个或 2 个部分名称。")
                return
            if not stage_name:
                stage_name = "·".join(labels)
            combo = self.route_table.cellWidget(row, 2)
            event = combo.currentData() if combo else None
            replacement = "D2" if event == "event2" else ("D3" if event == "event3" else None)
            stages.append({
                "name": stage_name,
                "parts": [{"label": label, "slot": label} for label in labels],
                "event": event,
                "replacement_slot": replacement,
            })
        try:
            saved = self.db.save_custom_route(route_id=getattr(self, "_route_id", None), name=name, stages=stages)
        except ValueError as exc:
            QMessageBox.warning(self, "无法保存", str(exc))
            return
        self._route_id = saved.id
        self.refresh_routes()
        for idx in range(self.route_list.count()):
            item = self.route_list.item(idx)
            if item.data(Qt.ItemDataRole.UserRole) == saved.id:
                self.route_list.setCurrentRow(idx)
                break
        self.data_changed.emit()
        self.route_status.setText("已保存。主页会显示它；若当前语言缺少所需示例，路线卡片会提示缺少的槽位。")

    def _delete_route(self) -> None:
        route = self._selected_route()
        if route is None:
            return
        answer = QMessageBox.question(self, "删除自定义路线？", f"确定删除“{route.name}”吗？",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_custom_route(route.id)
        self.refresh_routes()
        self.data_changed.emit()
