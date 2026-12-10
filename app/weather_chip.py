"""标题栏天气胶囊：用 QPainter 绘制矢量天气图标，保证深浅主题下清晰可读。"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from . import theme

SUN = "#F5B301"
RAIN = "#5B8DEF"
SNOW = "#9FD3F5"
FOG = "#98A2AE"
BOLT = "#F5B301"


class WeatherChip(QWidget):
    """点击发出 clicked 信号；无数据时调用方隐藏整个控件。"""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(190)
        self.setCursor(Qt.PointingHandCursor)
        self._icon = "unknown"
        self._text = ""

    def set_weather(self, icon: str, text: str, tip: str) -> None:
        self._icon = icon
        self._text = text
        self.setToolTip(tip)
        self.update()

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        bg = QColor(theme.CUR["surface_alt"])
        bg.setAlphaF(theme.ALPHA)
        p.setBrush(bg)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(rect, 8, 8)
        border = QColor(theme.CUR["border"])
        border.setAlphaF(theme.ALPHA)
        p.setPen(QPen(border, 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect, 8, 8)

        box = QRectF(10, (self.height() - 22) / 2, 22, 22)
        self._draw_icon(p, box)

        p.setPen(QColor(theme.CUR["text"]))
        font = QFont("Microsoft YaHei UI", 9)
        p.setFont(font)
        p.drawText(QRectF(40, 0, self.width() - 46, self.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, self._text)
        p.end()

    # -------------------------------------------------------------- 图标绘制
    def _draw_icon(self, p: QPainter, r: QRectF) -> None:
        key = self._icon
        cloud = QColor(theme.CUR["sub"])
        if key == "sun":
            self._sun(p, r.center().x(), r.center().y(), 5.5)
        elif key == "partly":
            self._sun(p, r.left() + 8, r.top() + 8, 4)
            self._cloud(p, cloud, r.left() + 5, r.top() + 9, r.width() - 5, r.height() - 9)
        elif key == "cloud":
            self._cloud(p, cloud, r.left() + 1, r.top() + 3, r.width() - 2, r.height() - 3)
        elif key == "fog":
            pen = QPen(QColor(FOG), 2, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            for i, length in enumerate((14, 18, 12)):
                y = r.top() + 6 + i * 5
                p.drawLine(QPointF(r.left() + 3, y), QPointF(r.left() + 3 + length, y))
        elif key in ("rain", "snow", "storm"):
            self._cloud(p, cloud, r.left() + 1, r.top() + 1, r.width() - 2, r.height() * 0.66)
            if key == "rain":
                pen = QPen(QColor(RAIN), 2, Qt.SolidLine, Qt.RoundCap)
                p.setPen(pen)
                for dx in (5, 11, 17):
                    p.drawLine(QPointF(r.left() + dx, r.bottom() - 6),
                               QPointF(r.left() + dx - 2, r.bottom() - 1))
            elif key == "snow":
                pen = QPen(QColor(SNOW), 1.6, Qt.SolidLine, Qt.RoundCap)
                p.setPen(pen)
                for dx in (6, 12, 18):
                    cx, cy = r.left() + dx, r.bottom() - 4
                    for a in range(3):
                        ang = a * math.pi / 3
                        p.drawLine(QPointF(cx - 3 * math.cos(ang), cy - 3 * math.sin(ang)),
                                   QPointF(cx + 3 * math.cos(ang), cy + 3 * math.sin(ang)))
            else:
                poly = QPolygonF([
                    QPointF(r.left() + 12, r.top() + 12),
                    QPointF(r.left() + 6, r.bottom() - 5),
                    QPointF(r.left() + 11, r.bottom() - 5),
                    QPointF(r.left() + 8, r.bottom()),
                    QPointF(r.left() + 17, r.top() + 13),
                    QPointF(r.left() + 12, r.top() + 13),
                ])
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(BOLT))
                p.drawPolygon(poly)
        else:
            p.setPen(QPen(QColor(FOG), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(4, 4, -4, -4))

    @staticmethod
    def _sun(p: QPainter, cx: float, cy: float, radius: float) -> None:
        pen = QPen(QColor(SUN), 1.8, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(cx + (radius + 2) * math.cos(a), cy + (radius + 2) * math.sin(a)),
                       QPointF(cx + (radius + 4) * math.cos(a), cy + (radius + 4) * math.sin(a)))
        p.setBrush(QColor(SUN))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), radius, radius)

    @staticmethod
    def _cloud(p: QPainter, color: QColor, x: float, y: float, w: float, h: float) -> None:
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(x + 1, y + h * 0.35, w * 0.48, h * 0.6))
        p.drawEllipse(QRectF(x + w * 0.34, y + h * 0.12, w * 0.52, h * 0.78))
        p.drawEllipse(QRectF(x + w * 0.60, y + h * 0.38, w * 0.38, h * 0.55))
        p.drawRoundedRect(QRectF(x + 1, y + h * 0.52, w - 2, h * 0.4), 3, 3)
