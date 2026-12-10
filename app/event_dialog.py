"""新建 / 编辑记事对话框。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QDate, QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from . import db


class EventDialog(QDialog):
    def __init__(self, parent=None, event: dict | None = None, default_date: dt.date | None = None):
        super().__init__(parent)
        self._event = event
        self._id: int | None = event["id"] if event else None
        self.setWindowTitle("编辑记事" if event else "新建记事")
        self.setModal(True)
        self.setMinimumWidth(430)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)

        title = QLabel("编辑记事" if event else "新建记事")
        title.setStyleSheet("font-size: 15pt; font-weight: 600;")
        root.addWidget(title)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText("例如：项目周会、客户回访…")
        self.ed_title.setMaxLength(120)

        self.ed_date = QDateEdit()
        self.ed_date.setCalendarPopup(True)
        self.ed_date.setDisplayFormat("yyyy-MM-dd")
        self.ed_date.setDate(QDate(default_date.year, default_date.month, default_date.day)
                             if default_date else QDate.currentDate())

        self.chk_allday = QCheckBox("全天")
        self.chk_allday.setChecked(False)  # 默认不勾选全天，需明确时间段

        # 24 小时制下拉时间选择：00:00 ~ 23:55，5 分钟一档，也可直接键入任意时刻
        self.cb_time = QComboBox()
        self.cb_time.setEditable(True)
        self.cb_time.setMaxVisibleItems(12)
        self.cb_time.setToolTip("24 小时制，可下拉选择或直接输入，如 14:30")
        for h in range(24):
            for m in range(0, 60, 5):
                self.cb_time.addItem(f"{h:02d}:{m:02d}")
        self.cb_time.setCurrentText("09:00")
        self.cb_time.lineEdit().setValidator(
            QRegularExpressionValidator(QRegularExpression(r"^([01]\d|2[0-3]):[0-5]\d$"), self)
        )
        self.cb_time.setEnabled(True)
        self.chk_allday.toggled.connect(lambda on: self.cb_time.setEnabled(not on))

        time_row = QHBoxLayout()
        time_row.setSpacing(10)
        time_row.addWidget(self.chk_allday)
        time_row.addWidget(self.cb_time, 1)

        self.cb_category = QComboBox()
        self.cb_category.addItems(db.CATEGORIES)

        self.cb_remind = QComboBox()
        for label, minutes in db.REMIND_OPTIONS:
            self.cb_remind.addItem(label, minutes)

        self.ed_note = QPlainTextEdit()
        self.ed_note.setPlaceholderText("备注（可选）：会议材料、联系人、地点…")
        self.ed_note.setFixedHeight(92)

        form.addRow("标题", self.ed_title)
        form.addRow("日期", self.ed_date)
        form.addRow("时间", time_row)
        form.addRow("分类", self.cb_category)
        form.addRow("提醒", self.cb_remind)
        form.addRow("备注", self.ed_note)
        root.addLayout(form)

        hint = QLabel("提示：提醒需要程序在运行（可最小化到托盘）。全天记事不触发提醒。")
        hint.setObjectName("Hint")
        root.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_delete = QPushButton("删除")
        self.btn_delete.setObjectName("DangerGhost")
        self.btn_delete.clicked.connect(self._on_delete)
        self.btn_delete.setVisible(bool(event))

        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存")
        btn_save.setObjectName("Primary")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self.accept)

        btn_row.addWidget(self.btn_delete)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        root.addLayout(btn_row)

        if event:
            self._load(event)

        self._delete_requested = False
        self.ed_title.setFocus()

    # ------------------------------------------------------------------
    def _load(self, ev: dict) -> None:
        self.ed_title.setText(ev["title"])
        d = dt.date.fromisoformat(ev["date"])
        self.ed_date.setDate(QDate(d.year, d.month, d.day))
        self.chk_allday.setChecked(bool(ev["all_day"]))
        if ev.get("start_time"):
            self.cb_time.setCurrentText(ev["start_time"])
        idx = self.cb_category.findText(ev.get("category") or "工作")
        self.cb_category.setCurrentIndex(max(0, idx))
        if ev.get("note"):
            self.ed_note.setPlainText(ev["note"])
        i = self.cb_remind.findData(int(ev.get("remind_minutes", -1)))
        self.cb_remind.setCurrentIndex(max(0, i))

    def _on_delete(self) -> None:
        if QMessageBox.question(self, "删除记事", "确定删除这条记事吗？",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self._delete_requested = True
            self.accept()

    # ------------------------------------------------------------------
    def delete_requested(self) -> bool:
        return getattr(self, "_delete_requested", False)

    def event_id(self) -> int | None:
        return self._id

    def _time_text(self) -> str:
        """返回规范化 HH:mm；输入非法时回退 09:00。"""
        txt = self.cb_time.currentText().strip()
        try:
            hh, mm = txt.split(":")
            h, m = int(hh), int(mm)
            if 0 <= h <= 23 and 0 <= m <= 59:
                return f"{h:02d}:{m:02d}"
        except Exception:
            pass
        return "09:00"

    def value(self) -> dict:
        d = self.ed_date.date()
        return {
            "title": self.ed_title.text().strip(),
            "date": dt.date(d.year(), d.month(), d.day()).isoformat(),
            "all_day": 1 if self.chk_allday.isChecked() else 0,
            "start_time": "" if self.chk_allday.isChecked() else self._time_text(),
            "category": self.cb_category.currentText(),
            "note": self.ed_note.toPlainText().strip(),
            "remind_minutes": int(self.cb_remind.currentData()),
        }

    def accept(self) -> None:
        if not self.delete_requested() and not self.ed_title.text().strip():
            QMessageBox.warning(self, "提示", "请填写记事标题。")
            self.ed_title.setFocus()
            return
        super().accept()
