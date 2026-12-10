"""Tests for the bronze heart in the nasal cavity.

The heart is checked at three levels: the state it keeps, the artwork
it is drawn from, and what actually reaches the screen.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from oldskul.skull import assets, heart
from oldskul.skull.heart import HeartState

#: A real file, so that a track can be loaded.
FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


# ---- The artwork ----------------------------------------------------------


def test_heart_artwork_loads():
    """The heart's artwork is there and can be read."""
    artwork = assets.load_heart_artwork()
    assert artwork is not None
    assert not artwork.isNull()
    assert artwork.width() > 0
    assert artwork.height() > 0


def test_heart_outline_loads():
    """The heart's outline is there and can be read.

    The shadow is made from this, so that it has the shape of the
    heart rather than being a disc.
    """
    outline = assets.load_heart_silhouette()
    assert outline is not None
    assert not outline.isNull()
    assert outline.size() == assets.load_heart_artwork().size()


def test_the_outline_is_the_artwork_shape():
    """The outline covers exactly what the artwork covers.

    It is the artwork's own alpha, so the two have to agree.
    """
    artwork = assets.load_heart_artwork()
    outline = assets.load_heart_silhouette()

    def coverage(image) -> float:
        total = 0
        opaque = 0
        for y in range(0, image.height(), 11):
            for x in range(0, image.width(), 11):
                total += 1
                if image.pixelColor(x, y).alpha() > 128:
                    opaque += 1
        return opaque / total

    assert coverage(outline) == pytest.approx(
        coverage(artwork), abs=0.02
    )


def test_heart_emission_mask_loads():
    """The heart's emission mask is there and can be read."""
    mask = assets.load_heart_emission()
    assert mask is not None
    assert not mask.isNull()


def test_mask_lines_up_with_the_artwork():
    """The mask is the same picture as the artwork."""
    artwork = assets.load_heart_artwork()
    mask = assets.load_heart_emission()
    assert artwork.size() == mask.size()


def test_mask_sits_inside_the_artwork():
    """Every lit pixel of the mask is on the artwork.

    The mask is the light in the heart's recess, so it cannot be
    anywhere the artwork is not.
    """
    artwork = assets.load_heart_artwork()
    mask = assets.load_heart_emission()
    width, height = artwork.width(), artwork.height()
    lit = 0
    for y in range(height):
        for x in range(width):
            if mask.pixelColor(x, y).alpha() <= 0:
                continue
            lit += 1
            assert artwork.pixelColor(x, y).alpha() > 0, (
                f"the mask is lit at ({x}, {y}), where there is no artwork"
            )
    assert lit > 0


def test_mask_leaves_the_rim_alone():
    """The metal around the recess does not emit.

    The mask is lit well inside the artwork's outline, so the outer
    rim - the part that should only be lit by reflection - is clear.
    """
    artwork = assets.load_heart_artwork()
    mask = assets.load_heart_emission()
    width, height = artwork.width(), artwork.height()

    # The artwork's outline, found by walking in from the edges.
    solid = set()
    for y in range(height):
        for x in range(width):
            if artwork.pixelColor(x, y).alpha() > 128:
                solid.add((x, y))

    edge = set()
    for (x, y) in solid:
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if (nx, ny) not in solid:
                edge.add((x, y))
                break

    for (x, y) in edge:
        assert mask.pixelColor(x, y).alpha() == 0, (
            f"the mask is lit on the artwork's outline at ({x}, {y})"
        )


def test_the_frozen_build_gets_the_heart():
    """The heart's artwork travels with the frozen executable.

    The build spec lists the skull's top-level assets by name, so the
    heart has to be on that list or it is simply missing from the
    build.  The mask lives in ``masks/``, which is collected whole.
    """
    from pathlib import Path

    spec = (
        Path(__file__).resolve().parent.parent / "oldskul.spec"
    ).read_text(encoding="utf-8")
    assert "heart_bronze.png" in spec
    assert '"masks"' in spec


# ---- The state ------------------------------------------------------------


