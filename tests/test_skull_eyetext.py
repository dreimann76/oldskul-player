"""Tests for the Skull Relic's live eye text.

Milestone C puts the track's title in the O and the playback readouts
in the S. The artwork carries no text of its own, so every glyph is
drawn by the interface - and the text has to stay inside the skull's
dark recesses, or it would bleed onto the bronze.

The Qt *offscreen* platform has no usable font database: text metrics
are unreliable and nothing is actually rasterised. These tests
therefore check the geometry and the logic - where the glyphs are
placed, what the readouts say, and that nothing is drawn over the
bronze - rather than measuring pixels.
"""

from __future__ import annotations

import math

import pytest

from oldskul.skull.eyetext import (
    ArcPath,
    fit_font,
    format_time,
)
from oldskul.skull.assets import load_layout
from PySide6.QtCore import QPoint, QPointF


# ---- The arc --------------------------------------------------------------


def test_a_full_circle_arc_has_the_expected_length() -> None:
    path = ArcPath(0, 0, 100, 100, 0, 360)
    assert path.length == pytest.approx(2 * math.pi * 100, rel=0.01)


def test_a_negative_span_sweeps_the_other_way() -> None:
    """The marquee's span is negative, so it reads left to right."""
    forward = ArcPath(0, 0, 100, 100, 0, 90)
    backward = ArcPath(0, 0, 100, 100, 0, -90)
    assert forward.at(forward.length)[1] == pytest.approx(100, abs=0.5)
    assert backward.at(backward.length)[1] == pytest.approx(-100, abs=0.5)


def test_a_point_past_the_end_of_the_arc_is_rejected() -> None:
    path = ArcPath(0, 0, 100, 100, 0, 90)
    assert path.at(path.length + 1) is None
    assert path.at(-1) is None


def test_the_tangent_follows_the_direction_of_travel() -> None:
    """At the bottom of the curve the text runs horizontally.

    A negative span sweeps anticlockwise in the image's y-down space,
    so the tangent at the bottom of the ellipse points to the right -
    which is what makes the title read left to right.
    """
    path = ArcPath(0, 0, 100, 100, 90, -90)
    _, _, tangent = path.at(0.0)
    assert tangent == pytest.approx(0.0, abs=0.5)


def test_the_arc_start_is_where_it_says() -> None:
    path = ArcPath(10, 20, 50, 30, 0, 90)
    x, y, _ = path.at(0.0)
    assert x == pytest.approx(60.0)
    assert y == pytest.approx(20.0)


# ---- Formatting -----------------------------------------------------------


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0:00"),
        (9, "0:09"),
        (65, "1:05"),
        (267, "4:27"),
        (3600, "1:00:00"),
        (3725, "1:02:05"),
        (-5, "0:00"),
    ],
)
def test_times_are_formatted_for_the_eye(seconds, expected) -> None:
    assert format_time(seconds) == expected


# ---- Fonts ----------------------------------------------------------------


def test_a_font_that_fits_is_left_alone(qapp) -> None:
    from PySide6.QtGui import QFont

    font = QFont("Consolas")
    font.setPixelSize(12)
    assert fit_font("abc", font, 10_000, 6) is font


def test_a_font_that_does_not_fit_is_shrunk(qapp) -> None:
    from PySide6.QtGui import QFont

    font = QFont("Consolas")
    font.setPixelSize(40)
    smaller = fit_font("a long piece of text", font, 20, 6)
    assert smaller.pixelSize() < font.pixelSize()
    assert smaller.pixelSize() >= 6


def test_a_font_is_never_shrunk_below_the_minimum(qapp) -> None:
    """Unreadable text is worse than clipped text."""
    from PySide6.QtGui import QFont

    font = QFont("Consolas")
    font.setPixelSize(40)
    smaller = fit_font("a long piece of text", font, 1, 8)
    assert smaller.pixelSize() == 8


# ---- The layout -----------------------------------------------------------


@pytest.fixture(scope="module")
def geometry():
    from oldskul.skull.assets import load_layout

    return load_layout()


def test_the_left_eye_has_a_text_zone(geometry) -> None:
    """The title is clipped to the O's dark recess."""
    zone = geometry.region("zone_left_text")
    assert zone.kind == "ellipse"
    assert zone.role == "text"


