"""重要待办面板：与日期弱关联的快速待办清单（无优先级、无截止日期）。"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import db


class TodoEditDialog(QDialog):
    """轻量编辑框：标题 + 备注。"""

    def __init__(self, parent=None, title: str = "", note: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("编辑待办")
        self.setModal(True)
        self.setMinimumWidth(360)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        form = QFormLayout()
        form.setHorizontalSpacing(10)
        self.ed_title = QLineEdit(title)
        self.ed_title.setMaxLength(120)
        self.ed_title.setPlaceholderText("待办内容")
        self.ed_note = QPlainTextEdit(note)
        self.ed_note.setPlaceholderText("备注（可选）")
        self.ed_note.setFixedHeight(80)
        form.addRow("内容", self.ed_title)
        form.addRow("备注", self.ed_note)
        root.addLayout(form)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("保存")
        save.setObjectName("Primary")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        row.addWidget(cancel)
        row.addWidget(save)
        root.addLayout(row)
        self.ed_title.setFocus()

    def value(self) -> tuple[str, str]:
        return self.ed_title.text().strip(), self.ed_note.toPlainText().strip()


class TodoPanel(QWidget):
    """右侧栏「重要待办」页签内容。"""

    changed = Signal()  # 数据变更，用于刷新头部数量角标

    def __init__(self, database: db.Database, parent=None) -> None:
        super().__init__(parent)
        self.db = database
        self._refreshing = False
        self._show_done = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 12, 10, 8)
        root.setSpacing(8)

        tip = QLabel("与日期无关；右键移入已完成，双击编辑")
        tip.setObjectName("Hint")
        root.addWidget(tip)

        self.ed_quick = QLineEdit()
        self.ed_quick.setPlaceholderText("添加待办，回车保存")
        self.ed_quick.returnPressed.connect(self._add)
        root.addWidget(self.ed_quick)

        self.list_open = self._make_list(allow_reorder=True)
        root.addWidget(self.list_open, 1)

        self.btn_done = QPushButton("已完成 0 项  ▸")
        self.btn_done.setObjectName("Ghost")
        self.btn_done.setToolTip("展开 / 收起已完成待办")
        self.btn_done.clicked.connect(self._toggle_done)
        root.addWidget(self.btn_done)

        self.list_done = self._make_list(allow_reorder=False)
        self.list_done.setVisible(False)
        root.addWidget(self.list_done, 1)

        self.btn_clear = QPushButton("清除已完成")
        self.btn_clear.setObjectName("DangerGhost")
        self.btn_clear.clicked.connect(self._clear_done)
        self.btn_clear.setVisible(False)
        root.addWidget(self.btn_clear)

        self.refresh()

    # ------------------------------------------------------------------ 构建
    def _make_list(self, allow_reorder: bool) -> QListWidget:
        lst = QListWidget()
        lst.setObjectName("TodoList")
        lst.setSelectionMode(QAbstractItemView.SingleSelection)
        lst.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        lst.setWordWrap(True)
        lst.setContextMenuPolicy(Qt.CustomContextMenu)
        lst.setToolTip("右键：移入已完成 / 移回未完成 / 编辑 / 上移下移 / 删除")
        lst.customContextMenuRequested.connect(lambda pos, w=lst: self._menu(w, pos))
        lst.itemDoubleClicked.connect(lambda _item, w=lst: self._edit(w))
        if allow_reorder:
            lst.setDragDropMode(QAbstractItemView.InternalMove)
            lst.setDefaultDropAction(Qt.MoveAction)
            lst.model().rowsMoved.connect(self._save_order_deferred)
        return lst

    # ------------------------------------------------------------------ 数据
    def refresh(self) -> None:
        self._refreshing = True
        rows = self.db.todos()
        self.list_open.clear()
        self.list_done.clear()
        done_count = 0
        for row in rows:
            item = self._make_item(row)
            if row["done"]:
                done_count += 1
                self.list_done.addItem(item)
            else:
                self.list_open.addItem(item)
        self.btn_done.setText(f"已完成 {done_count} 项  {'▾' if self._show_done else '▸'}")
        self.list_done.setVisible(self._show_done and done_count > 0)
        self.btn_clear.setVisible(self._show_done and done_count > 0)
        self._refreshing = False
        self.changed.emit()

    def _make_item(self, row: dict) -> QListWidgetItem:
        item = QListWidgetItem(row["title"])
        item.setData(Qt.UserRole, int(row["id"]))
        item.setFlags(
            Qt.ItemIsEnabled | Qt.ItemIsSelectable
            | Qt.ItemIsDragEnabled | Qt.ItemIsDropEnabled
        )
        if row["done"]:
            font = item.font()
            font.setStrikeOut(True)
            item.setFont(font)
            muted = QApplication.palette().color(QPalette.Disabled, QPalette.Text)
            item.setForeground(QColor(muted))
        if row.get("note"):
            item.setToolTip(row["note"])
        return item

    def open_count(self) -> int:
        return self.list_open.count()

    # ------------------------------------------------------------------ 交互
    def _add(self) -> None:
        title = self.ed_quick.text().strip()
        if not title:
            return
        self.db.add_todo(title)
        self.ed_quick.clear()
        self.refresh()

    def _toggle_done(self) -> None:
        self._show_done = not self._show_done
        self.refresh()

    def _clear_done(self) -> None:
        if QMessageBox.question(
            self, "清除已完成", "确定删除所有已完成的待办吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        self.db.clear_done_todos()
        self.refresh()

    def _edit(self, lst: QListWidget) -> None:
        item = lst.currentItem()
        if item is None:
            return
        todo_id = int(item.data(Qt.UserRole))
        row = next((r for r in self.db.todos() if r["id"] == todo_id), None)
        if row is None:
            return
        dlg = TodoEditDialog(self, row["title"], row.get("note", ""))
        if dlg.exec() == QDialog.Accepted:
            title, note = dlg.value()
            if title:
                self.db.update_todo(todo_id, title, note)
                self.refresh()

    def _menu(self, lst: QListWidget, pos) -> None:
        item = lst.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self)
        act_edit = menu.addAction("编辑")
        act_done = act_undone = None
        if lst is self.list_open:
            act_done = menu.addAction("移入已完成")
        elif lst is self.list_done:
            act_undone = menu.addAction("移回未完成")
        act_up = act_down = None
        if lst is self.list_open:
            menu.addSeparator()
            act_up = menu.addAction("上移")
            act_down = menu.addAction("下移")
        menu.addSeparator()
        act_del = menu.addAction("删除")

        chosen = menu.exec(lst.mapToGlobal(pos))
        if chosen is None:
            return
        todo_id = int(item.data(Qt.UserRole))
        if chosen is act_edit:
            lst.setCurrentItem(item)
            self._edit(lst)
        elif chosen is act_done:
            self.db.set_todo_done(todo_id, True)
            self.refresh()
        elif chosen is act_undone:
            self.db.set_todo_done(todo_id, False)
            self.refresh()
        elif chosen is act_del:
            if QMessageBox.question(
                self, "删除待办", "确定删除这条待办吗？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            ) == QMessageBox.Yes:
                self.db.delete_todo(todo_id)
                self.refresh()
        elif chosen is act_up or chosen is act_down:
            row = lst.row(item)
            target = row - 1 if chosen is act_up else row + 1
            if 0 <= target < lst.count():
                self._refreshing = True
                lst.insertItem(target, lst.takeItem(row))
                lst.setCurrentRow(target)
                self._refreshing = False
                self._save_order()

    def _save_order_deferred(self) -> None:
        if self._refreshing:
            return
        QTimer.singleShot(0, self._save_order)

    def _save_order(self) -> None:
        ids = [int(self.list_open.item(i).data(Qt.UserRole))
               for i in range(self.list_open.count())]
        self.db.reorder_todos(ids)
