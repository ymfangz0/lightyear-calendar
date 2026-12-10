"""开发用截图脚本：离屏渲染主窗口，便于检查布局。

用法：.venv\\Scripts\\python.exe scripts\\screenshot.py [浅色|深色]
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile

if "--offscreen" in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import ORG_NAME, db, main_window, theme  # noqa: E402
from app.main_window import MainWindow  # noqa: E402


def seed(database: db.Database) -> None:
    today = dt.date.today()
    samples = [
        ("项目周会", today, 0, "09:30", "工作", "会议室 A，带上周报表", 15),
        ("客户回访电话", today, 0, "14:00", "工作", "确认 11 月排期", 30),
        ("提交月度报表", today + dt.timedelta(days=2), 1, "", "重要", "财务口径，抄送张总", -1),
        ("体检预约", today + dt.timedelta(days=4), 0, "08:00", "个人", "空腹", 1440),
        ("系统上线演练", today + dt.timedelta(days=6), 0, "20:00", "工作", "与运维协同，准备回滚方案", 60),
        ("读书会", today - dt.timedelta(days=3), 0, "19:00", "其他", "", -1),
        ("季度述职", today + dt.timedelta(days=11), 1, "", "重要", "PPT 提前一天定稿", -1),
    ]
    for title, d, all_day, t, cat, note, remind in samples:
        database.add({"title": title, "date": d.isoformat(), "all_day": all_day,
                      "start_time": t, "category": cat, "note": note, "remind_minutes": remind})

    # 日期标记示例（右键菜单设置的效果）
    database.set_day_mark(today + dt.timedelta(days=1), "值班")
    database.set_day_mark(today - dt.timedelta(days=2), "休息")
    database.set_day_mark(today + dt.timedelta(days=5), "请假")
    # 自定义标记：先进入可复用列表，再应用到日期
    database.add_mark_option("出差")
    database.set_day_mark(today + dt.timedelta(days=3), "出差")


def main() -> None:
    dark = "深色" in sys.argv
    alpha = 100
    tag = ""
    for a in sys.argv[1:]:
        if a.isdigit():
            alpha = int(a)
            tag = f"_a{alpha}"
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    font = QFont("Microsoft YaHei UI", 10)
    app.setFont(font)
    theme.apply(app, dark=dark)

    # 预览脚本不得读写用户真实设置：把 MainWindow 的 QSettings 指向临时 INI
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
    main_window.QSettings = lambda *a, **k: QSettings(
        QSettings.IniFormat, QSettings.UserScope, ORG_NAME, "桌面日历"
    )

    path = os.path.join(tempfile.gettempdir(), "calendar_preview.db")
    if os.path.exists(path):
        os.remove(path)
    database = db.Database(path)
    seed(database)

    # 预览不联网：禁用天气自动刷新，稍后注入示例数据
    main_window.MainWindow._refresh_weather = lambda self: None
    w = MainWindow(database)
    # 默认主题可能已是深色；截图按参数强制指定，但不写入用户设置
    w.set_theme(dark, persist=False)
    w._set_opacity(alpha)
    # 预览不请求网络：注入一组示例天气数据，便于检查标题栏布局
    w._on_weather_updated({"name": "北京", "temp": 26, "code": 0, "text": "晴",
                           "high": 29, "low": 18})

    # 放到模拟桌面的容器里，便于直观查看半透明效果（背景透出 vs 文字清晰）
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    w.setWindowFlags(Qt.Widget)
    desk = QWidget()
    desk.setObjectName("Desktop")
    desk.setFixedSize(1320, 830)
    # 注意：必须用类型选择器限定，否则无选择器的规则会覆盖所有后代控件的背景
    desk.setStyleSheet(
        "QWidget#Desktop { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
        " stop:0 #1E3A5F, stop:0.5 #3D5A80, stop:1 #7A4E6B); }"
    )
    lay = QVBoxLayout(desk)
    lay.setContentsMargins(20, 20, 20, 20)
    lay.addWidget(w)
    w.resize(1280, 790)
    desk.show()
    app.processEvents()

    out = os.path.join(ROOT, "build", f"preview{('_dark' if dark else '')}{tag}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    desk.grab().save(out)

    # 选中一个有记事的日期并展开右侧面板，再拍一张
    w.selected = dt.date.today()
    w._side_date = dt.date.today()
    w._set_side_visible(True)
    w.refresh_all()
    app.processEvents()
    out2 = os.path.join(ROOT, "build", f"preview_selected{'_dark' if dark else ''}{tag}.png")
    desk.grab().save(out2)

    # 黄历页签预览：开启格子干支，切到黄历页（索引 0）并展开面板
    w._set_almanac_cell(True)
    w.side_tabs.setCurrentIndex(0)
    w.refresh_all()
    app.processEvents()
    out3 = os.path.join(ROOT, "build", f"preview_almanac{'_dark' if dark else ''}{tag}.png")
    desk.grab().save(out3)
    print("saved:", out, os.path.getsize(out), "|", out2, os.path.getsize(out2),
          "|", out3, os.path.getsize(out3))
    database.close()


if __name__ == "__main__":
    main()
