"""应用入口。"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="CodeType 代码打字训练器")
    parser.add_argument("--db", default=None, help="使用指定的 SQLite 数据库（默认 data/typing.db）")
    args = parser.parse_args()
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication
    from .ui.theme import APP_QSS, ui_font

    app = QApplication(sys.argv)
    app.setApplicationName("CodeType")
    app.setOrganizationName("CodeType")
    app.setStyle("Fusion")
    app.setFont(ui_font(13))
    app.setStyleSheet(APP_QSS)
    icon_path = Path(__file__).resolve().parents[2] / "assets" / "icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    from .main_window import MainWindow

    window = MainWindow(args.db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