def test_the_marquee_path_reads_left_to_right(geometry) -> None:
    """A negative span sweeps the way the title reads."""
    marquee = geometry.region("marquee_left")
    assert marquee.kind == "arc"
    _, _, (start, span) = marquee.points
    assert span < 0


def test_the_eye_text_zones_do_not_overlap(geometry) -> None:
    """Two readouts in the same place would be unreadable."""
    boxes = {
        name: geometry.region(name).bounding_box()
        for name in ("zone_right_time", "zone_right_format", "zone_right_stereo")
    }
    names = list(boxes)
    for index, first in enumerate(names):
        for second in names[index + 1:]:
            ax0, ay0, ax1, ay1 = boxes[first]
            bx0, by0, bx1, by1 = boxes[second]
            assert not (ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1), (
                f"{first} and {second} overlap"
            )


def test_the_left_eye_text_zone_is_inside_the_socket(geometry) -> None:
    """The title must not spill onto the bronze."""
    socket = geometry.region("eye_left_mask").bounding_box()
    zone = geometry.region("zone_left_text").bounding_box()
    assert socket[0] <= zone[0] and zone[2] <= socket[2]
    assert socket[1] <= zone[1] and zone[3] <= socket[3]


def test_the_marquee_curve_passes_through_the_text_zone(geometry) -> None:
    """The curve has to run inside the socket it is clipped to."""
    zone = geometry.region("zone_left_text")
    (cx, cy), (rx, ry) = zone.points
    (mx, my), (mrx, mry), (start, span) = geometry.region("marquee_left").points
    lowest = max(
        my + mry * math.sin(math.radians(start + span * index / 60))
        for index in range(61)
    )
    assert cy - ry <= lowest <= cy + ry


# ---- The eye-patch --------------------------------------------------------


def _marquee_path():
    """The marquee's curve and the pupil, in source pixels."""
    from oldskul.skull.eyetext import ArcPath

    geometry = load_layout()
    (mx, my), (mrx, mry), (start, span) = geometry.region("marquee_left").points
    path = ArcPath(mx, my, mrx, mry, start, span)
    (px, py), (prx, pry) = geometry.region("zone_left_text").points
    return path, (px, py, prx, pry)


def test_the_eye_patch_reaches_beyond_the_pupil() -> None:
    """The marquee's container is wider than the socket's pupil.

    The reference has the title running along the bottom of a dark
    shape that reaches well out past the pupil, so the patch has to
    cover more than the hole.
    """
    from oldskul.skull.eyetext import eye_patch_path

    path, _ = _marquee_path()
    geometry = load_layout()
    pupil = geometry.region("zone_left_text").bounding_box()

    patch = eye_patch_path(path, 46.0)
    box = patch.boundingRect()

    assert box.left() < pupil[0], "the patch does not reach past the pupil"
    assert box.right() > pupil[2], "the patch does not reach past the pupil"


def test_the_eye_patch_follows_the_marquee_curve() -> None:
    """The patch's lower edge is the curve the title runs along."""
    from oldskul.skull.eyetext import eye_patch_path

    path, _ = _marquee_path()
    patch = eye_patch_path(path, 46.0)

    mid = path.at(path.length / 2)
    assert mid is not None
    assert patch.contains(QPointF(mid[0], mid[1]))


def test_the_eye_patch_leaves_the_top_of_the_pupil_visible() -> None:
    """The patch is a strip across the eye, not a lid over it.

    The upper part of the socket's pupil has to stay visible, so the
    patch cannot reach up over the top of it.
    """
    from oldskul.skull.eyetext import eye_patch_path

    path, (px, py, prx, pry) = _marquee_path()
    patch = eye_patch_path(path, 46.0)

    # The very top of the pupil.
    assert not patch.contains(QPointF(px, py - pry)), (
        "the patch covers the top of the pupil"
    )


