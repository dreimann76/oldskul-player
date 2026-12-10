"""Tests for ``oldskul.settings.manager``.

No Qt required; these tests exercise the file-based config layer
directly using a temp directory.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oldskul.settings.manager import SCHEMA_VERSION, Settings, SettingsManager
from oldskul.settings.playlist_io import (
    deserialize_playlist,
    load_playlist_into,
    serialize_playlist,
)


def test_defaults_when_file_missing(tmp_path: Path) -> None:
    mgr = SettingsManager(config_path=tmp_path / "config.json")
    s = mgr.load()
    assert s.schema_version == SCHEMA_VERSION
    assert s.volume == 80
    assert s.muted is False
    assert s.theme == "classic"
    assert s.window_geometry_b64 == ""
    # Phase 4 defaults:
    assert s.playlist_paths == []
    assert s.loop_mode == "off"
    assert s.shuffle is False


def test_malformed_values_are_read_as_their_defaults(tmp_path: Path) -> None:
    """A settings file that has been edited by hand must not break the app.

    The values are read back as the types the app expects; anything
    that is not readable is replaced by the default rather than being
    allowed to fail later - a volume of "loud" would otherwise take
    the player down on the way in.
    """
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "volume": "loud",
                "muted": "yes",
                "theme": "",
                "loop_mode": "sideways",
                "presentation": "spreadsheet",
                "framing": "portrait",
                "shuffle": 1,
                "skull_scale": "big",
                "playlist_paths": "not a list",
                "skull_relic_options": "not a table",
                "window_geometry_b64": 42,
            }
        ),
        encoding="utf-8",
    )

    settings = SettingsManager(config_path=path).load()

    assert settings.volume == 80
    assert settings.muted is True
    assert settings.theme == "classic"
    assert settings.loop_mode == "off"
    assert settings.presentation == "classic"
    assert settings.framing == "cinematic"
    assert settings.shuffle is True
    assert settings.skull_scale == 1.0
    assert settings.playlist_paths == []
    assert settings.skull_relic_options == {}
    assert settings.window_geometry_b64 == ""


def test_out_of_range_values_are_clamped(tmp_path: Path) -> None:
    """A volume of 500 is a volume of 100, not a crash."""
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "volume": 500}),
        encoding="utf-8",
    )

    assert SettingsManager(config_path=path).load().volume == 100


def test_a_schema_7_file_still_loads(tmp_path: Path) -> None:
    """The settings this increment ships with are the ones that are out there."""
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 7,
                "volume": 33,
                "muted": True,
                "theme": "neon",
                "playlist_paths": ["C:/Music/a.mp3"],
                "loop_mode": "one",
                "shuffle": True,
                "presentation": "skull",
                "skull_relic_options": {"hooding": 0.5},
            }
        ),
        encoding="utf-8",
    )

    settings = SettingsManager(config_path=path).load()

    assert settings.schema_version == SCHEMA_VERSION
    assert settings.volume == 33
    assert settings.muted is True
    assert settings.theme == "neon"
    assert settings.playlist_paths == ["C:/Music/a.mp3"]
    assert settings.loop_mode == "one"
    assert settings.shuffle is True
    assert settings.presentation == "skull"
    assert settings.skull_relic_options == {"hooding": 0.5}


def test_the_log_lives_beside_the_settings(tmp_path: Path) -> None:
    """The log is in the same folder, where it can be found."""
    mgr = SettingsManager(config_path=tmp_path / "config.json")
    assert mgr.log_path == tmp_path / "oldskul.log"


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    mgr = SettingsManager(config_path=path)
    s = Settings(
        volume=42,
        muted=True,
        last_directory="C:/Music",
        window_geometry_b64="YWJjZA==",
        theme="neon",
        playlist_paths=["C:/Music/a.mp3", "C:/Music/b.mp3"],
        loop_mode="all",
        shuffle=True,
    )
    mgr.save(s)

    # Reload with a fresh manager
    mgr2 = SettingsManager(config_path=path)
    s2 = mgr2.load()
    assert s2.volume == 42
    assert s2.muted is True
    assert s2.last_directory == "C:/Music"
    assert s2.window_geometry_b64 == "YWJjZA=="
    assert s2.theme == "neon"
    assert s2.playlist_paths == ["C:/Music/a.mp3", "C:/Music/b.mp3"]
    assert s2.loop_mode == "all"
    assert s2.shuffle is True


def test_save_creates_parent_dir(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "deeper" / "config.json"
    mgr = SettingsManager(config_path=path)
    mgr.save()
    assert path.is_file()


def test_corrupt_json_recovers(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{not valid json", encoding="utf-8")
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    # Defaults
    assert s.volume == 80
    # Backup written
    assert (tmp_path / "config.json.bak").is_file()


def test_future_schema_recovers(tmp_path: Path) -> None:
    """A file with schema_version > current is backed up and defaulted."""
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"schema_version": SCHEMA_VERSION + 100, "volume": 50}),
        encoding="utf-8",
    )
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    assert s.volume == 80  # Defaults
    assert (tmp_path / "config.json.bak").is_file()


def test_v1_data_migrates_to_v2(tmp_path: Path) -> None:
    """An older v1 file is migrated in memory and loaded without loss."""
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({
            "schema_version": 1,
            "volume": 73,
            "muted": True,
            "last_directory": "C:/Music",
            "window_geometry_b64": "YWJjZA==",
            "theme": "neon",
        }),
        encoding="utf-8",
    )
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    # Original v1 data preserved:
    assert s.volume == 73
    assert s.muted is True
    assert s.last_directory == "C:/Music"
    assert s.window_geometry_b64 == "YWJjZA=="
    assert s.theme == "neon"
    # New v2 fields get defaults:
    assert s.playlist_paths == []
    assert s.loop_mode == "off"
    assert s.shuffle is False
    # No .bak was written (migration succeeded).
    assert not (tmp_path / "config.json.bak").exists()


def test_non_dict_root_recovers(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    assert s.volume == 80


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({
            "schema_version": SCHEMA_VERSION,
            "volume": 33,
            "future_field_we_dont_know": "ignore me",
        }),
        encoding="utf-8",
    )
    mgr = SettingsManager(config_path=path)
    s = mgr.load()
    assert s.volume == 33
    assert not hasattr(s, "future_field_we_dont_know")


def test_atomic_save_no_partial_writes(tmp_path: Path) -> None:
    """A .tmp file should not be left behind after a successful save."""
    path = tmp_path / "config.json"
    mgr = SettingsManager(config_path=path)
    mgr.save()
    assert path.is_file()
    assert not (tmp_path / "config.json.tmp").exists()


def test_save_failure_does_not_raise(tmp_path: Path) -> None:
    """If we can't create the dir, save should log and return, not crash."""
    # Use an obviously bad path (NUL on Windows is rejected; on Linux too).
    bad = tmp_path / "\x00bad" / "config.json"
    mgr = SettingsManager(config_path=bad)
    mgr.save()  # must not raise


