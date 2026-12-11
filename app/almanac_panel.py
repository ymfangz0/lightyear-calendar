"""黄历面板：侧栏第一个页签，展示选中日期的完整黄历详情与当年二十四节气。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import almanac, theme
from .lunar import lunar_full, weekday_cn


class AlmanacPanel(QScrollArea):
    """只读黄历详情；由主窗口在选中日期变化时调用 set_date()。

    termClicked 信号在用户点击二十四节气条目时发出对应日期，供主窗口跳转。
    """

    termClicked = Signal(object)  # datetime.date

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

        # 二十四节气：当年完整列表，点击条目跳转到该日
        self.lbl_terms_title = QLabel()
        self.lbl_terms_title.setObjectName("TermSectionTitle")
        v.addWidget(self.lbl_terms_title)

        self.term_buttons: list[QPushButton] = []
        self.grid_terms = QGridLayout()
        self.grid_terms.setContentsMargins(0, 0, 0, 0)
        self.grid_terms.setHorizontalSpacing(5)
        self.grid_terms.setVerticalSpacing(5)
        v.addLayout(self.grid_terms)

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

        self._build_terms(date)

    def _build_terms(self, date: dt.date) -> None:
        """更新当年二十四节气网格（按钮按需复用，避免反复销毁导致布局错乱）。"""
        rows = almanac.year_jieqi(date.year)
        self.lbl_terms_title.setText(f"二十四节气 · {date.year}")
        if not rows:
            return

        # 当前所处节气：最后一个日期 <= 选中日期的节气
        current_iso = ""
        for iso, _name in rows:
            if iso <= date.isoformat():
                current_iso = iso
            else:
                break

        # 按钮数量按年份固定为 24；仅首次创建，之后复用
        if len(self.term_buttons) != len(rows):
            for b in self.term_buttons:
                self.grid_terms.removeWidget(b)
                b.deleteLater()
            self.term_buttons.clear()
            for idx in range(len(rows)):
                btn = QPushButton()
                btn.setObjectName("TermChip")
                btn.clicked.connect(self._on_term_clicked)
                self.grid_terms.addWidget(btn, idx // 4, idx % 4)
                self.term_buttons.append(btn)

        for idx, (iso, name) in enumerate(rows):
            d = dt.date.fromisoformat(iso)
            btn = self.term_buttons[idx]
            btn.setText(f"{name}\n{d.month}/{d.day}")
            btn.setToolTip(f"{name}　{d.year}年{d.month}月{d.day}日（点击跳转）")
            obj = "TermChipCurrent" if iso == current_iso else "TermChip"
            if btn.objectName() != obj:
                btn.setObjectName(obj)
                # objectName 变化后需重新应用样式
                btn.style().unpolish(btn)
                btn.style().polish(btn)

    def _on_term_clicked(self) -> None:
        sender = self.sender()
        if sender not in self.term_buttons:
            return
        idx = self.term_buttons.index(sender)
        rows = almanac.year_jieqi(self._date.year if self._date else dt.date.today().year)
        if 0 <= idx < len(rows):
            self.termClicked.emit(dt.date.fromisoformat(rows[idx][0]))

    def refresh(self) -> None:
        if self._date is not None:
            self.set_date(self._date)

    def apply_theme(self) -> None:
        for w in (self.lbl_title, self.lbl_sub, self.lbl_detail,
                  self.body_yi, self.body_ji, self.lbl_terms_title):
            w.update()
        for b in self.term_buttons:
            b.update()
