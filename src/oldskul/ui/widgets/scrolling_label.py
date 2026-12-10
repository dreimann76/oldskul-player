"""Scrolling title label.

A :class:`QLabel` subclass that elides-or-marquees long titles. Short
text renders statically; long text triggers a 33 ms
:class:`QTimer`-driven horizontal marquee that pauses on hover and
when the widget is hidden.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFontMetrics, QPainter, QPixmap
from PySide6.QtWidgets import QLabel


class ScrollingLabel(QLabel):
    """A QLabel that scrolls long text horizontally.

    Marquee state is exposed via :attr:`_timer` and via the helpers
    :meth:`is_marqueeing` and :meth:`is_paused`.
    """

    _TICK_MS = 33  # ~30 fps
    _GAP_PX = 24  # spacing between successive text passes

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setInterval(self._TICK_MS)
        self._timer.timeout.connect(self._on_tick)

        self._pixmap: QPixmap | None = None
        self._text_width = 0
        self._fits = True
        self._offset = 0
        self._cycle = 0  # text_width + gap
        self._paused = False

        self.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

    # ---- Public API ----------------------------------------------------

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        super().setText(text)
        self._recompute_fit()

    def setPaused(self, paused: bool) -> None:
        """Pause or resume the marquee timer."""
        if self._paused == paused:
            return
        self._paused = paused
        if paused:
            self._timer.stop()
        elif not self._fits and self.isVisible():
            self._timer.start()

    def is_marqueeing(self) -> bool:
        return not self._fits and self._timer.isActive()

    def is_paused(self) -> bool:
        return self._paused

    # ---- Internal ------------------------------------------------------

    def _recompute_fit(self) -> None:
        fm = QFontMetrics(self.font())
        text = self.text()
        self._text_width = max(1, fm.horizontalAdvance(text))
        h = fm.height() + 4

        self._pixmap = QPixmap(self._text_width, h)
        self._pixmap.fill(Qt.transparent)

        p = QPainter(self._pixmap)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        p.drawText(QPoint(0, fm.ascent()), text)
        p.end()

        self._cycle = self._pixmap.width() + self._GAP_PX
        self._offset = 0

        available = max(1, self.width())
        self._fits = self._text_width + self._GAP_PX <= available

        self._timer.stop()
        if not self._fits and self.isVisible() and not self._paused:
            self._timer.start()

    def _on_tick(self) -> None:
        if self._cycle <= 0:
            return
        self._offset = (self._offset + 1) % self._cycle
        self.update()

    # ---- Qt event overrides -------------------------------------------

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt naming
        super().resizeEvent(event)
        self._recompute_fit()

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt naming
        super().enterEvent(event)
        if not self._fits:
            self._timer.stop()

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt naming
        super().leaveEvent(event)
        if not self._fits and not self._paused and self.isVisible():
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802 (Qt naming
        super().hideEvent(event)
        self._timer.stop()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt naming
        super().showEvent(event)
        if not self._fits and not self._paused:
            self._timer.start()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming
        if self._fits or self._pixmap is None or self._cycle <= 0:
            super().paintEvent(event)
            return

        pw = self._pixmap.width()
        if pw <= 0:
            super().paintEvent(event)
            return

        painter = QPainter(self)
        painter.setClipRect(self.rect())

        # Vertically center the text within the widget height.
        ty = (self.height() - self._pixmap.height()) // 2

        # Two copies: scrolling left, with cycle wrap-around so as the
        # leading copy slides off the left edge, the trailing copy
        # slides in from the right - no visible jump at the wrap.
        painter.drawPixmap(-self._offset, ty, self._pixmap)
        painter.drawPixmap(-self._offset + self._cycle, ty, self._pixmap)
        painter.end()