def test_the_heart_waits_before_it_comes_out():
    """The pointer has to rest before the heart comes out."""
    state = HeartState()
    state.set_hovered(True)
    for _ in range(3):
        state.update(0.016)
    assert state.emerge() == 0.0, "the heart came out too early"

    for _ in range(20):
        state.update(0.016)
    assert state.emerge() > 0.0, "the heart never came out"


def test_the_heart_goes_back_in():
    """Leaving the cavity puts the heart back."""
    state = HeartState()
    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)
    assert state.emerge() > 0.9

    state.set_hovered(False)
    for _ in range(60):
        state.update(0.016)
    assert state.emerge() < 0.1


def test_the_emergence_takes_its_time():
    """The emergence is about half a second."""
    state = HeartState()
    state.set_hovered(True)
    state.update(heart.HOVER_DELAY * 0.5)
    assert state.emerge() == 0.0, "the heart came out before the wait"

    # The wait is over, and the emergence has begun.
    state.update(heart.HOVER_DELAY * 0.5 + 0.002)
    assert state.emerge() < 0.2, "the heart came out all at once"

    state.update(heart.EMERGE_TIME / 2.0)
    middle = state.emerge()
    assert 0.1 < middle < 0.95, f"the heart was half out at {middle}"

    for _ in range(20):
        state.update(0.016)
    assert state.emerge() > 0.99


def test_the_rotation_endpoints():
    """The heart lies upside down and turns upright as it comes out."""
    assert heart.heart_rotation(0.0) == pytest.approx(180.0)
    assert heart.heart_rotation(1.0) == pytest.approx(0.0)
    assert heart.heart_rotation(0.5) == pytest.approx(90.0)


def test_the_heart_grows_as_it_comes_out():
    """Coming towards the viewer is a matter of growing."""
    assert heart.heart_scale(0.0) < heart.heart_scale(1.0)
    assert heart.heart_scale(1.0) == pytest.approx(1.0)


def test_the_heart_can_only_be_clicked_when_it_is_out():
    """A click while the heart is hidden does nothing."""
    state = HeartState()
    assert not state.is_out()
    assert state.toggle() is False
    assert not state.favorite()

    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)
    assert state.is_out()
    assert state.toggle() is True
    assert state.favorite()


def test_a_click_does_not_disturb_the_emergence():
    """Marking the heart does not restart it coming out."""
    state = HeartState()
    state.set_hovered(True)
    for _ in range(30):
        state.update(0.016)
    before = state.emerge()
    state.toggle()
    assert state.emerge() == pytest.approx(before)


def test_the_marking_is_not_saved():
    """The favourite state is only for this sitting."""
    state = HeartState()
    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)
    state.toggle()
    assert state.favorite()
    state.toggle()
    assert not state.favorite()


def test_the_pulse_fades():
    """The confirmation pulse dies away."""
    state = HeartState()
    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)
    state.toggle()
    assert state.pulse() > 0.9
    for _ in range(60):
        state.update(0.016)
    assert state.pulse() == pytest.approx(0.0)


def test_turning_it_off_is_answered_too():
    """Unmarking the heart gives a pulse as well.

    A click that changes nothing visible is a click the player cannot
    tell they made, so both directions have to be answered.
    """
    state = HeartState()
    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)

    state.toggle()
    assert state.pulse() > 0.9, "marking it was not answered"
    for _ in range(60):
        state.update(0.016)

    state.toggle()
    assert state.pulse() < -0.9, "unmarking it was not answered"
    for _ in range(60):
        state.update(0.016)
    assert state.pulse() == pytest.approx(0.0)


def test_the_heart_settles_after_a_pulse():
    """The heart knows when it has come to rest.

    A pulse that is on its way out is not a settled heart, whichever
    way it is going.
    """
    state = HeartState()
    state.set_hovered(True)
    for _ in range(60):
        state.update(0.016)
    state.toggle()
    assert not state.settled(), "the heart settled with the pulse going"
    for _ in range(60):
        state.update(0.016)
    assert state.settled()

    state.toggle()
    assert not state.settled(), "the heart settled with the pulse going"
    for _ in range(60):
        state.update(0.016)
    assert state.settled()


