"""月度台历底图：目录扫描、按文件名映射月份、校验去重、按需加载与缓存。

设计要点：
- 月份由文件名中的数字决定（1-12），与目录里的排列顺序无关，从根本上避免错位。
- 加载时把图片缩放并缓存为 720x960，控制内存；仅缓存当月及相邻月。
- 任何异常（缺图、非法名、重复、损坏、目录为空）都优雅降级，不影响主程序。
"""
from __future__ import annotations

import datetime as dt
import os
import re
import shutil
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap, QImageReader

from . import APP_NAME, ORG_NAME, db

# 统一加载尺寸：竖版 3:4，兼顾显示质量与内存占用
LOAD_SIZE = QSize(720, 960)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
# 重复月份时按此优先级挑选（越靠前越优先）
_EXT_PRIORITY = {".png": 0, ".jpg": 1, ".jpeg": 2, ".webp": 3, ".bmp": 4}

# 状态常量
STATUS_OK = "ok"
STATUS_MISSING = "missing"
STATUS_DUPLICATE = "duplicate"
STATUS_INVALID = "invalid"


def default_monthly_dir() -> str:
    """默认模板目录：与数据库同级的 monthly 子目录（安装版/绿色版通用，升级不丢）。"""
    base = os.path.dirname(db.default_db_path())
    return os.path.join(base, "monthly")


def bundled_monthly_dir() -> str:
    """内置底图目录：源码模式为项目 resources/monthly；打包模式为 exe 同级的 monthly。"""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        for candidate in (os.path.join(base, "monthly"),
                          os.path.join(getattr(sys, "_MEIPASS", base), "monthly")):
            if os.path.isdir(candidate):
                return candidate
        return os.path.join(base, "monthly")
    # 源码模式：app/ 的上一级即项目根
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "resources", "monthly")


def seed_bundled_templates(target_dir: str | None = None) -> int:
    """首次运行把内置底图复制到用户模板目录（仅当用户目录无任何有效图片）。

    返回本次复制的图片数量。用户已放入自己的底图时完全不介入。
    """
    target = target_dir or default_monthly_dir()
    src = bundled_monthly_dir()
    if not os.path.isdir(src):
        return 0
    os.makedirs(target, exist_ok=True)
    # 目标已有任一有效底图则视为用户已自定义，不再复制内置图
    existing = [f for f in os.listdir(target)
                if os.path.isfile(os.path.join(target, f))
                and os.path.splitext(f)[1].lower() in IMAGE_EXTS
                and parse_month(f) is not None]
    if existing:
        return 0
    copied = 0
    for f in sorted(os.listdir(src)):
        if os.path.splitext(f)[1].lower() not in IMAGE_EXTS:
            continue
        dst = os.path.join(target, f)
        if not os.path.exists(dst):
            shutil.copyfile(os.path.join(src, f), dst)  # 原始字节，保留 AIGC 元数据
            copied += 1
    return copied


def parse_month(filename: str) -> Optional[int]:
    """从文件名提取月份数字，只接受 1-12；取第一个落在有效区间的数字。

    支持 01.png / 7.jpg / month_03.png / 2026_12_雪景.png 等命名。
    忽略出现在年份里的 2026（超出区间），继续向后寻找有效月份。
    """
    stem = os.path.splitext(filename)[0]
    for token in re.findall(r"\d+", stem):
        try:
            n = int(token)
        except ValueError:
            continue
        if 1 <= n <= 12:
            return n
    return None


@dataclass
class MonthEntry:
    month: int
    path: Optional[str] = None
    status: str = STATUS_MISSING
    candidates: List[str] = field(default_factory=list)


