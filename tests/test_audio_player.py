"""Tests for ``oldskul.audio.player``.

Most audio-engine behaviour is verified with ``QMediaPlayer`` /
``QAudioOutput`` replaced by mocks (see the ``fake_qt`` fixture).
Playback itself requires a real audio device and is manually tested.

The mock stands in for a player that is *playing*: its media status is
``BufferedMedia``, which is the state a track really sits in for as
long as it is playing. That matters — a mock frozen in ``LoadedMedia``
is a mock frozen in a state the player is never in, and it will
happily agree with an engine that has stopped working.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest


# ---- Track metadata ---------------------------------------------------


def test_track_from_file_falls_back_to_filename(tmp_path: Path) -> None:
    """An unreadable file should produce a Track with the file stem."""
    fake = tmp_path / "My Song.mp3"
    fake.write_bytes(b"definitely not an mp3")
    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "My Song"
    assert t.artist == ""
    assert t.duration == 0.0
    assert t.bitrate == 0


def test_track_from_file_reads_id3_tags(tmp_path: Path, monkeypatch) -> None:
    """When the tag reader returns tags, the Track should reflect them."""
    fake = tmp_path / "song.mp3"
    fake.write_bytes(b"fake mp3 bytes")

    class _Tag:
        duration = 187.5
        bitrate = 256.0
        channels = 2
        title = "Real Title"
        artist = "Real Artist"
        album = "Real Album"

    class _FakeTinyTag:
        @staticmethod
        def get(path):
            return _Tag()

    monkeypatch.setattr("oldskul.audio.player._TinyTag", _FakeTinyTag)

    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "Real Title"
    assert t.artist == "Real Artist"
    assert t.album == "Real Album"
    assert t.duration == pytest.approx(187.5)
    assert t.bitrate == 256
    assert t.channels == 2


def test_track_handles_missing_tags(tmp_path: Path, monkeypatch) -> None:
    """MP3 with no tags should keep the filename as title."""
    fake = tmp_path / "another.mp3"
    fake.write_bytes(b"fake")

    class _Tag:
        duration = 30.0
        bitrate = 128.0
        channels = 2
        title = None
        artist = None
        album = None

    class _FakeTinyTag:
        @staticmethod
        def get(path):
            return _Tag()

    monkeypatch.setattr("oldskul.audio.player._TinyTag", _FakeTinyTag)

    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "another"
    assert t.artist == ""


def test_track_reads_a_flac_the_same_way(tmp_path: Path, monkeypatch) -> None:
    """A FLAC is read by the same reader, and gives the same fields."""
    fake = tmp_path / "song.flac"
    fake.write_bytes(b"fake flac bytes")

    seen = []

    class _Tag:
        duration = 42.25
        bitrate = 950.0
        channels = 2
        title = "Flac Title"
        artist = "Flac Artist"
        album = "Flac Album"

    class _FakeTinyTag:
        @staticmethod
        def get(path):
            seen.append(str(path))
            return _Tag()

    monkeypatch.setattr("oldskul.audio.player._TinyTag", _FakeTinyTag)

    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "Flac Title"
    assert t.artist == "Flac Artist"
    assert t.album == "Flac Album"
    assert t.duration == pytest.approx(42.25)
    assert t.bitrate == 950
    assert t.channels == 2
    assert t.format == "FLAC"
    assert seen, "the reader was never asked"


def test_track_does_not_ask_the_reader_about_a_wav(
    tmp_path: Path, monkeypatch
) -> None:
    """A WAV is read by the standard library, and the reader is not asked.

    The WAV branch is the one the player has always had, and it reads
    the shape of the file rather than its tags.
    """
    fake = tmp_path / "song.wav"
    fake.write_bytes(b"fake wav bytes")

    class _FakeTinyTag:
        @staticmethod
        def get(path):
            raise AssertionError("the tag reader was asked about a WAV")

    monkeypatch.setattr("oldskul.audio.player._TinyTag", _FakeTinyTag)

    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "song"
    assert t.format == "WAV"


def test_a_track_survives_a_reader_that_fails(
    tmp_path: Path, monkeypatch
) -> None:
    """A reader that raises must not take the track down with it."""
    fake = tmp_path / "song.mp3"
    fake.write_bytes(b"fake mp3 bytes")

    class _FakeTinyTag:
        @staticmethod
        def get(path):
            raise OSError("the file is not what it says it is")

    monkeypatch.setattr("oldskul.audio.player._TinyTag", _FakeTinyTag)

    from oldskul.audio.player import Track

    t = Track.from_file(fake)
    assert t.title == "song"
    assert t.duration == 0.0
    assert t.bitrate == 0
    assert t.channels == 0


# ---- AudioEngine state ------------------------------------------------


def test_engine_initial_state(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    fake_player, fake_audio = fake_qt
    engine = AudioEngine()
    assert engine.current_track() is None
    assert engine.is_muted() is False
    # Constructor should set the default volume on the underlying audio output.
    fake_audio.setVolume.assert_any_call(0.8)


def test_engine_load_missing_file_emits_error(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    _player, _audio = fake_qt
    engine = AudioEngine()

    errors = []
    engine.error_occurred.connect(errors.append)

    result = engine.load(Path("/this/does/not/exist.mp3"))
    assert result is False
    assert errors and "not found" in errors[0].lower()


def test_engine_load_success(fake_qt, qapp, tmp_path: Path) -> None:
    from oldskul.audio.player import AudioEngine

    fake_player, fake_audio = fake_qt
    engine = AudioEngine()

    track_seen = []
    engine.track_changed.connect(lambda t: track_seen.append(t))

    # Create a fake file (content doesn't matter; metadata will fail/empty)
    p = tmp_path / "song.mp3"
    p.write_bytes(b"not really mp3")

    ok = engine.load(p)
    assert ok is True
    assert track_seen, "track_changed should have fired"
    assert track_seen[-1].path == p
    # The QMediaPlayer.setSource should have been called.
    assert fake_player.setSource.called


def test_engine_set_volume_clamps_and_scales(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    _player, fake_audio = fake_qt
    engine = AudioEngine()
    # The constructor called setVolume(0.8). Reset the mock.
    fake_audio.setVolume.reset_mock()

    engine.set_volume(50)
    fake_audio.setVolume.assert_called_with(0.5)

    engine.set_volume(150)  # clamp to 100
    fake_audio.setVolume.assert_called_with(1.0)

    engine.set_volume(-10)  # clamp to 0
    fake_audio.setVolume.assert_called_with(0.0)


def test_engine_mute_preserves_pre_mute_volume(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    _player, fake_audio = fake_qt
    engine = AudioEngine()
    engine.set_volume(60)
    fake_audio.setVolume.reset_mock()

    engine.set_muted(True)
    assert engine.is_muted() is True
    fake_audio.setVolume.assert_called_with(0.0)

    engine.set_muted(False)
    assert engine.is_muted() is False
    fake_audio.setVolume.assert_called_with(0.6)


def test_engine_play_calls_player(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    engine = AudioEngine()
    engine.play()
    fake_player.play.assert_called_once()


def test_engine_pause_stop_call_player(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    engine = AudioEngine()
    engine.pause()
    engine.stop()
    assert fake_player.pause.called
    assert fake_player.stop.called


def test_engine_toggle_based_on_state(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.playbackState.return_value = QMediaPlayer.PlaybackState.PlayingState
    fake_player.source.return_value.isEmpty.return_value = False
    engine = AudioEngine()
    engine.toggle()
    fake_player.pause.assert_called_once()
    assert not fake_player.play.called


def test_engine_seek_sets_position_ms(fake_qt, qapp) -> None:
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    engine = AudioEngine()
    engine.seek(12.5)
    fake_player.setPosition.assert_called_with(12_500)


def test_engine_seek_is_clamped_to_the_track(fake_qt, qapp) -> None:
    """A seek past the end lands at the end, not beyond it."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    fake_player.duration.return_value = 60_000  # a minute, in milliseconds
    engine = AudioEngine()
    engine.seek(120.0)
    assert fake_player.setPosition.call_count == 1
    position = fake_player.setPosition.call_args[0][0]
    assert 59_000 < position <= 60_000, f"seeked to {position} ms"


