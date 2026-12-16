"""黄历面板：侧栏第一个页签，展示选中日期的完整黄历详情与月度台历底图。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import almanac, monthly_image, theme
from .lunar import lunar_full, weekday_cn


def _current_jieqi(date: dt.date) -> str:
    """当前所处节气：当天节气优先，其次当月最近已过节气，再次上月末节气。"""
    today = almanac.jieqi_of(date)
    if today:
        return today
    rows = almanac.month_jieqi(date.year, date.month)
    current = ""
    for day, name in rows:
        if day <= date.day:
            current = name
        else:
            break
    if current:
        return current
    prev = date.replace(day=1) - dt.timedelta(days=1)
    prev_rows = almanac.month_jieqi(prev.year, prev.month)
    return prev_rows[-1][1] if prev_rows else ""


class _MonthlyCard(QLabel):
    """台历卡片：等比绘制底图，并在其上叠加年月 / 农历 / 节气 / 天气。

    叠加层为运行时绘制，不烧录进图片，故日期与天气变化可同步更新。
    文字统一用白色配深色渐变遮罩，深浅主题下均保持可读。
    """

    def __init__(self) -> None:
        super().__init__()
        self._source: QPixmap | None = None
        self._date: dt.date | None = None
        self._lunar = ""
        self._ganzhi = ""
        self._jieqi = ""
        self._weather: dict | None = None
        self.setMinimumHeight(300)

    def set_source(self, pix: QPixmap | None) -> None:
        self._source = pix
        self.update()

    def set_info(self, date: dt.date, lunar: str, ganzhi: str,
                 jieqi: str, weather: dict | None) -> None:
        self._date = date
        self._lunar = lunar
        self._ganzhi = ganzhi
        self._jieqi = jieqi
        self._weather = weather
        self.update()

    def _scaled_rect(self, w: int, h: int) -> tuple[int, int, int, int]:
        """返回底图等比缩放后的居中矩形 (x, y, width, height)。"""
        if self._source is None or self._source.isNull():
            return 0, 0, w, h
        pw, ph = self._source.width(), self._source.height()
        ratio = min(w / max(pw, 1), h / max(ph, 1))
        tw, th = max(1, int(pw * ratio)), max(1, int(ph * ratio))
        return (w - tw) // 2, (h - th) // 2, tw, th

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        x, y, tw, th = self._scaled_rect(w, h)

        # 底图缺失时仅绘制占位文字
        if self._source is None or self._source.isNull():
            p.setPen(QColor(150, 146, 140))
            f = QFont()
            f.setPointSize(10)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter, "未找到当月台历底图")
            return

        scaled = self._source.scaled(tw, th, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap(x, y, scaled)

        pad = max(8, int(tw * 0.045))
        base = max(2, int(tw / 92))

        # ---- 顶部遮罩与年月大字 ----
        top_h = int(th * 0.30)
        grad = QLinearGradient(0, y, 0, y + top_h)
        grad.setColorAt(0, QColor(12, 12, 14, 185))
        grad.setColorAt(1, QColor(12, 12, 14, 0))
        p.fillRect(QRect(x, y, tw, top_h), grad)

        white = QColor(255, 252, 246)
        warm = QColor(255, 214, 170)
        faint = QColor(232, 226, 216)
        date = self._date or dt.date.today()

        f_year = QFont()
        f_year.setPointSize(base * 4)
        p.setFont(f_year)
        p.setPen(faint)
        year_txt = f"{date.year}  ·  {self._ganzhi.split('年')[0] + '年' if self._ganzhi else ''}"
        p.drawText(QRect(x + pad, y + pad, tw - 2 * pad, base * 7), Qt.AlignLeft | Qt.AlignTop,
                   QFontMetrics(f_year).elidedText(year_txt, Qt.ElideRight, tw - 2 * pad))

        f_month = QFont()
        f_month.setPointSize(base * 11)
        f_month.setBold(True)
        p.setFont(f_month)
        p.setPen(white)
        p.drawText(QRect(x + pad, y + base * 7, tw - 2 * pad, base * 15),
                   Qt.AlignLeft | Qt.AlignTop, f"{date.month} 月")

        # ---- 底部遮罩与信息行 ----
        bot_h = int(th * 0.40)
        grad2 = QLinearGradient(0, y + th - bot_h, 0, y + th)
        grad2.setColorAt(0, QColor(12, 12, 14, 0))
        grad2.setColorAt(0.35, QColor(12, 12, 14, 170))
        grad2.setColorAt(1, QColor(12, 12, 14, 230))
        p.fillRect(QRect(x, y + th - bot_h, tw, bot_h), grad2)

        f_line = QFont()
        f_line.setPointSize(base * 5)
        p.setFont(f_line)
        line_h = base * 9
        ty = y + th - bot_h + pad

        lines: list[tuple[str, QColor]] = []
        if self._lunar:
            lines.append((f"{self._lunar}　{weekday_cn(date)}", white))
        if self._jieqi:
            lines.append((f"节气　{self._jieqi}", warm))
        if self._weather:
            name = self._weather.get("name", "")
            text = self._weather.get("text", "")
            temp = self._weather.get("temp")
            high, low = self._weather.get("high"), self._weather.get("low")
            parts = " ".join(s for s in (name, text) if s)
            if temp is not None:
                parts += f"　{round(temp)}°"
            if high is not None and low is not None:
                parts += f"　{round(low)}°~{round(high)}°"
            if parts.strip():
                lines.append((parts.strip(), faint))
        if self._ganzhi:
            lines.append((self._ganzhi, faint))

        fm = QFontMetrics(f_line)
        for text, color in lines:
            p.setPen(color)
            p.drawText(QRect(x + pad, ty, tw - 2 * pad, line_h), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(text, Qt.ElideRight, tw - 2 * pad))
            ty += line_h


class AlmanacPanel(QScrollArea):
    """只读黄历详情；由主窗口在选中日期变化时调用 set_date()。"""

    def __init__(self, parent: QWidget | None = None,
                 cell_toggle=None, initial: bool = False,
                 monthly_store: monthly_image.MonthlyImageStore | None = None) -> None:
        super().__init__(parent)
        self._cell_toggle = cell_toggle
        self._monthly = monthly_store
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._date: dt.date | None = None
        self._month_shown: int | None = None
        self._weather: dict | None = None
        inner = QWidget()
        inner.setObjectName("AlmanacInner")
        self.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        if cell_toggle is not None:
            self.chk_cell = QCheckBox("在日历格子中显示干支")
            self.chk_cell.setObjectName("AlmanacToggle")
            self.chk_cell.setChecked(bool(initial))
            self.chk_cell.toggled.connect(self._on_cell_toggle)
            v.addWidget(self.chk_cell)

        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("AlmanacTitle")
        v.addWidget(self.lbl_title)

        self.lbl_sub = QLabel()
        self.lbl_sub.setObjectName("AlmanacSub")
        v.addWidget(self.lbl_sub)

        box_yi = QFrame()
        box_yi.setObjectName("AlmanacYi")
        hyi = QHBoxLayout(box_yi)
        hyi.setContentsMargins(10, 7, 10, 7)
        hyi.setSpacing(8)
        h_yi = QLabel("宜")
        h_yi.setObjectName("AlmanacBoxHead")
        self.body_yi = QLabel()
        self.body_yi.setObjectName("AlmanacBoxBody")
        self.body_yi.setWordWrap(True)
        self.body_yi.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hyi.addWidget(h_yi)
        hyi.addWidget(self.body_yi, 1)
        v.addWidget(box_yi)

        box_ji = QFrame()
        box_ji.setObjectName("AlmanacJi")
        hji = QHBoxLayout(box_ji)
        hji.setContentsMargins(10, 7, 10, 7)
        hji.setSpacing(8)
        h_ji = QLabel("忌")
        h_ji.setObjectName("AlmanacBoxHead")
        self.body_ji = QLabel()
        self.body_ji.setObjectName("AlmanacBoxBody")
        self.body_ji.setWordWrap(True)
        self.body_ji.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hji.addWidget(h_ji)
        hji.addWidget(self.body_ji, 1)
        v.addWidget(box_ji)

        self.lbl_detail = QLabel()
        self.lbl_detail.setObjectName("AlmanacDetail")
        self.lbl_detail.setWordWrap(True)
        v.addWidget(self.lbl_detail)

        # 月度台历底图：显示当月模板；无图 / 未启用时整块隐藏
        self.monthly_frame = QFrame()
        self.monthly_frame.setObjectName("MonthlyFrame")
        mf = QVBoxLayout(self.monthly_frame)
        mf.setContentsMargins(0, 8, 0, 0)
        mf.setSpacing(4)
        self.lbl_month_caption = QLabel()
        self.lbl_month_caption.setObjectName("MonthlyCaption")
        self.lbl_month_caption.setAlignment(Qt.AlignCenter)
        mf.addWidget(self.lbl_month_caption)
        self.lbl_monthly = _MonthlyCard()
        self.lbl_monthly.setObjectName("MonthlyImage")
        self.lbl_monthly.setAlignment(Qt.AlignCenter)
        self.lbl_monthly.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        mf.addWidget(self.lbl_monthly, 1)
        self.monthly_frame.hide()
        v.addWidget(self.monthly_frame, 1)

        v.addStretch(1)

    # ------------------------------------------------------------------ 交互
    def _on_cell_toggle(self, checked: bool) -> None:
        if self._cell_toggle is not None:
            self._cell_toggle(checked)

    def set_date(self, date: dt.date) -> None:
        self._date = date
        self._update_monthly(date)
        info = almanac.get(date)
        self.lbl_title.setText(
            f"{date.year}年{date.month}月{date.day}日　{weekday_cn(date)}"
        )
        lunar = lunar_full(date)
        if info and info.get("jieqi"):
            lunar += f"　·　{info['jieqi']}"
        self.lbl_sub.setText(lunar)

        ganzhi = ""
        if info:
            self.body_yi.setText("、".join(info["yi"]) if info["yi"] else "—")
            self.body_ji.setText("、".join(info["ji"]) if info["ji"] else "—")
            ganzhi = f"{info['ganzhi_year']}年 {info['ganzhi_month']}月 {info['ganzhi_day']}日"
            self.lbl_detail.setText(
                f"干支：{ganzhi}\n"
                f"生肖：{info['zodiac']}年　冲煞：冲{info['chong']} 煞{info['sha']}\n"
                f"五行：{info['nayin']}\n"
                f"值星：{info['zhixing']}\n"
                f"吉神：{info['tianshen']}"
            )
        else:
            self.body_yi.setText("—")
            self.body_ji.setText("—")
            self.lbl_detail.setText("（黄历数据不可用，请确认已安装 lunar-python）")

        # 底图叠加信息：随选中日期同步更新；当月节气取当前所处节气
        self.lbl_monthly.set_info(
            date, lunar, ganzhi, _current_jieqi(date), self._weather
        )

    def set_monthly_store(self, store: monthly_image.MonthlyImageStore | None) -> None:
        """设置/更换底图仓库后立即刷新；传 None 隐藏底图区域。"""
        self._monthly = store
        self._month_shown = None
        if self._date is not None:
            self._update_monthly(self._date)

    def _update_monthly(self, date: dt.date) -> None:
        """按月切换底图；同月内翻日期不重复加载/缩放，避免不必要的开销。"""
        if self._monthly is None or self._month_shown == date.month:
            return
        self._month_shown = date.month
        pix: QPixmap | None = self._monthly.pixmap_for(date.month)
        if pix is None or pix.isNull():
            self.monthly_frame.hide()
            return
        self.lbl_monthly.set_source(pix)
        self.lbl_month_caption.setText(f"{date.year} 年 {date.month} 月")
        self.monthly_frame.show()

    def set_weather(self, data: dict | None) -> None:
        """注入/清除天气摘要；由主窗口在天气更新或失败时调用。"""
        self._weather = data
        if self._date is not None:
            info = almanac.get(self._date)
            ganzhi = ""
            if info:
                ganzhi = (f"{info['ganzhi_year']}年 {info['ganzhi_month']}月 "
                          f"{info['ganzhi_day']}日")
            self.lbl_monthly.set_info(
                self._date, lunar_full(self._date), ganzhi,
                _current_jieqi(self._date), data,
            )

    def refresh_monthly(self) -> None:
        """模板目录内容变化后强制重取当前月份底图。"""
        self._month_shown = None
        if self._date is not None:
            self._update_monthly(self._date)

    def refresh(self) -> None:
        if self._date is not None:
            self.set_date(self._date)

    def apply_theme(self) -> None:
        for w in (self.lbl_title, self.lbl_sub, self.lbl_detail,
                  self.body_yi, self.body_ji, self.lbl_month_caption):
            w.update()
