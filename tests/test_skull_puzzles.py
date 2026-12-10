"""Tests for the rune puzzles.

The controller is the whole of a ritual's behaviour, and it is tested
on its own: no window, no artwork, no sound card.  The clock is the
controller's own, so a test can finish a demonstration in one call
and nothing here waits for real time.
"""

from __future__ import annotations

import pytest

from oldskul.skull.puzzle_controller import PuzzleController, State
from oldskul.skull.puzzles import (
    BURN,
    COLD,
    COLD_SKUL,
    BURN_SKUL,
    PUZZLES,
    Puzzle,
    Stage,
    puzzle_for,
)
from oldskul.skull.rune_regions import (
    ALL_RUNES,
    JAW_RUNES,
    FOREHEAD_RUNES,
    by_id,
    jaw_by_logical,
    rune_at,
)


# ---- The runes -------------------------------------------------------------


def test_there_are_nine_runes() -> None:
    assert len(ALL_RUNES) == 9
    assert len(JAW_RUNES) == 7
    assert len(FOREHEAD_RUNES) == 2


def test_the_jaw_runes_run_left_to_right() -> None:
    """The word is spelled along the jaw, in order.

    The positions were measured from the artwork, so this is a fact
    about the picture and not about the order the runes are named in.
    """
    centres = [rune.centre[0] for rune in JAW_RUNES]
    assert centres == sorted(centres)
    for index, rune in enumerate(JAW_RUNES, start=1):
        assert rune.logical == index


def test_the_two_laguz_runes_are_told_apart() -> None:
    """There are two Laguz runes, and they are not in the same place."""
    laguz = [rune for rune in JAW_RUNES if rune.name == "laguz"]
    assert len(laguz) == 2
    assert laguz[0].logical == 2
    assert laguz[1].logical == 7
    assert laguz[0].centre[0] < laguz[1].centre[0]


def test_the_forehead_runes_are_raidho_and_dagaz() -> None:
    names = [rune.name for rune in FOREHEAD_RUNES]
    assert names == ["raidho", "dagaz"]
    assert FOREHEAD_RUNES[0].centre[0] < FOREHEAD_RUNES[1].centre[0]


def test_the_runes_do_not_overlap() -> None:
    for one in ALL_RUNES:
        for other in ALL_RUNES:
            if one.id == other.id:
                continue
            a = one.box
            b = other.box
            assert not (
                a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
            ), f"{one.id} and {other.id} overlap"


def test_a_rune_is_found_where_it_is() -> None:
    for rune in ALL_RUNES:
        x, y = rune.centre
        assert rune_at(x, y) is rune


def test_nothing_is_found_where_there_is_no_rune() -> None:
    assert rune_at(5, 5) is None
    assert rune_at(660, 300) is None


def test_the_runes_can_be_looked_up() -> None:
    assert by_id("jaw1").name == "othala"
    assert by_id("jaw7").logical == 7
    assert by_id("nowhere") is None
    assert jaw_by_logical(3).id == "jaw3"
    assert jaw_by_logical(99) is None


# ---- The puzzles -----------------------------------------------------------


def test_the_two_puzzles_have_their_own_initiators() -> None:
    """The leftmost rune of the jaw starts one, the rightmost the other."""
    assert COLD_SKUL.initiator == "jaw1"
    assert BURN_SKUL.initiator == "jaw7"
    assert puzzle_for("jaw1") is COLD_SKUL
    assert puzzle_for("jaw7") is BURN_SKUL
    assert puzzle_for("jaw4") is None


def test_every_stage_has_a_clue() -> None:
    for puzzle in PUZZLES.values():
        assert len(puzzle.stages) == 3, puzzle.name
        for stage in puzzle.stages:
            assert stage.clue, stage.name
            for rune_id in stage.clue:
                assert by_id(rune_id) is not None, rune_id


def test_coldskul_asks_for_what_it_shows() -> None:
    stage = COLD_SKUL.stages[0]
    assert stage.clue == ("jaw2", "jaw4", "jaw6")
    assert stage.expected == ("jaw2", "jaw4", "jaw6")


