"""Table painting that stays readable on selected (accent-coloured) rows."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

# item data roles
PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 1   # float 0..1, or None for "unknown"
STATE_ROLE = Qt.ItemDataRole.UserRole + 2      # "running" | "done" | "failed" | "idle"

# (light theme, dark theme)
STATE_COLORS = {
    "done": ("#0f7b0f", "#6ccb5f"),
    "failed": ("#c42b1c", "#ff99a4"),
    "cancelled": ("#6e6e6e", "#a0a0a0"),
}


def _is_dark(palette: QPalette) -> bool:
    return palette.color(QPalette.ColorRole.Base).lightness() < 128


class StatusDelegate(QStyledItemDelegate):
    """Coloured status text; switches to the selection text colour when selected."""

    def initStyleOption(self, option: QStyleOptionViewItem, index) -> None:
        super().initStyleOption(option, index)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        colors = STATE_COLORS.get(index.data(STATE_ROLE))
        if colors and not selected:
            color = QColor(colors[_is_dark(option.palette)])
            option.palette.setColor(QPalette.ColorRole.Text, color)
        elif selected:
            option.palette.setBrush(QPalette.ColorRole.Text,
                                    option.palette.brush(QPalette.ColorRole.HighlightedText))


class ProgressDelegate(QStyledItemDelegate):
    """Thin progress bar plus a right-aligned label, drawn with contrast-aware colours."""

    TEXT_WIDTH = 118

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text, opt.text = opt.text, ""
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)

        palette = opt.palette
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        fg = palette.color(QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text)
        state = index.data(STATE_ROLE) or "idle"
        if selected:
            fill = fg
        elif state in STATE_COLORS:
            fill = QColor(STATE_COLORS[state][_is_dark(palette)])
        else:
            fill = palette.color(QPalette.ColorRole.Highlight)
        track = QColor(fg)
        track.setAlphaF(0.22)

        rect = opt.rect.adjusted(8, 0, -8, 0)
        bar = QRectF(rect.left(), rect.center().y() - 2.5,
                     max(10, rect.width() - self.TEXT_WIDTH - 8), 5)
        fraction = index.data(PROGRESS_ROLE)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(bar, 2.5, 2.5)
        if fraction:
            done = QRectF(bar)
            done.setWidth(bar.width() * max(0.0, min(1.0, fraction)))
            painter.setBrush(fill)
            painter.drawRoundedRect(done, 2.5, 2.5)
        painter.setPen(fg)
        text_rect = rect.adjusted(rect.width() - self.TEXT_WIDTH, 0, 0, 0)
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                         text)
        painter.restore()
