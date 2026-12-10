"""Tests for the relic's forward pitch.

The head comes down when the music starts. The pitch turns the face
about the neck, with the brow's ridge standing proud of it, and it has
to be undone for the hit tests - a click has to land on the control the
user aimed at, and not on the one that would have been there before.

These tests check the map itself, and that the window follows it.
"""

from __future__ import annotations

import pytest

from PySide6.QtGui import QRegion

from oldskul.skull.pitch import STRIPS, Pitch


WIDTH = 750.0
HEIGHT = 685.0
EYE_Y = 250.0
BROW_Y = 235.0


def _pitch(angle: float) -> Pitch:
    """The map at an angle."""
    return Pitch(WIDTH, HEIGHT, EYE_Y, BROW_Y, angle)


def _moved(pitch: Pitch, rest: Pitch, y: float) -> float:
    """How far a height has moved, in the window's pixels."""
    return pitch.project(WIDTH / 2.0, y)[1] - rest.project(WIDTH / 2.0, y)[1]


def test_no_pitch_leaves_the_picture_alone() -> None:
    """At zero degrees nothing is warped."""
    pitch = _pitch(0.0)
    assert pitch.is_identity()
    assert pitch.project(100.0, 100.0) == (100.0, 100.0)
    assert pitch.inverse(100.0, 100.0) == (100.0, 100.0)


def test_the_crown_comes_down() -> None:
    """The top of the picture moves down, and the jaw moves up.

    That is the whole of the illusion: the head comes down and tucks
    in at the bottom. If the crown did not move, nothing would read
    as a pitch.
    """
    pitch = _pitch(14.0)
    rest = _pitch(0.0)
    crown = _moved(pitch, rest, 20.0)
    jaw = _moved(pitch, rest, HEIGHT - 20.0)
    assert crown > 0.0, "the crown did not come down"
    assert jaw < 0.0, "the jaw did not come up"


def test_the_face_stays_where_it_was() -> None:
    """The head does not slide up the frame as it comes down.

    The face is foreshortened when the head nods, so the picture is
    shorter afterwards, and the fit that keeps it in the frame would
    otherwise bring the face up with it. The drop puts it back.
    """
    for angle in (3.0, 6.0, 12.0, 18.0, 24.0):
        pitch = _pitch(angle)
        rest = _pitch(0.0)
        moved = _moved(pitch, rest, EYE_Y)
        assert moved == pytest.approx(0.0, abs=0.5), (
            f"the face moved {moved:.2f} px at {angle}°"
        )


def test_the_brow_comes_down_over_the_socket() -> None:
    """The brow's ridge descends, and the brow comes over the eye.

    The relief - the brow standing proud of the face - is what does
    this. Without it the brow and the eye are too close together in
    the artwork for any turn to move one over the other.
    """
    rest = _pitch(0.0)
    for angle, expected in ((6.0, 2.0), (12.0, 5.5)):
        pitch = _pitch(angle)
        brow = _moved(pitch, rest, BROW_Y) - _moved(pitch, rest, EYE_Y)
        assert brow >= expected, (
            f"the brow only came down {brow:.2f} px at {angle}°"
        )


def test_the_lower_face_is_not_squashed() -> None:
    """The jaw keeps most of its distance from the eye.

    A head nods about the joint under it, so the face is foreshortened
    by the turn and by nothing else. Turning the picture about the
    line of the eyes instead would pull the whole lower face up.
    """
    rest = _pitch(0.0)
    pitch = _pitch(12.0)
    chin = _moved(pitch, rest, HEIGHT - 40.0) - _moved(pitch, rest, EYE_Y)
    # The foreshortening of the face at twelve degrees is about two
    # per cent; the jaw must not come up by several times that.
    assert chin > -HEIGHT * 0.05, f"the jaw came up {chin:.2f} px"


def test_the_skull_keeps_its_size() -> None:
    """The head does not shrink as it comes down."""
    pitch = _pitch(12.0)
    assert pitch.fit() > 0.99