@dataclass
class ScanResult:
    entries: Dict[int, MonthEntry] = field(default_factory=dict)
    invalid_files: List[str] = field(default_factory=list)
    directory: str = ""

    @property
    def ok_count(self) -> int:
        return sum(1 for e in self.entries.values()
                   if e.status in (STATUS_OK, STATUS_DUPLICATE) and e.path)

    @property
    def missing_months(self) -> List[int]:
        return sorted(m for m, e in self.entries.items() if not e.path)

    @property
    def duplicate_months(self) -> List[int]:
        return sorted(m for m, e in self.entries.items() if e.status == STATUS_DUPLICATE)


class MonthlyImageStore:
    """按当前月份提供底图，按需加载并缓存当月及相邻月（最多 5 张）。"""

    def __init__(self, directory: str | None = None) -> None:
        self.directory = directory or default_monthly_dir()
        self._cache: "OrderedDict[int, Optional[QPixmap]]" = OrderedDict()
        self._scan: ScanResult = ScanResult()

    # ---------------------------------------------------------------- 扫描
    def scan(self) -> ScanResult:
        """（重新）扫描目录，建立月份->文件映射并记录异常。不加载图片。"""
        result = ScanResult(directory=self.directory)
        result.entries = {m: MonthEntry(month=m) for m in range(1, 13)}
        if not self.directory or not os.path.isdir(self.directory):
            return result

        grouped: Dict[int, List[str]] = {m: [] for m in range(1, 13)}
        for name in sorted(os.listdir(self.directory)):
            path = os.path.join(self.directory, name)
            if not os.path.isfile(path):
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext not in IMAGE_EXTS:
                continue
            month = parse_month(name)
            if month is None:
                result.invalid_files.append(name)
                continue
            grouped[month].append(path)

        def rank(path: str):
            ext = os.path.splitext(path)[1].lower()
            return (_EXT_PRIORITY.get(ext, 99), -os.path.getmtime(path))

        for month in range(1, 13):
            paths = grouped[month]
            entry = result.entries[month]
            entry.candidates = paths
            if not paths:
                entry.status = STATUS_MISSING
                continue
            best = sorted(paths, key=rank)[0]
            entry.path = best
            entry.status = STATUS_DUPLICATE if len(paths) > 1 else STATUS_OK
        self._scan = result
        self._cache.clear()  # 目录内容可能已变化，丢弃旧缓存
        return result

    @property
    def last_scan(self) -> ScanResult:
        return self._scan

    # ---------------------------------------------------------------- 加载
    def _load_one(self, month: int) -> Optional[QPixmap]:
        entry = self._scan.entries.get(month)
        if not entry or not entry.path or not os.path.isfile(entry.path):
            return None
        reader = QImageReader(entry.path)
        if not reader.canRead():
            return None
        img = reader.read()
        if img.isNull():
            return None
        scaled = img.scaled(LOAD_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        if scaled.isNull():
            return None
        return QPixmap.fromImage(scaled)

    def _prime(self, month: int) -> None:
        """确保当月及相邻月已缓存，并把它们提升到最近使用。"""
        for m in self._neighbors(month):
            if m not in self._cache:
                self._cache[m] = self._load_one(m)
            else:
                self._cache.move_to_end(m)
        # 只保留最近 5 张，避免切月份后缓存无限增长
        while len(self._cache) > 5:
            self._cache.popitem(last=False)

    @staticmethod
    def _neighbors(month: int) -> List[int]:
        prev_m = 12 if month == 1 else month - 1
        next_m = 1 if month == 12 else month + 1
        # 当月排第一，保证 LRU 淘汰时最后才淘汰它
        return [month, prev_m, next_m]

    def pixmap_for(self, month: int) -> Optional[QPixmap]:
        """取指定月份底图；按需加载当月及相邻月。返回 None 表示该月无有效图片。"""
        if not 1 <= month <= 12:
            return None
        self._prime(month)
        return self._cache.get(month)

    def pixmap_for_date(self, date: dt.date) -> Optional[QPixmap]:
        return self.pixmap_for(date.month)

    def clear_cache(self) -> None:
        self._cache.clear()
