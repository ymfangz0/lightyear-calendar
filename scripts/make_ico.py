"""生成 build/app.ico：用 Qt 离屏渲染多尺寸 PNG，再按 ICO 规范打包（无需 Pillow）。

用法：.venv\\Scripts\\python.exe scripts\\make_ico.py
"""
from __future__ import annotations

import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.icons import _draw  # noqa: E402

SIZES = [16, 24, 32, 48, 64, 128, 256]


def png_bytes(size: int) -> bytes:
    pm = _draw(size)
    buf = QByteArray()
    device = QBuffer(buf)
    device.open(QIODevice.WriteOnly)
    pm.save(device, "PNG")
    device.close()
    return bytes(buf)


def main() -> None:
    app = QApplication.instance() or QApplication([])  # noqa: F841

    images = [(s, png_bytes(s)) for s in SIZES]
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)

    entries = b""
    offset = 6 + 16 * count
    payload = b""
    for size, data in images:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        payload += data

    out_dir = os.path.join(ROOT, "build")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "app.ico")
    with open(out, "wb") as f:
        f.write(header + entries + payload)
    print(f"已生成 {out}（{count} 个尺寸，共 {os.path.getsize(out)} 字节）")


if __name__ == "__main__":
    main()
