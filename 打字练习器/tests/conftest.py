from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from typing_trainer.ui.theme import APP_QSS, ui_font


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setFont(ui_font(13))
    app.setStyleSheet(APP_QSS)
    return app


@pytest.fixture
def main_window(qapp, tmp_path):
    from typing_trainer.main_window import MainWindow

    window = MainWindow(tmp_path / "ui.db")
    yield window
    window.close()