def test_engine_seek_before_the_media_is_ready_is_remembered(
    fake_qt, qapp
) -> None:
    """A seek that arrives too early is carried out when it can be."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.LoadingMedia
    )
    engine = AudioEngine()
    engine.seek(30.0)
    assert not fake_player.setPosition.called, "the seek was not remembered"

    # The media arrives.
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.LoadedMedia
    )
    engine._on_media_status(QMediaPlayer.MediaStatus.LoadedMedia)
    fake_player.setPosition.assert_called_with(30_000)


# ---- Seeking a track that is already playing -----------------------------
#
# These are the seeks that the player makes all the time: the user
# dragging the slider of a track that is playing.  The media status
# of such a track is ``BufferedMedia`` - ``LoadedMedia`` is only the
# moment before it - and a seek that was left waiting for a status
# that never comes again is a seek that never happens.


def test_a_seek_of_a_playing_track_is_carried_out_at_once(
    fake_qt, qapp
) -> None:
    """Dragging the slider of a playing track moves the playhead."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    engine = AudioEngine()

    engine.seek(42.0)

    fake_player.setPosition.assert_called_once_with(42_000)


def test_a_seek_of_a_paused_track_is_carried_out_at_once(
    fake_qt, qapp
) -> None:
    """Pausing does not change the media status, so a seek still works."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    engine = AudioEngine()

    engine.seek(7.0)

    fake_player.setPosition.assert_called_once_with(7_000)


def test_a_seek_of_a_playing_track_is_not_left_waiting(
    fake_qt, qapp
) -> None:
    """The seek is done, not remembered for a status that never comes."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    engine = AudioEngine()

    engine.seek(42.0)

    assert engine._seek_pending is None, "the seek was left waiting"