def test_rapid_hovering_does_not_make_the_heart_jump():
    """The pointer going back and forth does not throw the heart about."""
    state = HeartState()
    for _ in range(40):
        state.set_hovered(True)
        state.update(0.016)
        state.set_hovered(False)
        state.update(0.016)
    assert 0.0 <= state.emerge() <= 1.0
    assert state.emerge() < 0.5, "the heart came out without settling"

    # And it comes out cleanly afterwards.
    state.set_hovered(True)
    for _ in range(80):
        state.update(0.016)
    assert state.emerge() > 0.99


def test_the_heart_settles():
    """The heart says when it has come to rest."""
    state = HeartState()
    assert state.settled()
    state.set_hovered(True)
    assert not state.settled()
    for _ in range(80):
        state.update(0.016)
    assert state.settled()


# ---- Where the pointer is -------------------------------------------------


def test_the_cavity_is_found():
    """The pointer is picked up over the cavity."""
    cx, cy = heart.CAVITY_CENTRE
    assert heart.cavity_contains(cx, cy)
    assert not heart.cavity_contains(cx - 400, cy - 400)


def test_the_cavity_has_a_margin():
    """The pointer does not have to be exact."""
    cx, cy = heart.CAVITY_CENTRE
    rx, ry = heart.CAVITY_RADII
    just_outside = (cx + rx + heart.HOVER_TOLERANCE * 0.5, cy)
    assert heart.cavity_contains(*just_outside)
    far_outside = (cx + rx + heart.HOVER_TOLERANCE * 4, cy)
    assert not heart.cavity_contains(*far_outside)


def test_the_cavity_and_the_heart_are_one_region():
    """The cavity and the heart are tested together.

    Moving the pointer from the cavity onto the heart it is hiding in
    must not flicker, so the two have to be one region.
    """
    cx, cy = heart.heart_centre(1.0)
    # A point just off the heart, but still inside the cavity.
    edge = (cx + heart.HEART_SIZE * 0.5 + 1.0, cy)
    assert heart.heart_contains(*edge, 1.0) is False
    assert heart.over_heart_or_cavity(*edge, 1.0) is True


def test_the_heart_is_hit_on_its_own():
    """The heart is hit where it is drawn."""
    cx, cy = heart.heart_centre(1.0)
    assert heart.heart_contains(cx, cy, 1.0)
    assert not heart.heart_contains(cx + 400, cy, 1.0)


# ---- What reaches the screen ----------------------------------------------


@pytest.fixture
def window(qapp):
    """The real skull window, with the heart in it."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=theme)
    window.set_scale_factor(1.0)
    window.show()
    window._relic_timer.stop()
    yield window
    window.close()
    window.deleteLater()


def bring_out(window) -> None:
    """Bring the heart out of the cavity."""
    state = window._heart
    state.set_hovered(True)
    for _ in range(80):
        state.update(0.016)
    window.update()


@pytest.fixture
def favourites_window(qapp, tmp_path):
    """A skull window whose heart marks the player's real favourites.

    The heart is not a toy any more: it stands for the track that is
    playing, and the marking is the player's own collection.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.collections import CollectionStore, FavoritesController
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    store = CollectionStore(tmp_path / "collections.json")
    favorites = FavoritesController(store)
    theme = ThemeManager().get("classic")
    engine = AudioEngine()
    window = SkullPlayerWindow(
        engine, Playlist(), theme=theme, favorites=favorites
    )
    window.set_scale_factor(1.0)
    window.show()
    window._relic_timer.stop()
    yield window, favorites
    window.close()
    window.deleteLater()


