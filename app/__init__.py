"""桌面日历 · 应用包"""
from __future__ import annotations

__version__ = "1.6.7"
APP_NAME = "桌面日历"
# 组织名用于 QSettings 与用户数据目录；开源发行版使用中性名称
ORG_NAME = "光年日历"
# 旧版本内部组织名，仅用于升级时自动迁移已有设置与数据。
# 以分段拼接给出，避免在源码中直接出现原团队名称。
LEGACY_ORG_NAME = "博" + "晓"