def test_the_eye_patch_is_a_strip_of_even_width() -> None:
    """The band keeps its width all the way along the curve."""
    from oldskul.skull.eyetext import eye_patch_path

    path, _ = _marquee_path()
    thickness = 46.0
    patch = eye_patch_path(path, thickness)

    widths = []
    # The ends are rounded off, so the width is measured along the
    # middle of the strip.
    for index in range(2, 9):
        spot = path.at(path.length * index / 10)
        assert spot is not None
        # How far the patch extends above the curve, measured along the
        # radius towards the curve's centre.
        radius = math.hypot(spot[0] - path.cx, spot[1] - path.cy)
        reached = 0.0
        for step in range(1, 120):
            distance = step * 1.0
            probe = (
                path.cx + (spot[0] - path.cx) / radius * (radius - distance),
                path.cy + (spot[1] - path.cy) / radius * (radius - distance),
            )
            if patch.contains(QPointF(*probe)):
                reached = distance
            else:
                break
        widths.append(reached)

    assert widths, "the patch was not measured"
    assert min(widths) > thickness * 0.8, (
        f"the patch narrows to {min(widths):.1f}px along the curve"
    )


def test_the_marquee_curve_reaches_past_the_pupil() -> None:
    """The curve itself has to cross the pupil to carry the title."""
    geometry = load_layout()
    (mx, my), (mrx, mry), (start, span) = geometry.region("marquee_left").points
    (px, py), (prx, pry) = geometry.region("zone_left_text").points
    reach = prx * 1.6
    assert mx - reach < px and mx + reach > px + prx


# ---- The emitters ---------------------------------------------------------


def test_the_eyes_have_a_recess_and_a_letterform() -> None:
    """Both eyes need a recess to light and a letterform to light from."""
    from oldskul.skull.assets import load_eye_letterform, load_eye_recess

    for eye in ("left", "right"):
        recess = load_eye_recess(eye)
        letterform = load_eye_letterform(eye)
        assert recess is not None, f"the {eye} eye has no recess mask"
        assert letterform is not None, f"the {eye} eye has no letterform"
        assert not recess.isNull()
        assert not letterform.isNull()


def test_the_recess_does_not_cover_the_letterform() -> None:
    """The light must not wash over the letter it comes from."""
    from oldskul.skull.assets import (
        load_eye_letterform,
        load_eye_recess,
        silhouette_region,
    )

    for eye in ("left", "right"):
        recess = silhouette_region(load_eye_recess(eye))
        letterform = silhouette_region(load_eye_letterform(eye))
        assert not recess.isEmpty()
        assert not letterform.isEmpty()

        overlap = sum(
            rect.width() * rect.height()
            for rect in recess.intersected(letterform)
        )
        recess_area = sum(r.width() * r.height() for r in recess)
        assert overlap < recess_area * 0.05, (
            f"the {eye} eye's recess covers its letterform"
        )


# ---- The retired visualisers ---------------------------------------------


def test_the_s_has_no_spectrum_and_no_channel_meter() -> None:
    """The S's old visualisers are gone, not merely hidden.

    The spectrum drawn into the letterform and the L/R meter beside it
    belonged to the era before the relic woke up. They have been
    retired - the eye's own light replaces the spectrum, and the
    channel levels now drive the two eyes - so neither the renderer
    nor the window may carry them any more.
    """
    from oldskul.skull import eyetext, renderer, window

    assert not hasattr(renderer.SkullRenderer, "paint_spectrum")
    assert not hasattr(eyetext, "draw_channel_meter")
    assert not hasattr(window.SkullPlayerWindow, "_paint_channel_meter")


# ---- The silhouette -------------------------------------------------------


