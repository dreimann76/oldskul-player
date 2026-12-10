"""Tests for the presentations staying alive.

The two presentations are windows onto one player.  Everything that
reads the music - the conventional interface's visualiser and the
relic's own lighting - has to survive a switch between them, and the
relic has to come back in the state it was left in.

These are the tests for the failures that came out of ordinary use:
the visualiser that showed nothing, and the relic that came back
dormant with its music lighting dead.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    settings_mgr = SettingsManager(tmp_path / "config.json")
    playlist = Playlist()
    host = PresentationHost(
        AudioEngine(), playlist, classic_theme, settings, settings_mgr
    )
    yield host
    if host.window is not None:
        host.window.close()


def _settle(qapp) -> None:
    """Let the deferred deletion of the window that went away happen.

    ``deleteLater`` is not finished by ``processEvents``: the deferred
    deletions are posted events, and they have to be asked for.
    """
    from PySide6.QtCore import QEvent

    qapp.processEvents()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()


def _playing(fake_qt) -> None:
    """Make the mocked player say that it is playing."""
    from oldskul.audio import player as player_module

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        player_module.QMediaPlayer.PlaybackState.PlayingState
    )


# ---- One analyser for the player -------------------------------------------


def test_the_player_has_one_analyser(host) -> None:
    """Both presentations read the music through the same analyser.

    A ``QMediaPlayer`` has one audio buffer output and no more, so a
    second analyser takes the tap on the decoded stream away from the
    first - and the one that is destroyed takes the player's tap away
    altogether.  There is one analyser, and it belongs to the player.
    """
    host.show_classic()
    classic = host.window
    host.show_skull(notify=False)
    skull = host.window

    assert classic._analyzer is skull._analyzer, (
        "the two presentations have an analyser each"
    )
    assert skull._analyzer is host._engine.analyzer()


def test_the_player_is_tapped_only_once(host, fake_qt) -> None:
    """The decoded stream is tapped once, and not once per presentation."""
    fake_player, _ = fake_qt
    fake_player.setAudioBufferOutput.reset_mock()

    host.show_classic()
    host.show_skull(notify=False)
    host.show_classic()

    assert fake_player.setAudioBufferOutput.call_count == 1, (
        "the player was tapped more than once"
    )


def test_the_analyser_outlives_the_window_that_made_it(host) -> None:
    """The analyser belongs to the player, and not to a window."""
    host.show_classic()
    analyser = host._engine.analyzer()

    host.show_skull(notify=False)
    host.show_classic()

    assert host._engine.analyzer() is analyser, (
        "the analyser was thrown away with its window"
    )
    assert analyser.is_enabled() is True, "the analysis was switched off"


def test_the_classic_visualiser_is_fed_by_the_analyser(host) -> None:
    """The spectrum reaches the conventional interface's visualiser."""
    host.show_classic()
    window = host.window
    visualizer = window._spectrum_visualizer

    window._analyzer.spectrum_changed.emit([0.5] * 32)

    assert visualizer.bins() == [0.5] * 32, "the visualiser was not fed"


# ---- The relic hears the music again --------------------------------------


@pytest.fixture
def counted_spectrum(monkeypatch):
    """Count how often the relic is told about the spectrum.

    The relic window is **subclassed** rather than patched: a
    subclass's method is a method of the window as far as Qt is
    concerned, so it is disconnected when the window is destroyed, and
    a window that is not there any more is not called.
    """
    import oldskul.skull as skull_package
    from oldskul.skull import window as skull_window

    calls: list = []

    class CountingSkull(skull_window.SkullPlayerWindow):
        def _on_spectrum(self, bins):
            calls.append(list(bins))
            super()._on_spectrum(bins)

    monkeypatch.setattr(skull_package, "SkullPlayerWindow", CountingSkull)
    return calls


def test_the_relic_hears_the_music_again_after_a_switch(
    host, counted_spectrum, qapp
) -> None:
    """Coming back to the relic, its lighting works again.

    The analyser used to be made by each presentation, and the tap on
    the decoded stream went with the window that made it: the relic
    came back to a player that was not being listened to, and no
    amount of reawakening it would bring the music lighting back.
    """
    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    counted_spectrum.clear()
    host._engine.analyzer().spectrum_changed.emit([0.5] * 32)

    assert len(counted_spectrum) == 1, "the relic was not told about the music"
    assert host.window._spectrum == [0.5] * 32


def test_the_relic_is_not_connected_twice(host, counted_spectrum, qapp) -> None:
    """A window that is connected twice does its work twice."""
    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    counted_spectrum.clear()
    host._engine.analyzer().spectrum_changed.emit([0.5] * 32)

    assert len(counted_spectrum) == 1, "the relic is connected more than once"


