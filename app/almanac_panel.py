"""黄历面板：侧栏第三个页签，展示选中日期的完整黄历详情。"""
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
            self.chk_cell.toggled.connect(cell_toggle)
            v.addWidget(self.chk_cell)

        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("AlmanacTitle")
        self.lbl_title.setWordWrap(True)
        v.addWidget(self.lbl_title)

        self.lbl_sub = QLabel()
        self.lbl_sub.setObjectName("AlmanacSub")
        self.lbl_sub.setWordWrap(True)
        v.addWidget(self.lbl_sub)

        self.yi_box = self._make_box("宜", "AlmanacYi")
        self.ji_box = self._make_box("忌", "AlmanacJi")
        v.addWidget(self.yi_box)
        v.addWidget(self.ji_box)

        self.lbl_detail = QLabel()
        self.lbl_detail.setObjectName("AlmanacDetail")
        self.lbl_detail.setWordWrap(True)
        v.addWidget(self.lbl_detail)

        v.addStretch(1)
        self.set_date(dt.date.today())

    def _make_box(self, title: str, object_name: str) -> QWidget:
        box = QFrame()
        box.setObjectName(object_name)
        h = QHBoxLayout(box)
        h.setContentsMargins(10, 8, 10, 8)
        h.setSpacing(10)
        head = QLabel(title)
        head.setObjectName("AlmanacBoxHead")
        head.setFixedWidth(20)
        h.addWidget(head)
        body = QLabel()
        body.setObjectName("AlmanacBoxBody")
        body.setWordWrap(True)
        body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        h.addWidget(body, 1)
        setattr(self, "_body_yi" if title == "宜" else "_body_ji", body)
        return box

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
            self._body_yi.setText("、".join(info["yi"]) or "—")
            self._body_ji.setText("、".join(info["ji"]) or "—")
            self.lbl_detail.setText(
                f"干支：{info['ganzhi_year']}年 {info['ganzhi_month']}月 {info['ganzhi_day']}日\n"
                f"生肖：{info['zodiac']}年\n"
                f"冲煞：冲{info['chong']}　煞{info['sha']}\n"
                f"五行：{info['nayin']}\n"
                f"值星：{info['zhixing']}\n"
                f"吉神：{info['tianshen']}"
            )
        else:
            self._body_yi.setText("—")
            self._body_ji.setText("—")
            self.lbl_detail.setText("黄历数据不可用（依赖未安装）")

    def refresh(self) -> None:
        if self._date is not None:
            self.set_date(self._date)

    def apply_theme(self) -> None:
        """主题切换后重刷控件（样式由 QSS 统一处理，此处仅触发 update）。"""
        for w in (self.lbl_title, self.lbl_sub, self.lbl_detail,
                  self._body_yi, self._body_ji):
            w.update()
