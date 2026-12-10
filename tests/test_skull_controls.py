"""Tests for the Skull Relic interactive controls.

The teeth, the cheeks, the volume dial and the jaw are the whole
interface, so every control has to work against the real audio engine
and the real playlist - not a lookalike.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.loop_mode import LoopMode
from oldskul.playlist.model import Playlist

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from PySide6.QtGui import QMouseEvent

    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, fake_audio = fake_qt
    # The engine refuses to play without a source.
    fake_player.source.return_value.isEmpty.return_value = False

    # A plain MagicMock would keep returning the same volume forever;
    # the real QAudioOutput stores what it is given.
    audio_state = {"volume": 0.8}
    fake_audio.setVolume.side_effect = lambda v: audio_state.__setitem__(
        "volume", v
    )
    fake_audio.volume.side_effect = lambda: audio_state["volume"]

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine, fake_player, fake_audio
    window.close()


def _point_at(skull, region_id):
    """The window-space centre of a region."""
    from PySide6.QtCore import QPoint

    region = skull.geometry_().region(region_id)
    x0, y0, x1, y1 = region.bounding_box()
    scale = skull.geometry_().scale_for_width(skull.width())
    return QPoint(int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale))


def _click(skull, region_id):
    """Press and release on a control."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _point_at(skull, region_id)
    global_pos = QPoint(400, 400)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, global_pos,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mousePressEvent(press)
    release = QMouseEvent(
        QEvent.MouseButtonRelease, point, global_pos,
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    )
    skull.mouseReleaseEvent(release)