def test_nothing_is_clipped() -> None:
    """The picture stays inside the frame it is drawn in.

    The crown is tangent to the top of the artwork, so anything that
    pushes the picture up would cut the skull off.
    """
    for angle in (3.0, 6.0, 12.0, 18.0, 24.0):
        pitch = _pitch(angle)
        top = pitch.project(WIDTH / 2.0, 0.0)[1]
        bottom = pitch.project(WIDTH / 2.0, HEIGHT)[1]
        assert top >= -0.5, f"the top was cut at {angle}°"
        assert bottom <= HEIGHT + 0.5, f"the bottom was cut at {angle}°"


def test_the_eye_line_stays_where_it_was() -> None:
    """The head turns on the neck, so the face is left where it is."""
    pitch = _pitch(14.0)
    x, y = pitch.project(WIDTH / 2.0, EYE_Y)
    assert y == pytest.approx(EYE_Y, abs=1.0)
    assert x == pytest.approx(WIDTH / 2.0, abs=40.0)


def test_the_map_and_its_inverse_agree() -> None:
    """A point drawn somewhere comes back to where it came from.

    The hit tests take the pointer's position back through the map,
    so the two have to be inverses of each other. The relief makes the
    vertical map something that has to be solved rather than worked
    out, so this is worth checking carefully.
    """
    pitch = _pitch(14.0)
    for x, y in (
        (100.0, 60.0),
        (WIDTH / 2.0, HEIGHT / 2.0),
        (640.0, 600.0),
        (30.0, HEIGHT - 30.0),
        (WIDTH / 2.0, EYE_Y),
    ):
        drawn = pitch.project(x, y)
        back = pitch.inverse(*drawn)
        assert back[0] == pytest.approx(x, abs=0.5)
        assert back[1] == pytest.approx(y, abs=0.5)


def test_the_picture_is_drawn_in_bands() -> None:
    """The bands tile the picture without a seam."""
    pitch = _pitch(14.0)
    top, bottom = pitch.band_bounds(0)
    assert top == 0.0
    assert bottom > top
    last_top, last_bottom = pitch.band_bounds(STRIPS - 1)
    assert last_top < last_bottom <= HEIGHT + 1.0
    # Consecutive bands have to share their edge, or the picture has a
    # seam in it.
    for strip in range(STRIPS - 1):
        _, bottom = pitch.band_bounds(strip)
        next_top, _ = pitch.band_bounds(strip + 1)
        assert bottom == pytest.approx(next_top)


def test_the_silhouette_is_warped_with_the_picture() -> None:
    """The window is only as big as the skull it is showing."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QRegion

    pitch = _pitch(14.0)
    skull = QRegion(QRect(200, 100, 300, 400))
    warped = pitch.map_region(skull)
    assert not warped.isEmpty()
    assert warped != skull, "the silhouette did not move"
    # The warped silhouette is a little bigger, because it is grown so
    # that the picture's smooth edge is not clipped by it.
    assert (
        warped.boundingRect().width() >= skull.boundingRect().width()
    )


# ---- The window ---------------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine
    window.close()


def test_the_head_comes_down_when_the_relic_wakes(skull) -> None:
    """The pitch follows the relic, so it is a posture and not a nod.

    It rises as the relic wakes and stays down for as long as the
    music plays; it comes back up as the relic sleeps.
    """
    window, _ = skull
    assert window.pitch_angle() == pytest.approx(0.0)

    window._relic.options.pitch = 12.0
    window.set_relic_awakened(1.0)
    assert window.pitch_angle() == pytest.approx(12.0)

    window.set_relic_awakened(0.0)
    assert window.pitch_angle() == pytest.approx(0.0)


def test_a_pitch_of_zero_leaves_the_posture_alone(skull) -> None:
    """Forward Pitch at zero degrees turns the movement off."""
    window, _ = skull
    window._relic.options.pitch = 0.0
    window.set_relic_awakened(1.0)
    assert window.pitch_angle() == pytest.approx(0.0)
    assert window._current_pitch().is_identity()


def test_the_head_settles_more_slowly_than_the_light(skull) -> None:
    """The lighting wakes promptly; the head takes its time.

    The two clocks are separate: the light finishes on the awakening
    duration, and the head on its own, slower one.
    """
    from oldskul.skull.awakened import AWAKEN_TIME, PITCH_TIME

    window, _ = skull
    window._relic.set_awake(True)
    pitch = window.relic_options().pitch

    # The head's clock is the slower one.
    assert PITCH_TIME > AWAKEN_TIME

    # The light is up when the awakening duration has passed...
    window._relic.update(AWAKEN_TIME)
    assert window._relic.eased() == pytest.approx(1.0)
    # ...and the head is still on its way down.
    assert window._relic.pose_eased() < 1.0
    assert window.pitch_angle() < pitch

    # The head finishes on its own clock.
    window._relic.update(PITCH_TIME)
    assert window._relic.pose_eased() == pytest.approx(1.0)
    assert window.pitch_angle() == pytest.approx(pitch)


def test_the_head_keeps_going_after_the_light_has_finished(skull) -> None:
    """The two clocks are separate, and the head's is the slower one."""
    from oldskul.skull.awakened import AWAKEN_TIME

    window, _ = skull
    window._relic.set_awake(True)

    # While the light is still waking, the head is still moving.
    window._relic.update(AWAKEN_TIME / 2.0)
    first = window.pitch_angle()
    window._relic.update(AWAKEN_TIME / 2.0)
    second = window.pitch_angle()
    assert second > first, "the head stopped while the light was still waking"

    # The light has finished by now; the head has not.
    assert window._relic.eased() == pytest.approx(1.0)
    assert window._relic.pose_eased() < 1.0, (
        "the head arrived at the same time as the light"
    )


