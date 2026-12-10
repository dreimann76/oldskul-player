"""Tests for the Awakened Relic's live controls.

The controls are sliders over the relic's existing options, so these
tests are about three things: that a slider drives the parameter it
says it does, that the parameter has a visible effect across the
range it is given, and that the relic's own rules still hold when the
user moves them - the brow is still protected, the pulse still starts
from a constant baseline, and the cavity still comes from the eyes.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from oldskul.playlist.loop_mode import LoopMode
from oldskul.playlist.model import Playlist
from oldskul.skull.awakened import RelicOptions
from oldskul.skull.options_dialog import CONTROLS

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine, fake_player, fake_audio
    window.close()


def _awake(window, level: float = 0.85):
    """Put the relic in its awakened state, with the eyes lit.

    The relic's value is pinned rather than eased, and the pulse is
    pinned too, so that two renders of the same state are the same
    picture and a measurement of one thing is not a measurement of
    something else.
    """
    window.set_relic_awakened(1.0)
    window._relic._value = 1.0
    window._relic._target = 1.0
    window.set_channel_levels([level, level])
    window.set_channel_spectra(
        [0.95] + [0.02] * 31, [0.02] * 24 + [0.95] * 8
    )
    window._pulse = 0.85
    window.update()


def _render(window):
    """The window's picture, as a QImage."""
    window.update()
    return window.grab().toImage()


def _region(window, name):
    """A layout region, in window pixels."""
    x0, y0, x1, y1 = window.geometry_().region(name).bounding_box()
    scale = window._art_scale()
    return (
        int(x0 * scale),
        int(y0 * scale),
        int(x1 * scale) + 1,
        int(y1 * scale) + 1,
    )


def _mean_difference(first, second, boxes):
    """The mean per-channel difference between two pictures."""
    total = 0
    count = 0
    for x0, y0, x1, y1 in boxes:
        for y in range(y0, y1):
            for x in range(x0, x1):
                a = first.pixelColor(x, y).getRgb()
                b = second.pixelColor(x, y).getRgb()
                total += sum(abs(a[i] - b[i]) for i in range(3))
                count += 3
    return total / max(1, count)


def _inset(box, fraction=0.12):
    """A box pulled in from its edges.

    The bronze's silhouette has a soft edge, and the two ends of the
    breath are blended rather than multiplied, so the edge's own
    transparency moves a little as the bronze breathes. A measurement
    of the bronze's brightness wants the bronze, not the edge.
    """
    x0, y0, x1, y1 = box
    dx = int((x1 - x0) * fraction)
    dy = int((y1 - y0) * fraction)
    return (x0 + dx, y0 + dy, x1 - dx, y1 - dy)


def _mean_brightness(image, boxes):
    """The mean brightness of a box, over all of them."""
    total = 0
    count = 0
    for x0, y0, x1, y1 in boxes:
        for y in range(y0, y1):
            for x in range(x0, x1):
                colour = image.pixelColor(x, y)
                total += (colour.red() + colour.green() + colour.blue()) // 3
                count += 1
    return total / max(1, count)


def _visible_fraction(first, second, boxes, threshold: int = 8):
    """The share of the pixels that changed by a visible amount."""
    changed = 0
    count = 0
    for x0, y0, x1, y1 in boxes:
        for y in range(y0, y1):
            for x in range(x0, x1):
                a = first.pixelColor(x, y).getRgb()
                b = second.pixelColor(x, y).getRgb()
                count += 1
                if max(abs(a[i] - b[i]) for i in range(3)) >= threshold:
                    changed += 1
    return changed / max(1, count)


# ---- The options themselves ------------------------------------------------


def test_the_options_round_trip_through_a_dictionary() -> None:
    options = RelicOptions()
    options.pulse = 0.25
    options.nasal_glow = 1.5
    stored = options.to_dict()

    again = RelicOptions.from_dict(stored)
    assert again.pulse == pytest.approx(0.25)
    assert again.nasal_glow == pytest.approx(1.5)
    assert again.darkening == pytest.approx(options.darkening)


def test_a_broken_stored_value_leaves_the_default_alone() -> None:
    """A settings file must never be able to break the renderer."""
    options = RelicOptions.from_dict(
        {"pulse": "not a number", "nonsense": 1.0, "nasal_glow": None}
    )
    defaults = RelicOptions()
    assert options.pulse == pytest.approx(defaults.pulse)
    assert options.nasal_glow == pytest.approx(defaults.nasal_glow)


