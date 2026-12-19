"""统一色彩、字体与样式表。"""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette


BG = "#0E1116"
BG_DEEP = "#090C11"
SURFACE = "#151A22"
CARD = "#1B222D"
CARD_2 = "#222B38"
BORDER = "#2B3544"
BORDER_LIGHT = "#3A475A"
TEXT = "#F2F5FA"
MUTED = "#8F9BAD"
FAINT = "#5C687A"
ACCENT = "#3B82F6"
ACCENT_HOVER = "#5B9BFF"
ACCENT_DOWN = "#2563EB"
GREEN = "#38D996"
GREEN_DARK = "#0E2A20"
RED = "#FF5D68"
RED_DARK = "#3B1820"
YELLOW = "#FFD166"
WHITE = "#F8FAFC"


def ui_font(size: int = 13, weight: int = 400) -> QFont:
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "Segoe UI", "Arial"])
    font.setPointSize(size)
    font.setWeight(QFont.Weight(weight))
    return font


def mono_font(size: int = 15, weight: int = 400) -> QFont:
    font = QFont()
    font.setFamilies(["Cascadia Mono", "JetBrains Mono", "Consolas", "Courier New"])
    font.setPointSize(size)
    font.setWeight(QFont.Weight(weight))
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


APP_QSS = f"""
QWidget {{
    color: {TEXT};
}}
QMainWindow, QDialog, QWidget#Root, QWidget#TypingRoot {{
    background: {BG};
}}
QFrame#Surface {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#Card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 13px;
}}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Faint {{ color: {FAINT}; }}
QLabel#Heading {{ font-size: 25px; font-weight: 800; color: {TEXT}; }}
QLabel#Subheading {{ font-size: 16px; font-weight: 700; color: {TEXT}; }}
QLabel#SectionLabel {{
    color: {MUTED}; font-size: 12px; font-weight: 700;
    letter-spacing: 1px;
}}
QComboBox {{
    background: {CARD}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 9px; padding: 8px 12px; min-height: 20px;
    selection-background-color: {ACCENT};
}}
QComboBox:hover {{ border-color: {BORDER_LIGHT}; }}
QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: #131A24; color: {TEXT}; border: 1px solid {BORDER_LIGHT};
    selection-background-color: #2A426A; selection-color: #FFFFFF;
    outline: none; padding: 4px;
}}
QComboBox QAbstractItemView::item {{
    background: #131A24; color: {TEXT}; min-height: 28px; padding: 4px 8px;
}}
QComboBox QAbstractItemView::item:hover {{
    background: #22344D; color: #FFFFFF;
}}
QComboBox QAbstractItemView::item:selected {{
    background: #2A426A; color: #FFFFFF;
}}
QPushButton {{
    background: {CARD}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 9px; padding: 8px 14px; font-weight: 600;
}}
QPushButton:hover {{ background: {CARD_2}; border-color: {BORDER_LIGHT}; }}
QPushButton:pressed {{ background: #18202B; }}
QPushButton:disabled {{ color: {FAINT}; background: #161C25; border-color: #232C39; }}
QPushButton#Ghost {{ background: transparent; border-color: transparent; color: {MUTED}; }}
QPushButton#Ghost:hover {{ background: {CARD}; color: {TEXT}; }}
QPushButton#Danger {{ color: {RED}; border-color: #56303A; background: #26181D; }}
QPushButton#Danger:hover {{ background: #351E25; border-color: {RED}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #384455; min-height: 30px; border-radius: 4px; }}
QScrollBar::handle:vertical:hover {{ background: #4B5B72; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #384455; min-width: 30px; border-radius: 4px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QToolTip {{
    background: #0B0F15; color: {TEXT}; border: 1px solid {BORDER_LIGHT};
    padding: 6px; border-radius: 6px;
}}
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser {{
    background: #0F141C; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 9px; padding: 9px; selection-background-color: {ACCENT};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QTextBrowser:focus {{ border-color: {ACCENT}; }}
QListWidget {{
    background: #10151D; border: 1px solid {BORDER}; border-radius: 10px;
    outline: none; padding: 5px;
}}
QListWidget::item {{ padding: 10px 8px; border-radius: 7px; margin: 2px; }}
QListWidget::item:selected {{ background: #263B5B; color: {TEXT}; }}
QListWidget::item:hover {{ background: {CARD}; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 12px; background: {SURFACE}; top: -1px; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 10px 20px; margin-right: 4px;
    border-bottom: 2px solid transparent; font-weight: 600;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTableWidget {{
    background: #10151D; alternate-background-color: #131A23; border: 1px solid {BORDER};
    border-radius: 9px; gridline-color: #222B38; selection-background-color: #263B5B;
}}
QHeaderView::section {{
    background: {CARD}; color: {MUTED}; border: none; padding: 8px; font-weight: 700;
}}
QCheckBox {{ spacing: 8px; color: {TEXT}; }}
QCheckBox::indicator {{ width: 17px; height: 17px; }}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 5px; }}
QMenu::item {{ padding: 7px 22px 7px 10px; border-radius: 5px; }}
QMenu::item:selected {{ background: #2A426A; }}
QMessageBox {{ background: {SURFACE}; }}
QSplitter::handle {{ background: transparent; width: 12px; }}
"""


