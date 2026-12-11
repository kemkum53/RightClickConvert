"""Background picture of the macOS .dmg window (drawn with Qt, used by build.py).

The window is WIDTH x HEIGHT points; icons sit at APP_POS and APPS_POS (centres).
Preview: python scripts/dmg_background.py build/dmg
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
    QRadialGradient,
)

WIDTH, HEIGHT = 660, 420
APP_POS = (180, 205)
APPS_POS = (480, 205)
ICON_SIZE = 128
LABEL_OFFSET = 83   # icon centre -> centre of Finder's name label (13 pt text)

TITLE = "Drag RightClickConvert to Applications"
FOOTER = "To update, drag the new version over the old one and choose Replace."


def render(scale: int) -> QImage:
    image = QImage(WIDTH * scale, HEIGHT * scale, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(scale)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    base = QLinearGradient(0, 0, 0, HEIGHT)
    base.setColorAt(0, QColor("#1C2433"))
    base.setColorAt(1, QColor("#0E121A"))
    p.fillRect(QRectF(0, 0, WIDTH, HEIGHT), base)

    # Soft blue glow behind the icons.
    glow = QRadialGradient(QPointF(WIDTH / 2, APP_POS[1]), WIDTH * 0.55)
    glow.setColorAt(0, QColor(30, 140, 255, 70))
    glow.setColorAt(1, QColor(30, 140, 255, 0))
    p.fillRect(QRectF(0, 0, WIDTH, HEIGHT), glow)

    # Title.
    font = QFont(["Helvetica Neue", "Helvetica", "Segoe UI", "Arial"])
    font.setPixelSize(19)
    font.setWeight(QFont.Weight.DemiBold)
    p.setFont(font)
    p.setPen(QColor("#F2F5FA"))
    p.drawText(QRectF(0, 34, WIDTH, 30), Qt.AlignmentFlag.AlignCenter, TITLE)

    # Arrow from the app to Applications.
    left = APP_POS[0] + ICON_SIZE / 2 + 18
    right = APPS_POS[0] - ICON_SIZE / 2 - 18
    y = APP_POS[1]
    arrow = QLinearGradient(left, 0, right, 0)
    arrow.setColorAt(0, QColor(51, 177, 255, 90))
    arrow.setColorAt(1, QColor("#33B1FF"))
    pen = QPen(arrow, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    path = QPainterPath(QPointF(left, y + 6))
    path.quadTo(QPointF((left + right) / 2, y - 26), QPointF(right - 4, y + 2))
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    head = QPainterPath()
    head.moveTo(right + 6, y + 4)
    head.lineTo(right - 12, y - 10)
    head.lineTo(right - 8, y + 14)
    head.closeSubpath()
    p.setPen(QPen(QColor("#33B1FF"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor("#33B1FF"))
    p.drawPath(head)

    # Finder draws the icon names itself: black in light mode, white in dark mode. A mid-tone
    # plate under each name keeps both readable on this dark background.
    for (x, y), width in ((APP_POS, 148), (APPS_POS, 112)):
        plate = QRectF(x - width / 2, y + LABEL_OFFSET - 11, width, 22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#8A96AA"))
        p.drawRoundedRect(plate, 11, 11)

    # Footer hint.
    font.setPixelSize(12)
    font.setWeight(QFont.Weight.Normal)
    p.setFont(font)
    p.setPen(QColor(220, 228, 240, 150))
    p.drawText(QRectF(0, HEIGHT - 52, WIDTH, 24), Qt.AlignmentFlag.AlignCenter, FOOTER)
    p.end()
    return image


def write(folder: Path) -> tuple[Path, Path]:
    """Write background.png (1x) and background@2x.png; returns both paths."""
    if QGuiApplication.instance() is None:
        # The native platform plugin (not "offscreen") is needed for system fonts.
        QGuiApplication(sys.argv[:1])
    folder.mkdir(parents=True, exist_ok=True)
    one, two = folder / "background.png", folder / "background@2x.png"
    render(1).save(str(one))
    render(2).save(str(two))
    return one, two


if __name__ == "__main__":
    print(write(Path(sys.argv[1] if len(sys.argv) > 1 else "build/dmg")))