def test_the_stored_options_survive_the_settings_file(tmp_path) -> None:
    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    manager = SettingsManager(path)
    settings = manager.load()
    settings.skull_relic_options = {"pulse": 0.125, "pitch": 20.0}
    manager.save(settings)

    again = SettingsManager(path).load()
    assert again.skull_relic_options["pulse"] == pytest.approx(0.125)
    assert again.skull_relic_options["pitch"] == pytest.approx(20.0)


def test_an_older_settings_file_still_loads(tmp_path) -> None:
    """The tuning is a new key, so an old file simply lacks it."""
    import json

    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {"schema_version": 3, "volume": 42, "presentation": "skull"}
        ),
        encoding="utf-8",
    )
    settings = SettingsManager(path).load()
    assert settings.volume == 42
    # The tuning is still empty, except for the brow's drawn shadow:
    # the head comes down over the socket now, and the shadow has to
    # come with it. Nothing else is touched.
    assert settings.skull_relic_options == {"hooding": 0.55}


# ---- The dialog ------------------------------------------------------------


def test_every_control_drives_a_real_option() -> None:
    """Each slider has to drive a field of the options.

    A slider bound to nothing would look like it worked and do
    nothing, which is the worst kind of control there is.
    """
    names = {f for f in RelicOptions().to_dict()}
    defaults = RelicOptions()
    for control in CONTROLS:
        assert control.option in names, (
            f"{control.label} drives {control.option}, which is not an "
            "option"
        )
        assert control.minimum < control.maximum
        assert control.minimum <= control.default <= control.maximum
        assert control.default == pytest.approx(
            getattr(defaults, control.option)
        ), f"{control.label} starts somewhere the option does not"


def test_the_dialog_writes_the_option_it_drives(qapp) -> None:
    from oldskul.skull.options_dialog import RelicOptionsDialog

    options = RelicOptions()
    dialog = RelicOptionsDialog(options)
    seen = []
    dialog.changed.connect(lambda o: seen.append(o))

    control = next(c for c in CONTROLS if c.option == "pulse")
    slider = dialog._sliders["pulse"]
    slider.setValue(0)
    assert options.pulse == pytest.approx(control.minimum)
    assert seen, "the dialog did not report the change"

    slider.setValue(slider.maximum())
    assert options.pulse == pytest.approx(control.maximum)


def test_the_reset_button_puts_everything_back(qapp) -> None:
    from oldskul.skull.options_dialog import RelicOptionsDialog

    options = RelicOptions()
    dialog = RelicOptionsDialog(options)
    for control in CONTROLS:
        setattr(options, control.option, control.maximum)
        dialog._sliders[control.option].setValue(dialog._sliders[control.option].maximum())

    dialog.reset_to_defaults()
    defaults = RelicOptions()
    for control in CONTROLS:
        assert getattr(options, control.option) == pytest.approx(
            getattr(defaults, control.option)
        ), f"{control.label} was not reset"


def test_the_skull_has_an_options_entry(skull) -> None:
    """Options -> Awakened Relic is on the skull's right-click menu."""
    from PySide6.QtWidgets import QMenu

    window, engine, fake_player, fake_audio = skull
    menu = QMenu(window)
    window._fill_context_menu(menu)
    labels = [action.text() for action in menu.actions()]
    assert "Options" in labels

    options_menu = next(
        action.menu() for action in menu.actions() if action.text() == "Options"
    )
    assert "Awakened Relic" in [a.text() for a in options_menu.actions()]


def test_the_dialog_opens_and_edits_the_live_options(skull) -> None:
    window, engine, fake_player, fake_audio = skull
    window.show_relic_options()
    dialog = window._options_dialog
    assert dialog is not None

    dialog._sliders["pulse"].setValue(0)
    assert window.relic_options().pulse == pytest.approx(0.0)
    dialog.close()


# ---- The effects -----------------------------------------------------------


def test_the_awakening_duration_is_the_one_that_is_asked_for(qapp) -> None:
    """The awakening takes the time the options say."""
    from oldskul.skull.awakened import AwakenedState

    for want in (0.2, 0.45, 1.5):
        options = RelicOptions()
        options.awaken_time = want
        state = AwakenedState(options)
        state.set_awake(True)

        steps = 0
        while state.eased() < 0.999 and steps < 10000:
            state.update(1.0 / 120.0)
            steps += 1
        took = steps / 120.0
        assert took == pytest.approx(want, abs=0.05)


def test_a_sensitivity_of_zero_means_no_reaction_at_all(skull) -> None:
    """Zero disables the audio reaction, rather than dulling it."""
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.sensitivity = 0.0

    window._on_raw_level(0.4)
    window._on_raw_level(0.9)
    assert window.pulse() == pytest.approx(0.0)

    options.sensitivity = 1.0
    window._on_raw_level(0.4)
    window._on_raw_level(0.9)
    assert window.pulse() > 0.0


