"""一次性迁移：从旧版内部组织名迁移到开源版中性组织名。

旧版使用内部组织名（见 LEGACY_ORG_NAME）存放 QSettings 与 SQLite 数据库。
开源版改用中性组织名 ORG_NAME。本模块在启动时把旧位置的数据迁移到新位置，
仅在目标位置尚无数据时执行，幂等、可重复调用，升级不丢记事与偏好。

迁移内容：
- SQLite 数据库：%APPDATA%/<旧组织>/桌面日历/calendar.db → 新 AppDataLocation
- QSettings（主题 / 天气城市 / 面板状态等）：旧组织 → 新组织
"""
from __future__ import annotations

import os
import shutil

from PySide6.QtCore import QSettings

from . import APP_NAME, LEGACY_ORG_NAME, ORG_NAME


def migrate_legacy_data() -> None:
    """把旧组织名下的用户数据与设置迁移到新组织名，幂等。"""
    _migrate_settings()
    _migrate_database()


def _migrate_settings() -> None:
    """旧 QSettings 的键整体复制到新 QSettings（仅当新设置为空时）。"""
    if LEGACY_ORG_NAME == ORG_NAME:
        return
    old = QSettings(LEGACY_ORG_NAME, APP_NAME)
    new = QSettings(ORG_NAME, APP_NAME)
    if new.allKeys() or not old.allKeys():
        return
    for key in old.allKeys():
        new.setValue(key, old.value(key))
    new.sync()


def _migrate_database() -> None:
    """把旧 AppDataLocation 下的 calendar.db 复制到新位置（仅当新库不存在时）。"""
    if LEGACY_ORG_NAME == ORG_NAME:
        return
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return
    old_db = os.path.join(appdata, LEGACY_ORG_NAME, APP_NAME, "calendar.db")
    if not os.path.isfile(old_db):
        return

    from .db import default_db_path

    new_db = default_db_path()
    if os.path.abspath(old_db) == os.path.abspath(new_db) or os.path.exists(new_db):
        return
    os.makedirs(os.path.dirname(new_db), exist_ok=True)
    shutil.copy2(old_db, new_db)