def test_a_seek_before_the_media_is_there_is_remembered(
    fake_qt, qapp
) -> None:
    """A seek of a track that has not arrived yet is remembered."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = QMediaPlayer.MediaStatus.NoMedia
    engine = AudioEngine()

    engine.seek(30.0)

    assert not fake_player.setPosition.called, "the seek was not remembered"
    assert engine._seek_pending == 30.0


def test_a_remembered_seek_is_carried_out_when_the_media_arrives_buffered(
    fake_qt, qapp
) -> None:
    """The media may arrive buffered without passing through loaded.

    A seek left waiting for ``LoadedMedia`` would wait for a status
    that does not come, and would never happen at all.
    """
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = QMediaPlayer.MediaStatus.NoMedia
    engine = AudioEngine()
    engine.seek(30.0)

    # The media arrives, buffered.
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    engine._on_media_status(QMediaPlayer.MediaStatus.BufferedMedia)

    fake_player.setPosition.assert_called_with(30_000)
    assert engine._seek_pending is None


def test_a_play_of_a_playing_track_is_not_left_waiting(
    fake_qt, qapp
) -> None:
    """A play request for a track that is already there is taken at once.

    The same mistake as the seek: asking for ``LoadedMedia`` alone
    would leave the request pending against a track whose status is
    ``BufferedMedia``.
    """
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    fake_player.mediaStatus.return_value = (
        QMediaPlayer.MediaStatus.BufferedMedia
    )
    fake_player.source.return_value = MagicMock(isEmpty=MagicMock(return_value=False))
    engine = AudioEngine()

    engine.play()

    assert engine._play_pending is False, "the play request was left waiting"


def test_engine_volume_setting_survives_a_mute(fake_qt, qapp) -> None:
    """The level to remember is the one the user chose.

    The audio output's own volume is zero while the player is muted,
    so saving that would save silence - and the player would come up
    silent the next time.
    """
    from oldskul.audio.player import AudioEngine

    _player, _audio = fake_qt
    engine = AudioEngine()
    engine.set_volume(60)
    engine.set_muted(True)

    assert engine.volume_setting() == 60
    assert engine.volume() == 0  # what can be heard

    engine.set_muted(False)
    assert engine.volume_setting() == 60


def test_engine_skips_a_missing_file(fake_qt, qapp, tmp_path: Path) -> None:
    """A file that has gone from under the player is skipped."""
    from oldskul.audio.player import AudioEngine, Track

    fake_player, _ = fake_qt
    good = tmp_path / "good.mp3"
    good.write_bytes(b"fake mp3 bytes")
    gone = tmp_path / "gone.mp3"  # never written

    tracks = [
        Track.from_file(good),
        Track.from_file(gone),
        Track.from_file(good),
    ]
    pl = _playlist_with(*tracks)
    pl.set_current(0)

    engine = AudioEngine()
    errors = []
    engine.error_occurred.connect(errors.append)

    resolved = engine.next_track(pl)

    assert resolved is tracks[2], "the missing file was not skipped"
    assert pl.current_index == 2, "the cursor did not follow the engine"
    assert errors, "the failure was not reported"


def test_engine_gives_up_on_a_queue_of_broken_files(
    fake_qt, qapp, tmp_path: Path
) -> None:
    """A queue of nothing but broken files ends, rather than spinning."""
    from oldskul.audio.player import AudioEngine, Track

    fake_player, _ = fake_qt
    tracks = [
        Track.from_file(tmp_path / f"missing-{index}.mp3")
        for index in range(3)
    ]
    pl = _playlist_with(*tracks)

    engine = AudioEngine()
    exhausted: list = []
    engine.playlist_exhausted.connect(lambda: exhausted.append(True))

    assert engine.next_track(pl) is None
    assert exhausted == [True], "the engine did not give up"
    assert fake_player.stop.called


def test_engine_error_moves_on_to_the_next_track(
    fake_qt, qapp, tmp_path: Path
) -> None:
    """A file that cannot be decoded does not stop the queue."""
    from oldskul.audio.player import AudioEngine, QMediaPlayer

    fake_player, _ = fake_qt
    tracks = [_track_for(tmp_path, n) for n in ("a.mp3", "b.mp3")]
    pl = _playlist_with(*tracks)
    pl.set_current(0)

    engine = AudioEngine()
    engine.set_playlist(pl)
    engine.load(tracks[0].path)

    engine._on_error(QMediaPlayer.Error.FormatError, "cannot decode")

    assert pl.current_index == 1, "the queue did not move on"
    assert fake_player.setSource.called


# ---- Playlist navigation ----------------------------------------------


def _track_for(tmp_path: Path, name: str) -> "Track":
    """Create a fake mp3 file and return its Track."""
    from oldskul.audio.player import Track

    p = tmp_path / name
    p.write_bytes(b"fake mp3 bytes - content isn't read here")
    return Track.from_file(p)


def _playlist_with(*tracks) -> "Playlist":
    from oldskul.playlist.model import Playlist

    pl = Playlist()
    pl.extend(tracks)
    return pl


def test_engine_next_track_advances_and_loads(fake_qt, qapp, tmp_path: Path) -> None:
    """next_track(playlist) loads the resolved track and returns it."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    tracks = [_track_for(tmp_path, n) for n in ("a.mp3", "b.mp3", "c.mp3")]
    pl = _playlist_with(*tracks)

    engine = AudioEngine()
    track_seen: list = []
    engine.track_changed.connect(lambda t: track_seen.append(t))

    resolved = engine.next_track(pl)

    assert resolved is tracks[1]
    assert pl.current_index == 1
    assert fake_player.setSource.called
    assert track_seen and track_seen[-1].path == tracks[1].path


