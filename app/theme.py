"""配色与 QSS 样式表。CUR 为当前生效的配色（就地更新，供自绘控件读取）。"""
from __future__ import annotations

from string import Template

LIGHT = {
    "bg": "#F4F5F7",
    "surface": "#FFFFFF",
    "surface_alt": "#FAFBFC",
    "hover": "#F1F3F6",
    "border": "#E4E7EC",
    "grid": "#C6CBD4",
    "text": "#14181D",
    "sub": "#5A6472",
    "faint": "#8B95A3",
    "accent": "#2F6FED",
    "accent_soft": "#EAF0FE",
    "accent_text": "#FFFFFF",
    "danger": "#E5484D",
    "weekend": "#D9534F",
    "jieqi": "#0E9384",
    "shadow": "#00000010",
}

DARK = {
    "bg": "#141619",
    "surface": "#1C1F24",
    "surface_alt": "#20242A",
    "hover": "#262B32",
    "border": "#2E343C",
    "grid": "#3A4149",
    "text": "#F5F7FA",
    "sub": "#BFC7D2",
    "faint": "#98A2AE",
    "accent": "#5B8DEF",
    "accent_soft": "#233252",
    "accent_text": "#FFFFFF",
    "danger": "#F97066",
    "weekend": "#F38B84",
    "jieqi": "#4FD1C5",
    "shadow": "#00000030",
}

CUR: dict[str, str] = dict(LIGHT)
# 背景不透明度（1.0 = 完全不透明）。仅作用于背景绘制，文字/图标始终不透明。
ALPHA: float = 1.0

