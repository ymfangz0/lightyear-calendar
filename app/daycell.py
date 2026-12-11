"""日历格子：自绘控件（公历日 + 农历/节日 + 右上角记事标记 + 分类彩点）。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme


class DayCell(QWidget):
    clicked = Signal(object)        # datetime.date
    doubleClicked = Signal(object)  # datetime.date
    markerClicked = Signal(object)  # datetime.date（点击右上角记事标记）
    rightClicked = Signal(object, object)  # date, globalPos（右键菜单）

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._date: dt.date | None = None
        self._in_month = True
        self._today = False
        self._selected = False
        self._hover = False
        self._lunar = ""
        self._festival = ""
        self._dots: list[str] = []
        self._weekend = False
        self._extra = 0
        self._events = 0
        self._badge_hot = False
        self._mark = ""
        self._mark_color = "#6B7280"
        self._ganzhi = ""
        self.setMinimumHeight(74)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)

    # ------------------------------------------------------------------ 数据
    def set_data(
        self,
        date: dt.date,
        *,
        in_month: bool,
        is_today: bool,
        selected: bool,
        lunar: str,
        festival: str = "",
        dot_colors: list[str],
        mark: str = "",
        mark_color: str = "#6B7280",
        ganzhi: str = "",
        jieqi: str = "",
        almanac_tip: str = "",
    ) -> None:
        self._date = date
        self._in_month = in_month
        self._today = is_today
        self._selected = selected
        self._lunar = lunar
        self._festival = festival
        self._dots = list(dot_colors[:4])
        self._extra = max(0, len(dot_colors) - 4)
        self._events = len(dot_colors)
        self._weekend = date.weekday() >= 5
        self._mark = mark
        self._mark_color = mark_color
        self._ganzhi = ganzhi
        self._jieqi = jieqi
        tip = f"{date:%Y-%m-%d}  "
        if self._festival:
            tip += f"{self._festival} · "
        if jieqi:
            tip += f"节气 {jieqi} · "
        tip += lunar
        if mark:
            tip += f"  ·  [{mark}]"
        if dot_colors:
            tip += f"  ·  {len(dot_colors)} 项记事（点击右上角标记查看）"
        if almanac_tip:
            tip += "\n\n" + almanac_tip
        self.setToolTip(tip)
        self.update()

    def date(self) -> dt.date | None:
        return self._date

    # ------------------------------------------------------------------ 几何
    def _badge_rect(self) -> QRectF:
        """右上角记事标记的矩形。"""
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        return QRectF(r.right() - 26, r.top() + 5, 19, 19)

    def _badge_hit(self, pos: QPointF) -> bool:
        if not self._events or self._date is None:
            return False
        return self._badge_rect().contains(pos)

    # ------------------------------------------------------------------ 交互
    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._badge_hot = False
        self.update()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        hot = self._badge_hit(e.position())
        if hot != self._badge_hot:
            self._badge_hot = hot
            self.update()
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._date:
            if self._badge_hit(e.position()):
                self.markerClicked.emit(self._date)
            else:
                self.clicked.emit(self._date)
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self._date:
            if not self._badge_hit(e.position()):
                self.doubleClicked.emit(self._date)
        super().mouseDoubleClickEvent(e)

    def contextMenuEvent(self, e):
        if self._date:
            self.rightClicked.emit(self._date, e.globalPos())
        super().contextMenuEvent(e)

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, _e):
        c = theme.CUR
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)

        # 背景：只有非本月 / 悬停 / 选中才填充，普通态留空透出卡片底色，
        # 避免半透明背景二次叠加把格子糊实。填充时按 theme.ALPHA 控制透明度。
        alpha = theme.ALPHA
        if not self._in_month:
            bg, bg_a = c["surface_alt"], alpha * 0.55
        elif self._selected:
            bg, bg_a = c["accent_soft"], min(1.0, alpha * 1.15)
        elif self._hover:
            bg, bg_a = c["hover"], alpha
        else:
            bg, bg_a = None, 0.0

        if bg:
            p.setOpacity(bg_a)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(bg))
            p.drawRoundedRect(r, 10, 10)
            p.setOpacity(1.0)

        # 分割线：柔和灰边框，保证格子边界清晰但不抢眼
        if not self._selected:
            pen = QPen(QColor(c.get("grid", c["border"])))
            pen.setWidthF(1.2)
        else:
            pen = QPen(QColor(c["accent"]))
            pen.setWidthF(1.8)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 10, 10)

        # 日期数字
        num_h = 24.0
        num_rect = QRectF(r.left() + 8, r.top() + 7, 30, num_h)
        if self._today:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["accent"]))
            p.drawEllipse(QPointF(num_rect.center().x(), num_rect.center().y()), 12.5, 12.5)
            color = QColor(c["accent_text"])
        elif not self._in_month:
            color = QColor(c["faint"])
        elif self._weekend:
            color = QColor(c["weekend"])
        else:
            color = QColor(c["text"])

        f = QFont(self.font())
        f.setPointSizeF(12.0)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QPen(color))
        p.drawText(num_rect, Qt.AlignCenter, str(self._date.day) if self._date else "")

        # 农历 / 节气 / 节日：节气优先（绿色加粗），其次节日，最后农历
        f2 = QFont(self.font())
        f2.setPointSizeF(8.0)
        lun_rect = QRectF(r.left() + 8, r.top() + 7 + num_h + 1, r.width() - 16, 16)
        if self._jieqi:
            f2.setBold(True)
            p.setFont(f2)
            p.setPen(QPen(QColor(c["jieqi"] if self._in_month else c["faint"])))
            p.drawText(lun_rect, Qt.AlignLeft | Qt.AlignVCenter, self._jieqi)
        elif self._festival:
            f2.setBold(True)
            p.setFont(f2)
            p.setPen(QPen(QColor(c["accent"] if self._in_month else c["faint"])))
            p.drawText(lun_rect, Qt.AlignLeft | Qt.AlignVCenter, self._festival)
        elif self._lunar:
            p.setFont(f2)
            p.setPen(QPen(QColor(c["faint"] if not self._in_month else c["sub"])))
            p.drawText(lun_rect, Qt.AlignLeft | Qt.AlignVCenter, self._lunar)

        # 干支纪日：与农历同行、靠右对齐，7pt 淡色，不占用额外行高
        if self._ganzhi:
            fg = QFont(self.font())
            fg.setPointSizeF(7.0)
            p.setFont(fg)
            p.setPen(QPen(QColor(c["faint"] if not self._in_month else c["sub"])))
            gz_rect = QRectF(r.left() + 34, r.top() + 7 + num_h + 1, r.width() - 42, 16)
            p.drawText(gz_rect, Qt.AlignRight | Qt.AlignVCenter, self._ganzhi)

        # 彩点
        if self._dots:
            y = r.bottom() - 12
            x = r.left() + 10
            for col in self._dots:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(col))
                p.drawEllipse(QPointF(x + 3, y), 3.0, 3.0)
                x += 9
            if self._extra:
                f3 = QFont(self.font())
                f3.setPointSizeF(7.5)
                p.setFont(f3)
                p.setPen(QPen(QColor(c["sub"])))
                p.drawText(QRectF(x + 2, y - 8, 24, 16), Qt.AlignLeft | Qt.AlignVCenter, f"+{self._extra}")

        # 单元格中央：分类标识
        if self._mark:
            fc = QFont(self.font())
            fc.setPointSizeF(8.5)
            fc.setBold(True)
            p.setFont(fc)
            fm = p.fontMetrics()
            tw = max(fm.horizontalAdvance(self._mark) + 18, 36)
            cx, cy = r.center().x(), r.center().y() + 8
            chip = QRectF(cx - tw / 2, cy - 12, tw, 24)
            col = QColor(self._mark_color)
            col.setAlpha(220)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(chip, 12, 12)
            p.setPen(QPen(QColor("#FFFFFF")))
            p.drawText(chip, Qt.AlignCenter, self._mark)

        # 右上角记事数量标记
        if self._events:
            br = self._badge_rect()
            hot = self._badge_hot
            d = 19 if not hot else 21
            center = QPointF(br.center().x(), br.center().y())
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["accent"]))
            p.drawEllipse(center, d / 2, d / 2)
            fb = QFont(self.font())
            fb.setPointSizeF(7.5)
            fb.setBold(True)
            p.setFont(fb)
            p.setPen(QPen(QColor(c["accent_text"])))
            text = str(self._events) if self._events <= 9 else "9+"
            p.drawText(QRectF(center.x() - 12, center.y() - 9, 24, 18),
                       Qt.AlignCenter, text)

        p.end()