def test_the_pulse_at_zero_holds_a_constant_baseline(skull) -> None:
    """With no pulse the bronze is the same whatever the music does."""
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pulse = 0.0
    options.pitch = 0.0
    _awake(window, level=0.85)
    options.pulse = 0.0
    window._pulse = 0.0
    quiet = _render(window)

    options.pulse = 0.0
    window._pulse = 0.9
    loud = _render(window)

    boxes = [_region(window, "eye_left_mask")]
    assert _mean_difference(quiet, loud, boxes) < 0.2, (
        "the bronze changed even with the pulse at zero"
    )


def test_the_pulse_at_max_is_clearly_perceptible(skull) -> None:
    """At full strength the bronze answers the music."""
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pulse = 1.0
    options.pitch = 0.0
    _awake(window, level=0.85)
    options.pulse = 1.0
    window._pulse = 0.0
    quiet = _render(window)

    options.pulse = 1.0
    window._pulse = 0.9
    loud = _render(window)

    boxes = [_region(window, "eye_left_mask")]
    assert _mean_difference(quiet, loud, boxes) > 1.0, (
        "the pulse at full strength is not perceptible"
    )


def test_the_breath_moves_the_bronze_both_ways(skull) -> None:
    """The breath is a movement, not a lift.

    Music risen above where it has been lifts the bronze, and music
    fallen below it sinks the bronze. The resting point between them
    is where the bronze sits when the music is where it usually is.
    """
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pulse = 1.0
    options.pitch = 0.0
    _awake(window)

    boxes = [_region(window, "drag_forehead")]

    window._pulse = 0.0
    rest = _render(window)
    window._pulse = -1.0
    low = _render(window)
    window._pulse = 1.0
    high = _render(window)

    assert _mean_difference(low, rest, boxes) > 1.0, (
        "the bronze did not sink when the music fell"
    )
    assert _mean_difference(high, rest, boxes) > 1.0, (
        "the bronze did not lift when the music rose"
    )


def test_the_pulse_slider_moves_the_swing_and_not_the_resting_brightness(
    skull,
) -> None:
    """Turning the strength up makes the breath bigger, not the skull brighter.

    This is the difference between a breath and a brightness control:
    the resting brightness stays where it is, and the movement around
    it is what gets bigger.
    """
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pitch = 0.0
    _awake(window)

    boxes = [_inset(_region(window, "drag_forehead"))]

    options.pulse = 0.05
    window._pulse = 0.0
    weak_rest = _render(window)
    window._pulse = 1.0
    weak_high = _render(window)

    options.pulse = 1.0
    window._pulse = 0.0
    strong_rest = _render(window)
    window._pulse = 1.0
    strong_high = _render(window)

    resting = _mean_brightness(strong_rest, boxes) - _mean_brightness(
        weak_rest, boxes
    )
    assert abs(resting) < 0.5, (
        f"the resting brightness moved with the slider ({resting:.2f})"
    )
    weak = _mean_difference(weak_rest, weak_high, boxes)
    strong = _mean_difference(strong_rest, strong_high, boxes)
    assert strong > weak * 1.5, (
        f"the breath did not grow with the slider ({weak:.2f} -> {strong:.2f})"
    )


def test_the_resting_brightness_survives_the_darkest_bronze(skull) -> None:
    """The darkest the bronze can be, it still rests where it should.

    There is no room below the darkest grade, so the breath can only
    travel upwards from there. The resting point must still be the
    grade the darkening asked for, or the pulse would turn into a
    brightness control at the bottom of the darkening's travel.
    """
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pitch = 0.0
    options.darkening = 1.0
    _awake(window)

    boxes = [_inset(_region(window, "drag_forehead"))]

    options.pulse = 0.0
    window._pulse = 0.0
    without = _render(window)

    options.pulse = 1.0
    window._pulse = 0.0
    resting = _render(window)

    resting_difference = _mean_brightness(resting, boxes) - _mean_brightness(
        without, boxes
    )
    assert abs(resting_difference) < 0.5, (
        "the resting brightness moved with the slider "
        f"({resting_difference:.2f})"
    )

    window._pulse = 1.0
    risen = _render(window)
    assert _mean_difference(resting, risen, boxes) > 1.0, (
        "the bronze could not rise at all"
    )


def test_the_nasal_cavity_goes_out_at_zero(skull) -> None:
    """The cavity is lit by the eyes, and zero puts it out."""
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    options.pitch = 0.0
    _awake(window)
    options.nasal_glow = 1.0
    lit = _render(window)

    options.nasal_glow = 0.0
    dark = _render(window)

    boxes = [_region(window, "nasal_light")]
    assert _mean_difference(lit, dark, boxes) > 1.0, (
        "the cavity did not go out"
    )


