"""应用控制器：串联内容库、数据库、主页和全屏打字页。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMainWindow, QMessageBox

from .content import ContentBook, builtin_routes, builtin_samples
from .engine import TypingEngine
from .storage import Database, now_iso
from .ui.home import HomePage
from .ui.report_dialog import ReportDialog
from .ui.settings_dialog import SettingsDialog
from .ui.typing_window import TypingWindow


class MainWindow(QMainWindow):
    def __init__(self, db_path: str | Path | None = None) -> None:
        super().__init__()
        self.db = Database(db_path)
        self.typing: TypingWindow | None = None
        self.settings_dialog: SettingsDialog | None = None
        self.setWindowTitle("CodeType · 代码打字训练器")
        self.setMinimumSize(1100, 720)
        self.resize(1440, 900)
        self.home = HomePage(self)
        self.setCentralWidget(self.home)
        self.home.settings_requested.connect(lambda: self.open_settings(0))
        self.home.history_requested.connect(lambda: self.open_settings(0))
        self.home.start_test_requested.connect(self.start_test)
        self.home.start_training_requested.connect(self.start_training)
        self.home.continue_requested.connect(self.continue_session)
        self.reload_content(preserve=False)

    # ------------------------------------------------------------------ 内容
    def load_book(self) -> ContentBook:
        return ContentBook(
            builtin_samples(),
            builtin_routes() + self.db.list_custom_routes(),
            self.db.list_custom_samples(),
        )

    def reload_content(self, preserve: bool = True) -> None:
        book = self.load_book()
        self.home.set_book(
            book,
            last_language=self.db.get_setting("last_language", "Python"),
            last_route=self.db.get_setting("last_route", "preset2"),
            saved_rows=self.db.list_saved(),
            reports=self.db.list_reports(),
            preserve=preserve,
        )
        self.home.language_changed_cb = lambda lang: self.db.set_setting("last_language", lang)
        self.home.route_changed_cb = lambda rid: self.db.set_setting("last_route", rid)

    def engine_from_snapshot(self, payload: dict) -> TypingEngine:
        return TypingEngine.from_dict(payload)

    # ------------------------------------------------------------------ 启动练习
    def start_training(self) -> None:
        if self.typing is not None:
            return
        sample = self.home.selected_sample()
        if sample is None:
            QMessageBox.information(self, "没有可用示例", "当前语言没有可用的训练示例，请先在设置中添加。")
            return
        self.db.set_setting("last_language", sample.language)
        engine = TypingEngine.for_sample(sample)
        self._launch(engine)

    def start_test(self) -> None:
        if self.typing is not None:
            return
        book = self.home.book
        route = self.home.selected_route()
        language = self.home.language_combo.currentText()
        if book is None or route is None:
            QMessageBox.information(self, "没有可用路线", "当前语言没有完整可用的测试路线，请选择其他语言或补充示例。")
            return
        if book.route_samples(route, language) is None:
            QMessageBox.warning(self, "缺少示例", "这条路线需要的示例并不完整，左下角的选择信息会提示缺少的槽位。")
            return
        try:
            engine = TypingEngine.for_route(route, language, book.pick)
        except ValueError as exc:
            QMessageBox.warning(self, "无法开始测试", str(exc))
            return
        self.db.set_setting("last_language", language)
        if route.builtin:
            self.db.set_setting("last_route", route.id)
        self._launch(engine)

    def continue_session(self, session_id: str) -> None:
        if self.typing is not None:
            return
        rows = self.db.list_saved()
        row = next((r for r in rows if r.id == session_id), None)
        if row is None:
            QMessageBox.information(self, "存档不存在", "这条存档可能已被删除。")
            self.reload_content(preserve=True)
            return
        try:
            engine = TypingEngine.from_dict(row.payload)
        except Exception as exc:
            QMessageBox.warning(self, "存档无法读取", f"这条存档已损坏，无法继续：{exc}")
            return
        self._launch(engine)

    def _launch(self, engine: TypingEngine) -> None:
        window = TypingWindow(self, engine)
        self.typing = window
        window.session_finished.connect(self.on_session_finished)
        window.leave_requested.connect(self.on_typing_left)
        window.checkpoint_changed.connect(lambda: self.home._rebuild_resumes())
        self.hide()
        window.start_session()

    def on_typing_left(self) -> None:
        window = self.typing
        self.typing = None
        if window is not None:
            window.deleteLater()
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.reload_content(preserve=True)

    def on_session_finished(self, engine: TypingEngine) -> None:
        report = engine.build_report(now_iso())
        self.db.save_report(report)
        self.db.delete_saved(engine.session_id)
        window = self.typing
        self.typing = None
        if window is not None:
            window.close()
            window.deleteLater()
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.reload_content(preserve=True)
        dialog = ReportDialog(report, self)
        # 让主页先完成一次重绘，再显示模态报告。
        QTimer.singleShot(80, dialog.exec)

    # ------------------------------------------------------------------ 设置
    def open_settings(self, tab: int = 0) -> None:
        if self.settings_dialog is not None:
            return
        dialog = SettingsDialog(self, self)
        self.settings_dialog = dialog
        dialog.tabs.setCurrentIndex(tab)
        dialog.data_changed.connect(lambda: self.reload_content(preserve=True))
        dialog.continue_requested.connect(self.continue_session)
        dialog.exec()
        self.settings_dialog = None
        # 设置可能新增了语言或路线；消失的已保存选择已经由 set_book 做回落。
        self.reload_content(preserve=True)
