"""Tests for the Awakened Relic's state machine.

The relic has two states - dormant and awake - and the whole visual
system is driven by one number between them. The transport state, not
the button, decides which one it is in.
"""

from __future__ import annotations

import pytest

from oldskul.skull.awakened import (
    AWAKEN_TIME,
    AwakenedState,
    RelicOptions,
    smoothstep,
)


# ---- The easing ------------------------------------------------------------


def test_the_easing_is_smooth_at_both_ends() -> None:
    """A linear ramp reads as mechanical."""
    assert smoothstep(0.0) == 0.0
    assert smoothstep(1.0) == 1.0
    assert smoothstep(0.5) == pytest.approx(0.5)
    # The curve starts slower than a straight line.
    assert smoothstep(0.1) < 0.1
    assert smoothstep(0.9) > 0.9


def test_the_easing_clamps() -> None:
    assert smoothstep(-1.0) == 0.0
    assert smoothstep(2.0) == 1.0


# ---- The transition -------------------------------------------------------


def test_the_relic_starts_dormant() -> None:
    relic = AwakenedState()
    assert relic.value() == 0.0
    assert relic.is_awake() is False


def test_the_awakening_takes_about_450_ms() -> None:
    """The specification puts the awakening between 250 and 500 ms."""
    relic = AwakenedState()
    relic.set_awake(True)

    # Half way through, it is half awake.
    relic.update(AWAKEN_TIME / 2.0)
    assert relic.value() == pytest.approx(0.5, abs=0.05)

    relic.update(AWAKEN_TIME / 2.0)
    assert relic.value() == pytest.approx(1.0, abs=0.05)


def test_the_awakening_is_not_linear() -> None:
    """The movement eases, so the middle of it is quicker.

    The blend moves at a steady rate and the easing is applied to the
    whole of it, so what the painting sees starts slowly, moves
    quickly through the middle and slows down again.
    """
    relic = AwakenedState()
    relic.set_awake(True)

    relic.update(AWAKEN_TIME * 0.25)
    early = relic.eased()
    relic.update(AWAKEN_TIME * 0.25)
    later = relic.eased()

    # The second quarter covers more ground than the first.
    assert later - early > early
    # And the last quarter covers less than the second.
    relic.update(AWAKEN_TIME * 0.25)
    third = relic.eased()
    relic.update(AWAKEN_TIME * 0.25)
    assert third - later > relic.eased() - third


def test_stopping_reverses_the_awakening() -> None:
    relic = AwakenedState()
    relic.set_awake(True)
    relic.update(AWAKEN_TIME)
    assert relic.value() == pytest.approx(1.0)

    relic.set_awake(False)
    relic.update(0.1)
    assert relic.value() < 1.0
    relic.update(1.0)
    assert relic.value() == pytest.approx(0.0)


def test_an_interruption_reverses_from_where_it_got_to() -> None:
    """A stop half way through the awakening reverses smoothly.

    The relic must not jump back to dormant and start again.
    """
    relic = AwakenedState()
    relic.set_awake(True)
    relic.update(AWAKEN_TIME * 0.4)
    partway = relic.value()
    assert 0.1 < partway < 0.9

    relic.set_awake(False)
    assert relic.value() == pytest.approx(partway), "the value jumped"
    relic.update(0.05)
    assert relic.value() < partway


def test_the_value_never_leaves_the_range() -> None:
    relic = AwakenedState()
    relic.set_awake(True)
    for _ in range(100):
        relic.update(0.05)
    assert 0.0 <= relic.value() <= 1.0
    relic.set_awake(False)
    for _ in range(100):
        relic.update(0.05)
    assert 0.0 <= relic.value() <= 1.0


def test_the_eased_value_is_the_blend_the_painting_uses() -> None:
    relic = AwakenedState()
    relic.set_awake(True)
    relic.update(AWAKEN_TIME * 0.25)
    assert relic.eased() != relic.value()
    relic.update(AWAKEN_TIME)
    assert relic.eased() == pytest.approx(1.0)


# ---- The options ----------------------------------------------------------


def test_the_options_have_the_specified_defaults() -> None:
    """The defaults are the values the relic was tuned to by ear."""
    options = RelicOptions()
    assert options.darkening == pytest.approx(0.60)
    # The lighting study settled on "Dramatic" as the setting the relic
    # wakes at.
    assert options.glow == pytest.approx(1.28)
    assert options.spill == pytest.approx(2.00)
    assert options.bloom == pytest.approx(1.40)
    assert options.pulse == pytest.approx(0.35)
    assert options.sensitivity == pytest.approx(0.75)
    assert options.tilt == pytest.approx(0.70)
    assert options.pitch == pytest.approx(11.5)
    assert options.emission == pytest.approx(0.85)
    assert options.emission_floor == pytest.approx(0.30)
    assert options.awaken_time == pytest.approx(AWAKEN_TIME)


def test_the_reset_button_puts_back_the_defaults() -> None:
    """The Reset button and the defaults must not drift apart."""
    from oldskul.skull.options_dialog import CONTROLS

    defaults = RelicOptions().to_dict()
    for control in CONTROLS:
        assert control.default == pytest.approx(defaults[control.option]), (
            f"{control.option} resets to {control.default}, but the "
            f"default is {defaults[control.option]}"
        )


def test_the_options_are_kept_on_the_state() -> None:
    relic = AwakenedState(RelicOptions(darkening=0.1))
    assert relic.options.darkening == pytest.approx(0.1)
