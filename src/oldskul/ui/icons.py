"""The small pictures the playlist draws.

They are drawn rather than borrowed, so that they are the same shape
wherever the player runs and take their colour from the theme - and so
that they do not depend on a font having a particular character in
it.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPixmap

#: The icons, made once each.
_icons: dict[tuple[str, int], QIcon] = {}


def heart_path(rect: QRectF) -> QPainterPath:
    """The shape of a heart, drawn in the rectangle given.

    Two lobes and a point: the classic shape, in a square.
    """
    path = QPainterPath()
    left = rect.left()
    top = rect.top()
    width = rect.width()
    height = rect.height()

    def point(x: float, y: float) -> QPointF:
        return QPointF(left + x * width, top + y * height)

    path.moveTo(point(0.50, 1.00))
    path.cubicTo(point(0.00, 0.62), point(0.02, 0.16), point(0.24, 0.16))
    path.cubicTo(point(0.38, 0.16), point(0.46, 0.30), point(0.50, 0.40))
    path.cubicTo(point(0.54, 0.30), point(0.62, 0.16), point(0.76, 0.16))
    path.cubicTo(point(0.98, 0.16), point(1.00, 0.62), point(0.50, 1.00))
    path.closeSubpath()
    return path


def heart_icon(colour: str = "#e05a6d", size: int = 14) -> QIcon:
    """A small heart, in the colour given.

    The icon is made once and kept, because the list asks for it for
    every row that is drawn.
    """
    key = (str(colour), int(size))
    cached = _icons.get(key)
    if cached is not None:
        return cached

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(colour)))
    painter.drawPath(heart_path(QRectF(1, 1, size - 2, size - 2)))
    painter.end()

    icon = QIcon(pixmap)
    _icons[key] = icon
    return icon


def menu_icon(colour: str = "#cccccc", size: int = 16) -> QIcon:
    """Three short lines: the button that opens the commands.

    Drawn rather than typed, so that it is the same everywhere and
    does not need a font that has the character in it.
    """
    key = ("menu:" + str(colour), int(size))
    cached = _icons.get(key)
    if cached is not None:
        return cached

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = painter.pen()
    pen.setColor(QColor(colour))
    pen.setWidthF(max(1.0, size / 8.0))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    left = size * 0.2
    right = size * 0.8
    for fraction in (0.28, 0.5, 0.72):
        y = size * fraction
        painter.drawLine(QPointF(left, y), QPointF(right, y))
    painter.end()

    icon = QIcon(pixmap)
    _icons[key] = icon
    return icon


def play_icon(colour: str = "#cccccc", size: int = 16) -> QIcon:
    """A triangle: the button that starts the collection.

    Drawn rather than typed, for the same reason as the menu's three
    lines.
    """
    key = ("play:" + str(colour), int(size))
    cached = _icons.get(key)
    if cached is not None:
        return cached

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(colour)))
    path = QPainterPath()
    path.moveTo(size * 0.30, size * 0.20)
    path.lineTo(size * 0.82, size * 0.50)
    path.lineTo(size * 0.30, size * 0.80)
    path.closeSubpath()
    painter.drawPath(path)
    painter.end()

    icon = QIcon(pixmap)
    _icons[key] = icon
    return icon


def add_icon(colour: str = "#cccccc", size: int = 16) -> QIcon:
    """A cross: the button that adds to the collection being shown.

    Drawn rather than typed, for the same reason as the menu's three
    lines.
    """
    key = ("add:" + str(colour), int(size))
    cached = _icons.get(key)
    if cached is not None:
        return cached

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = painter.pen()
    pen.setColor(QColor(colour))
    pen.setWidthF(max(1.0, size / 8.0))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    middle = size * 0.5
    reach = size * 0.68
    painter.drawLine(QPointF(middle, middle - reach), QPointF(middle, middle + reach))
    painter.drawLine(QPointF(middle - reach, middle), QPointF(middle + reach, middle))
    painter.end()

    icon = QIcon(pixmap)
    _icons[key] = icon
    return icon
