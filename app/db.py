"""数据层：SQLite 存储记事。

数据库默认位于 %APPDATA%/<组织名>/桌面日历/calendar.db（见 default_db_path），
与安装位置无关，卸载程序不会删除用户数据。
"""
from __future__ import annotations

import datetime as dt
import os
import sqlite3
from typing import Any

from PySide6.QtCore import QStandardPaths

CATEGORIES = ["工作", "个人", "重要", "其他"]

CATEGORY_COLORS = {
    "工作": "#2F6FED",
    "个人": "#12B76A",
    "重要": "#F04438",
    "其他": "#7A5AF8",
}

# 右键给日期单元格打的整体分类标记
DAY_MARKS = {
    "工作": "#2F6FED",
    "值班": "#F59E0B",
    "休息": "#12B76A",
    "请假": "#F04438",
    "外出": "#7A5AF8",
}

# 自定义标记轮换颜色
CUSTOM_MARK_COLORS = [
    "#0EA5E9", "#EC4899", "#14B8A6", "#8B5CF6",
    "#F97316", "#06B6D4", "#EF4444", "#84CC16",
]

REMIND_OPTIONS = [
    ("不提醒", -1),
    ("准时提醒", 0),
    ("提前 5 分钟", 5),
    ("提前 15 分钟", 15),
    ("提前 30 分钟", 30),
    ("提前 1 小时", 60),
    ("提前 1 天", 1440),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT    NOT NULL,
    date          TEXT    NOT NULL,
    all_day       INTEGER NOT NULL DEFAULT 1,
    start_time    TEXT    NOT NULL DEFAULT '',
    category      TEXT    NOT NULL DEFAULT '工作',
    note          TEXT    NOT NULL DEFAULT '',
    remind_minutes INTEGER NOT NULL DEFAULT -1,
    created_at    TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_events_date ON events(date);
CREATE INDEX IF NOT EXISTS idx_events_title ON events(title);
CREATE TABLE IF NOT EXISTS day_marks (
    date  TEXT PRIMARY KEY,
    label TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mark_options (
    label      TEXT PRIMARY KEY,
    color      TEXT    NOT NULL DEFAULT '#6B7280',
    builtin    INTEGER NOT NULL DEFAULT 0,
    hidden     INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_mark_options_visible ON mark_options(hidden, sort_order);
CREATE TABLE IF NOT EXISTS todos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    note       TEXT    NOT NULL DEFAULT '',
    done       INTEGER NOT NULL DEFAULT 0,
    done_at    TEXT    NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_todos_done ON todos(done, sort_order);
"""


def default_db_path() -> str:
    """优先使用 QStandardPaths 的 AppDataLocation（与安装位置无关，升级不丢数据）。"""
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    if not base:
        base = os.path.join(os.path.expanduser("~"), "AppData", "Roaming", "桌面日历")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "calendar.db")


class Database:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or default_db_path()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._ensure_mark_options()

    def _ensure_mark_options(self) -> None:
        """初始化默认标记，并把历史自定义标记导入可复用列表。"""
        for order, (label, color) in enumerate(DAY_MARKS.items()):
            self.conn.execute(
                "INSERT OR IGNORE INTO mark_options (label, color, builtin, sort_order) "
                "VALUES (?, ?, 1, ?)",
                (label, color, order),
            )
        existing = {r["label"] for r in self.conn.execute("SELECT label FROM mark_options")}
        order = self.conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) FROM mark_options"
        ).fetchone()[0]
        for row in self.conn.execute("SELECT DISTINCT label FROM day_marks"):
            label = row["label"]
            if not label or label in existing:
                continue
            order += 1
            color = CUSTOM_MARK_COLORS[(order - len(DAY_MARKS)) % len(CUSTOM_MARK_COLORS)]
            self.conn.execute(
                "INSERT INTO mark_options (label, color, builtin, sort_order) VALUES (?, ?, 0, ?)",
                (label, color, order),
            )
        self.conn.commit()

    # ------------------------------------------------------------------ 查询
    def by_date(self, date: dt.date) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM events WHERE date = ? "
            "ORDER BY all_day DESC, CASE WHEN start_time = '' THEN '99:99' ELSE start_time END",
            (date.isoformat(),),
        ).fetchall()
        return [dict(r) for r in rows]

    def in_range(self, start: dt.date, end: dt.date) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM events WHERE date BETWEEN ? AND ? "
            "ORDER BY date, all_day DESC, CASE WHEN start_time = '' THEN '99:99' ELSE start_time END",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        return [dict(r) for r in rows]

    def all_events(self) -> list[dict[str, Any]]:
        """全部记事：从最早有记录的日期起，按日期升序。"""
        rows = self.conn.execute(
            "SELECT * FROM events "
            "ORDER BY date, all_day DESC, CASE WHEN start_time = '' THEN '99:99' ELSE start_time END"
        ).fetchall()
        return [dict(r) for r in rows]

    def month_counts(self, year: int, month: int) -> dict[str, list[str]]:
        """返回 {date: [category, ...]}，用于日历格子上的彩色圆点。

        覆盖视图所在月前后完整 6 周网格范围，跨月补位格同样显示徽标。
        """
        first = dt.date(year, month, 1)
        start = first - dt.timedelta(days=first.weekday())
        end = start + dt.timedelta(days=42)  # 半开区间 [start, end)
        rows = self.conn.execute(
            "SELECT date, category FROM events WHERE date >= ? AND date < ? ORDER BY date",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        out: dict[str, list[str]] = {}
        for r in rows:
            out.setdefault(r["date"], []).append(r["category"] or "其他")
        return out

    def search(self, keyword: str, limit: int = 300) -> list[dict[str, Any]]:
        like = f"%{keyword}%"
        rows = self.conn.execute(
            "SELECT * FROM events WHERE title LIKE ? OR note LIKE ? OR category LIKE ? "
            "ORDER BY date DESC LIMIT ?",
            (like, like, like, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def remindable(self, day: dt.date) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM events WHERE date = ? AND remind_minutes >= 0 AND all_day = 0 AND start_time <> ''",
            (day.isoformat(),),
        ).fetchall()
        return [dict(r) for r in rows]

    def get(self, event_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        return dict(row) if row else None

    # -------------------------------------------------------------- 日期标记
    def set_day_mark(self, date: dt.date, label: str) -> None:
        self.conn.execute(
            "INSERT INTO day_marks (date, label) VALUES (?, ?) "
            "ON CONFLICT(date) DO UPDATE SET label = excluded.label",
            (date.isoformat(), label),
        )
        self.conn.commit()

    def get_day_mark(self, date: dt.date) -> str | None:
        row = self.conn.execute("SELECT label FROM day_marks WHERE date = ?", (date.isoformat(),)).fetchone()
        return row["label"] if row else None

    def month_marks(self, year: int, month: int) -> dict[str, str]:
        """返回 {date: label}，覆盖视图所在月前后完整 6 周范围。"""
        first = dt.date(year, month, 1)
        start = first - dt.timedelta(days=first.weekday())
        end = start + dt.timedelta(days=41)
        rows = self.conn.execute(
            "SELECT date, label FROM day_marks WHERE date >= ? AND date <= ?",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        return {r["date"]: r["label"] for r in rows}

    def clear_day_mark(self, date: dt.date) -> None:
        self.conn.execute("DELETE FROM day_marks WHERE date = ?", (date.isoformat(),))
        self.conn.commit()

    # -------------------------------------------------------------- 标记选项
    def mark_options(self, include_hidden: bool = False) -> list[dict[str, Any]]:
        """标记选项；默认标记在前，自定义标记按创建顺序排列。"""
        sql = "SELECT label, color, builtin, hidden, sort_order FROM mark_options"
        if not include_hidden:
            sql += " WHERE hidden = 0"
        sql += " ORDER BY builtin DESC, sort_order ASC, label ASC"
        return [dict(r) for r in self.conn.execute(sql).fetchall()]

    def add_mark_option(self, label: str) -> bool:
        """新增或恢复标记选项；返回 False 表示已存在且未隐藏。"""
        label = (label or "").strip()[:8]
        if not label:
            return False
        row = self.conn.execute(
            "SELECT hidden FROM mark_options WHERE label = ?", (label,)
        ).fetchone()
        if row is not None:
            if not row["hidden"]:
                return False
            self.conn.execute(
                "UPDATE mark_options SET hidden = 0 WHERE label = ?", (label,)
            )
            self.conn.commit()
            return True
        order = self.conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM mark_options"
        ).fetchone()[0]
        color = CUSTOM_MARK_COLORS[(order - len(DAY_MARKS)) % len(CUSTOM_MARK_COLORS)]
        self.conn.execute(
            "INSERT INTO mark_options (label, color, builtin, sort_order) VALUES (?, ?, 0, ?)",
            (label, color, order),
        )
        self.conn.commit()
        return True

    def set_mark_option_hidden(self, label: str, hidden: bool = True) -> None:
        """停用/恢复标记选项；日期上已使用的标记不受影响。"""
        self.conn.execute(
            "UPDATE mark_options SET hidden = ? WHERE label = ?",
            (1 if hidden else 0, label),
        )
        self.conn.commit()

    # ------------------------------------------------------------------ 写入
    def add(self, ev: dict[str, Any]) -> int:
        cur = self.conn.execute(
            "INSERT INTO events (title, date, all_day, start_time, category, note, remind_minutes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ev["title"].strip(),
                ev["date"],
                int(ev.get("all_day", 1)),
                ev.get("start_time", "") if not ev.get("all_day") else "",
                ev.get("category", "工作"),
                ev.get("note", ""),
                int(ev.get("remind_minutes", -1)),
                dt.datetime.now().isoformat(timespec="seconds"),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update(self, event_id: int, ev: dict[str, Any]) -> None:
        self.conn.execute(
            "UPDATE events SET title = ?, date = ?, all_day = ?, start_time = ?, category = ?, "
            "note = ?, remind_minutes = ? WHERE id = ?",
            (
                ev["title"].strip(),
                ev["date"],
                int(ev.get("all_day", 1)),
                ev.get("start_time", "") if not ev.get("all_day") else "",
                ev.get("category", "工作"),
                ev.get("note", ""),
                int(ev.get("remind_minutes", -1)),
                event_id,
            ),
        )
        self.conn.commit()

    def delete(self, event_id: int) -> None:
        self.conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ 待办
    def todos(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM todos ORDER BY done ASC, sort_order ASC, id ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def add_todo(self, title: str, note: str = "") -> int:
        order = self.conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM todos").fetchone()[0]
        cur = self.conn.execute(
            "INSERT INTO todos (title, note, sort_order, created_at) VALUES (?, ?, ?, ?)",
            (title.strip(), note.strip(), order, dt.datetime.now().isoformat(timespec="seconds")),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update_todo(self, todo_id: int, title: str, note: str) -> None:
        self.conn.execute(
            "UPDATE todos SET title = ?, note = ? WHERE id = ?",
            (title.strip(), note.strip(), todo_id),
        )
        self.conn.commit()

    def set_todo_done(self, todo_id: int, done: bool) -> None:
        self.conn.execute(
            "UPDATE todos SET done = ?, done_at = ? WHERE id = ?",
            (1 if done else 0,
             dt.datetime.now().isoformat(timespec="seconds") if done else "",
             todo_id),
        )
        self.conn.commit()

    def delete_todo(self, todo_id: int) -> None:
        self.conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        self.conn.commit()

    def reorder_todos(self, ids: list[int]) -> None:
        self.conn.executemany("UPDATE todos SET sort_order = ? WHERE id = ?",
                              [(i, todo_id) for i, todo_id in enumerate(ids)])
        self.conn.commit()

    def clear_done_todos(self) -> None:
        self.conn.execute("DELETE FROM todos WHERE done = 1")
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