def test_raising_the_emission_does_not_reach_the_brow(skull) -> None:
    """The light leaving the letter must stay on the letter.

    The brow's own surface is protected: the light in the socket
    reaches the letter and the hollow around it, and no further. This
    compares the two extremes of the emission and checks that nothing
    above the brow's crease is lit by the change.
    """
    from PySide6.QtGui import QColor

    from oldskul.skull import receiving

    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    # The pitch warps the picture, so the frame's coordinates and the
    # screen's would not match. With the head upright they do.
    options.pitch = 0.0
    # The reflection and the bloom light the bronze *around* the eyes,
    # and reaching the brow is what they are for.  This test is about
    # the light leaving the letter, so they are taken out of the
    # picture; what they do to the brow is the reflection's own
    # business, and is measured elsewhere.
    options.spill = 0.0
    options.bloom = 0.0
    _awake(window)

    # The eye's colour follows the music over time, which would swamp
    # the measurement. It is held still instead.
    window._renderer._eye_colour = lambda eye, bands: QColor(255, 180, 60)

    options.emission = 0.0
    dark = _render(window)
    options.emission = 1.0
    lit = _render(window)

    scale = window._art_scale()
    brows = {eye: receiving.Brow(eye) for eye in ("left", "right")}
    worst = 0
    for y in range(lit.height()):
        for x in range(lit.width()):
            a = dark.pixelColor(x, y)
            b = lit.pixelColor(x, y)
            if a.alpha() < 255 or b.alpha() < 255:
                continue
            source_x = x / scale
            source_y = y / scale
            for eye in ("left", "right"):
                brow = brows[eye]
                column = int(source_x)
                crease = brow.crease(column) if column in brow.columns else None
                if crease is None or source_y >= crease:
                    continue
                # Above the brow's crease: protected bronze.
                worst = max(
                    worst,
                    max(
                        abs(a.getRgb()[i] - b.getRgb()[i]) for i in range(3)
                    ),
                )
                break

    assert worst <= 8, (
        f"the emission reached the brow: a pixel changed by {worst}"
    )


def test_every_control_has_a_visible_effect(skull) -> None:
    """Each slider must do something across the range it is given.

    The measurement is taken in the part of the picture the control is
    about, between the control's minimum and its maximum. A control
    that changes the whole of that part counts; so does one that
    changes a small part of it a lot, which is what the bronze's
    reflection does - it is light off metal, and it lands on a narrow
    band of bronze next to the socket.
    """
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()
    _awake(window)

    eyes = [_region(window, "light_left"), _region(window, "light_right")]
    nose = [_region(window, "nasal_light")]
    whole = [(0, 0, window.width(), window.height())]

    where = {
        "darkening": whole,
        "pulse": whole,
        "emission": eyes,
        "spill": eyes,
        "bloom": eyes,
        "nasal_glow": nose,
    }

    for control in CONTROLS:
        if control.option not in where:
            # The pitch and the awakening are not painting parameters,
            # and the sensitivity is about how fast the relic follows
            # the music rather than about what it looks like.
            continue
        boxes = where[control.option]

        setattr(options, control.option, control.minimum)
        low = _render(window)
        setattr(options, control.option, control.maximum)
        high = _render(window)
        setattr(options, control.option, control.default)

        mean = _mean_difference(low, high, boxes)
        visible = _visible_fraction(low, high, boxes)
        assert mean > 0.25 or visible > 0.002, (
            f"{control.label} does nothing across its range "
            f"(mean {mean:.3f}, {visible * 100:.2f}% visibly changed)"
        )


def test_the_sensitivity_control_decides_whether_the_relic_follows(skull) -> None:
    """The sensitivity is about how the relic follows the music.

    It has no effect on the picture by itself - it decides how fast
    the bronze takes a beat up - so it is measured on the pulse it
    drives rather than on the painting.

    The relic answers the music's *movement*, so the music has to
    move: a level that never changes has nothing to breathe with.
    """
    window, engine, fake_player, fake_audio = skull
    options = window.relic_options()

    options.sensitivity = 0.0
    window._pulse = 0.0
    for _ in range(20):
        window._on_raw_level(0.35)
        window._on_raw_level(0.95)
    assert window.pulse() == pytest.approx(0.0), (
        "the relic followed the music with the sensitivity at zero"
    )

    options.sensitivity = 1.0
    window._pulse = 0.0
    window._on_raw_level(0.35)
    window._on_raw_level(0.95)
    assert window.pulse() > 0.1, (
        "the relic did not follow the music with the sensitivity at one"
    )