def test_an_interrupted_awakening_does_not_jump(skull) -> None:
    """Stopping half way through brings the head back from where it was.

    Nothing may jump: the head reverses from wherever it had got to,
    so the pose and the light are both continuous.
    """
    window, _ = skull
    window._relic.set_awake(True)
    window._relic.update(0.40)
    pose = window._relic.pose()
    light = window._relic.value()
    assert 0.0 < pose < 1.0

    window._relic.set_awake(False)
    window._relic.update(0.01)
    assert window._relic.pose() < pose, "the head did not reverse"
    assert window._relic.pose() > pose - 0.05, "the head jumped"
    assert window._relic.value() < light
    assert window._relic.value() > light - 0.05, "the light jumped"


def test_the_timer_runs_until_the_head_has_settled(skull) -> None:
    """The window keeps ticking while the head is still moving."""
    window, _ = skull
    window._relic.set_awake(True)
    window._relic.update(0.5)
    assert not window._relic.settled(), "the relic settled too early"
    window._relic.update(1.0)
    assert window._relic.settled()


def test_a_click_lands_on_the_control_it_was_aimed_at(skull) -> None:
    """The pointer is taken back through the pitch before the hit test.

    The controls are drawn with the picture, so a click has to be
    measured against the picture as it is drawn - not as it would have
    been with the head up.
    """
    from PySide6.QtCore import QPoint

    window, _ = skull
    window.set_scale_factor(1.5)
    window._relic.options.pitch = 14.0
    window.set_relic_awakened(1.0)

    geometry = window.geometry_()
    scale = window._art_scale()
    for region_id in ("control_play_pause", "control_next", "control_volume"):
        box = geometry.regions[region_id].bounding_box()
        x = (box[0] + box[2]) / 2.0 * scale
        y = (box[1] + box[3]) / 2.0 * scale
        drawn = window._current_pitch().project(x, y)
        region = window._region_at(QPoint(int(drawn[0]), int(drawn[1])))
        assert region is not None, f"{region_id} was not found"
        assert region.id == region_id


def test_the_tilt_is_taken_back_off(skull) -> None:
    """The relic is given the music's spectrum, not the display's.

    The analyser tilts its bands up, so that the treble is visible in
    the spectrum display. The relic wants the music's own balance, so
    a band that is fifteen decibels down has to look fifteen decibels
    down - otherwise the socket comes out rose and violet instead of
    crimson.
    """
    window, _ = skull
    window.set_spectrum([1.0] * 32)
    bands = window._eye_lights()[0].bands
    assert len(bands) == 32
    # The top of the range is tilted up the most, so it comes back the
    # most.
    assert bands[31] < bands[0] - 0.15


def test_the_window_is_masked_to_the_skull_it_is_showing(skull) -> None:
    """The hit area follows the head down."""
    window, _ = skull
    window.set_scale_factor(1.5)
    window._relic.options.pitch = 14.0
    window.set_relic_awakened(1.0)
    window._current_pitch()

    mask = window.mask()
    assert not mask.isEmpty()
    assert mask != QRegion(), "the window has no shape"
