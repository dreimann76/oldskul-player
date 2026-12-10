"""Tests for the artefacts that a recording could keep.

Three things were left behind by the picture, and all three of them
were invisible on the desktop and obvious in a recording, because a
recording is made over a dark backdrop and the desktop is not:

* the glow on the control the pointer was last over stayed on when
  the pointer left the skull;
* the flat frame the picture is drawn into before it is warped was
  never cleared, so it kept the light of the last picture and that
  light was then warped by the next pose;
* the band of light that runs along the jaw was painted before the
  clip was set, so it reached out past the teeth.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QRegion


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window
    window.close()


# ---- The hover that stayed on ---------------------------------------------


def test_the_glow_goes_off_when_the_pointer_leaves(skull) -> None:
    """A control that is not under the pointer is not lit.

    The pointer leaves the skull, and the control it was over is not
    under it any more.  The glow has to go with it, or it stays until
    the pointer comes back and moves - and a recording, where the
    pointer never moves, has it in every frame.
    """
    skull._hovered = "control_volume"
    assert skull._hovered is not None

    skull.leaveEvent(QEvent(QEvent.Leave))
    assert skull._hovered is None, "the control is still lit"


def test_the_pointer_is_left_alone_when_nothing_was_hovered(skull) -> None:
    """Leaving the skull with nothing under the pointer is not an error."""
    skull._hovered = None
    skull.leaveEvent(QEvent(QEvent.Leave))
    assert skull._hovered is None


def test_the_hover_glow_is_actually_painted(skull) -> None:
    """The glow is there while the pointer is over the control.

    Without this the test above would pass on a window that never
    painted a glow at all.
    """
    picture = _picture(skull)
    skull._hovered = "control_volume"
    hovered = _picture(skull)
    assert _different(picture, hovered) > 0, "the control does not light up"

    skull.leaveEvent(QEvent(QEvent.Leave))
    after = _picture(skull)
    assert _different(picture, after) == 0, "the light did not go off"


def _picture(window) -> QImage:
    """The window's picture, copied."""
    from PySide6.QtGui import QPainter

    picture = window._picture_image()
    painter = QPainter(picture)
    window._paint_relic(painter)
    painter.end()
    return QImage(picture)


def _different(first: QImage, second: QImage) -> int:
    """How many sampled pixels differ between two pictures."""
    count = 0
    for y in range(0, first.height(), 3):
        for x in range(0, first.width(), 3):
            if first.pixelColor(x, y) != second.pixelColor(x, y):
                count += 1
    return count


# ---- The frame that was never cleared --------------------------------------


def test_the_flat_frame_is_cleared_before_it_is_painted(skull) -> None:
    """The frame the picture is drawn into does not keep the last one.

    The picture is drawn flat and then warped by whatever the pose is,
    and the flat frame is the same buffer every time.  A frame that is
    not cleared keeps the last picture's light, and that light is then
    warped by *this* pose - which is a smear of light across the
    picture that belongs to no moment at all.
    """
    frame = skull._pitch_frame()
    painter = QPainter(frame)
    painter.fillRect(frame.rect(), QColor(255, 0, 0, 255))
    painter.end()
    assert frame.pixelColor(10, 10).alpha() > 0, "the test did not paint"

    again = skull._pitch_frame()
    assert again.pixelColor(10, 10).alpha() == 0, (
        "the frame kept the last picture"
    )


def test_the_picture_does_not_keep_the_last_one(skull) -> None:
    """Two poses in a row do not smear into each other.

    The picture is rendered twice, at two different poses, and the
    second is compared with the same picture rendered on a clean
    frame.  The two must be the same.
    """
    from oldskul.skull.pitch import Pitch

    def render(angle: float, clean: bool) -> QImage:
        picture = skull._picture_image()
        frame = skull._pitch_frame()
        if clean:
            frame.fill(QColor(0, 0, 0, 0))
        painter = QPainter(frame)
        skull._paint_relic(painter)
        painter.end()
        pitch = Pitch(
            float(skull.width()), float(skull.height()),
            skull._eye_line(), skull._brow_line(), angle,
        )
        warped = QPainter(picture)
        skull._blit_pitched(warped, frame, pitch)
        warped.end()
        return QImage(picture)

    angles = [9.0, 8.0, 7.0, 6.0, 5.0, 4.0]
    skull._frame = None
    for angle in angles:
        render(angle, clean=False)
    accumulated = render(angles[-1], clean=False)

    skull._frame = None
    for angle in angles:
        render(angle, clean=True)
    clean = render(angles[-1], clean=True)

    assert _different(accumulated, clean) == 0, (
        "the picture kept something from the pose before"
    )


# ---- The band that reached past the teeth ----------------------------------


def test_the_sweep_is_kept_inside_the_skull(qapp) -> None:
    """The band of light along the jaw does not reach past the teeth.

    The jaw tapers, so a band of light along it reaches out beyond
    the outline of the teeth unless it is clipped - and it was painted
    before the clip was set.

    The picture here is the size of the artwork, so that the jaw is
    really in it, and the clip is a small part of the jaw: the band
    is much bigger than the clip, so a band that is not clipped
    reaches out of it.
    """
    from oldskul.skull.rune_lighting import RuneLighting, Sweep
    from oldskul.skull.rune_regions import JAW_RUNES

    lighting = RuneLighting()
    # A clip over the middle of the jaw - the runes, and not much else.
    left = JAW_RUNES[3].box[0]
    right = JAW_RUNES[5].box[2]
    top = JAW_RUNES[0].box[1]
    bottom = JAW_RUNES[0].box[3]
    clip = QRegion(
        QRect(int(left), int(top), int(right - left), int(bottom - top))
    )
    lighting.set_clip(clip)

    width = 1400
    height = 1300
    picture = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    picture.fill(QColor(0, 0, 0, 0))
    painter = QPainter(picture)
    lighting.paint(
        painter, 1.0, sweep=Sweep(colour=(1.0, 0.4, 0.2), position=0.5)
    )
    painter.end()

    outside = 0
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            if picture.pixelColor(x, y).alpha() > 0 and not clip.contains(
                QPoint(x, y)
            ):
                outside += 1
    assert outside == 0, "the band reached out past the clip"
