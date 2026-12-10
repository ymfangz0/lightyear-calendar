"""标题栏品牌标识：星空光束图标 + 「光年日历」名称。

图标取自用户提供的星空光束参考图，裁剪缩放后以 base64 内嵌
（见 logo_asset.py），打包无外部文件依赖；绘制时做圆角裁剪，
深浅主题下均清晰。文字颜色随主题自适应。
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QWidget

from . import theme
from .logo_asset import logo_image


class LogoBadge(QWidget):
    """标题栏品牌标识，固定高度 32，图标为圆角裁剪的星空光束图。"""

    _ICON = 34  # 图标边长（放大以呈现光束细节）
    _X0 = 1     # 图标左边距
    _TXT_X = 40  # 文字起始 x

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(32)
        self.setFixedWidth(116)
        self.setToolTip("光年日历")
        self._pixmap: QPixmap | None = None

    def _ensure_pixmap(self) -> QPixmap:
        if self._pixmap is None:
            img = logo_image()
            self._pixmap = QPixmap.fromImage(img)
        return self._pixmap

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        # 图标：圆角裁剪的星空光束图
        n = self._ICON
        top = (self.height() - n) / 2
        icon = QRectF(self._X0, top, n, n)
        clip = QPainterPath()
        clip.addRoundedRect(icon, 7, 7)
        p.save()
        p.setClipPath(clip)
        p.drawPixmap(icon, self._ensure_pixmap(),
                     QRectF(0, 0, self._pixmap.width(), self._pixmap.height()))
        p.restore()
        # 细描边，与天气胶囊风格一致
        p.setPen(QColor(theme.CUR["border"]))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(icon, 7, 7)

        # 名称文字：光年（强调色） + 日历（主文字色）
        font = QFont("Microsoft YaHei UI", 11, QFont.Bold)
        p.setFont(font)
        fm = QFontMetrics(font)
        w1 = fm.horizontalAdvance("光年")
        x0 = self._TXT_X
        p.setPen(QColor(theme.CUR["accent"]))
        p.drawText(QRectF(x0, 0, w1 + 2, self.height()), Qt.AlignVCenter | Qt.AlignLeft, "光年")
        p.setPen(QColor(theme.CUR["text"]))
        p.drawText(QRectF(x0 + w1 + 1, 0, fm.horizontalAdvance("日历") + 2, self.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, "日历")
        p.end()
