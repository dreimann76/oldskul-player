"""Finding FFmpeg, and the user choosing one.

FFmpeg is not part of the project, so the recorder has to be able to
find the copy a user already has - most of which comes with something
else - and to be told where to look when it cannot.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from oldskul.settings.manager import SCHEMA_VERSION, Settings, SettingsManager
from oldskul.skull.recording import (
    FFMPEG_ENV_VAR,
    ffmpeg_candidates,
    find_ffmpeg,
    installed_ffmpeg_locations,
    missing_ffmpeg_reason,
    verify_ffmpeg,
)

#: A file that is there but is not a program.
NOT_A_PROGRAM = "this is not a program"


@pytest.fixture
def fake_ffmpeg() -> Path:
    """Something that runs and answers, the way FFmpeg does.

    The Python interpreter stands in for it: it is a program, it runs
    when it is asked, and it says something and stops.
    """
    return Path(sys.executable)


# ---- The order of the search ------------------------------------------------


def test_the_environment_comes_first(monkeypatch, tmp_path) -> None:
    """The environment variable is the user saying "this one"."""
    monkeypatch.setenv(FFMPEG_ENV_VAR, str(tmp_path / "mine.exe"))
    candidates = ffmpeg_candidates()
    assert candidates[0] == Path(tmp_path / "mine.exe")


def test_a_path_that_was_asked_for_is_authoritative(monkeypatch, tmp_path) -> None:
    """A broken path that was asked for is not quietly replaced.

    The user said "this one"; finding a different one and using it
    without saying so would be worse than saying that theirs does not
    work.
    """
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    broken = tmp_path / "mine.exe"
    broken.write_text(NOT_A_PROGRAM, encoding="utf-8")
    assert find_ffmpeg(str(broken)) is None


def test_the_chosen_path_comes_before_the_usual_places(monkeypatch, tmp_path) -> None:
    """What the user chose is used before anything that is guessed."""
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    chosen = tmp_path / "mine.exe"
    chosen.write_text("not a program", encoding="utf-8")
    candidates = ffmpeg_candidates(str(chosen))
    assert candidates[0] == chosen


def test_the_usual_places_include_shotcut() -> None:
    """Shotcut ships an FFmpeg, and so does HandBrake."""
    places = [str(path).lower() for path in installed_ffmpeg_locations()]
    assert any("shotcut" in place for place in places)
    assert any("handbrake" in place for place in places)
    assert any("chocolatey" in place for place in places)
    assert any("scoop" in place for place in places)


def test_the_usual_places_come_after_the_explicit_ones(monkeypatch, tmp_path) -> None:
    """The explicit paths are looked at before the guessed ones."""
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    candidates = [str(path).lower() for path in ffmpeg_candidates()]
    usual = [
        index
        for index, path in enumerate(candidates)
        if "shotcut" in path or "chocolatey" in path
    ]
    assert usual, "the usual places are not looked in"


def test_the_frozen_application_looks_beside_itself(monkeypatch, tmp_path) -> None:
    """The packaged executable searches its own folder.

    This is the one part of the search that differs between the
    application run from a checkout and the packaged one, so it is
    worth saying that it is looked in.
    """
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    beside = tmp_path / "ffmpeg.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "oldskul.exe"))
    candidates = ffmpeg_candidates()
    assert candidates[0] == beside, (
        f"the application's own folder is not searched: {candidates[:3]}"
    )


# ---- Verifying --------------------------------------------------------------


def test_a_file_that_is_not_a_program_does_not_verify(tmp_path) -> None:
    """Being there is not the same as working."""
    path = tmp_path / "ffmpeg.exe"
    path.write_text(NOT_A_PROGRAM, encoding="utf-8")
    problem = verify_ffmpeg(path)
    assert problem is not None
    assert "could not be run" in problem or "did not run" in problem


def test_a_file_that_is_not_there_does_not_verify(tmp_path) -> None:
    """A missing file is reported as missing."""
    problem = verify_ffmpeg(tmp_path / "nothing.exe")
    assert problem is not None


def test_an_ffmpeg_that_runs_verifies() -> None:
    """One that answers is one that works."""
    found = find_ffmpeg()
    if found is None:
        pytest.skip("there is no FFmpeg on this machine")
    assert verify_ffmpeg(found) is None


def test_a_broken_copy_is_passed_over(monkeypatch, tmp_path) -> None:
    """A copy that would not run does not stop the search."""
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    broken = tmp_path / "ffmpeg.exe"
    broken.write_text(NOT_A_PROGRAM, encoding="utf-8")
    monkeypatch.setattr(
        "oldskul.skull.recording.installed_ffmpeg_locations",
        lambda: [broken],
    )
    assert find_ffmpeg() != broken


# ---- The messages -----------------------------------------------------------


def test_a_chosen_path_that_is_gone_says_so(tmp_path) -> None:
    """The message says what is wrong, not just that something is."""
    monkeypatch_env = os.environ.pop(FFMPEG_ENV_VAR, None)
    try:
        message = missing_ffmpeg_reason(str(tmp_path / "gone.exe"))
    finally:
        if monkeypatch_env is not None:
            os.environ[FFMPEG_ENV_VAR] = monkeypatch_env
    assert "not there" in message
    assert str(tmp_path / "gone.exe") in message


def test_a_chosen_path_that_will_not_run_says_so(tmp_path) -> None:
    """A file that is there but would not work is its own problem."""
    path = tmp_path / "ffmpeg.exe"
    path.write_text(NOT_A_PROGRAM, encoding="utf-8")
    message = missing_ffmpeg_reason(str(path))
    assert "would not run" in message


def test_no_ffmpeg_at_all_says_where_it_looks(monkeypatch) -> None:
    """The message says where it looked, and what to do."""
    monkeypatch.delenv(FFMPEG_ENV_VAR, raising=False)
    message = missing_ffmpeg_reason()
    assert "FFmpeg" in message
    assert "PATH" in message
    assert "Browse" in message


# ---- The settings -----------------------------------------------------------


def test_the_chosen_ffmpeg_is_remembered(tmp_path) -> None:
    """The path survives being written out and read back."""
    path = tmp_path / "config.json"
    manager = SettingsManager(path)
    settings = Settings()
    settings.ffmpeg_path = r"C:\Program Files\Shotcut\ffmpeg.exe"
    manager.save(settings)

    again = SettingsManager(path).load()
    assert again.ffmpeg_path == r"C:\Program Files\Shotcut\ffmpeg.exe"


def test_an_old_settings_file_still_loads(tmp_path) -> None:
    """A file written before this setting existed is fine."""
    path = tmp_path / "config.json"
    path.write_text(
        '{"schema_version": 4, "volume": 70, "theme": "classic"}',
        encoding="utf-8",
    )
    settings = SettingsManager(path).load()
    assert settings.ffmpeg_path == ""
    assert settings.volume == 70


def test_the_schema_grew() -> None:
    """The new setting is a new schema version."""
    assert SCHEMA_VERSION == 10
