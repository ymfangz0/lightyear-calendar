"""主窗口：月视图 + 当日记事面板 + 托盘提醒。"""
from __future__ import annotations

import csv
import datetime as dt
import random

from PySide6.QtCore import QEvent, QPoint, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSystemTrayIcon,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from . import APP_NAME, ORG_NAME, almanac, icons, monthly_image, theme
from .almanac_panel import AlmanacPanel
from .db import CATEGORY_COLORS, Database
from .monthly_dialog import MonthlyTemplateDialog
from .daycell import DayCell
from .event_dialog import EventDialog
from .lunar import festival_label, lunar_full, lunar_label, weekday_cn
from .logo_badge import LogoBadge
from .marquee import MarqueeLabel
from .todo_panel import TodoPanel
from .weather import CITIES, DEFAULT_CITY, WeatherService, describe
from .weather_chip import WeatherChip

WEEK_HEADS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


class _ResizeHandle(QWidget):
    """无边框半透明窗口右下角的缩放手柄。

    Windows 下 startSystemResize() 依赖非客户区消息（WM_NCLBUTTONDOWN），
    对 FramelessWindowHint + WA_TranslucentBackground 窗口无效。
    这里改为手动拖拽：按下时记录全局坐标与窗口尺寸，移动时按位移直接
    resize，并用 grabMouse() 保证鼠标移出手柄后仍持续接收事件。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(26, 26)
        self.setCursor(Qt.SizeFDiagCursor)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setToolTip("拖动调整窗口大小")
        self._dragging = False
        self._origin = QPoint()
        self._start_size = QSize()

    def paintEvent(self, event) -> None:  # noqa: N802
        # 右下角三道斜纹：低调的可拖拽提示，深浅主题下均可见
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(150, 148, 142, 170))
        pen.setWidthF(1.3)
        p.setPen(pen)
        w, h = self.width(), self.height()
        for i in range(3):
            inset = 5 + i * 5
            p.drawLine(w - inset - 9, h - 3, w - 3, h - inset - 9)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        win = self.window()
        if event.button() == Qt.LeftButton and win is not None and not win.isMaximized():
            self._dragging = True
            self._origin = event.globalPosition().toPoint()
            self._start_size = QSize(win.width(), win.height())
            self.grabMouse()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._dragging:
            super().mouseMoveEvent(event)
            return
        win = self.window()
        if win is not None:
            delta = event.globalPosition().toPoint() - self._origin
            new_w = max(win.minimumWidth(), self._start_size.width() + delta.x())
            new_h = max(win.minimumHeight(), self._start_size.height() + delta.y())
            win.resize(new_w, new_h)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            self._dragging = False
            self.releaseMouse()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MarkManagerDialog(QDialog):
    """日期标记统一管理：应用、新建、停用/恢复、清除。"""

    def __init__(self, parent: QWidget, database: Database,
                 date: dt.date, current: str | None) -> None:
        super().__init__(parent)
        self.db = database
        self.date = date
        self.current = current or ""
        self.applied_label: str | None = None
        self.cleared = False
        self._loading = False

        self.setWindowTitle("自定义标记")
        self.setModal(True)
        self.setMinimumWidth(400)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)

        tip = QLabel(f"{date:%Y-%m-%d}  当前标记：{self.current or '无'}")
        tip.setObjectName("Hint")
        root.addWidget(tip)

        self.lst = QListWidget()
        self.lst.setObjectName("MarkList")
        self.lst.itemDoubleClicked.connect(self._apply_item)
        self.lst.itemChanged.connect(self._on_toggle)
        root.addWidget(self.lst, 1)

        note = QLabel("勾选 = 右键菜单可用；取消勾选 = 停用（含默认标记），已打标记不受影响")
        note.setObjectName("Hint")
        note.setWordWrap(True)
        root.addWidget(note)

        row = QHBoxLayout()
        btn_new = QPushButton("新建…")
        btn_new.clicked.connect(self._add)
        btn_clear = QPushButton("清除当前标记")
        btn_clear.clicked.connect(self._clear)
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(self.reject)
        btn_apply = QPushButton("应用到该日")
        btn_apply.setObjectName("Primary")
        btn_apply.clicked.connect(self._apply_selected)
        row.addWidget(btn_new)
        row.addWidget(btn_clear)
        row.addStretch(1)
        row.addWidget(btn_close)
        row.addWidget(btn_apply)
        root.addLayout(row)

        self._reload()

    def _reload(self) -> None:
        self._loading = True
        self.lst.clear()
        for opt in self.db.mark_options(include_hidden=True):
            label = opt["label"]
            item = QListWidgetItem(label + ("（默认）" if opt["builtin"] else ""))
            item.setData(Qt.UserRole, label)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked if opt["hidden"] else Qt.Checked)
            item.setForeground(QColor(opt["color"]))
            if label == self.current:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                item.setToolTip("当前日期已使用；双击可再次应用")
            self.lst.addItem(item)
        self._loading = False

    def _on_toggle(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        self.db.set_mark_option_hidden(
            str(item.data(Qt.UserRole)), item.checkState() != Qt.Checked
        )

    def _add(self) -> None:
        text, ok = QInputDialog.getText(
            self, "新建标记", "标记文本（建议 4 字以内）：", QLineEdit.Normal, ""
        )
        if not ok:
            return
        label = text.strip()[:8]
        if not label:
            return
        if not self.db.add_mark_option(label):
            QMessageBox.information(self, "新建标记", "该标记已存在。")
            return
        self._reload()
        for i in range(self.lst.count()):
            if self.lst.item(i).data(Qt.UserRole) == label:
                self.lst.setCurrentRow(i)
                break

    def _apply_item(self, item: QListWidgetItem) -> None:
        self.applied_label = str(item.data(Qt.UserRole))
        self.accept()

    def _apply_selected(self) -> None:
        item = self.lst.currentItem()
        if item is None:
            QMessageBox.information(self, "应用标记", "请先选择一个标记。")
            return
        self._apply_item(item)

    def _clear(self) -> None:
        self.cleared = True
        self.accept()


class WeatherCityDialog(QDialog):
    """切换天气城市：常用城市下拉 + 在线搜索，结果写入 self.selected。"""

    def __init__(self, parent: QWidget, service: WeatherService,
                 current: dict) -> None:
        super().__init__(parent)
        self.service = service
        self.selected = dict(current)
        self.setWindowTitle("切换天气城市")
        self.setMinimumWidth(380)

        root = QVBoxLayout(self)
        root.addWidget(QLabel("常用城市："))
        self.combo = QComboBox()
        for name, lat, lon in CITIES:
            self.combo.addItem(name, (name, lat, lon))
        idx = self.combo.findText(current.get("name", ""))
        if idx >= 0:
            self.combo.setCurrentIndex(idx)
        root.addWidget(self.combo)

        root.addSpacing(6)
        root.addWidget(QLabel("或搜索其他城市："))
        row = QHBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("输入城市名，如：洛阳")
        self.ed_search.returnPressed.connect(self._search)
        btn_search = QPushButton("搜索")
        btn_search.clicked.connect(self._search)
        row.addWidget(self.ed_search, 1)
        row.addWidget(btn_search)
        root.addLayout(row)

        self.lst = QListWidget()
        self.lst.itemClicked.connect(self._on_pick)
        self.lst.itemDoubleClicked.connect(lambda _item: self.accept())
        root.addWidget(self.lst)
        self.hint = QLabel("双击搜索结果，或选中后点“确定”。")
        self.hint.setObjectName("Hint")
        root.addWidget(self.hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, Qt.Horizontal, self
        )
        buttons.button(QDialogButtonBox.Ok).setText("确定")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        service.searched.connect(self._show_results)
        service.searchFailed.connect(lambda msg: self.hint.setText(f"搜索失败：{msg}"))

    def _search(self) -> None:
        keyword = self.ed_search.text().strip()
        if not keyword:
            return
        self.hint.setText("搜索中…")
        self.service.search(keyword)

    def _show_results(self, rows: list[dict]) -> None:
        self.lst.clear()
        for row in rows:
            name = row.get("name", "")
            lat, lon = row.get("lat"), row.get("lon")
            if not name or lat is None or lon is None:
                continue
            item = QListWidgetItem(f"{name}（{row.get('region', '')}）")
            item.setData(Qt.UserRole, {"name": name, "lat": float(lat), "lon": float(lon)})
            self.lst.addItem(item)
        self.hint.setText(
            f"找到 {self.lst.count()} 个结果；双击或选中后点“确定”。"
            if self.lst.count() else "未找到城市，可改用“常用城市”下拉。"
        )

    def _on_pick(self, item: QListWidgetItem) -> None:
        self.selected = dict(item.data(Qt.UserRole))

    def accept(self) -> None:
        item = self.lst.currentItem()
        if item is not None and self.lst.count():
            self._on_pick(item)
        else:
            data = self.combo.currentData()
            if data:
                self.selected = {"name": data[0], "lat": data[1], "lon": data[2]}
        super().accept()


class MainWindow(QMainWindow):
    def __init__(self, database: Database):
        super().__init__()
        self.db = database
        today = dt.date.today()
        self.today = today
        self.selected = today
        self.view_year, self.view_month = today.year, today.month
        # 主题偏好：无历史设置时默认深色；用户手动切换后记住选择
        self.settings = QSettings(ORG_NAME, APP_NAME)
        self.dark = bool(self.settings.value("ui/dark", True, type=bool))
        self._weather_on = bool(self.settings.value("weather/enabled", True, type=bool))
        self._weather_ready = False
        # 格子内干支：默认关闭，用户可在「黄历」页签开启
        self._almanac_cell = bool(self.settings.value("ui/almanac_cell", False, type=bool))
        # 月度台历底图：目录可被用户自定义；启动时扫描一次建立月份映射
        saved_dir = self.settings.value("monthly/dir", "", type=str)
        if not saved_dir:
            # 仅使用默认目录时做首次内置底图播种；用户自定义目录不写入
            monthly_image.seed_bundled_templates()
        self.monthly_store = monthly_image.MonthlyImageStore(saved_dir or None)
        self.monthly_store.scan()
        self.weather_service = WeatherService(self)
        self._tray_hinted = False
        self._really_quit = False
        self._search_kw = ""
        self._fired: set[str] = set()

        self.setWindowTitle("光年日历")
        self.setWindowIcon(icons.app_icon())
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        # 背景半透明、文字不透明：不使用 setWindowOpacity（它会让文字一起变淡）
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # 默认尺寸贴合内容：宽度 1280，高度取内容适配值 825px——此时标题栏、
        # 黄历详情与台历卡片均完整显示，卡片下方不留大面积空白；小屏幕上
        # clamp 到可用高度。窗口定位到屏幕顶部水平居中。
        screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            win_w = 1280
            win_h = min(825, max(640, avail.height()))
            self.resize(win_w, win_h)
            self.move(avail.left() + max(0, (avail.width() - win_w) // 2), avail.top())
        else:
            self.resize(1280, 825)
        self.setMinimumSize(960, 640)

        # 面板开合：首次运行默认展开，之后沿用用户上次选择
        self._side_open = bool(self.settings.value("ui/side_open", True, type=bool))
        self._side_date: dt.date | None = None
        self._ticker_on = True
        self._ticker_texts: list[str] = []
        self.bar: QFrame | None = None

        self._build_ui()
        self._build_shortcuts()
        self._build_tray()
        self._build_timers()

        self._load_ticker()
        # 右侧面板：首次运行默认展开并显示黄历，之后沿用用户上次的开合选择
        self.side.setVisible(self._side_open)
        self.btn_side.setChecked(self._side_open)
        self.side_tabs.setCurrentIndex(0)
        self._set_opacity(int(self.settings.value("ui/opacity", 100)))
        self._sync_weather_visibility()

        self.refresh_all()
        if self._ticker_on and self._ticker_texts:
            self._ticker_next()

    # ================================================================== UI
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(10, 8, 10, 2)
        outer.setSpacing(8)
        outer.addWidget(self._build_titlebar())

        content = QHBoxLayout()
        content.setContentsMargins(4, 0, 4, 2)
        content.setSpacing(14)
        content.addWidget(self._build_calendar_card(), 1)
        self.side = self._build_sidebar()
        content.addWidget(self.side)
        outer.addLayout(content, 1)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.addStretch(1)
        bottom.addWidget(_ResizeHandle(central))
        outer.addLayout(bottom)

    def _build_titlebar(self) -> QWidget:
        """无边框窗口的自定义标题栏：2/3 宽的文本框 + 随机文本按钮 + 窗口按钮。"""
        bar = QFrame()
        bar.setObjectName("TitleBar")
        bar.setFixedHeight(44)
        bar.installEventFilter(self)
        self.bar = bar

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 6, 10, 6)
        lay.setSpacing(6)

        # 品牌标识：光年日历（置于天气胶囊之前）
        self.logo = LogoBadge()
        lay.addWidget(self.logo)

        self.lbl_weather = WeatherChip()
        self.lbl_weather.clicked.connect(lambda: self._weather_menu(
            self.lbl_weather.mapToGlobal(self.lbl_weather.rect().center())))
        self.lbl_weather.setToolTip("点击查看 / 切换城市；30 分钟自动刷新")
        lay.addWidget(self.lbl_weather)
        self.lbl_weather.hide()  # 无实时数据时完全隐藏，不留空胶囊

        self.ticker = MarqueeLabel()
        self.ticker.setObjectName("Ticker")
        self.ticker.setToolTip("双击快速编辑当前文本；点 ⚙ 配置多条随机轮播")
        self.ticker.doubleClicked.connect(self._quick_edit_ticker)
        lay.addWidget(self.ticker, 1)

        btn_ticker = self._win_button("⚙", "滚动文本设置（可输入多条，滚完一条自动换下一条）")
        btn_ticker.clicked.connect(self._config_ticker)
        self.btn_min = self._win_button("─", "最小化")
        self.btn_min.clicked.connect(self.showMinimized)
        self.btn_max = self._win_button("▢", "最大化 / 还原")
        self.btn_max.clicked.connect(self._toggle_max)
        btn_close = self._win_button("✕", "关闭（最小化到托盘）")
        btn_close.setObjectName("CloseBtn")
        btn_close.clicked.connect(self.close)

        for b in (btn_ticker, self.btn_min, self.btn_max, btn_close):
            lay.addWidget(b)
        return bar

    def _win_button(self, text: str, tip: str) -> QToolButton:
        b = QToolButton()
        b.setText(text)
        b.setToolTip(tip)
        b.setObjectName("WinBtn")
        b.setCursor(Qt.PointingHandCursor)
        return b

    def eventFilter(self, obj, event) -> bool:
        # 标题栏拖动移动窗口
        bar = getattr(self, "bar", None)
        if bar is not None and obj is bar and event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            handle = self.windowHandle()
            if handle is not None and not self.isMaximized():
                handle.startSystemMove()
            return True
        return super().eventFilter(obj, event)

    def _toggle_max(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _build_calendar_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(6)

        self.lbl_month = QLabel()
        self.lbl_month.setObjectName("MonthLabel")
        # 固定尺寸策略：侧栏展开时头部变窄也不被压缩截断
        self.lbl_month.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        head.addWidget(self.lbl_month)
        head.addSpacing(4)

        self.btn_prev = QToolButton()
        self.btn_prev.setText("‹")
        self.btn_prev.setToolTip("上一月")
        self.btn_prev.clicked.connect(lambda: self.shift_month(-1))
        self.btn_next = QToolButton()
        self.btn_next.setText("›")
        self.btn_next.setToolTip("下一月")
        self.btn_next.clicked.connect(lambda: self.shift_month(1))

        self.btn_today = QPushButton("今天")
        self.btn_today.setToolTip("回到今天 (Ctrl+T)")
        self.btn_today.clicked.connect(self.goto_today)

        head.addWidget(self.btn_prev)
        head.addWidget(self.btn_next)
        head.addWidget(self.btn_today)

        # 实时时钟（与月份标题同字号，精确到秒，12 小时制 AM/PM）
        self.lbl_clock = QLabel()
        self.lbl_clock.setObjectName("ClockLabel")
        self.lbl_clock.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        self.lbl_clock.setToolTip("当前时间")
        head.addWidget(self.lbl_clock)

        head.addStretch(1)

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索记事…")
        self.ed_search.setClearButtonEnabled(True)
        self.ed_search.setMinimumWidth(95)
        self.ed_search.setMaximumWidth(190)
        self.ed_search.textChanged.connect(self._on_search_text)

        self.btn_export = QToolButton()
        self.btn_export.setText("⇩")
        self.btn_export.setObjectName("HeadIconBtn")
        self.btn_export.setToolTip("记事导出：从最早记录起导出全部记事为 CSV")
        self.btn_export.clicked.connect(self.export_csv)

        self.btn_theme = QToolButton()
        self.btn_theme.setObjectName("HeadIconBtn")
        self.btn_theme.setText("☀" if self.dark else "☾")
        self.btn_theme.setToolTip("切换深色 / 浅色")
        self.btn_theme.clicked.connect(self.toggle_theme)

        self.btn_side = QToolButton()
        self.btn_side.setText("记事面板")
        self.btn_side.setToolTip("显示 / 隐藏右侧面板")
        self.btn_side.setCheckable(True)
        self.btn_side.setStyleSheet("font-size:10pt;")
        self.btn_side.clicked.connect(self._toggle_side)

        self.btn_alpha = QToolButton()
        self.btn_alpha.setObjectName("HeadIconBtn")
        self.btn_alpha.setText("◐")
        self.btn_alpha.setToolTip("设置窗口透明度")
        self.btn_alpha.clicked.connect(self._show_opacity_menu)

        head.addWidget(self.ed_search)
        head.addWidget(self.btn_side)
        head.addWidget(self.btn_alpha)
        head.addWidget(self.btn_theme)
        head.addWidget(self.btn_export)
        lay.addLayout(head)

        week = QHBoxLayout()
        week.setSpacing(6)
        for i, text in enumerate(WEEK_HEADS):
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setObjectName("WeekdayWeekend" if i >= 5 else "Weekday")
            week.addWidget(lbl, 1)
        lay.addLayout(week)

        grid = QGridLayout()
        grid.setSpacing(6)
        self.cells: list[DayCell] = []
        for idx in range(42):
            cell = DayCell()
            cell.clicked.connect(self.on_cell_clicked)
            cell.doubleClicked.connect(self.on_cell_double_clicked)
            cell.markerClicked.connect(self.on_marker_clicked)
            cell.rightClicked.connect(self.on_cell_right_clicked)
            grid.addWidget(cell, idx // 7, idx % 7)
            self.cells.append(cell)
        lay.addLayout(grid, 1)
        return card

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(340)
        root = QVBoxLayout(side)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(0)

        self.side_tabs = QTabWidget()
        self.side_tabs.setObjectName("SideTabs")
        page_events = QWidget()
        lay = QVBoxLayout(page_events)
        lay.setContentsMargins(10, 12, 10, 8)
        lay.setSpacing(10)

        self.lbl_date = QLabel()
        self.lbl_date.setObjectName("DateTitle")
        self.lbl_datesub = QLabel()
        self.lbl_datesub.setObjectName("DateSub")

        self.btn_new = QPushButton("＋  新建记事")
        self.btn_new.setObjectName("Primary")
        self.btn_new.setToolTip("新建记事 (Ctrl+N)")
        self.btn_new.clicked.connect(lambda: self.new_event(self.selected))

        lay.addWidget(self.lbl_date)
        lay.addWidget(self.lbl_datesub)
        lay.addSpacing(4)
        lay.addWidget(self.btn_new)
        lay.addSpacing(2)

        self.lbl_section = QLabel("当日记事")
        self.lbl_section.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_section)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setWordWrap(True)
        self.list.itemDoubleClicked.connect(lambda _i: self.edit_selected())
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._list_menu)
        lay.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        self.btn_edit = QPushButton("编辑")
        self.btn_edit.setObjectName("Ghost")
        self.btn_edit.clicked.connect(self.edit_selected)
        self.btn_del = QPushButton("删除")
        self.btn_del.setObjectName("DangerGhost")
        self.btn_del.clicked.connect(self.delete_selected)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("Hint")
        bottom.addWidget(self.btn_edit)
        bottom.addWidget(self.btn_del)
        bottom.addStretch(1)
        bottom.addWidget(self.lbl_count)
        lay.addLayout(bottom)

        self.todo_panel = TodoPanel(self.db)
        self.almanac_panel = AlmanacPanel(
            cell_toggle=self._set_almanac_cell, initial=self._almanac_cell,
            monthly_store=self.monthly_store,
        )
        # 黄历置顶：面板打开即默认显示，并跟随当前选中日期
        self.side_tabs.addTab(self.almanac_panel, "黄历")
        self.side_tabs.addTab(page_events, "当日记事")
        self.side_tabs.addTab(self.todo_panel, "重要待办")
        root.addWidget(self.side_tabs)
        return side

    def _build_shortcuts(self) -> None:
        def bind(key: str, slot) -> None:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(slot)

        bind("Ctrl+N", lambda: self.new_event(self.selected))
        bind("Ctrl+F", self._focus_search)
        bind("Ctrl+T", self.goto_today)
        # 用 PageUp/PageDown 翻月，避免与输入框里的方向键冲突
        bind("PgUp", lambda: self.shift_month(-1))
        bind("PgDown", lambda: self.shift_month(1))

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu()
        act_show = QAction("显示主窗口", self)
        act_show.triggered.connect(self._show_window)
        act_new = QAction("新建记事", self)
        act_new.triggered.connect(lambda: (self._show_window(), self.new_event(self.selected)))
        act_weather = QAction("显示天气", self)
        act_weather.setCheckable(True)
        act_weather.setChecked(self._weather_on)
        act_weather.triggered.connect(self._set_weather_enabled)
        act_monthly = QAction("月度台历模板", self)
        act_monthly.triggered.connect(self._show_monthly_dialog)
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_show)
        menu.addAction(act_new)
        menu.addAction(act_weather)
        menu.addAction(act_monthly)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("桌面日历")
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
            QApplication.instance().setQuitOnLastWindowClosed(False)
        else:
            QApplication.instance().setQuitOnLastWindowClosed(True)

    def _build_timers(self) -> None:
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(220)
        self.search_timer.timeout.connect(self._apply_search)

        self.tick_timer = QTimer(self)
        self.tick_timer.setInterval(30_000)
        self.tick_timer.timeout.connect(self._tick)
        self.tick_timer.start()

        # 时钟：每秒刷新
        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(1_000)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start()
        self._update_clock()

        # 天气：启动时延迟请求，之后每 30 分钟刷新
        self.weather_service.updated.connect(self._on_weather_updated)
        self.weather_service.failed.connect(self._on_weather_failed)
        self.weather_timer = QTimer(self)
        self.weather_timer.setInterval(30 * 60 * 1000)
        self.weather_timer.timeout.connect(self._refresh_weather)
        self.weather_timer.start()
        QTimer.singleShot(1_000, self._refresh_weather)

        # 文本滚完一条、完全消失后自动切换下一条（由 MarqueeLabel.cycleDone 驱动）
        self.ticker.cycleDone.connect(self._ticker_next)

    # ================================================================== 刷新
    def refresh_all(self) -> None:
        self.refresh_grid()
        self.refresh_side()

    def refresh_grid(self) -> None:
        first = dt.date(self.view_year, self.view_month, 1)
        start = first - dt.timedelta(days=first.weekday())
        counts = self.db.month_counts(self.view_year, self.view_month)
        marks = self.db.month_marks(self.view_year, self.view_month)
        mark_colors = {o["label"]: o["color"] for o in self.db.mark_options(include_hidden=True)}
        for i, cell in enumerate(self.cells):
            d = start + dt.timedelta(days=i)
            cats = counts.get(d.isoformat(), [])
            mark = marks.get(d.isoformat(), "")
            cell.set_data(
                d,
                in_month=(d.month == self.view_month and d.year == self.view_year),
                is_today=(d == dt.date.today()),
                selected=(d == self.selected),
                lunar=lunar_label(d),
                festival=festival_label(d),
                dot_colors=[CATEGORY_COLORS.get(c, "#8A9099") for c in cats],
                mark=mark,
                mark_color=mark_colors.get(mark, "#6B7280"),
                ganzhi=almanac.cell_text(d) if self._almanac_cell else "",
                jieqi=almanac.jieqi_of(d),
                almanac_tip=almanac.tooltip_text(d),
            )
        self.lbl_month.setText(f"{self.view_year}年{self.view_month}月")

    def _set_almanac_cell(self, enabled: bool) -> None:
        """黄历页签开关：控制格子内是否显示干支，设置持久化。"""
        enabled = bool(enabled)
        if enabled == self._almanac_cell:
            return
        self._almanac_cell = enabled
        self.settings.setValue("ui/almanac_cell", enabled)
        self.refresh_grid()

    def refresh_side(self) -> None:
        self.list.clear()
        # 黄历页签始终跟随当前选中日期，与搜索状态无关
        self.almanac_panel.set_date(self.selected)
        if self._search_kw:
            rows = self.db.search(self._search_kw)
            self.lbl_section.setText(f"搜索结果（{len(rows)}）")
            self.lbl_date.setText(f"搜索：{self._search_kw}")
            self.lbl_datesub.setText("双击结果可编辑，清空搜索框返回月视图")
            for ev in rows:
                d = dt.date.fromisoformat(ev["date"])
                self._add_item(ev, prefix=f"{d.month}月{d.day}日")
            self.lbl_count.setText(f"共 {len(rows)} 项")
        else:
            self.lbl_section.setText("当日记事")
            d = self.selected
            self.lbl_date.setText(f"{d.month} 月 {d.day} 日   {weekday_cn(d)}")
            self.lbl_datesub.setText(lunar_full(d))
            rows = self.db.by_date(d)
            for ev in rows:
                self._add_item(ev)
            self.lbl_count.setText(f"共 {len(rows)} 项")
            if not rows:
                item = QListWidgetItem()
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setSizeHint(QSize(0, 46))
                self.list.addItem(item)
                hint = QLabel("这一天还没有记事，点击「新建记事」或双击日历格子添加")
                hint.setObjectName("Hint")
                hint.setWordWrap(True)
                hint.setContentsMargins(10, 6, 10, 6)
                self.list.setItemWidget(item, hint)

    def _add_item(self, ev: dict, prefix: str = "") -> None:
        color = CATEGORY_COLORS.get(ev.get("category") or "其他", "#8A9099")
        item = QListWidgetItem()
        item.setData(Qt.UserRole, ev["id"])
        item.setSizeHint(QSize(0, 60))
        self.list.addItem(item)

        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(8, 6, 8, 6)
        h.setSpacing(10)

        bar = QFrame()
        bar.setFixedWidth(3)
        bar.setFixedHeight(32)
        bar.setStyleSheet(f"background:{color}; border-radius:1.5px;")

        v = QVBoxLayout()
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)

        title = QLabel(ev["title"])
        tf = QFont(title.font())
        tf.setPointSizeF(10.5)
        tf.setBold(True)
        title.setFont(tf)
        title.setTextInteractionFlags(Qt.NoTextInteraction)

        bits = []
        if prefix:
            bits.append(prefix)
        bits.append("全天" if ev["all_day"] else (ev.get("start_time") or ""))
        bits.append(ev.get("category") or "")
        if int(ev.get("remind_minutes", -1)) >= 0:
            bits.append("提醒")
        meta_text = "  ·  ".join([b for b in bits if b])
        if ev.get("note"):
            note = ev["note"].replace("\n", " ")
            meta_text += "    " + (note[:26] + "…" if len(note) > 26 else note)
        meta = QLabel(meta_text)
        meta.setObjectName("Hint")

        v.addWidget(title)
        v.addWidget(meta)
        h.addWidget(bar, 0, Qt.AlignTop)
        h.addLayout(v, 1)
        self.list.setItemWidget(item, row)

    # ================================================================== 交互
    def wheelEvent(self, event) -> None:
        """鼠标滚轮：向上滚上一月，向下滚下一月（列表区域仍由其自身处理滚动）。"""
        self.shift_month(-1 if event.angleDelta().y() > 0 else 1)
        event.accept()

    def shift_month(self, delta: int) -> None:
        m = self.view_month + delta
        y = self.view_year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        self.view_year, self.view_month = y, m
        self.refresh_grid()

    def goto_today(self) -> None:
        today = dt.date.today()
        self.today = today
        self.selected = today
        self.view_year, self.view_month = today.year, today.month
        self.ed_search.clear()
        self.refresh_all()

    def on_cell_clicked(self, date: dt.date) -> None:
        if self._search_kw:
            self.ed_search.clear()
        self.selected = date
        self.side_tabs.setCurrentIndex(0)
        if date.month != self.view_month or date.year != self.view_year:
            self.view_year, self.view_month = date.year, date.month
        self.refresh_all()

    def on_cell_double_clicked(self, date: dt.date) -> None:
        self.selected = date
        self.refresh_all()
        self.new_event(date)

    def new_event(self, date: dt.date | None = None) -> None:
        dlg = EventDialog(self, default_date=date or self.selected)
        if dlg.exec() != QDialog.Accepted:
            return
        ev = dlg.value()
        self.db.add(ev)
        new_date = dt.date.fromisoformat(ev["date"])
        self.selected = new_date
        self.view_year, self.view_month = new_date.year, new_date.month
        self.refresh_all()

    def _current_id(self) -> int | None:
        item = self.list.currentItem()
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def edit_selected(self) -> None:
        eid = self._current_id()
        if eid is None:
            return
        ev = self.db.get(int(eid))
        if not ev:
            return
        dlg = EventDialog(self, event=ev)
        if dlg.exec() != QDialog.Accepted:
            return
        if dlg.delete_requested():
            self.db.delete(int(eid))
        else:
            self.db.update(int(eid), dlg.value())
        self.refresh_all()

    def delete_selected(self) -> None:
        eid = self._current_id()
        if eid is None:
            return
        if QMessageBox.question(self, "删除记事", "确定删除这条记事吗？",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.db.delete(int(eid))
        self.refresh_all()

    def _list_menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if item is None or item.data(Qt.UserRole) is None:
            return
        self.list.setCurrentItem(item)
        menu = QMenu(self)
        menu.addAction("编辑", self.edit_selected)
        menu.addAction("删除", self.delete_selected)
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def _focus_search(self) -> None:
        self.ed_search.setFocus()
        self.ed_search.selectAll()

    # ================================================================== 面板与透明度
    def _set_side_visible(self, visible: bool) -> None:
        self._side_open = visible
        # 记录面板开合偏好，首次运行默认展开，之后沿用用户上次选择
        self.settings.setValue("ui/side_open", visible)
        if visible:
            # 面板打开即定位到黄历页（索引 0），并同步当前选中日期
            self.side_tabs.setCurrentIndex(0)
            self.almanac_panel.set_date(self.selected)
        self.side.setVisible(visible)
        self.btn_side.setChecked(visible)

    def _toggle_side(self) -> None:
        self._set_side_visible(not self.side.isVisible())

    def on_marker_clicked(self, date: dt.date) -> None:
        """点击单元格右上角记事标记：展开该日记事面板；再次点击同一标记收起。"""
        if self.side.isVisible() and self._side_date == date:
            self._set_side_visible(False)
            return
        self._side_date = date
        self.on_cell_clicked(date)
        if not self.side.isVisible():
            self._set_side_visible(True)

    # ================================================================== 日期标记
    def on_cell_right_clicked(self, date: dt.date, gpos) -> None:
        current = self.db.get_day_mark(date)
        menu = QMenu(self)
        head = menu.addAction(
            f"{date:%Y-%m-%d}  标记" + (f"：{current}" if current else "")
        )
        head.setEnabled(False)
        menu.addSeparator()
        menu.addAction("自定义标记…", lambda: self._manage_mark(date))
        menu.addSeparator()
        menu.addAction("新建记事…", lambda: self.new_event(date))
        menu.exec(gpos)

    def _manage_mark(self, date: dt.date) -> None:
        dlg = MarkManagerDialog(self, self.db, date, self.db.get_day_mark(date))
        if dlg.exec() != QDialog.Accepted:
            return
        if dlg.cleared:
            self._clear_mark(date)
        elif dlg.applied_label:
            self._set_day_mark(date, dlg.applied_label)

    def _set_day_mark(self, date: dt.date, label: str) -> None:
        self.db.set_day_mark(date, label)
        self.refresh_grid()

    def _clear_mark(self, date: dt.date) -> None:
        self.db.clear_day_mark(date)
        self.refresh_grid()

    # ================================================================== 标题栏随机文本
    def _load_ticker(self) -> None:
        val = self.settings.value("ui/ticker_texts", "")
        if isinstance(val, str):
            texts = [val] if val else []
        else:
            texts = [str(t) for t in (val or [])]
        self._ticker_texts = [t for t in texts if str(t).strip()]
        self._ticker_on = bool(self.settings.value("ui/ticker_on", True, type=bool))
        self.ticker.setText(str(self.settings.value("ui/ticker_last", "")))

    def _ticker_next(self) -> None:
        if not self._ticker_on or not self._ticker_texts:
            return
        if len(self._ticker_texts) == 1:
            self.ticker.setText(self._ticker_texts[0])
            return
        # 多条时随机换下一条，且避免与当前这条相同
        choices = [t for t in self._ticker_texts if t != self.ticker.text()]
        self.ticker.setText(random.choice(choices or self._ticker_texts))

    def _quick_edit_ticker(self) -> None:
        """双击滚动条：快速编辑当前文本，并加入轮播列表。"""
        text, ok = QInputDialog.getMultiLineText(
            self, "编辑展示文本", "文本内容：", self.ticker.text())
        if not ok:
            return
        text = text.strip()
        if not text:
            return
        if text not in self._ticker_texts:
            self._ticker_texts.append(text)
            self.settings.setValue("ui/ticker_texts", self._ticker_texts)
        self.settings.setValue("ui/ticker_last", text)
        self.ticker.setText(text)

    def _config_ticker(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("随机文本设置")
        dlg.setMinimumSize(460, 380)
        v = QVBoxLayout(dlg)
        tip = QLabel("每行一条文本；开启后每条文本从右往左缓慢滚动，滚完并消失后自动换下一条。")
        tip.setWordWrap(True)
        tip.setObjectName("Hint")
        edit = QPlainTextEdit("\n".join(self._ticker_texts))
        edit.setPlaceholderText("例如：\n今日事今日毕\n15:00 项目评审\n距离周末还有 2 天")
        chk = QCheckBox("开启随机轮播")
        chk.setChecked(self._ticker_on)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("保存")
        bb.button(QDialogButtonBox.Cancel).setText("取消")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(tip)
        v.addWidget(edit, 1)
        v.addWidget(chk)
        v.addWidget(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        self._ticker_texts = [ln.strip() for ln in edit.toPlainText().splitlines() if ln.strip()]
        self._ticker_on = chk.isChecked()
        self.settings.setValue("ui/ticker_texts", self._ticker_texts)
        self.settings.setValue("ui/ticker_on", self._ticker_on)
        if self._ticker_on and self._ticker_texts:
            self._ticker_next()

    # ------------------------------------------------------------------ 天气
    def _weather_city(self) -> dict:
        name = str(self.settings.value("weather/city", DEFAULT_CITY["name"]))
        try:
            lat = float(self.settings.value("weather/lat", DEFAULT_CITY["lat"]))
            lon = float(self.settings.value("weather/lon", DEFAULT_CITY["lon"]))
        except (TypeError, ValueError):
            return dict(DEFAULT_CITY)
        return {"name": name, "lat": lat, "lon": lon}

    def _sync_weather_visibility(self) -> None:
        """仅在「用户开启」且「本次成功取到实时数据」时显示天气胶囊。"""
        self.lbl_weather.setVisible(self._weather_on and self._weather_ready)

    def _weather_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(f"当前城市：{self._weather_city()['name']}").setEnabled(False)
        menu.addSeparator()
        menu.addAction("刷新天气", self._refresh_weather)
        menu.addAction("切换城市…", self._choose_city)
        act = menu.addAction("显示天气")
        act.setCheckable(True)
        act.setChecked(self._weather_on)
        act.triggered.connect(self._set_weather_enabled)
        menu.exec(pos)

    def _set_weather_enabled(self, enabled: bool) -> None:
        was_on = self._weather_on
        self._weather_on = bool(enabled)
        self.settings.setValue("weather/enabled", self._weather_on)
        if self._weather_on and not was_on:
            self._weather_ready = False  # 重新开启后等新数据，不显示旧天气
        self._sync_weather_visibility()
        if self._weather_on:
            self._refresh_weather()
        else:
            self.almanac_panel.set_weather(None)

    def _choose_city(self) -> None:
        dialog = WeatherCityDialog(self, self.weather_service, self._weather_city())
        if dialog.exec() != QDialog.Accepted:
            return
        city = dialog.selected
        self.settings.setValue("weather/city", city["name"])
        self.settings.setValue("weather/lat", city["lat"])
        self.settings.setValue("weather/lon", city["lon"])
        self.settings.sync()
        self._weather_ready = False
        self._sync_weather_visibility()
        self._refresh_weather()

    def _refresh_weather(self) -> None:
        if not self._weather_on:
            return
        city = self._weather_city()
        self.weather_service.fetch(city["name"], city["lat"], city["lon"])

    def _on_weather_updated(self, data: dict) -> None:
        self._render_weather(data)
        self._weather_ready = True
        self._sync_weather_visibility()
        # 同步到黄历面板台历底图的叠加信息
        self.almanac_panel.set_weather(dict(data))

    def _on_weather_failed(self, _msg: str) -> None:
        # 网络不通：不显示整体天气预报，待下次自动刷新成功后再出现
        self._weather_ready = False
        self._sync_weather_visibility()
        self.almanac_panel.set_weather(None)

    def _render_weather(self, data: dict) -> None:
        temp = data.get("temp")
        if temp is None:
            self._weather_ready = False
            self._sync_weather_visibility()
            return
        icon_key = describe(data.get("code"))[0]
        # 城市名以本地设置为准：它本就是本地配置项，接口字段仅兜底。
        # 这样即使接口链路缺失 name/city，胶囊也始终显示当前城市。
        name = self._weather_city()["name"] or data.get("name") or data.get("city", "")
        text = data.get("text", "")
        tip = f"{name} {text}\n当前 {round(temp)}°C"
        high, low = data.get("high"), data.get("low")
        if high is not None and low is not None:
            tip += f"，今日 {round(low)}° ~ {round(high)}°"
        tip += "\n点击：切换城市 / 刷新 / 隐藏"
        self.lbl_weather.set_weather(icon_key, f"{name} {round(temp)}° {text}", tip)

    def _set_opacity(self, value: int) -> None:
        """只让背景半透明：重刷带 alpha 的 QSS，文字/图标保持全不透明。"""
        self._opacity = max(30, min(100, int(value)))
        self.settings.setValue("ui/opacity", self._opacity)
        theme.apply(QApplication.instance(), self.dark, self._opacity / 100.0)
        chip = getattr(self, "lbl_weather", None)
        if chip is not None:
            chip.update()
        for cell in self.cells:
            cell.update()
        if getattr(self, "lbl_opacity", None) is not None:
            self.lbl_opacity.setText(f"{self._opacity}%")

    def _opacity_widget(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(8)
        cap = QLabel("窗口透明度")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(30, 100)
        slider.setValue(self._opacity)
        slider.setFixedWidth(170)
        self.lbl_opacity = QLabel(f"{self._opacity}%")
        self.lbl_opacity.setObjectName("Hint")
        slider.valueChanged.connect(self._set_opacity)
        lay.addWidget(cap)
        lay.addWidget(slider, 1)
        lay.addWidget(self.lbl_opacity)
        return w

    def _show_opacity_menu(self) -> None:
        menu = QMenu(self)
        act = QWidgetAction(menu)
        act.setDefaultWidget(self._opacity_widget())
        menu.addAction(act)
        menu.exec(self.btn_alpha.mapToGlobal(self.btn_alpha.rect().bottomLeft()))

    def _show_monthly_dialog(self) -> None:
        self._show_window()
        dlg = MonthlyTemplateDialog(self.monthly_store, self)
        dlg.on_changed = self._on_monthly_dir_changed
        dlg.exec()

    def _on_monthly_dir_changed(self, path: str) -> None:
        """模板目录/内容变化：持久化目录，重新加载当前月底图。"""
        self.settings.setValue("monthly/dir", path)
        self.monthly_store.scan()
        self.almanac_panel.refresh_monthly()

    def _on_search_text(self, _text: str) -> None:
        self.search_timer.start()

    def _apply_search(self) -> None:
        kw = self.ed_search.text().strip()
        if kw == self._search_kw:
            return
        self._search_kw = kw
        if kw:
            # 搜索结果展示在「当日记事」页（索引 1），搜索时自动展开；清空搜索后恢复原状态
            self.side_tabs.setCurrentIndex(1)
            self.side.setVisible(True)
            self.btn_side.setChecked(True)
        else:
            self.side.setVisible(self._side_open)
            self.btn_side.setChecked(self._side_open)
        self.refresh_side()

    def set_theme(self, dark: bool, persist: bool = True) -> None:
        """切换主题；persist=False 用于截图等临时预览，不写入用户设置。"""
        self.dark = bool(dark)
        if persist:
            self.settings.setValue("ui/dark", self.dark)
        theme.apply(QApplication.instance(), self.dark, self._opacity / 100.0)
        self.btn_theme.setText("☀" if self.dark else "☾")
        self.lbl_weather.update()
        for c in self.cells:
            c.update()

    def toggle_theme(self) -> None:
        self.set_theme(not self.dark)

    def export_csv(self) -> None:
        # 从最早有记录的日期起，导出全部记事（不再局限于当前查看的月份）
        rows = self.db.all_events()
        if not rows:
            QMessageBox.information(self, "导出", "尚无记事可导出。")
            return
        first_date, last_date = rows[0]["date"], rows[-1]["date"]
        scope = first_date if first_date == last_date else f"{first_date} 至 {last_date}"
        default = f"记事-{first_date}-{last_date}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, f"导出全部记事（{scope}）", default, "CSV 文件 (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["日期", "星期", "时间", "标题", "分类", "提醒", "备注"])
                for ev in rows:
                    d = dt.date.fromisoformat(ev["date"])
                    w.writerow([
                        ev["date"], weekday_cn(d),
                        "全天" if ev["all_day"] else ev.get("start_time", ""),
                        ev["title"], ev.get("category", ""),
                        "-" if int(ev.get("remind_minutes", -1)) < 0 else f"提前{ev['remind_minutes']}分钟",
                        ev.get("note", ""),
                    ])
        except OSError as exc:
            QMessageBox.warning(self, "导出失败", f"无法写入文件：\n{exc}")
            return
        QMessageBox.information(
            self, "导出完成", f"已导出 {len(rows)} 条记事（{scope}）到：\n{path}"
        )

    # ================================================================== 托盘与提醒
    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_window()

    def _quit(self) -> None:
        self._really_quit = True
        self.weather_service.cancel()
        self.tray.hide()
        QApplication.quit()

    def _update_clock(self) -> None:
        self.lbl_clock.setText(dt.datetime.now().strftime("%I:%M:%S %p"))

    def _tick(self) -> None:
        now = dt.datetime.now()
        if now.date() != self.today:
            self.today = now.date()
            self.refresh_grid()

        for ev in self.db.remindable(now.date()):
            try:
                hh, mm = ev["start_time"].split(":")
                start = dt.datetime.combine(now.date(), dt.time(int(hh), int(mm)))
            except Exception:
                continue
            remind_at = start - dt.timedelta(minutes=int(ev["remind_minutes"]))
            key = f"{ev['id']}-{ev['date']}-{ev['start_time']}"
            if key in self._fired:
                continue
            delta = (now - remind_at).total_seconds()
            if -30 <= delta <= 45:
                self._fired.add(key)
                minutes = int(ev["remind_minutes"])
                prefix = "记事提醒" if minutes == 0 else f"记事提醒（{minutes} 分钟后开始）"
                self.tray.showMessage(
                    prefix,
                    f"{ev['title']}\n时间：{start:%H:%M}",
                    QSystemTrayIcon.Information,
                    8000,
                )

    # ==================================================================
    def closeEvent(self, event) -> None:
        if self._really_quit or not QSystemTrayIcon.isSystemTrayAvailable():
            self.db.close()
            event.accept()
            return
        event.ignore()
        self.hide()
        if not self._tray_hinted:
            self._tray_hinted = True
            self.tray.showMessage(
                "桌面日历仍在运行",
                "程序已最小化到系统托盘，记事提醒继续生效。\n右键托盘图标可退出。",
                QSystemTrayIcon.Information,
                5000,
            )
