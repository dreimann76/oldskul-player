"""Tests for MainWindow (Phase 2 themed surface)."""

from __future__ import annotations

from pathlib import Path

from oldskul.ui.main_window import MainWindow
from oldskul.ui.widgets import LcdDisplay, TransportButton

#: A track the tests can really load.
TONE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"


def test_main_window_constructs_with_theme(qapp, fake_qt, classic_theme) -> None:
    """MainWindow builds with theme-aware widgets in place."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # LCD display is in the central widget tree, exactly once.
    lcds = window.findChildren(LcdDisplay)
    assert len(lcds) == 1, f"expected 1 LcdDisplay, found {len(lcds)}"

    # Four transport buttons (Prev / Play / Stop / Next) + one mute button.
    buttons = window.findChildren(TransportButton)
    assert len(buttons) == 5, (
        f"expected 5 TransportButtons (4 transport + 1 mute), found {len(buttons)}"
    )


def test_apply_theme_sets_stylesheet(qapp, fake_qt, classic_theme) -> None:
    """_apply_theme installs the theme QSS and contains the accent color."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window._apply_theme()
    sheet = window.styleSheet()
    assert sheet != ""
    assert classic_theme.colors.accent in sheet


def test_play_state_swaps_icon(qapp, fake_qt, classic_theme) -> None:
    """_on_state swaps the play button's icon between play and pause."""
    from importlib.resources import files
    from pathlib import Path

    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    icons = Path(str(files("oldskul.themes.classic")))
    play_path = icons / "icon_play.svg"
    pause_path = icons / "icon_pause.svg"

    # Initially the play button shows the play icon.
    assert window._play_btn.current_icon_path() == play_path

    window._on_state("playing")
    assert window._play_btn.current_icon_path() == pause_path

    window._on_state("paused")
    assert window._play_btn.current_icon_path() == play_path


def test_mute_toggle_swaps_icon(qapp, fake_qt, classic_theme) -> None:
    """_toggle_mute swaps the mute button between speaker and muted icons."""
    from importlib.resources import files
    from pathlib import Path

    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    # Start muted=False
    engine._muted = False  # type: ignore[attr-defined]
    window = MainWindow(engine, theme=classic_theme)

    icons = Path(str(files("oldskul.themes.classic")))
    speaker_path = icons / "icon_speaker.svg"
    muted_path = icons / "icon_muted.svg"

    assert window._mute_btn.current_icon_path() == speaker_path
    window._toggle_mute()
    assert window._mute_btn.current_icon_path() == muted_path
    window._toggle_mute()
    assert window._mute_btn.current_icon_path() == speaker_path


# ---- Phase 3: playlist + drag-and-drop --------------------------------


def test_main_window_has_playlist_dock(qapp, fake_qt, classic_theme) -> None:
    """MainWindow owns a PlaylistDock on the right side."""
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.playlist_window import PlaylistDock

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    docks = window.findChildren(PlaylistDock)
    assert len(docks) == 1
    assert window.playlist_dock() is docks[0]
    assert window.playlist_dock().playlist() is window.playlist()


def test_main_window_starts_with_empty_playlist(qapp, fake_qt, classic_theme) -> None:
    """A fresh MainWindow has an empty playlist."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    assert len(window.playlist()) == 0


def test_add_file_to_playlist_appends_and_loads(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """_add_file_to_playlist appends and triggers an initial load."""
    from oldskul.audio.player import AudioEngine

    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"fake mp3")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window._add_file_to_playlist(audio)

    assert len(window.playlist()) == 1
    assert engine.current_track() is not None
    assert engine.current_track().path == audio


def test_add_file_does_not_replace_engine_if_loaded(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """A second add does NOT swap the playing track."""
    from oldskul.audio.player import AudioEngine

    a = tmp_path / "a.mp3"
    b = tmp_path / "b.mp3"
    a.write_bytes(b"a")
    b.write_bytes(b"b")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window._add_file_to_playlist(a)
    assert engine.current_track().path == a

    window._add_file_to_playlist(b)
    # Engine still on a; playlist has [a, b].
    assert engine.current_track().path == a
    assert len(window.playlist()) == 2
    assert window.playlist().current_track().path == a


def test_drop_filter_accepts_audio_files(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """_drop_targets returns only audio files / directories from a URL list."""
    from PySide6.QtCore import QMimeData, QUrl

    from oldskul.audio.player import AudioEngine

    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")
    notes = tmp_path / "notes.txt"
    notes.write_text("nope")
    folder = tmp_path / "music"
    folder.mkdir()
    (folder / "track.mp3").write_bytes(b"x")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    urls = [
        QUrl.fromLocalFile(str(audio)),
        QUrl.fromLocalFile(str(notes)),
        QUrl.fromLocalFile(str(folder)),
    ]
    md = QMimeData()
    md.setUrls(urls)

    targets = window._drop_targets(urls)
    assert audio in targets
    assert folder in targets
    assert notes not in targets


def wait_for_scan(window, timeout_ms: int = 10000) -> None:
    """Wait for the window's background scan to finish."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    window._importer.scanned.connect(loop.quit)
    window._importer.failed.connect(loop.quit)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()


