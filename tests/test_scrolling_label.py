"""Tests for ScrollingLabel."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QEnterEvent

from oldskul.ui.widgets import ScrollingLabel


def _process(qapp, ms: int = 50) -> None:
    """Spin the event loop long enough for any pending timer ticks."""
    from PySide6.QtCore import QCoreApplication

    loop_end = QCoreApplication.processEvents
    deadline = ms
    import time as _t

    end_at = _t.monotonic() + deadline / 1000.0
    while _t.monotonic() < end_at:
        loop_end()


def test_short_text_does_not_marquee(qapp) -> None:
    """A short label fits inside its viewport and does not animate."""
    label = ScrollingLabel()
    label.resize(400, 30)
    label.show()
    qapp.processEvents()
    label.setText("hi")
    assert label.is_marqueeing() is False
    assert label._timer.isActive() is False


def test_long_text_marquees(qapp) -> None:
    """An over-wide label triggers marquee mode."""
    label = ScrollingLabel()
    label.resize(60, 30)
    label.show()
    qapp.processEvents()
    label.setText("x" * 200)
    assert label.is_marqueeing() is True
    assert label._timer.isActive() is True


def test_hover_pauses(qapp) -> None:
    """Synthesized mouse-enter event pauses the marquee timer."""
    label = ScrollingLabel()
    label.resize(60, 30)
    label.show()
    qapp.processEvents()
    label.setText("x" * 200)
    assert label._timer.isActive() is True

    enter = QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5))
    label.enterEvent(enter)
    assert label._timer.isActive() is False

    label.leaveEvent(QEvent(QEvent.Leave))
    assert label._timer.isActive() is True


def test_set_text_recomputes_fit(qapp) -> None:
    """Toggling text between short and long resets the marquee state."""
    label = ScrollingLabel()
    label.resize(200, 30)
    label.show()
    qapp.processEvents()

    label.setText("hi")
    assert label._timer.isActive() is False

    label.setText("x" * 300)
    assert label._timer.isActive() is True

    label.setText("ok")
    assert label._timer.isActive() is False