def click_the_heart(window) -> None:
    """Click the heart, through the window's own event handling."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    scale = 500 / 1312.0
    x, y = heart.heart_centre(1.0)
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(x * scale, y * scale),
        QPointF(x * scale, y * scale),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mousePressEvent(event)


def cavity_pixels(image):
    """The pixels of the cavity, and how much light is in them."""
    from PySide6.QtCore import QRect

    x0, y0 = heart.CAVITY_CENTRE
    scale = 500 / 1312.0
    crop = image.copy(
        QRect(
            int((x0 - 60) * scale),
            int((y0 - 60) * scale),
            int(220 * scale),
            int(220 * scale),
        )
    )
    total = 0.0
    red = 0.0
    for y in range(crop.height()):
        for x in range(crop.width()):
            colour = crop.pixelColor(x, y)
            total += colour.red() + colour.green() + colour.blue()
            red += colour.red()
    return total, red


def test_the_heart_is_drawn(qapp, window):
    """The heart shows up in the cavity when it comes out."""
    bring_out(window)
    image = window.grab().toImage()
    lit, red = cavity_pixels(image)
    assert lit > 0
    assert red > 0


def test_the_marking_makes_the_heart_lighter(qapp, window):
    """Marking the heart lights its recess.

    The same picture is taken before and after the marking, and the
    cavity has to be brighter and redder afterwards.
    """
    bring_out(window)
    before = cavity_pixels(window.grab().toImage())

    window._heart.toggle()
    window.update()
    after = cavity_pixels(window.grab().toImage())

    assert after[0] > before[0], "the marked heart is not brighter"
    assert after[1] > before[1], "the marked heart is not redder"


def test_the_heart_works_dormant(qapp, window):
    """The heart is there when the relic is asleep."""
    window.set_relic_awakened(0.0)
    bring_out(window)
    image = window.grab().toImage()
    lit, _red = cavity_pixels(image)
    assert lit > 0


def test_the_heart_works_awake(qapp, window):
    """The heart is there when the relic is awake."""
    window.set_relic_awakened(1.0)
    bring_out(window)
    image = window.grab().toImage()
    lit, _red = cavity_pixels(image)
    assert lit > 0


def test_the_pointer_brings_the_heart_out(qapp, window):
    """Moving the pointer over the cavity brings the heart out.

    This goes through the window's own event handling, rather than
    setting the heart's state directly.
    """
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    scale = 500 / 1312.0
    x, y = heart.CAVITY_CENTRE
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(x * scale, y * scale),
        QPointF(x * scale, y * scale),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mouseMoveEvent(event)
    assert window._heart.hovered(), "the pointer did not find the cavity"


def test_a_click_on_the_heart_marks_it(qapp, favourites_window):
    """Clicking the heart marks the track that is playing.

    Again through the window's own event handling.  The marking is the
    player's own collection, so it is written down and not just shown.
    """
    window, favorites = favourites_window
    window._engine.load(FIXTURE)

    bring_out(window)
    assert not window._heart.favorite()

    click_the_heart(window)
    assert window._heart.favorite(), "the click did not mark the heart"
    assert favorites.is_favorite(FIXTURE), (
        "the click did not save the marking"
    )


def test_the_heart_shows_the_marking_of_the_loaded_track(qapp, favourites_window):
    """The heart stands for the track that is playing.

    A track that was marked before it was loaded shows its marking as
    soon as it becomes the current one.
    """
    window, favorites = favourites_window
    favorites.add(FIXTURE)

    window._engine.load(FIXTURE)
    assert window._heart.favorite(), (
        "the heart did not show the marking of the loaded track"
    )


def test_a_click_with_no_track_does_nothing(qapp, favourites_window):
    """With nothing loaded there is nothing to mark.

    The click is answered by doing nothing at all, rather than by
    marking a track that is not there.
    """
    window, favorites = favourites_window

    bring_out(window)
    click_the_heart(window)

    assert not window._heart.favorite(), (
        "the heart was marked with nothing loaded"
    )
    assert favorites.count() == 0, "something was marked with nothing loaded"


def test_a_click_turns_the_marking_off_again(qapp, favourites_window):
    """The second click unmarks the track."""
    window, favorites = favourites_window
    window._engine.load(FIXTURE)

    bring_out(window)
    click_the_heart(window)
    assert favorites.is_favorite(FIXTURE)

    click_the_heart(window)
    assert not favorites.is_favorite(FIXTURE), (
        "the second click did not unmark the track"
    )
    assert not window._heart.favorite(), (
        "the heart did not go back to its unmarked look"
    )


def test_rapid_clicks_leave_one_marking(qapp, favourites_window):
    """Clicking over and over does not make a mess.

    A click that lands before the last one has been written down must
    still leave one marking, and the heart must agree with it.
    """
    window, favorites = favourites_window
    window._engine.load(FIXTURE)

    bring_out(window)
    for _ in range(5):
        click_the_heart(window)
        window._heart.update(0.016)

    assert favorites.count() == 1, (
        "the rapid clicks left %d markings" % favorites.count()
    )
    assert window._heart.favorite() == favorites.is_favorite(FIXTURE), (
        "the heart and the collection disagree"
    )


def test_a_click_starts_the_clock_again(qapp, window):
    """A click on the heart restarts the animation.

    The heart's colour and its pulse are animated, and the animation
    is driven from the relic's timer.  If a click does not restart
    that timer, the click changes the state underneath but the picture
    never follows: the gem does not change colour, and the heart does
    not go back to its unmarked look when it is turned off.
    """
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    bring_out(window)
    # The heart has settled, so the timer has stopped.
    for _ in range(80):
        window._heart.update(0.016)
    assert window._heart.settled()
    window._relic_timer.stop()
    assert not window._relic_timer.isActive()

    scale = 500 / 1312.0
    x, y = heart.heart_centre(1.0)
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(x * scale, y * scale),
        QPointF(x * scale, y * scale),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mousePressEvent(event)

    assert window._relic_timer.isActive(), (
        "the click did not restart the clock, so the heart's colour "
        "would never change"
    )


def test_the_heart_goes_back_to_its_unmarked_look(qapp, window):
    """Turning the heart off puts it back the way it was.

    The marking is temporary, and turning it off has to undo it: the
    gem goes back to being a dark stone and the recess goes back to
    being dark.
    """
    bring_out(window)
    before = cavity_pixels(window.grab().toImage())

    window._heart.toggle()
    for _ in range(60):
        window._heart.update(0.016)
    marked = cavity_pixels(window.grab().toImage())
    assert marked[1] > before[1], "the marked heart is not redder"

    window._heart.toggle()
    for _ in range(60):
        window._heart.update(0.016)
    after = cavity_pixels(window.grab().toImage())

    assert after[0] == pytest.approx(before[0], abs=before[0] * 0.05), (
        "the heart did not go back to its unmarked brightness"
    )
    assert after[1] == pytest.approx(before[1], abs=before[1] * 0.05), (
        "the heart did not go back to its unmarked colour"
    )


def test_a_click_while_the_heart_is_hidden_does_nothing(qapp, window):
    """The heart cannot be marked while it is down in the cavity."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    scale = 500 / 1312.0
    x, y = heart.heart_centre(0.0)
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(x * scale, y * scale),
        QPointF(x * scale, y * scale),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mousePressEvent(event)
    assert not window._heart.favorite()