_QSS = Template(
    """
* { outline: none; }
QWidget {
    color: $text;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 10pt;
}
/* 半透明只作用于背景：主窗口背景透明，由各卡片自身带 alpha 绘制，
   文字与图标始终 100% 不透明（解决整体 setWindowOpacity 导致的文字发灰） */
QMainWindow { background: $bg_a; }
QDialog { background: $bg; }

QFrame#Card {
    background: $surface_a;
    border: 1px solid $border_a;
    border-radius: 14px;
}
QFrame#Sidebar {
    background: $surface_a;
    border: 1px solid $border_a;
    border-radius: 14px;
}
QTabWidget::pane { border: none; background: transparent; }
QTabBar::tab {
    background: transparent;
    color: $sub;
    padding: 7px 10px;
    border-radius: 8px;
    font-size: 11pt;
}
QTabBar::tab:selected { background: $accent_soft; color: $accent; }
QListWidget#TodoList { background: transparent; border: none; }
QFrame#TitleBar {
    background: $surface_a;
    border: 1px solid $border_a;
    border-radius: 12px;
}
/* 顶部滚动文本条（MarqueeLabel，自绘控件） */
QWidget#Ticker {
    font-size: 11pt;
    background: transparent;
    border: 1px dashed $border;
    border-radius: 8px;
}
QWidget#Ticker:hover {
    border: 1px solid $accent;
}
QToolButton#HeadIconBtn { font-size: 13pt; padding: 2px 6px; }
QToolButton#WinBtn { font-size: 11pt; padding: 4px 9px; }
QToolButton#CloseBtn { font-size: 11pt; padding: 4px 9px; }
QToolButton#CloseBtn:hover { background: $danger; color: #FFFFFF; }

QLabel { background: transparent; }
QLabel#MonthLabel {
    font-size: 17pt;
    font-weight: 600;
    color: $text;
}
QLabel#ClockLabel {
    font-size: 17pt;
    font-weight: 600;
    color: $text;
}
QLabel#YearLabel { font-size: 10pt; color: $sub; }
QLabel#DateTitle { font-size: 14pt; font-weight: 600; }
QLabel#DateSub { font-size: 9pt; color: $sub; }
QLabel#SectionTitle { font-size: 9pt; font-weight: 600; color: $sub; }
QLabel#Hint { font-size: 9pt; color: $sub; }
QLabel#Weekday { color: $sub; font-size: 9pt; font-weight: 600; }
QLabel#WeekdayWeekend { color: $weekend; font-size: 9pt; font-weight: 600; }

QPushButton {
    background: $surface;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 6px 14px;
    color: $text;
}
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $border; }
QPushButton#Primary {
    background: $accent;
    border: 1px solid $accent;
    color: $accent_text;
    font-weight: 600;
    padding: 8px 16px;
}
QPushButton#Primary:hover { background: $accent; border-color: $accent_text; }
QPushButton#Ghost {
    background: transparent;
    border: none;
    color: $sub;
    padding: 6px 8px;
}
QPushButton#Ghost:hover { color: $text; background: $hover; border-radius: 8px; }
QPushButton#DangerGhost {
    background: transparent;
    border: none;
    color: $danger;
    padding: 6px 10px;
}
QPushButton#DangerGhost:hover { background: $hover; border-radius: 8px; }

QToolButton {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 5px 10px;
    color: $text;
    font-size: 12pt;
}
QToolButton:hover { background: $hover; }

QLineEdit, QPlainTextEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: $accent;
    selection-color: $accent_text;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QDateEdit:focus, QTimeEdit:focus, QSpinBox:focus {
    border: 1px solid $accent;
    background: $surface;
}
QComboBox QAbstractItemView {
    background: $surface;
    border: 1px solid $border;
    border-radius: 8px;
    selection-background-color: $accent_soft;
    selection-color: $text;
    padding: 4px;
}

QListWidget {
    background: transparent;
    border: none;
}
QListWidget::item {
    border-radius: 10px;
    margin: 2px 0;
}
QListWidget::item:hover { background: $hover; }
QListWidget::item:selected { background: $accent_soft; }

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: $faint;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: $sub; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid $border;
    border-radius: 4px;
    background: $surface_alt;
}
QCheckBox::indicator:checked {
    background: $accent;
    border-color: $accent;
    image: none;
}

QMenu {
    background: $surface;
    border: 1px solid $border;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item { padding: 6px 22px; border-radius: 6px; }
QMenu::item:selected { background: $accent_soft; }

QToolTip {
    background: $surface;
    color: $text;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 4px 8px;
}

QScrollArea > QWidget > QWidget#AlmanacInner {
    background: $surface;
}
QScrollArea { background: $surface; }
QLabel#AlmanacTitle {
    font-size: 13pt;
    font-weight: 600;
    color: $text;
}
QLabel#AlmanacSub {
    font-size: 10pt;
    color: $sub;
}
QCheckBox#AlmanacToggle {
    font-size: 10pt;
    color: $sub;
    padding: 4px 0px 8px 0px;
}
QFrame#AlmanacYi, QFrame#AlmanacJi {
    border: 1px solid $border;
    border-radius: 10px;
    background: $surface_alt;
}
QLabel#AlmanacBoxHead {
    font-size: 12pt;
    font-weight: 600;
}
QFrame#AlmanacYi QLabel#AlmanacBoxHead { color: $accent; }
QFrame#AlmanacJi QLabel#AlmanacBoxHead { color: $danger; }
QLabel#AlmanacBoxBody {
    font-size: 10pt;
    color: $text;
}
QLabel#AlmanacDetail {
    font-size: 10pt;
    color: $sub;
    line-height: 150%;
}
QLabel#TermSectionTitle {
    font-size: 10pt;
    font-weight: 600;
    color: $sub;
    padding-top: 4px;
    border-top: 1px solid $border;
}
QPushButton#TermChip {
    background: $surface_alt;
    border: 1px solid $border;
    border-radius: 8px;
    color: $text;
    font-size: 9pt;
    padding: 5px 2px;
    text-align: center;
}
QPushButton#TermChip:hover { border: 1px solid $jieqi; }
QPushButton#TermChipCurrent {
    background: $accent_soft;
    border: 1px solid $jieqi;
    border-radius: 8px;
    color: $jieqi;
    font-size: 9pt;
    font-weight: 600;
    padding: 5px 2px;
    text-align: center;
}

QMessageBox { background: $surface; }
QCalendarWidget QWidget { alternate-background-color: $surface_alt; }
"""
)


def _rgba(hex_color: str, alpha: float) -> str:
    """#RRGGBB -> rgba(r, g, b, a)。Qt QSS 的 rgba() 第四个参数是 0-255 整数。"""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = round(max(0.0, min(1.0, alpha)) * 255)
    return f"rgba({r}, {g}, {b}, {a})"


def qss(palette: dict[str, str], alpha: float = 1.0) -> str:
    d = dict(palette)
    d["surface_a"] = _rgba(palette["surface"], alpha)
    d["surface_alt_a"] = _rgba(palette["surface_alt"], alpha)
    d["border_a"] = _rgba(palette["border"], alpha)
    # 完全不透明时主窗口要有底色；半透明时透出桌面，避免卡片背景二次叠加变实
    d["bg_a"] = palette["bg"] if alpha >= 0.999 else "transparent"
    return _QSS.substitute(**d)


def apply(app, dark: bool = False, alpha: float = 1.0) -> None:
    """alpha：背景不透明度（0.30–1.0）。文字/图标不受 alpha 影响，始终清晰。"""
    global CUR, ALPHA
    palette = DARK if dark else LIGHT
    CUR.clear()
    CUR.update(palette)
    ALPHA = max(0.30, min(1.0, float(alpha)))
    app.setStyleSheet(qss(palette, ALPHA))
