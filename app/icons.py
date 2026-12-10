"""程序图标：用 QPainter 直接绘制，避免依赖外部图片资源。"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap


def _draw(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    radius = size * 0.22
    # 底：圆角蓝色方块
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2F6FED"))
    p.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)

    # 白色日历页
    m = size * 0.16
    page = QRectF(m, m * 1.15, size - 2 * m, size - m * 2.2)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(page, size * 0.05, size * 0.05)

    # 顶部红条
    p.setBrush(QColor("#F04438"))
    p.drawRoundedRect(QRectF(page.left(), page.top(), page.width(), size * 0.10), size * 0.03, size * 0.03)

    # 网格点
    p.setBrush(QColor("#C7D6F7"))
    r = max(1.0, size * 0.022)
    cols, rows = 3, 2
    gx = page.width() / (cols + 1)
    gy = (page.height() - size * 0.16) / (rows + 1)
    for cx in range(cols):
        for cy in range(rows):
            x = page.left() + gx * (cx + 1)
            y = page.top() + size * 0.16 + gy * (cy + 1)
            p.drawEllipse(QRectF(x - r, y - r, r * 2, r * 2))

    # 日期数字
    p.setPen(QPen(QColor("#2F6FED")))
    f = QFont("Microsoft YaHei UI")
    f.setPixelSize(int(size * 0.30))
    f.setBold(True)
    p.setFont(f)
    p.drawText(
        QRectF(page.left(), page.top() + size * 0.16, page.width(), page.height() - size * 0.20),
        Qt.AlignCenter,
        "31",
    )
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_draw(s))
    return icon


def save_ico(path: str) -> None:
    """供打包脚本调用：多尺寸 PNG 写入，再由 Pillow 合成 ico。"""
    pm = _draw(256)
    pm.save(path.rsplit(".", 1)[0] + ".png", "PNG")