def test_the_music_moving_does_not_disturb_the_heart(qapp, window):
    """The heart keeps coming out while the music starts and stops.

    The relic's own movement is a different clock, and the two must
    not tread on each other.
    """
    state = window._heart
    state.set_hovered(True)
    for _ in range(20):
        state.update(0.016)
    before = state.emerge()

    window._relic.set_awake(True)
    window._relic.update(0.2)
    for _ in range(10):
        state.update(0.016)
    assert state.emerge() > before, "the heart stopped coming out"

    window._relic.set_awake(False)
    window._relic.update(0.2)
    for _ in range(10):
        state.update(0.016)
    assert state.emerge() > before, "the heart stopped coming out"


def test_repeated_clicks_do_not_throw_the_heart_about(qapp, window):
    """Clicking the heart over and over does not disturb it."""
    bring_out(window)
    before = window._heart.emerge()
    for _ in range(6):
        window._heart.toggle()
        window._heart.update(0.016)
    assert window._heart.emerge() == pytest.approx(before)
    assert not window._heart.favorite()


def test_the_gem_is_drawn_in_both_states(qapp, window):
    """The gem is the status, and it changes with the marking.

    The gem is drawn over the heart, so it is seen whether the heart
    is out or not.
    """
    bring_out(window)
    before = cavity_pixels(window.grab().toImage())

    window._heart.toggle()
    for _ in range(40):
        window._heart.update(0.016)
    window.update()
    after = cavity_pixels(window.grab().toImage())

    assert after[0] != before[0], "the gem did not change with the marking"