def test_coldskul_asks_for_three_runes_in_the_second_stage() -> None:
    """The second stage is three runes, and none of them are stage one."""
    first = COLD_SKUL.stages[0]
    second = COLD_SKUL.stages[1]
    assert len(second.clue) == 3
    assert set(second.clue).isdisjoint(set(first.clue)), (
        "the second stage uses a rune the first stage used"
    )


def test_coldskul_asks_for_the_second_stage_in_the_order_it_shows_it() -> None:
    """The second stage is an order, and not a reversal."""
    second = COLD_SKUL.stages[1]
    assert second.expected == second.clue
    assert not second.reverse


def test_coldskul_leaves_out_the_rune_that_starts_burnskul() -> None:
    """jaw7 starts BurnSkul, so it is not something ColdSkul asks for."""
    for stage in COLD_SKUL.stages:
        assert "jaw7" not in stage.clue, stage.name
        assert "jaw7" not in stage.expected, stage.name


def test_coldskul_ends_on_the_forehead() -> None:
    stage = COLD_SKUL.stages[2]
    assert stage.clue == ("raidho", "dagaz", "raidho", "dagaz")
    assert stage.expected == stage.clue
    assert stage.input_kind == "forehead"


def test_burnskul_asks_for_the_pattern_backwards() -> None:
    stage = BURN_SKUL.stages[0]
    assert stage.clue == ("jaw6", "jaw3", "jaw5", "jaw2")
    assert stage.expected == ("jaw2", "jaw5", "jaw3", "jaw6")


def test_burnskul_asks_for_four_runes_in_the_first_stage() -> None:
    """The first stage is four runes, and it wants all four of them."""
    stage = BURN_SKUL.stages[0]
    assert len(stage.clue) == 4
    assert len(stage.expected) == 4
    assert stage.awaits_input, "the first stage does not wait for an answer"


def test_burnskul_reads_the_second_stage_by_its_light() -> None:
    """The second stage is four runes, and they burn at four levels."""
    stage = BURN_SKUL.stages[1]
    assert len(stage.clue) == 4
    assert len(set(stage.clue)) == 4, "a rune is used twice"
    assert sorted(stage.intensity.values()) == [1, 2, 3, 4]
    assert set(stage.intensity) == set(stage.clue)
    assert stage.is_read_by_light


def test_burnskul_shows_the_second_stage_from_the_left() -> None:
    """The runes are shown in the order they sit on the jaw."""
    stage = BURN_SKUL.stages[1]
    centres = [by_id(rune_id).centre[0] for rune_id in stage.clue]
    assert centres == sorted(centres)


def test_burnskul_answers_the_second_stage_from_the_dimmest() -> None:
    """The answer is the runes from the dimmest to the brightest."""
    stage = BURN_SKUL.stages[1]
    assert stage.expected == ("jaw5", "jaw2", "jaw6", "jaw4")


def test_burnskul_second_stage_is_not_the_order_it_shows() -> None:
    """The answer is neither the demonstration nor its reverse."""
    stage = BURN_SKUL.stages[1]
    assert stage.expected != stage.clue
    assert stage.expected != tuple(reversed(stage.clue))
    # And the ranks along the jaw are not in order either.
    ranks = [stage.intensity[rune_id] for rune_id in stage.clue]
    assert ranks != [1, 2, 3, 4]
    assert ranks != [4, 3, 2, 1]


def test_burnskul_leaves_out_the_rune_that_starts_coldskul() -> None:
    """jaw1 starts ColdSkul, so it is not something BurnSkul asks for."""
    for stage in BURN_SKUL.stages:
        assert "jaw1" not in stage.clue, stage.name
        assert "jaw1" not in stage.expected, stage.name


