"""Render the app icon in every size the platforms need.

    python scripts/make_icons.py

Writes into src/rightclickconvert/resources:
  icon.png        256 px  window icon on macOS/Linux, Linux menu entries
  icon-1024.png   1024 px macOS app icon (PyInstaller turns it into .icns)
  icon.ico        16-256 px Windows exe, installer and Explorer menu
"""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)

OUT = Path(__file__).resolve().parents[1] / "src" / "rightclickconvert" / "resources"
TOP, BOTTOM = QColor("#33B1FF"), QColor("#0A5FD8")
GLYPH = QColor("#FFFFFF")


def render(size: int, margin: float) -> QImage:
    """Rounded tile with the 'two frames + convert arrows' glyph.

    margin: empty border as a fraction of the size (macOS icons leave ~10 %).
    """
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    inset = size * margin
    tile = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
    gradient = QLinearGradient(tile.topLeft(), tile.bottomLeft())
    gradient.setColorAt(0, TOP)
    gradient.setColorAt(1, BOTTOM)
    background = QBrush(gradient)
    radius = tile.width() * 0.225
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(background)
    p.drawRoundedRect(tile, radius, radius)

    # Glyph drawn on a 32-unit grid inside the tile.
    unit = tile.width() / 32
    p.translate(tile.topLeft())
    p.scale(unit, unit)
    pen = QPen(GLYPH, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

    back = QRectF(13.5, 7.5, 11.5, 11.5)
    front = QRectF(7, 13, 11.5, 11.5)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(back, 2.6, 2.6)
    # Knock the back frame out behind the front one (same gradient, so it blends in).
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(background_in_grid(tile, unit))
    p.drawRoundedRect(front.adjusted(-1.6, -1.6, 1.6, 1.6), 3.6, 3.6)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(front, 2.6, 2.6)

    arrow(p, pen, center=QPointF(12, 12), radius=7.2, start=180, end=90)
    arrow(p, pen, center=QPointF(20, 20), radius=7.2, start=0, end=-90)
    p.end()
    return image


def background_in_grid(tile: QRectF, unit: float) -> QBrush:
    """The tile gradient expressed in the glyph's 32-unit coordinates."""
    gradient = QLinearGradient(0, 0, 0, tile.height() / unit)
    gradient.setColorAt(0, TOP)
    gradient.setColorAt(1, BOTTOM)
    return QBrush(gradient)


def arrow(p: QPainter, pen: QPen, center: QPointF, radius: float, start: float, end: float) -> None:
    """Quarter-circle arc from angle start to end (degrees, Qt convention) with a head at end."""
    rect = QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)
    path = QPainterPath()
    path.arcMoveTo(rect, start)
    path.arcTo(rect, start, end - start)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)

    tip = path.currentPosition()
    # Head points along the tangent at the end of the arc.
    direction = 1 if end > start else -1
    angle = math.radians(end)
    tangent = QPointF(-math.sin(angle) * direction, -math.cos(angle) * direction)
    normal = QPointF(-tangent.y(), tangent.x())
    length, half = 3.4, 2.6
    tip = tip + tangent * 1.2
    base = tip - tangent * length
    head = QPainterPath()
    head.moveTo(tip)
    head.lineTo(base + normal * half)
    head.lineTo(base - normal * half)
    head.closeSubpath()
    p.setPen(QPen(GLYPH, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(GLYPH)
    p.drawPath(head)


def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def main() -> int:
    QGuiApplication(sys.argv[:1] + ["-platform", "offscreen"])
    from PIL import Image  # dev dependency (pillow)

    render(1024, margin=0.09).save(str(OUT / "icon-1024.png"))
    render(256, margin=0.03).save(str(OUT / "icon.png"))
    # Windows: small sizes get a nearly full-bleed tile so the glyph stays legible.
    frames = [Image.open(io.BytesIO(png_bytes(render(s, margin=0.0 if s <= 32 else 0.03))))
              for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
    frames[-1].save(OUT / "icon.ico", format="ICO", sizes=[f.size for f in frames],
                    append_images=frames[:-1])
    print("written to", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
