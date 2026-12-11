"""程序图标：统一使用「光年日历」星空光束 logo（内嵌资源，无外部依赖）。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap

from .logo_asset import logo_image

_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _draw(size: int) -> QPixmap:
    """把星空 logo 缩放为指定尺寸并圆角裁剪，供 ICO 与窗口图标共用。"""
    src = QPixmap.fromImage(logo_image())
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    path = QPainterPath()
    radius = max(2.0, size * 0.22)
    path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    p.drawPixmap(pm.rect(), src, src.rect())
    p.setClipping(False)
    p.setPen(QColor("#FFFFFF"))
    p.drawRoundedRect(0.5, 0.5, size - 1, size - 1, radius, radius)
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for s in _SIZES:
        icon.addPixmap(_draw(s))
    return icon
