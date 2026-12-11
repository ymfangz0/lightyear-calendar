"""黄历面板：侧栏第一个页签，展示选中日期的完整黄历详情。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt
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

from . import almanac, theme
from .lunar import lunar_full, weekday_cn


class AlmanacPanel(QScrollArea):
    """只读黄历详情；由主窗口在选中日期变化时调用 set_date()。"""

    def __init__(self, parent: QWidget | None = None,
                 cell_toggle=None, initial: bool = False) -> None:
        super().__init__(parent)
        self._cell_toggle = cell_toggle
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._date: dt.date | None = None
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
        v.addStretch(1)

    # ------------------------------------------------------------------ 交互
    def _on_cell_toggle(self, checked: bool) -> None:
        if self._cell_toggle is not None:
            self._cell_toggle(checked)

    def set_date(self, date: dt.date) -> None:
        self._date = date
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

    def refresh(self) -> None:
        if self._date is not None:
            self.set_date(self._date)

    def apply_theme(self) -> None:
        for w in (self.lbl_title, self.lbl_sub, self.lbl_detail,
                  self.body_yi, self.body_ji):
            w.update()
