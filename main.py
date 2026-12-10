"""桌面日历 入口。

运行：python main.py
打包：见 README.md「打包」章节
"""
from __future__ import annotations

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from app import APP_NAME, ORG_NAME, db, icons, theme
from app.main_window import MainWindow
from app.migration import migrate_legacy_data


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    app.setWindowIcon(icons.app_icon())

    font = QFont("Microsoft YaHei UI", 10)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)

    theme.apply(app, dark=False)

    # 升级迁移：把旧组织名下的记事与设置搬到新位置，避免升级后数据丢失
    migrate_legacy_data()

    database = db.Database()
    window = MainWindow(database)
    window.show()

    code = app.exec()
    database.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
