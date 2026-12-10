"""从右往左无缝滚动的文本控件（顶部展示条）。

- 文本从控件右端进入，匀速左移，完全滚出左端后短暂停顿，再开始下一条
- 每条文本完整滚出后发出 cycleDone 信号，由主窗口决定下一条内容
- 双击可快速编辑当前文本（由主窗口处理）
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from . import theme


class MarqueeLabel(QWidget):
    doubleClicked = Signal()
    cycleDone = Signal()  # 一条文本完整滚出左端时发出

    def __init__(
        self,
        parent=None,
        interval_ms: int = 50,
        step_px: float = 1.5,
        pause_ticks: int = 14,
    ) -> None:
        super().__init__(parent)
        self._text = ""
        self._offset: float | None = None  # None = 待首次绘制时初始化
        self._step = step_px
        self._pause_ticks = pause_ticks   # 滚出后停顿的 tick 数（14×50ms ≈ 0.7s）
        self._waiting = 0                 # >0 表示正处于滚出后的停顿期
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)  # 50ms / 1.5px ≈ 30px/s，缓慢平缓
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.setMinimumHeight(30)
        self.setCursor(Qt.IBeamCursor)
        self.setAttribute(Qt.WA_Hover, True)

    # ------------------------------------------------------------------ 数据
    def setText(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self._offset = None  # 新文本从右端重新进入
            self._waiting = 0
            self.update()

    def text(self) -> str:
        return self._text

    # ------------------------------------------------------------------ 滚动
    def _tick(self) -> None:
        if not self._text or self.width() <= 0:
            return
        if self._offset is None:
            self._offset = float(self.width() - 8)
        if self._waiting > 0:
            # 停顿期：让上一条彻底消失后，再让（可能已被替换的）新文本进场
            self._waiting -= 1
            if self._waiting == 0:
                self._offset = float(self.width() - 8)
            self.update()
            return
        tw = self.fontMetrics().horizontalAdvance(self._text)
        self._offset -= self._step
        if self._offset < -tw - 8:
            # 完整滚出左端：通知主窗口换下一条，并停顿片刻
            self.cycleDone.emit()
            self._waiting = self._pause_ticks
            self._offset = -tw - 16.0  # 确保停在视野外
        self.update()

    # ------------------------------------------------------------------ 事件
    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.doubleClicked.emit()
        super().mouseDoubleClickEvent(e)

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        f = QFont(self.font())
        f.setPointSizeF(11.0)
        p.setFont(f)
        p.setPen(QColor(theme.CUR["text"]))
        if self._offset is None:
            self._offset = float(self.width() - 8)
        tw = self.fontMetrics().horizontalAdvance(self._text)
        r = QRectF(self._offset, 0, tw + 40, self.height())
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, self._text)
        p.end()
