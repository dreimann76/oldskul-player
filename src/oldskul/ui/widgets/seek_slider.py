"""A progress slider that seeks when the track is clicked.

A press away from the **handle** is the slider's own business, and
the stock behaviour is to page the value by one step and to give no
release: nothing is ever sought, and the next playback tick puts the
handle back where it was, so the click looks like it was ignored.
Only dragging the handle works.

This slider asks for the position that was clicked instead, so that
the two presentations behave the same way - the Skull Relic's own
progress control has always sought on the press.  A press on the
handle is left to the slider, which drags it well.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider


class SeekSlider(QSlider):
    """A slider that asks for a position when the track is clicked.

    The position is asked for as a **fraction** of the track, from 0 to
    1, rather than as a number of seconds: a track whose length is not
    known yet has a range of nothing, and a fraction of nothing is
    still nothing.

    Dragging the handle is left to the slider, which does it well.
    """

    #: Emitted when the track is pressed: the fraction of the way
    #: along it that was pressed, from 0 to 1.
    track_pressed = Signal(float)

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        point = event.position().toPoint()
        if self._on_the_handle(point):
            # A press on the handle is the beginning of a drag, and the
            # drag is the slider's own business.
            super().mousePressEvent(event)
            return
        value = self._value_at(point.x())
        if value is None:
            super().mousePressEvent(event)
            return
        # The stock behaviour on a press away from the handle is to
        # page the value by one step and to give no release, so that
        # nothing was ever sought and the next playback tick put the
        # handle back where it was.  Seek to where the click was
        # instead, and do not let the stock behaviour have its say
        # first - the handle would jump a step and then jump again.
        event.accept()
        self.setValue(value)
        self.track_pressed.emit(self._fraction_of(value))

    # ---- Where the click landed ------------------------------------------

    def _on_the_handle(self, point) -> bool:
        """Whether a press landed on the handle."""
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(
            QStyle.CC_Slider, option, QStyle.SC_SliderHandle, self
        )
        return handle.contains(point)

    def _value_at(self, x: int):
        """The slider value at a point along the track.

        ``None`` when the slider has no range to speak of.
        """
        if self.maximum() <= self.minimum():
            return None
        return self.style().sliderValueFromPosition(
            self.minimum(), self.maximum(), x, self.width()
        )

    def _fraction_of(self, value: int) -> float:
        """A value as a fraction of the way along the track."""
        span = self.maximum() - self.minimum()
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (value - self.minimum()) / span))