# ---- Phase 4: playlist IO helpers -------------------------------------


def test_serialize_playlist_returns_paths(tmp_path: Path) -> None:
    """serialize_playlist yields absolute paths in order."""
    from oldskul.audio.player import Track
    from oldskul.playlist.model import Playlist

    pl = Playlist()
    pl.extend([
        Track(path=tmp_path / "a.mp3", title="a", artist="", album="",
              duration=1.0, bitrate=0),
        Track(path=tmp_path / "b.mp3", title="b", artist="", album="",
              duration=1.0, bitrate=0),
    ])
    out = serialize_playlist(pl)
    assert out == [str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3")]


def test_deserialize_playlist_skips_missing(tmp_path: Path) -> None:
    """deserialize_playlist drops paths that don't exist."""
    real = tmp_path / "real.mp3"
    real.write_bytes(b"x")
    paths = [str(real), str(tmp_path / "does_not_exist.mp3")]
    tracks = deserialize_playlist(paths)
    assert len(tracks) == 1
    assert tracks[0].path == real


def test_load_playlist_into_resets_and_populates(tmp_path: Path) -> None:
    """load_playlist_into replaces the playlist contents."""
    from oldskul.audio.player import Track
    from oldskul.playlist.model import Playlist

    real_a = tmp_path / "a.mp3"
    real_b = tmp_path / "b.mp3"
    real_a.write_bytes(b"a")
    real_b.write_bytes(b"b")

    pl = Playlist()
    pl.append(Track(path=tmp_path / "old.mp3", title="old", artist="",
                    album="", duration=1.0, bitrate=0))

    count = load_playlist_into(pl, [str(real_a), str(real_b)])
    assert count == 2
    assert len(pl) == 2
    assert pl.tracks[0].path == real_a