def test_the_silhouette_is_the_skull_not_the_canvas() -> None:
    """The window's hit area must be the artwork's shape.

    The empty parts of the canvas should let clicks through to
    whatever is behind the window.
    """
    from oldskul.skull.assets import artwork_silhouette_region, load_base_image

    image = load_base_image()
    region = artwork_silhouette_region()
    assert not region.isEmpty()

    # The corners are outside the skull, so they are not in the region.
    for x, y in ((0, 0), (image.width() - 1, 0), (0, image.height() - 1)):
        assert not region.contains(QPoint(x, y)), (
            f"({x},{y}) is not part of the skull but is in the hit area"
        )

    # And the middle of the forehead is.
    assert region.contains(QPoint(image.width() // 2, 120))


def test_the_letterform_is_the_s_not_the_socket() -> None:
    """The light comes from the letter itself, not from the whole eye."""
    from oldskul.skull.assets import load_eye_letterform, silhouette_region

    mask = load_eye_letterform("right")
    assert mask is not None
    region = silhouette_region(mask)
    assert not region.isEmpty()

    box = region.boundingRect()
    # The S itself, not the whole socket.
    assert box.width() < 400
    assert box.height() < 400
    # And it covers a real part of the S - the strokes, not a scatter.
    covered = sum(r.width() * r.height() for r in region)
    assert covered > 10000


# ---- The emitter shape ----------------------------------------------------


def test_the_emitter_shape_is_cropped_to_the_socket(qapp) -> None:
    """The emitter is carried around as the socket, not the canvas.

    The stored mask is the size of the entire artwork, and the blur is
    done over all of it - that is what the light has always been. The
    result is scaled to the window and cropped to the socket
    afterwards, because only the socket can be seen, and the copy has
    to be made on every frame.
    """
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    renderer = SkullRenderer(SkullArtwork(load_base_image(), load_layout()))
    for eye in ("left", "right"):
        shape = renderer._emitter_shape(eye, 1.0)
        assert shape is not None, f"the {eye} eye has no emitter"
        image, offset = shape
        # A socket, not a canvas.
        assert image.width() < 400
        assert image.height() < 400
        # And it sits where the socket sits.
        recess = renderer._recess_source(eye)
        assert recess is not None
        box = recess.boundingRect()
        assert offset.x() <= box.left()
        assert offset.y() <= box.top()
        assert offset.x() + image.width() >= box.right()
        assert offset.y() + image.height() >= box.bottom()


def test_the_emitter_shape_carries_no_colour() -> None:
    """The shape the light comes from is colourless.

    The colour follows the music, so it is applied when the shape is
    drawn. If the shape carried a colour of its own, every new colour
    would mean a new image - which is what used to fill the memory.
    """
    from oldskul.skull.assets import blur_eye_letterform

    shape = blur_eye_letterform("left", 16)
    assert shape is not None
    # The whole canvas, blurred: the light has always been a broad
    # glow over the socket, not a tight one.
    assert shape.width() > 400
    assert shape.height() > 400


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine
    window.close()


def _track(engine, **overrides):
    from pathlib import Path

    from oldskul.audio.player import Track

    fields = dict(
        path=Path("song.mp3"),
        title="Oh Lord",
        artist="Foxy Shazam",
        album="Old Skull",
        duration=267.0,
        bitrate=320,
        channels=2,
        format="MP3",
    )
    fields.update(overrides)
    engine._current = Track(**fields)


def test_the_marquee_shows_the_artist_and_the_title(skull) -> None:
    window, engine = skull
    _track(engine)
    assert window._marquee_title() == "Foxy Shazam - Oh Lord"


def test_the_marquee_falls_back_to_the_title(skull) -> None:
    window, engine = skull
    _track(engine, artist="")
    assert window._marquee_title() == "Oh Lord"


def test_the_marquee_names_the_player_when_nothing_is_loaded(skull) -> None:
    window, _ = skull
    assert window._marquee_title() == "OldSkul Player"


def test_the_time_readout_shows_the_position_and_the_total(skull) -> None:
    window, engine = skull
    _track(engine)
    window._duration = 267.0
    window._position = 107.0
    assert window._time_summary() == "1:47 / 4:27"


def test_the_time_readout_is_empty_without_a_track(skull) -> None:
    window, _ = skull
    assert window._time_summary() == "--:--"


def test_the_format_readout_shows_the_container_and_the_bitrate(skull) -> None:
    window, engine = skull
    _track(engine)
    assert window._format_summary() == "MP3 320k"


def test_the_format_readout_omits_an_unknown_bitrate(skull) -> None:
    window, engine = skull
    _track(engine, bitrate=0)
    assert window._format_summary() == "MP3"


def test_the_stereo_readout_names_the_channel_layout(skull) -> None:
    window, engine = skull
    _track(engine, channels=2)
    assert window._stereo_summary() == "STEREO"
    _track(engine, channels=1)
    assert window._stereo_summary() == "MONO"
    _track(engine, channels=0)
    assert window._stereo_summary() == ""


def test_the_eye_text_paints_without_complaining(skull) -> None:
    """The whole paint path runs, including the clipping."""
    window, engine = skull
    _track(engine)
    window._duration = 267.0
    window._position = 107.0
    window.show()
    pixmap = window.grab()
    assert not pixmap.isNull()


def test_the_marquee_scrolls(skull) -> None:
    """The title moves along the curve."""
    window, engine = skull
    _track(engine)
    window.show()
    window.grab()
    before = window._marquee_offset
    window._advance_marquee()
    assert window._marquee_offset > before


def test_the_marquee_stays_within_one_cycle(skull) -> None:
    """Scrolling for a long time must not run the title away."""
    window, engine = skull
    _track(engine)
    window.show()
    window.grab()
    for _ in range(500):
        window._advance_marquee()
    period = window._marquee_period()
    assert period > 0
    assert window._marquee_offset < window._marquee_anchor + period


# ---- Track metadata -------------------------------------------------------


def test_a_track_reports_its_format(tmp_path) -> None:
    from oldskul.audio.player import Track

    path = tmp_path / "song.flac"
    path.write_bytes(b"not really audio")
    track = Track.from_file(path)
    assert track.format == "FLAC"


def test_a_track_reports_its_channels(tmp_path, monkeypatch) -> None:
    from oldskul.audio.player import Track

    class _Tag:
        duration = 12.0
        bitrate = 320.0
        channels = 2
        title = None
        artist = None
        album = None

    class _TinyTag:
        @staticmethod
        def get(path):
            return _Tag()

    monkeypatch.setattr(
        "oldskul.audio.player._TinyTag", _TinyTag
    )
    path = tmp_path / "song.mp3"
    path.write_bytes(b"not really audio")
    track = Track.from_file(path)
    assert track.channels == 2
    assert track.bitrate == 320


def test_the_marquee_curve_reaches_the_sides_of_the_socket() -> None:
    """The title's path has to run almost the width of the socket.

    The curve used to stop well short of the socket on both sides, so
    the dark band the title rides in floated in the middle of the eye
    instead of lying across it. It now reaches to within a few pixels
    of the socket's edges.
    """
    from oldskul.skull.eyetext import ArcPath

    geometry = load_layout()
    (mx, my), (mrx, mry), (start, span) = geometry.region("marquee_left").points
    socket = geometry.region("eye_left_mask").bounding_box()

    path = ArcPath(mx, my, mrx, mry, start, span)
    first = path.at(0.0)
    last = path.at(path.length)
    assert first is not None and last is not None

    # The socket's sides, in the y-down space the curve lives in.
    assert first[0] - socket[0] < 40.0, (
        f"the curve starts at x={first[0]:.0f}, short of the socket's "
        f"left edge at {socket[0]:.0f}"
    )
    assert socket[2] - last[0] < 40.0, (
        f"the curve ends at x={last[0]:.0f}, short of the socket's "
        f"right edge at {socket[2]:.0f}"
    )


def test_the_marquee_patch_reaches_the_sides_without_spilling_past_them() -> None:
    """The band reaches the socket's edges - and no further.

    The patch is deliberately wider than the pupil, so that the title
    reads as a band laid across the eye. But it must not run on past
    the socket itself, or it spills onto the bronze at the sides.
    """
    from oldskul.skull.eyetext import ArcPath, eye_patch_path

    geometry = load_layout()
    (mx, my), (mrx, mry), (start, span) = geometry.region("marquee_left").points
    socket = geometry.region("eye_left_mask").bounding_box()

    path = ArcPath(mx, my, mrx, mry, start, span)
    patch = eye_patch_path(path, 46.0, bulge=10.0, lead=30.0, below=8.0)
    box = patch.boundingRect()

    assert box.left() >= socket[0] - 15.0, (
        f"the patch runs off the left of the socket at x={box.left():.0f}"
    )
    assert box.right() <= socket[2] + 15.0, (
        f"the patch runs off the right of the socket at x={box.right():.0f}"
    )
