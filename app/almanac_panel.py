"""黄历面板：侧栏第一个页签，展示选中日期的完整黄历详情与月度台历底图。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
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


class _KeepRatioLabel(QLabel):
    """按控件可用空间等比缩放底图（保持 3:4，不拉伸变形）。"""

    def __init__(self) -> None:
        super().__init__()
        self._source: QPixmap | None = None
        self.setMinimumHeight(240)

    def set_source(self, pix: QPixmap | None) -> None:
        self._source = pix
        self._rescale()

    def _rescale(self) -> None:
        if self._source is None or self._source.isNull():
            self.clear()
            return
        w = max(1, self.width() - 4)
        h = max(1, self.height() - 4)
        scaled = self._source.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        super().setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rescale()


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
        self.lbl_monthly = _KeepRatioLabel()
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

        if info:
            self.body_yi.setText("、".join(info["yi"]) if info["yi"] else "—")
            self.body_ji.setText("、".join(info["ji"]) if info["ji"] else "—")
            self.lbl_detail.setText(
                f"干支：{info['ganzhi_year']}年 {info['ganzhi_month']}月 {info['ganzhi_day']}日\n"
                f"生肖：{info['zodiac']}年　冲煞：冲{info['chong']} 煞{info['sha']}\n"
                f"五行：{info['nayin']}\n"
                f"值星：{info['zhixing']}\n"
                f"吉神：{info['tianshen']}"
            )
        else:
            self.body_yi.setText("—")
            self.body_ji.setText("—")
            self.lbl_detail.setText("（黄历数据不可用，请确认已安装 lunar-python）")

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