def test_burnskul_ends_by_translating_the_forehead() -> None:
    stage = BURN_SKUL.stages[2]
    assert stage.clue == ("raidho", "dagaz", "dagaz", "raidho")
    assert stage.expected == ("jaw2", "jaw7", "jaw7", "jaw2")
    assert stage.input_kind == "jaw"


# ---- The controller --------------------------------------------------------


@pytest.fixture
def controller():
    """A controller, with the world's reactions recorded."""
    flashes = []
    tones = []
    stages = []
    completed = []
    ctrl = PuzzleController(
        on_flashes=flashes.append,
        on_tone=lambda tone, purpose: tones.append((tone, purpose)),
        on_stage=stages.append,
        on_complete=completed.append,
    )
    ctrl.flashes_seen = flashes
    ctrl.tones_seen = tones
    ctrl.stages_seen = stages
    ctrl.completed_seen = completed
    return ctrl


def _run_clue(controller, seconds: float = 30.0) -> None:
    """Step the clock until the controller is waiting for an answer."""
    for _ in range(50):
        controller.update(seconds)
        if controller.state() in (State.AWAITING, State.WRONG):
            return
    raise AssertionError("the demonstration never finished")


def _complete(controller) -> None:
    """Step the clock on until the ritual is finished."""
    for _ in range(20):
        controller.update(1.0)
        if controller.state() in (State.PUZZLE_COMPLETE, State.IDLE):
            return


def _advance_stage(controller) -> None:
    """Step the clock on until the controller is on a new stage."""
    before = controller.stage_index()
    for _ in range(30):
        controller.update(1.0)
        if controller.stage_index() != before:
            return


def _settle(controller, seconds: float = 2.0) -> None:
    """Step the clock on until the controller comes to rest.

    A stage takes the controller through its own moment - the answer is
    shown, the stage is finished, and then the next one begins - so a
    single step is not always enough.
    """
    for _ in range(20):
        controller.update(seconds)
        if controller.state() in (
            State.AWAITING,
            State.CLUE,
            State.IDLE,
        ):
            return


def test_nothing_happens_until_a_rune_is_held(controller) -> None:
    assert controller.state() == State.IDLE
    controller.hold_start("jaw1")
    controller.update(0.5)
    assert controller.state() == State.IDLE, "half a second is not a hold"
    controller.update(0.6)
    assert controller.state() == State.INITIATING
    assert controller.puzzle() is COLD_SKUL


def test_holding_a_rune_in_the_middle_starts_nothing(controller) -> None:
    controller.hold_start("jaw4")
    controller.update(2.0)
    assert controller.state() == State.IDLE