def test_the_old_window_is_not_still_listening(host, counted_spectrum, qapp) -> None:
    """The window that went away stops hearing the music."""
    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)   # the deferred deletion happens here

    counted_spectrum.clear()
    host._engine.analyzer().spectrum_changed.emit([0.5] * 32)

    assert counted_spectrum == [], "a window that went away is still listening"


# ---- The relic comes back awake -------------------------------------------


def test_the_relic_is_awake_again_when_the_music_is_playing(
    host, fake_qt, qapp
) -> None:
    """A relic that was awake must be awake when the player comes back.

    The window adopted the engine's playback state but not what the
    state *means*: the relic wakes when the music plays, and the
    signals that would have said so had already fired by the time the
    window was made.
    """
    _playing(fake_qt)
    host.show_skull(notify=False)
    window = host.window
    window._on_state("playing")
    window.set_relic_awakened(1.0)
    assert window.relic_awakened() > 0.5

    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    assert host.window.relic_awakened() > 0.5, "the relic came back dormant"


def test_the_relic_stays_dormant_when_the_music_is_not_playing(
    host, fake_qt, qapp
) -> None:
    """A relic that is not playing stays as it is.

    The player opens paused, and the skull is asleep until the music
    starts: waking it up for a track that is not playing would take
    the moment the player is waiting for away from them.
    """
    fake_player, _ = fake_qt
    from oldskul.audio import player as player_module

    fake_player.playbackState.return_value = (
        player_module.QMediaPlayer.PlaybackState.StoppedState
    )
    host.show_skull(notify=False)

    assert host.window.relic_awakened() < 0.5, "the relic is awake with no music"


# ---- Repeated switching ----------------------------------------------------


def test_switching_back_and_forth_keeps_the_music(host, fake_qt, qapp) -> None:
    """Skull, classic, skull, classic, skull - and the music is still there.

    The state that belongs to the player is not touched by a switch:
    the track, where it had got to, and whether it is playing.
    """
    _playing(fake_qt)
    host.show_skull(notify=False)
    for _ in range(3):
        host.show_classic()
        _settle(qapp)
        host.show_skull(notify=False)
        _settle(qapp)

    assert host.window.relic_awakened() > 0.5, "the relic came back dormant"
    assert host.window._analyzer is host._engine.analyzer()


def test_the_appearance_survives_a_switch(host, fake_qt, qapp) -> None:
    """The look the relic is wearing is the player's, and it survives."""
    from oldskul.skull.palette import BLIZZARD
    from oldskul.skull.puzzles import COLD

    host.show_skull(notify=False)
    # A look the player has not found is not put on, so the ritual is
    # found first.
    host.window._puzzle.mark_unlocked(COLD)
    host.window.set_relic_mode(BLIZZARD)
    host.persist()

    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    assert host.window.relic_mode() == BLIZZARD, "the relic changed its look"


def test_the_position_survives_a_switch(host, fake_qt, qapp) -> None:
    """Where the music had got to is the player's, and it survives."""
    fake_player, _ = fake_qt
    fake_player.position.return_value = 45_000
    fake_player.duration.return_value = 300_000

    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    assert host.window.seek_fraction() == pytest.approx(0.15, abs=0.01)


def test_switching_while_the_window_is_hidden(host, fake_qt, qapp) -> None:
    """A window that is out of sight can still be swapped for another.

    The window may be in the tray rather than on the screen when the
    player decides to change presentation.
    """
    _playing(fake_qt)
    host.show_skull(notify=False)
    host.window.hide()

    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    assert host.window.relic_awakened() > 0.5, "the relic came back dormant"


def test_the_classic_window_shows_the_music_after_a_switch(
    host, fake_qt, qapp
) -> None:
    """Coming back to the conventional interface, the music is still there.

    The conventional window is made new, and the engine's signals have
    already fired by the time it exists - so it has to ask the engine
    what it is holding.  Otherwise the readout is empty and the
    progress bar is dead, and the player is looking at a window that
    has forgotten the song.
    """
    from pathlib import Path

    tone = Path(__file__).parent / "fixtures" / "tone_1khz.wav"
    host._engine.load(tone)
    _playing(fake_qt)

    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)

    window = host.window
    assert "tone_1khz" in window._lcd_display.text(), (
        "the readout is empty after the switch"
    )
    assert window._seek_slider.isEnabled(), (
        "the progress bar is dead after the switch"
    )


def test_switching_while_paused_does_not_start_the_music(
    host, fake_qt, qapp
) -> None:
    """A switch respects the transport: a paused track stays paused."""
    from oldskul.audio import player as player_module

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = (
        player_module.QMediaPlayer.PlaybackState.PausedState
    )

    host.show_skull(notify=False)
    host.show_classic()
    _settle(qapp)
    host.show_skull(notify=False)

    assert host._engine.playback_state() == "paused", (
        "the music was started by the switch"
    )
    fake_player.play.assert_not_called()