def _drag(skull, region_id, from_global, to_global):
    """Press on a control and drag to another global position."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    point = _point_at(skull, region_id)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, from_global,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mousePressEvent(press)
    move = QMouseEvent(
        QEvent.MouseMove, point, to_global,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mouseMoveEvent(move)
    skull.mouseReleaseEvent(press)


# ---- Transport ------------------------------------------------------------


def test_the_play_button_toggles_playback(skull) -> None:
    window, engine, fake_player, _ = skull
    engine.load(FIXTURE)
    _click(window, "control_play_pause")
    fake_player.play.assert_called()


def test_the_stop_button_stops_playback(skull) -> None:
    window, engine, fake_player, _ = skull
    engine.load(FIXTURE)
    _click(window, "control_stop")
    fake_player.stop.assert_called()


def test_the_next_button_advances_the_playlist(skull) -> None:
    from oldskul.audio.player import Track

    window, engine, fake_player, _ = skull
    playlist = window._playlist
    playlist.append(Track(path=FIXTURE, title="One"))
    playlist.append(Track(path=FIXTURE, title="Two"))

    _click(window, "control_next")
    assert playlist.current_index == 1


def test_the_previous_button_goes_back(skull) -> None:
    from oldskul.audio.player import Track

    window, engine, fake_player, _ = skull
    playlist = window._playlist
    playlist.append(Track(path=FIXTURE, title="One"))
    playlist.append(Track(path=FIXTURE, title="Two"))
    playlist.set_current(1)

    _click(window, "control_prev")
    assert playlist.current_index == 0


def test_the_transport_buttons_do_nothing_without_a_track(skull) -> None:
    window, engine, fake_player, _ = skull
    _click(window, "control_play_pause")
    fake_player.play.assert_not_called()


# ---- Shuffle and repeat ---------------------------------------------------


def test_the_shuffle_control_toggles_shuffle(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    assert window.shuffle_active() is False
    _click(window, "control_shuffle")
    assert window.shuffle_active() is True
    assert window._playlist.shuffle is True
    _click(window, "control_shuffle")
    assert window.shuffle_active() is False


def test_the_repeat_control_cycles_the_modes(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    assert window.repeat_mode() == LoopMode.OFF
    _click(window, "control_repeat")
    assert window.repeat_mode() == LoopMode.ALL
    _click(window, "control_repeat")
    assert window.repeat_mode() == LoopMode.ONE
    _click(window, "control_repeat")
    assert window.repeat_mode() == LoopMode.OFF


# ---- The repeat-one badge -------------------------------------------------


def _badge_ink(scale: float):
    """The pixels the badge paints, on a blank canvas.

    Returns the set of painted pixels, in window coordinates.
    """
    from PySide6.QtGui import QImage, QPainter

    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    geometry = load_layout()
    renderer = SkullRenderer(SkullArtwork(load_base_image(), geometry))

    image = QImage(1600, 1200, QImage.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    renderer.paint_repeat_badge(painter, scale)
    painter.end()

    ink = set()
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                ink.add((x, y))
    return ink, geometry


def test_the_repeat_one_badge_is_drawn_in_window_coordinates() -> None:
    """The badge lands in the repeat glyph, not off in the artwork.

    The artwork is drawn into the window as a scaled pixmap and the
    painter is never scaled, so a badge placed at the artwork's own
    coordinates would land far outside the window.
    """
    scale = 0.381
    ink, geometry = _badge_ink(scale)
    assert ink, "the badge was not drawn at all"

    gx0, gy0, gx1, gy1 = geometry.region("glyph_repeat").bounding_box()
    for x, y in ink:
        assert gx0 * scale <= x <= gx1 * scale, f"the badge is off at x={x}"
        assert gy0 * scale <= y <= gy1 * scale, f"the badge is off at y={y}"


def test_the_repeat_one_badge_fits_inside_the_loop() -> None:
    """The '1' has to fit in the hollow, so it is smaller than the loop.

    A '1' that spilled over the loop's stroke would read as a smear
    across the glyph rather than as a digit inside it.
    """
    scale = 0.381
    ink, geometry = _badge_ink(scale)
    assert ink, "the badge was not drawn at all"

    gx0, gy0, gx1, gy1 = geometry.region("glyph_repeat").bounding_box()
    width = max(x for x, _ in ink) - min(x for x, _ in ink)
    height = max(y for _, y in ink) - min(y for _, y in ink)

    assert width < (gx1 - gx0) * scale, "the '1' is wider than the loop"
    assert height < (gy1 - gy0) * scale, "the '1' is taller than the loop"
    # A '1' is taller than it is wide.
    assert height > width, "the badge is not a '1'"


def _window_badge_ink(window):
    """The pixels the badge adds to the window, in window coordinates.

    The window is captured twice - once with the badge suppressed and
    once with it drawn - and the difference is the badge and nothing
    else.
    """
    renderer = window._renderer
    original = renderer.paint_repeat_badge
    try:
        renderer.paint_repeat_badge = lambda painter, scale: None
        without = window.grab().toImage()
        renderer.paint_repeat_badge = original
        with_badge = window.grab().toImage()
    finally:
        renderer.paint_repeat_badge = original

    return [
        (x, y)
        for y in range(with_badge.height())
        for x in range(with_badge.width())
        if (
            with_badge.pixelColor(x, y).getRgb()
            != without.pixelColor(x, y).getRgb()
        )
    ]


def test_the_repeat_one_badge_goes_in_the_hollow_of_the_loop(skull) -> None:
    """Repeat-one is the same loop with a '1' in the middle of it.

    The '1' has to land inside the loop's hollow and nowhere else.
    """
    window, engine, fake_player, fake_audio = skull
    window._playlist.loop_mode = LoopMode.ONE

    ink = _window_badge_ink(window)
    assert ink, "the badge was not drawn at all"

    geometry = window.geometry_()
    scale = geometry.scale_for_width(window.width())
    gx0, gy0, gx1, gy1 = geometry.region("glyph_repeat").bounding_box()

    for x, y in ink:
        assert gx0 * scale <= x <= gx1 * scale, f"the badge is off at x={x}"
        assert gy0 * scale <= y <= gy1 * scale, f"the badge is off at y={y}"

    width = max(x for x, _ in ink) - min(x for x, _ in ink)
    height = max(y for _, y in ink) - min(y for _, y in ink)
    assert height > width, "the badge is not a '1'"


def test_the_repeat_one_badge_is_only_drawn_in_repeat_one(skull) -> None:
    """Repeat-all and repeat-off show the bare loop.

    The window asks for the badge only when the mode is repeat-one.
    """
    window, engine, fake_player, fake_audio = skull

    calls = []
    renderer = window._renderer
    original = renderer.paint_repeat_badge

    def spy(painter, scale):
        calls.append(scale)
        original(painter, scale)

    renderer.paint_repeat_badge = spy
    try:
        for mode in (LoopMode.OFF, LoopMode.ALL):
            window._playlist.loop_mode = mode
            window.grab()
            assert not calls, f"the badge was drawn in {mode.name}"

        window._playlist.loop_mode = LoopMode.ONE
        window.grab()
        assert calls, "the badge was not drawn in repeat-one"
    finally:
        renderer.paint_repeat_badge = original


# ---- Volume ---------------------------------------------------------------


def test_dragging_the_dial_changes_the_volume(skull) -> None:
    from PySide6.QtCore import QPoint

    window, engine, fake_player, fake_audio = skull
    before = engine.volume()
    # The dial reads downwards, so dragging down raises the volume.
    _drag(window, "control_volume", QPoint(400, 440), QPoint(400, 500))
    assert engine.volume() > before


def test_dragging_the_dial_up_lowers_the_volume(skull) -> None:
    from PySide6.QtCore import QPoint

    window, engine, fake_player, fake_audio = skull
    before = engine.volume()
    _drag(window, "control_volume", QPoint(400, 500), QPoint(400, 440))
    assert engine.volume() < before


def test_sliding_the_dial_right_raises_the_volume(skull) -> None:
    """The dial takes a sideways drag as well as a vertical one."""
    from PySide6.QtCore import QPoint

    window, engine, fake_player, fake_audio = skull
    before = engine.volume()
    _drag(window, "control_volume", QPoint(400, 500), QPoint(500, 500))
    assert engine.volume() > before


def test_sliding_the_dial_left_lowers_the_volume(skull) -> None:
    from PySide6.QtCore import QPoint

    window, engine, fake_player, fake_audio = skull
    before = engine.volume()
    _drag(window, "control_volume", QPoint(500, 500), QPoint(400, 500))
    assert engine.volume() < before


def test_the_volume_is_clamped(skull) -> None:
    from PySide6.QtCore import QPoint

    window, engine, fake_player, fake_audio = skull
    _drag(window, "control_volume", QPoint(400, 900), QPoint(400, 200))
    assert engine.volume() == 0
    _drag(window, "control_volume", QPoint(400, 200), QPoint(400, 900))
    assert engine.volume() == 100


def test_double_clicking_the_dial_mutes(skull) -> None:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QMouseEvent

    window, engine, fake_player, fake_audio = skull
    point = _point_at(window, "control_volume")
    event = QMouseEvent(
        QEvent.MouseButtonDblClick, point, point,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mouseDoubleClickEvent(event)
    assert engine.is_muted() is True


def test_the_mute_control_toggles_mute(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    assert engine.is_muted() is False
    _click(window, "control_mute")
    assert engine.is_muted() is True
    _click(window, "control_mute")
    assert engine.is_muted() is False


def test_the_volume_level_follows_the_engine(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    engine.set_volume(40)
    assert window.volume_level() == pytest.approx(0.4)


# ---- Seeking --------------------------------------------------------------


def test_clicking_the_jaw_seeks(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    engine.load(FIXTURE)
    engine.duration_changed.emit(200.0)

    # Click near the right-hand end of the track.
    from oldskul.skull.geometry import SkullGeometry

    track = window.geometry_().region("seek_track")
    x0, _, x1, _ = track.bounding_box()
    scale = window.geometry_().scale_for_width(window.width())
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    target_x = x0 + (x1 - x0) * 0.75
    point = QPoint(int(target_x * scale), int(995 * scale))
    global_pos = QPoint(400, 400)
    press = QMouseEvent(
        QEvent.MouseButtonPress, point, global_pos,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mousePressEvent(press)
    window.mouseReleaseEvent(press)

    fake_player.setPosition.assert_called()
    seconds = fake_player.setPosition.call_args[0][0] / 1000.0
    assert 120 < seconds < 180


def test_dragging_the_jaw_seeks_continuously(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    engine.load(FIXTURE)
    engine.duration_changed.emit(100.0)

    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    track = window.geometry_().region("seek_track")
    x0, _, x1, _ = track.bounding_box()
    scale = window.geometry_().scale_for_width(window.width())

    start = QPoint(int((x0 + 20) * scale), int(995 * scale))
    press = QMouseEvent(
        QEvent.MouseButtonPress, start, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mousePressEvent(press)

    end = QPoint(int((x1 - 20) * scale), int(995 * scale))
    move = QMouseEvent(
        QEvent.MouseMove, end, QPoint(500, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    window.mouseMoveEvent(move)

    seconds = fake_player.setPosition.call_args[0][0] / 1000.0
    assert seconds > 80


def test_seeking_is_disabled_without_a_duration(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    assert window.can_seek() is False
    _click(window, "control_seek")
    fake_player.setPosition.assert_not_called()


def test_a_window_created_mid_playback_knows_the_track(
    qapp, fake_qt, classic_theme
) -> None:
    """The window has to ask the engine what is playing.

    The player is switched between presentations at runtime, so the
    skull window is often built while a track is already loaded. The
    engine's signals have fired by then, and a window that waits to be
    told believes there is no track - so the seek bar refuses to move
    and the play glyph shows the wrong state.
    """
    from oldskul.audio.player import AudioEngine, QMediaPlayer, Track
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    fake_player.duration.return_value = 200_000
    fake_player.position.return_value = 40_000
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )

    engine = AudioEngine()
    engine._current = Track(path=FIXTURE, title="Test")
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    try:
        assert window.can_seek() is True
        assert window.seek_fraction() == pytest.approx(0.2)
        assert window.shows_play_glyph() is False
    finally:
        window.close()


def test_the_seek_fraction_follows_playback(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    engine.load(FIXTURE)
    engine.duration_changed.emit(200.0)
    engine.position_changed.emit(50.0)
    assert window.seek_fraction() == pytest.approx(0.25)


# ---- Playback state feedback ---------------------------------------------


def test_the_play_glyph_shows_when_not_playing(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    engine.state_changed.emit("playing")
    assert window.shows_play_glyph() is False
    engine.state_changed.emit("paused")
    assert window.shows_play_glyph() is True
    engine.state_changed.emit("stopped")
    assert window.shows_play_glyph() is True


def test_the_artwork_has_both_play_variants(skull) -> None:
    """The play/pause socket is swapped, not painted over."""
    window, engine, fake_player, fake_audio = skull
    renderer = window._renderer
    playing = renderer.pixmap(100, 100, show_play=False)
    paused = renderer.pixmap(100, 100, show_play=True)
    assert not playing.isNull()
    assert not paused.isNull()
    assert playing.toImage() != paused.toImage()


# ---- The volume gauge -----------------------------------------------------


def _gauge_ticks(qapp):
    """The bright tick marks around the volume dial, in source pixels.

    The artwork bakes a fan of nine ticks into the bone beside the
    dial. They are the gauge's scale, so the lit arc has to run along
    them. The two at the upper left are dimmer than the rest - they
    sit in the shadow - but they are ticks, and the gauge has to reach
    them.
    """
    from oldskul.skull.assets import load_base_image

    image = load_base_image()
    points = {
        (x, y)
        for y in range(735, 920)
        for x in range(190, 300)
        if sum(image.pixelColor(x, y).getRgb()[:3]) // 3 > 60
    }

    seen: set = set()
    ticks = []
    for start in sorted(points):
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        blob = []
        while stack:
            cx, cy = stack.pop()
            blob.append((cx, cy))
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    spot = (cx + dx, cy + dy)
                    if spot in points and spot not in seen:
                        seen.add(spot)
                        stack.append(spot)
        if len(blob) < 25:
            continue
        xs = [p[0] for p in blob]
        ys = [p[1] for p in blob]
        # A tick is a short bar. The dial's own rim is a long arc, the
        # bone's edges are thin, and the speaker glyph is a blob - none
        # of them is a tick.
        width = max(xs) - min(xs)
        height = max(ys) - min(ys)
        if 6 <= width <= 18 and 8 <= height <= 18:
            ticks.append((sum(xs) / len(xs), sum(ys) / len(ys)))
    return image, ticks


def test_the_volume_gauge_runs_along_the_artwork_s_ticks(qapp) -> None:
    """The lit arc has to follow the dial's own scale.

    The gauge used to be an arc of its own, which started in the
    shadow under the brow - so at low volume the indicator vanished
    into the jaw instead of showing where the level was. The arc is
    now the circle the artwork's ticks lie on.
    """
    import math

    from oldskul.skull.assets import load_layout

    geometry = load_layout()
    (cx, cy), (rx, ry), (start, span) = geometry.region("volume_scale").points

    _image, ticks = _gauge_ticks(qapp)
    assert len(ticks) == 9, (
        f"the artwork's nine ticks were not found - found {len(ticks)}"
    )

    for tx, ty in ticks:
        distance = math.hypot(tx - cx, ty - cy)
        assert abs(distance - rx) < 6.0, (
            f"the tick at ({tx:.0f}, {ty:.0f}) is {distance:.1f} from the "
            f"gauge's centre, not {rx:.1f}"
        )


def test_the_volume_gauge_starts_at_the_first_tick(qapp) -> None:
    """The arc must begin at the first tick, not above it.

    Anything before the first tick is off the gauge, in the bone.
    """
    import math

    from oldskul.skull.assets import load_layout

    geometry = load_layout()
    (cx, cy), (rx, ry), (start, span) = geometry.region("volume_scale").points

    _image, ticks = _gauge_ticks(qapp)
    angles = sorted(
        math.degrees(math.atan2(ty - cy, tx - cx)) for tx, ty in ticks
    )

    # The gauge's own start and end, in the same convention.
    assert abs(angles[0] - start) < 6.0, (
        f"the gauge starts at {start:.1f} but the first tick is at "
        f"{angles[0]:.1f}"
    )
    assert abs(angles[-1] - (start + span)) < 6.0, (
        f"the gauge ends at {start + span:.1f} but the last tick is at "
        f"{angles[-1]:.1f}"
    )


def test_the_volume_gauge_reaches_the_two_dim_ticks(qapp) -> None:
    """The two dimmest ticks are still ticks.

    They sit in the shadow at the top of the fan, so they are easy to
    miss when the gauge is calibrated - and the gauge then starts
    above the scale, in the bone, where nothing can be seen of it.
    """
    import math

    from oldskul.skull.assets import load_layout

    geometry = load_layout()
    (cx, cy), (rx, ry), (start, span) = geometry.region("volume_scale").points

    _image, ticks = _gauge_ticks(qapp)
    angles = sorted(
        (math.degrees(math.atan2(ty - cy, tx - cx)), tx, ty) for tx, ty in ticks
    )

    # The first two ticks are the dim ones, up at the top left.
    for angle, tx, ty in angles[:2]:
        assert tx < 240 and ty < 780, (
            f"the tick at ({tx:.0f}, {ty:.0f}) is not one of the dim ones"
        )
        assert start <= angle, (
            f"the gauge starts at {start:.1f} and leaves the tick at "
            f"{angle:.1f} outside the scale"
        )