def test_the_demonstration_lights_the_runes_in_turn(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    lit = [
        f.rune_id
        for group in controller.flashes_seen
        for f in group
        if f.rune_id
    ]
    assert "jaw2" in lit
    assert "jaw4" in lit
    assert "jaw6" in lit


def test_the_player_is_asked_for_the_pattern(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    assert controller.state() == State.AWAITING
    assert controller.expected() == ("jaw2", "jaw4", "jaw6")


def test_the_right_pattern_finishes_the_stage(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    for rune_id in ("jaw2", "jaw4", "jaw6"):
        controller.press(rune_id)

    assert controller.state() == State.CORRECT
    controller.update(1.0)
    assert controller.state() == State.STAGE_COMPLETE
    assert len(controller.stages_seen) == 1


def test_the_next_stage_comes_after_the_first(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)
    for rune_id in ("jaw2", "jaw4", "jaw6"):
        controller.press(rune_id)
    _settle(controller)

    assert controller.stage_index() == 1
    assert controller.stage().name == "The Echo"


def test_a_wrong_entry_resets_only_the_current_sequence(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    controller.press("jaw2")
    controller.press("jaw5")  # wrong

    assert controller.state() == State.WRONG
    assert controller.entered() == ()

    # The stage is still the stage it was, and the player is asked
    # again without waiting through the whole introduction.
    _settle(controller)
    assert controller.state() == State.AWAITING
    assert controller.stage_index() == 0
    assert controller.expected() == ("jaw2", "jaw4", "jaw6")


def test_a_wrong_entry_does_not_undo_the_stages_already_done(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)
    for rune_id in ("jaw2", "jaw4", "jaw6"):
        controller.press(rune_id)
    _settle(controller)

    assert controller.stage_index() == 1
    _run_clue(controller)
    controller.press("jaw1")  # wrong
    _settle(controller)

    assert controller.stage_index() == 1, "the stage went back"


def test_holding_the_initiator_replays_the_clue(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    before = len(controller.tones_seen)
    controller.hold_start("jaw1")
    controller.update(1.2)

    assert controller.state() == State.CLUE, "the clue was not shown again"
    assert len(controller.tones_seen) > before

    # And the stages that were done are still done.
    _run_clue(controller)
    assert controller.stage_index() == 0


def test_replaying_the_clue_keeps_what_was_entered(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)
    controller.press("jaw2")

    assert controller.replay_clue() is True
    _run_clue(controller)

    assert controller.entered() == ("jaw2",), "the entry was thrown away"


def test_cancelling_puts_every_light_out(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)
    controller.press("jaw2")

    controller.cancel()

    assert controller.state() == State.IDLE
    assert controller.lit_runes() == []
    assert controller.puzzle() is None


def test_the_whole_puzzle_can_be_finished(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    for _ in range(2):  # stages one and two
        for rune_id in controller.expected():
            controller.press(rune_id)
        _settle(controller)
        _run_clue(controller)

    # The third stage is on the forehead.
    assert controller.stage().name == "The Frozen Seal"
    for rune_id in controller.expected():
        controller.press(rune_id)
    _complete(controller)

    assert controller.state() == State.PUZZLE_COMPLETE
    assert controller.is_unlocked(COLD)
    assert len(controller.completed_seen) == 1


def test_burnskul_asks_for_the_pattern_backwards(controller) -> None:
    controller.hold_start("jaw7")
    controller.update(1.2)

    _run_clue(controller)
    assert controller.stage().name == "The Reverse Flame"
    assert controller.expected() == ("jaw2", "jaw5", "jaw3", "jaw6")

    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)
    assert controller.stage().name == "The Reading Flames"


def test_burnskul_ends_in_the_jaw_runes(controller) -> None:
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)

    assert controller.stage().name == "The Twin Seal"
    assert controller.expected() == ("jaw2", "jaw7", "jaw7", "jaw2")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _complete(controller)

    assert controller.is_unlocked(BURN)


# ---- BurnSkul's first stage: the stage that finished by itself ------


def test_a_stage_that_only_demonstrates_finishes_by_itself() -> None:
    """The cause of the old defect, shown against the old shape.

    A stage with ``awaits_input`` false is a stage the player only
    watches: the moment its demonstration is over it is done, and
    nothing the player does can change that.  BurnSkul's first stage
    was one of those, so it finished without anybody answering it.
    """
    from oldskul.skull.puzzles import PUZZLES

    watched = Puzzle(
        key="watched",
        name="A stage that only demonstrates",
        initiator="jaw4",
        initiator_logical=4,
        stages=(
            Stage(
                name="The Hidden Ember",
                clue=("jaw6", "jaw3", "jaw5", "jaw2"),
                awaits_input=False,
            ),
        ),
    )
    finished = []
    ctrl = PuzzleController(on_stage=finished.append)
    PUZZLES["watched"] = watched
    try:
        assert ctrl.start_puzzle("watched") is True
    finally:
        del PUZZLES["watched"]

    for _ in range(30):
        ctrl.update(1.0)
        if finished:
            break

    assert finished, "the stage did not finish by itself"
    assert ctrl.entered() == (), "something was entered"


def test_burnskul_does_not_finish_its_first_stage_by_itself(
    controller,
) -> None:
    """The first stage waits for the player."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    assert controller.stage().name == "The Reverse Flame"
    assert controller.state() is State.AWAITING
    assert controller.stages_seen == [], "the stage finished by itself"
    assert controller.entered() == ()


def test_the_initiation_hold_is_not_an_answer(controller) -> None:
    """The hold that starts the ritual is not an answer to it."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    # The hold has been taken by the ritual, so the pointer coming off
    # the rune is not a tap and is not an answer.
    assert controller.holding() is None
    controller.hold_end("jaw7")
    assert controller.entered() == ()
    assert controller.state() is State.AWAITING


def test_the_first_stage_wants_all_four_runes(controller) -> None:
    """Three right runes are not enough."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    expected = controller.expected()
    assert len(expected) == 4
    for rune_id in expected[:-1]:
        controller.press(rune_id)

    assert controller.state() is State.AWAITING
    assert controller.stages_seen == [], "the stage finished too early"


def test_the_forward_order_does_not_finish_the_first_stage(
    controller,
) -> None:
    """The order the runes were shown in is not the answer."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    for rune_id in ("jaw6", "jaw3", "jaw5", "jaw2"):
        controller.press(rune_id)

    assert controller.stages_seen == [], "the stage finished the wrong way"
    assert controller.entered() == ()


def test_a_wrong_answer_in_the_first_stage_is_the_old_retry(
    controller,
) -> None:
    """A wrong rune resets the entry, and not the stage."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    controller.press("jaw2")
    controller.press("jaw6")     # wrong

    assert controller.state() is State.WRONG
    assert controller.entered() == ()
    _settle(controller)
    assert controller.state() is State.AWAITING
    assert controller.stage_index() == 0


def test_a_replay_does_not_answer_the_first_stage(controller) -> None:
    """Showing the clue again is a reminder, and not an answer."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    controller.press("jaw2")
    assert controller.replay_clue() is True
    _run_clue(controller)

    assert controller.entered() == ("jaw2",), "the entry was thrown away"
    assert controller.stages_seen == []
    assert controller.state() is State.AWAITING


def test_the_first_stage_runs_a_band_backwards(controller) -> None:
    """The sign that the answer is the other way round."""
    controller.start_puzzle(BURN)
    assert controller.jump_to_stage(0) is True

    seen = []
    for _ in range(60):
        controller.update(0.1)
        hint = controller.hint_sweep()
        if hint is not None:
            seen.append(hint)

    assert seen, "no band ran backwards"
    progress, runes = seen[-1]
    assert runes == ("jaw6", "jaw3", "jaw5", "jaw2")
    assert seen[0][0] < seen[-1][0], "the band did not move"


# ---- BurnSkul's second stage: the stage read by its light -----------


def _the_four_together(controller):
    """The last moment when all four runes were lit together."""
    for group in reversed(controller.flashes_seen):
        if len({flash.rune_id for flash in group}) == 4:
            return group
    return None


def test_the_reading_stage_shows_its_four_runes_together(
    controller,
) -> None:
    """The four are shown together, so that they can be compared."""
    controller.start_puzzle(BURN)
    assert controller.jump_to_stage(1) is True
    _run_clue(controller)

    together = _the_four_together(controller)
    assert together is not None, "the four runes were never lit together"
    assert {flash.rune_id for flash in together} == {
        "jaw2", "jaw4", "jaw5", "jaw6",
    }


def test_the_four_runes_burn_at_four_levels(controller) -> None:
    """Each rune has its own brightness and its own colour."""
    controller.start_puzzle(BURN)
    controller.jump_to_stage(1)
    _run_clue(controller)

    together = _the_four_together(controller)
    strengths = {flash.rune_id: flash.strength for flash in together}
    assert len(set(strengths.values())) == 4, "two runes burn alike"
    colours = {flash.rune_id: flash.colour for flash in together}
    assert len(set(colours.values())) == 4, "two runes are the same colour"
    # And the dimmest really is the dimmest.
    assert strengths["jaw5"] < strengths["jaw2"] < strengths["jaw6"]
    assert strengths["jaw6"] < strengths["jaw4"]


def test_the_light_stays_on_its_own_rune(controller) -> None:
    """The bloom of a rune of the reading stage is a short one."""
    controller.start_puzzle(BURN)
    controller.jump_to_stage(1)
    _run_clue(controller)

    together = _the_four_together(controller)
    for flash in together:
        assert flash.bloom < 1.0, "the light would reach the next rune"


def test_only_the_dimmest_to_the_brightest_finishes_the_reading_stage(
    controller,
) -> None:
    """The order they were shown in is not the answer."""
    controller.start_puzzle(BURN)
    controller.jump_to_stage(1)
    _run_clue(controller)

    assert controller.expected() == ("jaw5", "jaw2", "jaw6", "jaw4")

    controller.press("jaw2")       # the first one shown, not the dimmest
    assert controller.state() is State.WRONG
    assert controller.stages_seen == []

    _settle(controller)
    for rune_id in controller.expected():
        controller.press(rune_id)
    assert controller.state() is State.CORRECT
    controller.update(1.0)
    assert len(controller.stages_seen) == 1


def test_a_replay_shows_the_same_levels(controller) -> None:
    """The four runes burn at the same levels every time."""
    controller.start_puzzle(BURN)
    controller.jump_to_stage(1)
    _run_clue(controller)

    first = {flash.rune_id: flash.strength for flash in _the_four_together(controller)}

    controller.replay_clue()
    _run_clue(controller)

    second = {
        flash.rune_id: flash.strength
        for flash in _the_four_together(controller)
    }
    assert second == first


# ---- The whole of each ritual ---------------------------------------------


def test_coldskul_can_be_played_all_the_way_through(controller) -> None:
    """The frost ritual, stage by stage."""
    controller.hold_start("jaw1")
    controller.update(1.2)
    _run_clue(controller)

    assert controller.expected() == ("jaw2", "jaw4", "jaw6")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)

    assert controller.expected() == ("jaw1", "jaw3", "jaw5")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)

    assert controller.expected() == ("raidho", "dagaz", "raidho", "dagaz")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _complete(controller)

    assert controller.is_unlocked(COLD)
    assert len(controller.stages_seen) == 3
    assert len(controller.completed_seen) == 1


def test_burnskul_can_be_played_all_the_way_through(controller) -> None:
    """The ember ritual, stage by stage."""
    controller.hold_start("jaw7")
    controller.update(1.2)
    _run_clue(controller)

    assert controller.expected() == ("jaw2", "jaw5", "jaw3", "jaw6")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)

    assert controller.expected() == ("jaw5", "jaw2", "jaw6", "jaw4")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _settle(controller)
    _run_clue(controller)

    assert controller.expected() == ("jaw2", "jaw7", "jaw7", "jaw2")
    for rune_id in controller.expected():
        controller.press(rune_id)
    _complete(controller)

    assert controller.is_unlocked(BURN)
    assert len(controller.stages_seen) == 3
    assert len(controller.completed_seen) == 1


def test_a_rune_pressed_while_the_clue_is_playing_is_ignored(controller) -> None:
    controller.hold_start("jaw1")
    controller.update(1.2)

    controller.press("jaw2")

    assert controller.entered() == ()
    assert controller.state() != State.AWAITING


def test_the_controller_can_be_started_by_name(controller) -> None:
    assert controller.start_puzzle(COLD) is True
    assert controller.puzzle() is COLD_SKUL
    assert controller.start_puzzle("nothing") is False


def test_the_controller_can_jump_to_a_stage(controller) -> None:
    controller.start_puzzle(BURN)
    assert controller.jump_to_stage(2) is True
    assert controller.stage().name == "The Twin Seal"
    assert controller.jump_to_stage(9) is False


def test_a_replay_keeps_the_reward(controller) -> None:
    controller.start_puzzle(COLD)
    controller.update(5.0)
    controller.mark_unlocked(COLD)

    controller.start_puzzle(COLD)
    controller.update(5.0)

    assert controller.is_unlocked(COLD)