def test_engine_next_track_at_end_returns_none_and_emits(
    fake_qt, qapp, tmp_path: Path
) -> None:
    """next_track at the last track stops the engine and emits
    playlist_exhausted."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    tracks = [_track_for(tmp_path, n) for n in ("a.mp3", "b.mp3")]
    pl = _playlist_with(*tracks)
    pl.set_current(1)  # already at the last track

    engine = AudioEngine()
    exhausted: list = []
    engine.playlist_exhausted.connect(lambda: exhausted.append(True))

    resolved = engine.next_track(pl)

    assert resolved is None
    assert pl.current_index == 1  # cursor doesn't advance past the end
    assert fake_player.stop.called
    assert exhausted == [True]


def test_engine_previous_track_rewinds_and_loads(fake_qt, qapp, tmp_path: Path) -> None:
    """previous_track(playlist) loads the prior track and returns it."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    tracks = [_track_for(tmp_path, n) for n in ("a.mp3", "b.mp3", "c.mp3")]
    pl = _playlist_with(*tracks)
    pl.set_current(2)  # currently 'c.mp3'

    engine = AudioEngine()
    track_seen: list = []
    engine.track_changed.connect(lambda t: track_seen.append(t))

    resolved = engine.previous_track(pl)

    assert resolved is tracks[1]
    assert pl.current_index == 1
    assert fake_player.setSource.called
    assert track_seen and track_seen[-1].path == tracks[1].path


def test_engine_previous_track_at_start_returns_none(
    fake_qt, qapp, tmp_path: Path
) -> None:
    """previous_track at index 0 does not load anything."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    tracks = [_track_for(tmp_path, n) for n in ("a.mp3", "b.mp3")]
    pl = _playlist_with(*tracks)

    engine = AudioEngine()
    resolved = engine.previous_track(pl)

    assert resolved is None
    assert pl.current_index == 0
    assert not fake_player.setSource.called


def test_engine_next_track_rejects_non_playlist(fake_qt, qapp) -> None:
    """next_track raises TypeError when given a non-Playlist."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    with pytest.raises(TypeError):
        engine.next_track("not a playlist")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        engine.previous_track(None)  # type: ignore[arg-type]


def test_engine_next_track_empty_playlist_returns_none(fake_qt, qapp) -> None:
    """next_track on an empty playlist returns None without loading."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist

    fake_player, _ = fake_qt
    engine = AudioEngine()
    pl = Playlist()

    assert engine.next_track(pl) is None
    assert engine.previous_track(pl) is None
    assert not fake_player.setSource.called