def style_button(button, kind: str = "secondary") -> None:
    """为少量特殊按钮设置独立样式。"""
    if kind == "primary":
        button.setStyleSheet(f"""
            QPushButton {{ background: {ACCENT}; color: white; border: none;
                border-radius: 17px; padding: 0 28px; font-size: 30px; font-weight: 800; }}
            QPushButton:hover {{ background: {ACCENT_HOVER}; }}
            QPushButton:pressed {{ background: {ACCENT_DOWN}; }}
            QPushButton:disabled {{ background: #24344B; color: #6F819B; }}
        """)
    elif kind == "white":
        button.setStyleSheet(f"""
            QPushButton {{ background: {WHITE}; color: #0D1117; border: none;
                border-radius: 14px; padding: 0 24px; font-size: 22px; font-weight: 750; }}
            QPushButton:hover {{ background: #E7ECF3; }}
            QPushButton:pressed {{ background: #CFD7E3; }}
        """)
    elif kind == "blue-pill":
        button.setStyleSheet(f"""
            QPushButton {{ background: {ACCENT}; color: white; border: none;
                border-radius: 9px; padding: 9px 17px; font-weight: 700; }}
            QPushButton:hover {{ background: {ACCENT_HOVER}; }}
            QPushButton:disabled {{ background: #202B3A; color: #56657A; }}
        """)
    elif kind == "green-pill":
        button.setStyleSheet(f"""
            QPushButton {{ background: {GREEN}; color: #06150F; border: none;
                border-radius: 9px; padding: 9px 17px; font-weight: 800; }}
            QPushButton:hover {{ background: #62E9AF; }}
        """)
    elif kind == "danger":
        button.setStyleSheet(f"""
            QPushButton {{ background: #26181D; color: {RED}; border: 1px solid #56303A;
                border-radius: 9px; padding: 8px 14px; font-weight: 700; }}
            QPushButton:hover {{ background: #351E25; border-color: {RED}; }}
        """)
    elif kind == "ghost-dark":
        button.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: #B7C1D0; border: 1px solid #303B4D;
                border-radius: 11px; padding: 10px 18px; font-weight: 650; }}
            QPushButton:hover {{ background: #161D28; color: white; }}
        """)
    elif kind == "white-dark":
        button.setStyleSheet(f"""
            QPushButton {{ background: #F5F7FA; color: #10151D; border: none;
                border-radius: 11px; padding: 10px 18px; font-weight: 750; }}
            QPushButton:hover {{ background: #FFFFFF; }}
        """)


def polish_combo(combo) -> None:
    """显式给 QComboBox 自身、编辑框和弹出列表设置高对比度调色板。

    某些 Windows 主题不会把全局样式表应用到下拉弹层的 item 上，导致
    深色背景上出现深色文字。这里同时设置调色板和视图自身的样式作为兜底。
    """
    palette = combo.palette()
    palette.setColor(QPalette.ColorRole.Base, QColor("#131A24"))
    palette.setColor(QPalette.ColorRole.Button, QColor(CARD))
    palette.setColor(QPalette.ColorRole.Window, QColor(CARD))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#2A426A"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    combo.setPalette(palette)
    combo.setMaxVisibleItems(14)
    view = combo.view()
    view.setAutoFillBackground(True)
    view.setPalette(palette)
    view.setStyleSheet(f"""
        QListView {{
            background: #131A24; color: {TEXT}; border: 1px solid {BORDER_LIGHT};
            selection-background-color: #2A426A; selection-color: #FFFFFF;
            outline: none; padding: 4px;
        }}
        QListView::item {{
            background: #131A24; color: {TEXT}; min-height: 28px; padding: 4px 8px;
        }}
        QListView::item:hover {{
            background: #22344D; color: #FFFFFF;
        }}
        QListView::item:selected {{
            background: #2A426A; color: #FFFFFF;
        }}
    """)
    line_edit = combo.lineEdit()
    if line_edit is not None:
        line_edit.setStyleSheet(
            f"QLineEdit {{ background: {CARD}; color: {TEXT}; border: none; "
            f"padding: 0; selection-background-color: {ACCENT}; "
            f"selection-color: white; }}"
        )
