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
    preview_date: dt.date | None = None
    for a in sys.argv[1:]:
        if a.isdigit():
            alpha = int(a)
            tag = f"_a{alpha}"
        elif a.startswith("--date="):
            preview_date = dt.date.fromisoformat(a.split("=", 1)[1])
            tag += f"_d{preview_date:%m%d}"
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    # 与真实程序一致：设置组织/应用名，使月度底图默认目录解析到用户数据目录
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName("桌面日历")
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
    # 预览不请求网络：注入一组示例天气数据，便于检查标题栏与台历排版
    # 采用冬季样例，与附图「北京 阴 -5.5℃ / 湿度 43%」一致
    w._on_weather_updated({"name": "北京", "temp": -5.5, "code": 3, "text": "阴",
                           "high": 0.7, "low": -9.1, "humidity": 43})

    # 以独立顶层窗口渲染：嵌入容器会导致 QScrollArea 内容在 grab 时错位，
    # 直接 show 顶层窗口可保证黄历面板等滚动区域正确合成。
    # 复用主窗口的默认尺寸（宽度为 1280、高度贴合屏幕可用工作区），
    # 不再强制 resize，保证预览反映真实的默认打开效果。
    w.show()
    # show 之后再刷一次，确保 QScrollArea 在可见状态下完成布局计算
    w.refresh_all()
    if preview_date is not None:
        w.on_cell_clicked(preview_date)
    for _ in range(5):
        app.processEvents()

    out = os.path.join(ROOT, "build", f"preview{('_dark' if dark else '')}{tag}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    w.grab().save(out)

    # 选中一个有记事的日期并展开右侧面板，再拍一张
    focus = preview_date or dt.date.today()
    w.selected = focus
    w._side_date = focus
    w._set_side_visible(True)
    w.refresh_all()
    app.processEvents()
    out2 = os.path.join(ROOT, "build", f"preview_selected{'_dark' if dark else ''}{tag}.png")
    w.grab().save(out2)

    # 黄历页签预览：开启格子干支，切到黄历页（索引 0）并展开面板
    w._set_almanac_cell(True)
    w.side_tabs.setCurrentIndex(0)
    w.refresh_all()
    w.almanac_panel.verticalScrollBar().setValue(0)
    app.processEvents()
    out3 = os.path.join(ROOT, "build", f"preview_almanac{'_dark' if dark else ''}{tag}.png")
    w.grab().save(out3)
    print("saved:", out, os.path.getsize(out), "|", out2, os.path.getsize(out2),
          "|", out3, os.path.getsize(out3))
    database.close()


if __name__ == "__main__":
    main()