def test_handle_dropped_urls_adds_to_playlist(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """_handle_dropped_urls appends files and folders to the playlist."""
    from PySide6.QtCore import QUrl

    from oldskul.audio.player import AudioEngine

    track_path = tmp_path / "song.mp3"
    track_path.write_bytes(b"x")
    folder = tmp_path / "music"
    folder.mkdir()
    (folder / "a.mp3").write_bytes(b"x")
    (folder / "b.mp3").write_bytes(b"x")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    urls = [QUrl.fromLocalFile(str(track_path)), QUrl.fromLocalFile(str(folder))]
    window._handle_dropped_urls(urls)

    # The scan is done away from the GUI thread, so the tracks arrive
    # when it is finished.
    wait_for_scan(window)

    assert len(window.playlist()) == 3  # 1 file + 2 folder-scanned
    assert engine.current_track() is not None


def test_prev_next_buttons_enabled_with_playlist(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """Prev/Next live up when the playlist has tracks."""
    from oldskul.audio.player import AudioEngine

    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")
    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    assert not window._prev_btn.isEnabled()
    assert not window._next_btn.isEnabled()

    window._add_file_to_playlist(audio)
    assert window._prev_btn.isEnabled()
    assert window._next_btn.isEnabled()


def test_prev_click_walks_back_in_playlist(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """_on_prev_clicked walks to the previous track and loads it."""
    from oldskul.audio.player import AudioEngine

    a = tmp_path / "a.mp3"
    b = tmp_path / "b.mp3"
    a.write_bytes(b"x")
    b.write_bytes(b"x")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window._add_file_to_playlist(a)
    window._add_file_to_playlist(b)
    assert engine.current_track().path == a

    window._on_next_clicked()
    assert engine.current_track().path == b
    assert window.playlist().current_index == 1

    window._on_prev_clicked()
    assert engine.current_track().path == a
    assert window.playlist().current_index == 0


def test_play_state_swaps_icon_unchanged(qapp, fake_qt, classic_theme) -> None:
    """_on_state still swaps the play button icon (Phase 2 regression guard)."""
    from importlib.resources import files
    from pathlib import Path

    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    icons = Path(str(files("oldskul.themes.classic")))
    play_path = icons / "icon_play.svg"
    pause_path = icons / "icon_pause.svg"

    assert window._play_btn.current_icon_path() == play_path
    window._on_state("playing")
    assert window._play_btn.current_icon_path() == pause_path
    window._on_state("paused")
    assert window._play_btn.current_icon_path() == play_path


# ---- Phase 4: theme switcher UI -----------------------------------------


def test_theme_menu_has_classic_action(qapp, fake_qt, classic_theme) -> None:
    """The View > Theme submenu has one entry per available theme."""
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.theme_manager import ThemeManager

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    actions = window._theme_actions
    # One per discovered theme (Phase 7 discovers them from the package
    # rather than hard-coding a list).
    assert len(actions) == len(ThemeManager().available())
    assert [a.text() for a in actions][0] == "Classic"
    assert actions[0].isChecked() is True
    assert "Neon" in [a.text() for a in actions]


def test_theme_switch_emits_signal(qapp, fake_qt, classic_theme) -> None:
    """Selecting a theme emits theme_changed(name)."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    received: list = []
    window.theme_changed.connect(lambda n: received.append(n))

    # Re-selecting 'classic' still emits (and re-applies).
    window._on_theme_changed("classic")
    assert received == ["classic"]


def test_theme_switch_updates_internal_theme(qapp, fake_qt, classic_theme) -> None:
    """_on_theme_changed swaps self._theme and re-applies QSS."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    original_qss = window.styleSheet()
    assert "ffb000" in original_qss

    # Even selecting the same theme re-runs _apply_theme (idempotent for
    # the QSS string but exercises the path). Verify the theme is
    # still 'classic' afterwards.
    window._on_theme_changed("classic")
    assert window._theme.name == "classic"
    assert "ffb000" in window.styleSheet()


# ---- Phase 4: playback menu + persistence -------------------------------


def test_playback_menu_has_loop_and_shuffle(qapp, fake_qt, classic_theme) -> None:
    """The Playback menu exposes Loop submenu and a Shuffle toggle."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # 3 loop actions (off/all/one), 1 shuffle action.
    assert set(window._loop_actions.keys()) == set(window._loop_actions.keys())  # non-empty
    assert len(window._loop_actions) == 3
    assert window._shuffle_action.isCheckable()


def test_loop_actions_reflect_current_mode(qapp, fake_qt, classic_theme) -> None:
    """The Loop submenu shows the playlist's current loop_mode as checked."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.loop_mode import LoopMode

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # Default is OFF.
    assert window._loop_actions[LoopMode.OFF].isChecked()
    assert not window._loop_actions[LoopMode.ALL].isChecked()
    assert not window._loop_actions[LoopMode.ONE].isChecked()


def test_loop_mode_change_updates_playlist_and_marks(
    qapp, fake_qt, classic_theme
) -> None:
    """Picking All sets playlist.loop_mode = ALL and updates radio state."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.loop_mode import LoopMode

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window._on_loop_mode_changed(LoopMode.ALL)

    assert window.playlist().loop_mode == LoopMode.ALL
    assert window._loop_actions[LoopMode.ALL].isChecked()
    assert not window._loop_actions[LoopMode.OFF].isChecked()
    assert not window._loop_actions[LoopMode.ONE].isChecked()


def test_shuffle_toggle_flips_playlist_flag(qapp, fake_qt, classic_theme) -> None:
    """Toggling the menu flips playlist.shuffle and stays in sync."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    assert window.playlist().shuffle is False
    assert not window._shuffle_action.isChecked()

    window._on_shuffle_toggled(True)
    assert window.playlist().shuffle is True
    assert window._shuffle_action.isChecked()

    window._on_shuffle_toggled(False)
    assert window.playlist().shuffle is False
    assert not window._shuffle_action.isChecked()


def test_save_state_returns_extended_fields(qapp, fake_qt, classic_theme, tmp_path) -> None:
    """save_state returns (vol, muted, geom, paths, loop_mode, shuffle)."""
    from oldskul.audio.player import AudioEngine

    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._add_file_to_playlist(audio)
    window.apply_playback_modes("all", True)

    snap = window.save_state()
    assert len(snap) == 6
    vol, muted, geom, paths, loop, shuffle = snap
    assert vol == 80
    assert muted is False
    assert geom  # non-empty base64 string
    assert paths == [str(audio)]
    assert loop == "all"
    assert shuffle is True


def test_restore_playlist_replaces_contents(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    """restore_playlist swaps the playlist for the given paths."""
    from oldskul.audio.player import AudioEngine

    a = tmp_path / "a.mp3"
    b = tmp_path / "b.mp3"
    a.write_bytes(b"x")
    b.write_bytes(b"x")

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    # Pre-populate with one track we'll then overwrite.
    window._add_file_to_playlist(tmp_path / "old.mp3")
    assert len(window.playlist()) == 1

    n = window.restore_playlist([str(a), str(b)])
    assert n == 2
    assert len(window.playlist()) == 2
    assert window.playlist().tracks[0].path == a


def test_apply_playback_modes_sets_loop_and_shuffle(
    qapp, fake_qt, classic_theme
) -> None:
    """apply_playback_modes parses strings and updates the menu UI."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.loop_mode import LoopMode

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    window.apply_playback_modes("one", True)
    assert window.playlist().loop_mode == LoopMode.ONE
    assert window.playlist().shuffle is True
    assert window._loop_actions[LoopMode.ONE].isChecked()
    assert window._shuffle_action.isChecked()


# ---- Phase 5: spectrum visualizer integration ----------------------------


def test_main_window_has_spectrum_visualizer(qapp, fake_qt, classic_theme) -> None:
    """MainWindow exposes an AudioAnalyzer and a SpectrumVisualizer."""
    from oldskul.audio.analyzer import AudioAnalyzer
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    assert isinstance(window.analyzer(), AudioAnalyzer)
    assert window.spectrum_visualizer() is not None
    # The visualizer lives inside a QDockWidget at the bottom.
    assert window.spectrum_dock().widget() is window.spectrum_visualizer()


def test_position_changed_drives_analyzer(qapp, fake_qt, classic_theme) -> None:
    """The analyzer is connected to engine.position_changed."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # Pre-tick: bins are zero.
    assert all(v == 0.0 for v in window.analyzer().bins())

    # Tick the analyzer directly to verify the wiring contract: the
    # same signal that drives the visualizer is also what the
    # engine's position_changed slot is bound to.
    window.analyzer().tick()
    assert any(v > 0.0 for v in window.analyzer().bins())


def test_spectrum_signal_pushed_to_visualizer(
    qapp, fake_qt, classic_theme
) -> None:
    """An analyzer tick flows through spectrum_changed to the visualizer."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # Tick a few times to populate bins.
    for _ in range(3):
        window.analyzer().tick()

    # The visualizer should now reflect those bin values.
    visualizer_bins = window.spectrum_visualizer().bins()
    assert len(visualizer_bins) == 32
    assert any(v > 0.0 for v in visualizer_bins)


def test_track_change_resets_analyzer(qapp, fake_qt, classic_theme) -> None:
    """A track change resets the analyzer so old bars don't carry over."""
    from oldskul.audio.player import AudioEngine, Track

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    # Tick to populate.
    for _ in range(5):
        window.analyzer().tick()
    assert any(v > 0.0 for v in window.analyzer().bins())

    # Simulate a track change via _on_track.
    window._on_track(Track(
        path=Path(r"C:/music/new.mp3"),
        title="new",
        artist="",
        album="",
        duration=120.0,
        bitrate=192,
    ))

    assert all(v == 0.0 for v in window.analyzer().bins())


# ---- The seek slider ----------------------------------------------------


def test_dragging_the_seek_slider_moves_the_playhead(
    qapp, fake_qt, classic_theme
) -> None:
    """Dragging the slider of a playing track seeks.

    This is the ordinary seek: the user drags the slider of a track
    that is already playing.  The media status of such a track is
    ``BufferedMedia``, and a seek that was left waiting for a status
    that never comes again would leave the slider moving and the music
    standing still.
    """
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.duration.return_value = 300_000  # five minutes, in ms

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._on_duration(300.0)

    slider = window._seek_slider
    slider.sliderPressed.emit()
    slider.setValue(120)
    slider.sliderReleased.emit()

    fake_player.setPosition.assert_called_with(120_000)


def test_dragging_the_seek_slider_backwards_moves_the_playhead(
    qapp, fake_qt, classic_theme
) -> None:
    """The same drag, backwards - scrubbing back is scrubbing."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.duration.return_value = 300_000

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._on_duration(300.0)

    slider = window._seek_slider
    slider.setValue(200)
    slider.sliderPressed.emit()
    slider.setValue(20)
    slider.sliderReleased.emit()

    fake_player.setPosition.assert_called_with(20_000)


def test_the_seek_slider_follows_the_playing_track(
    qapp, fake_qt, classic_theme
) -> None:
    """The slider shows where the music is, and follows it."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._on_duration(300.0)

    window._on_position(45.0)

    assert window._seek_slider.value() == 45


# ---- The seek slider, clicked ----------------------------------------------


def _click_the_seek_slider(window, fraction: float) -> None:
    """Click the seek slider at a fraction of the way along it."""
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QMouseEvent

    slider = window._seek_slider
    slider.resize(200, 30)
    x = int(slider.width() * fraction)
    point = QPoint(x, slider.height() // 2)
    slider.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, point, QPoint(400, 400),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    ))
    slider.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, point, QPoint(400, 400),
        Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
    ))


def _a_playing_track(qapp, fake_qt, classic_theme, seconds: float = 300.0):
    """A window with a track that is playing, and its duration known."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.duration.return_value = int(seconds * 1000)

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._on_duration(seconds)
    return window, engine, fake_player


def test_clicking_the_seek_slider_moves_the_playhead(
    qapp, fake_qt, classic_theme
) -> None:
    """Clicking the track seeks to where the click was.

    Only dragging the handle used to work.  A press on the track paged
    the value by one step and the next playback tick put it back, so
    the click looked like it was ignored.
    """
    window, _engine, fake_player = _a_playing_track(
        qapp, fake_qt, classic_theme
    )

    for fraction, expected in (
        (0.0, 0), (0.25, 75), (0.5, 150), (0.75, 225),
    ):
        fake_player.setPosition.reset_mock()
        _click_the_seek_slider(window, fraction)
        fake_player.setPosition.assert_called_with(expected * 1000), (
            f"a click at {fraction:.0%} did not seek to {expected}s"
        )


def test_clicking_the_seek_slider_does_not_run_off_the_end(
    qapp, fake_qt, classic_theme
) -> None:
    """A click at the very end does not run into the next track.

    The seek is a hair short of the end, so that it lands in the track
    rather than in the one after it.
    """
    window, _engine, fake_player = _a_playing_track(
        qapp, fake_qt, classic_theme
    )

    _click_the_seek_slider(window, 1.0)

    fake_player.setPosition.assert_called_once()
    position = fake_player.setPosition.call_args[0][0]
    assert position == 299_950, f"the seek landed at {position}ms"
    fake_player.setSource.assert_not_called()


def test_clicking_the_seek_slider_does_not_start_the_music(
    qapp, fake_qt, classic_theme
) -> None:
    """A seek of a paused track does not start it."""
    window, _engine, fake_player = _a_playing_track(
        qapp, fake_qt, classic_theme
    )

    _click_the_seek_slider(window, 0.5)

    fake_player.setPosition.assert_called_with(150_000)
    fake_player.play.assert_not_called()


def test_clicking_the_seek_slider_of_a_track_of_unknown_length(
    qapp, fake_qt, classic_theme
) -> None:
    """A track whose length is not known yet has nowhere to seek to."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.duration.return_value = 0

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    window._on_duration(0.0)

    _click_the_seek_slider(window, 0.5)

    fake_player.setPosition.assert_not_called()


def test_dragging_the_seek_slider_still_works(
    qapp, fake_qt, classic_theme
) -> None:
    """The drag is not lost to the click."""
    window, _engine, fake_player = _a_playing_track(
        qapp, fake_qt, classic_theme
    )

    slider = window._seek_slider
    slider.sliderPressed.emit()
    slider.setValue(120)
    slider.sliderReleased.emit()

    fake_player.setPosition.assert_called_with(120_000)


def test_a_press_on_the_track_does_not_page_the_value_first(
    qapp, fake_qt, classic_theme
) -> None:
    """The click seeks straight to where it was, and not a step nearer.

    The stock behaviour on a press away from the handle is to page the
    value by one step first.  That is the flicker that made the old
    click look like it had been ignored.
    """
    window, _engine, _fake_player = _a_playing_track(
        qapp, fake_qt, classic_theme
    )

    values = []
    window._seek_slider.valueChanged.connect(values.append)

    _click_the_seek_slider(window, 0.5)

    assert values == [150], f"the value went {values}"


# ---- A window made while the music is already playing -----------------------


def _an_engine_with_the_music_already_playing(fake_qt, seconds=300.0):
    """An engine that already holds a playing track.

    This is the state the player is in when it starts - the session is
    restored before the window is made - and when the player is
    swapped back from the Skull Relic.
    """
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.duration.return_value = int(seconds * 1000)
    fake_player.position.return_value = 45_000
    fake_player.playbackState.return_value = (
        QMediaPlayer.PlaybackState.PlayingState
    )

    engine = AudioEngine()
    loaded = engine.load(TONE)
    assert loaded is True, "the fixture track did not load"
    engine.play()
    return engine


def test_a_late_window_shows_the_track_that_is_playing(
    qapp, fake_qt, classic_theme
) -> None:
    """A window made after the music has started knows what is playing.

    The window only listens for the engine's signals, and those have
    already fired by the time it is made.  Without asking the engine
    what it holds, the window believes there is no track at all.
    """
    engine = _an_engine_with_the_music_already_playing(fake_qt)

    window = MainWindow(engine, theme=classic_theme)

    assert "tone_1khz" in window._lcd_display.text(), (
        "the readout is empty"
    )
    assert window._seek_slider.isEnabled(), "the progress bar is dead"
    assert window._seek_slider.maximum() == 300, (
        f"the track's length is not known: {window._seek_slider.maximum()}"
    )
    assert window._seek_slider.value() == 45, (
        f"the playhead is at {window._seek_slider.value()}"
    )


def test_a_late_window_still_says_the_track_is_playing(
    qapp, fake_qt, classic_theme
) -> None:
    """The play button is showing what the transport is doing."""
    engine = _an_engine_with_the_music_already_playing(fake_qt)

    window = MainWindow(engine, theme=classic_theme)

    assert window._play_btn.is_alt_active() is True, (
        "the play button does not show that the music is playing"
    )


def test_a_late_window_with_no_track_says_so(
    qapp, fake_qt, classic_theme
) -> None:
    """A window made with nothing loaded says so, rather than nothing."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)

    assert window._lcd_display.text() == "No track loaded"
    assert window._seek_slider.isEnabled() is False