def test_the_gem_is_there_while_the_heart_is_hidden(qapp, window):
    """The status is shown even when the heart is down in the cavity.

    The heart is not out, so what is in the cavity is the gem.
    """
    image = window.grab().toImage()
    lit, _red = cavity_pixels(image)
    assert lit > 0, "there is nothing at all in the cavity"


def test_the_gem_follows_the_marking_smoothly(qapp, window):
    """The gem's colour eases rather than snapping to the marking."""
    bring_out(window)
    assert window._heart.gem_lit() == pytest.approx(0.0)

    window._heart.toggle()
    assert window._heart.gem_lit() == pytest.approx(0.0), (
        "the gem snapped to the marking"
    )
    for _ in range(40):
        window._heart.update(0.016)
    assert window._heart.gem_lit() > 0.95


def test_nothing_changes_outside_the_nose(qapp, window):
    """The heart's shadow stays in the nose.

    The skull's face must be exactly the same whether the heart is out
    or not, so that the heart leaves no blotch on the face.
    """
    from PySide6.QtCore import QRect

    hidden = window.grab().toImage()
    bring_out(window)
    out = window.grab().toImage()

    scale = 500 / 1312.0
    # The forehead, well above the nose.
    patch = QRect(
        int(400 * scale), int(150 * scale),
        int(400 * scale), int(150 * scale),
    )
    before = hidden.copy(patch)
    after = out.copy(patch)
    for y in range(before.height()):
        for x in range(before.width()):
            assert (
                before.pixelColor(x, y) == after.pixelColor(x, y)
            ), "the heart changed the face above the nose"


def test_the_bevel_is_only_on_the_upper_edges():
    """The highlight is on the edges that face upwards.

    A highlight all the way round would make the heart look like a
    sticker.
    """
    bevel = assets.load_heart_bevel()
    artwork = assets.load_heart_artwork()
    assert bevel is not None and not bevel.isNull()
    assert bevel.size() == artwork.size()

    lit = 0
    low = 0
    height = artwork.height()
    for y in range(height):
        for x in range(artwork.width()):
            if bevel.pixelColor(x, y).alpha() <= 0:
                continue
            lit += 1
            if y > height * 0.6:
                low += 1
    assert lit > 0, "the bevel is empty"
    assert low < lit * 0.2, "the bevel runs down the whole heart"


def test_the_glow_sits_in_the_lower_part_of_the_recess():
    """The light is in the recess, not up in the lobes.

    The recess is wider at the top, where the lobes are, so a light
    that simply followed the recess's own shape would sit high in it.
    The centre of the light is measured against the heart's own
    outline, and it has to be in the lower half.
    """
    mask = assets.load_heart_emission()
    artwork = assets.load_heart_artwork()
    assert mask is not None and artwork is not None

    total = 0.0
    weighted = 0.0
    top = None
    bottom = None
    for y in range(mask.height()):
        for x in range(mask.width()):
            alpha = mask.pixelColor(x, y).alpha()
            if alpha <= 0:
                continue
            total += alpha
            weighted += alpha * y
            if top is None:
                top = y
            bottom = y
    assert total > 0
    centre = weighted / total

    outline_top = None
    outline_bottom = None
    for y in range(artwork.height()):
        for x in range(artwork.width()):
            if artwork.pixelColor(x, y).alpha() <= 128:
                continue
            if outline_top is None:
                outline_top = y
            outline_bottom = y
    middle = (outline_top + outline_bottom) / 2.0
    assert centre >= middle, (
        f"the light is centred at {centre:.0f}, above the middle of the "
        f"heart at {middle:.0f}"
    )


def test_the_window_closes_cleanly(qapp, window):
    """The heart does not keep the window alive."""
    bring_out(window)
    window.close()
    assert not window.isVisible()


def test_the_heart_does_not_survive_the_window(qapp, window):
    """A new window starts with the heart back in its cavity."""
    bring_out(window)
    window.close()

    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow
    from oldskul.ui.theme_manager import ThemeManager

    theme = ThemeManager().get("classic")
    other = SkullPlayerWindow(AudioEngine(), Playlist(), theme=theme)
    try:
        assert other._heart.emerge() == 0.0
        assert not other._heart.favorite()
    finally:
        other.close()
        other.deleteLater()
