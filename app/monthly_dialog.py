"""月度台历模板管理：目录设置 + 12 宫格自检（文件名、状态、缺失提示）。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import monthly_image


class MonthlyTemplateDialog(QDialog):
    """显示 12 个月底图的装载状态，并允许更换模板目录。"""

    def __init__(self, store: monthly_image.MonthlyImageStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("月度台历模板")
        self.setMinimumSize(720, 520)
        self.resize(820, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        head = QLabel("12 张底图按文件名中的月份数字对应（01.png … 12.png），与摆放顺序无关。")
        head.setWordWrap(True)
        head.setObjectName("Hint")
        root.addWidget(head)

        # 目录行
        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        dir_row.addWidget(QLabel("模板目录："))
        self.lbl_dir = QLabel()
        self.lbl_dir.setObjectName("Hint")
        self.lbl_dir.setWordWrap(True)
        dir_row.addWidget(self.lbl_dir, 1)
        btn_pick = QPushButton("选择目录")
        btn_pick.clicked.connect(self._pick_dir)
        btn_open = QPushButton("打开目录")
        btn_open.clicked.connect(self._open_dir)
        btn_rescan = QPushButton("重新扫描")
        btn_rescan.clicked.connect(self._on_rescan_clicked)
        dir_row.addWidget(btn_pick)
        dir_row.addWidget(btn_open)
        dir_row.addWidget(btn_rescan)
        root.addLayout(dir_row)

        # 12 宫格
        self.grid = QGridLayout()
        self.grid.setSpacing(8)
        root.addLayout(self.grid, 1)

        self.lbl_summary = QLabel()
        self.lbl_summary.setObjectName("Hint")
        root.addWidget(self.lbl_summary)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        btn_close = QPushButton("完成")
        btn_close.setObjectName("Primary")
        btn_close.clicked.connect(self.accept)
        close_row.addWidget(btn_close)
        root.addLayout(close_row)

        self.on_changed = None  # 回调：目录/内容变化后通知主窗口刷新
        self._rescan()

    def _rescan(self) -> None:
        result = self.store.scan()
        self.lbl_dir.setText(result.directory or "（未设置）")
        # 清理旧宫格
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        for month in range(1, 13):
            entry = result.entries[month]
            card = QFrame()
            card.setObjectName("MonthlyCard")
            card.setFixedHeight(150)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(4, 4, 4, 4)
            lay.setSpacing(2)

            title = QLabel(f"{month:02d} 月")
            title.setAlignment(Qt.AlignCenter)
            title.setObjectName("MonthlyCardTitle")
            lay.addWidget(title)

            thumb = QLabel()
            thumb.setAlignment(Qt.AlignCenter)
            thumb.setScaledContents(True)
            thumb.setFixedHeight(92)
            if entry.path and os.path.isfile(entry.path):
                pm = QPixmap(entry.path)
                if not pm.isNull():
                    thumb.setPixmap(pm.scaled(100, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            lay.addWidget(thumb, 1)

            if entry.status == monthly_image.STATUS_OK:
                status = "正常"
                name = os.path.basename(entry.path or "")
            elif entry.status == monthly_image.STATUS_DUPLICATE:
                status = f"重复 {len(entry.candidates)} 张"
                name = os.path.basename(entry.path or "")
            else:
                status = "缺失"
                name = "未找到模板"
            info = QLabel(f"{status}\n{name}")
            info.setAlignment(Qt.AlignCenter)
            info.setObjectName("MonthlyCardStatus")
            info.setWordWrap(True)
            lay.addWidget(info)

            self.grid.addWidget(card, (month - 1) // 4, (month - 1) % 4)

        invalid = "；".join(result.invalid_files[:5])
        extra = f"；忽略无月份文件：{invalid}" if invalid else ""
        self.lbl_summary.setText(
            f"已装载 {result.ok_count}/12 张"
            + (f"；缺失月份：{result.missing_months}" if result.missing_months else "")
            + (f"；重复月份：{result.duplicate_months}" if result.duplicate_months else "")
            + extra
        )

    def _on_rescan_clicked(self) -> None:
        self._rescan()
        self._notify_refresh()

    def _pick_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择月度底图目录", self.store.directory)
        if not path:
            return
        self.store.directory = path
        self.store.clear_cache()
        self._rescan()
        if self.on_changed:
            self.on_changed(path)

    def _open_dir(self) -> None:
        path = self.store.directory
        if path and os.path.isdir(path):
            try:
                os.startfile(path)  # noqa: S606 - Windows 资源管理器
            except OSError:
                pass

    def _notify_refresh(self) -> None:
        if self.on_changed:
            self.on_changed(self.store.directory)
