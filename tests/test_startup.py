"""Tests for the player's start-up, its log and its clean-up.

These are the things that have to be true before the player is any
use: it must start whatever the settings file says, it must leave a
record of what went wrong, and it must not leave the old window
running behind it.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest


# ---- the theme -----------------------------------------------------------


def test_a_missing_theme_falls_back_to_the_classic_one() -> None:
    """A skin that has been deleted must not stop the player.

    The settings can name a theme that is not installed any more - the
    folder may have been removed, or the file edited by hand. The
    player falls back to the classic theme and says so.
    """
    from oldskul.app import resolve_theme
    from oldskul.settings.manager import Settings
    from oldskul.ui.theme_manager import ThemeManager

    settings = Settings(theme="a-theme-that-was-deleted")
    theme = resolve_theme(settings, ThemeManager())

    assert theme.name == "classic"
    assert settings.theme == "classic", "the fallback was not remembered"


def test_a_valid_theme_is_used_as_it_is() -> None:
    """The normal case: the theme that is configured is the one used."""
    from oldskul.app import resolve_theme
    from oldskul.settings.manager import Settings
    from oldskul.ui.theme_manager import ThemeManager

    settings = Settings(theme="neon")
    theme = resolve_theme(settings, ThemeManager())

    assert theme.name == "neon"
    assert settings.theme == "neon"


# ---- the log -------------------------------------------------------------


def test_the_log_is_written_to_its_file(tmp_path: Path) -> None:
    """The log is a file, and it is where the settings are."""
    from oldskul.diagnostics import configure_logging

    path = tmp_path / "oldskul.log"
    written = configure_logging(path)

    assert written == path
    logging.getLogger("oldskul.test").warning("a line for the log")
    for handler in list(logging.getLogger().handlers):
        handler.flush()
        if getattr(handler, "baseFilename", None) == str(path):
            logging.getLogger().removeHandler(handler)
            handler.close()

    assert path.is_file()
    assert "a line for the log" in path.read_text(encoding="utf-8")


def test_the_log_is_bounded(tmp_path: Path) -> None:
    """The log cannot grow without end."""
    from oldskul.diagnostics import (
        LOG_BACKUP_COUNT,
        LOG_MAX_BYTES,
        configure_logging,
    )

    path = tmp_path / "oldskul.log"
    configure_logging(path)

    logger = logging.getLogger("oldskul.test")
    for index in range(5000):
        logger.warning("a line for the log %d %s", index, "x" * 200)
    for handler in list(logging.getLogger().handlers):
        handler.flush()
        if getattr(handler, "baseFilename", None) == str(path):
            logging.getLogger().removeHandler(handler)
            handler.close()

    files = sorted(tmp_path.glob("oldskul.log*"))
    assert len(files) <= LOG_BACKUP_COUNT + 1, f"the log kept {len(files)} files"
    assert path.stat().st_size <= LOG_MAX_BYTES


def test_an_unhandled_exception_is_written_down(tmp_path: Path) -> None:
    """A traceback must not be lost in a program with no console."""
    from oldskul.diagnostics import configure_logging, install_excepthook

    path = tmp_path / "oldskul.log"
    configure_logging(path)

    # The hook that was already installed belongs to the test runner,
    # and it is not what is being tested here.
    previous = sys.excepthook
    sys.excepthook = lambda *args: None
    try:
        install_excepthook()
        try:
            raise ValueError("something nobody caught")
        except ValueError:
            sys.excepthook(*sys.exc_info())
    finally:
        sys.excepthook = previous

    for handler in list(logging.getLogger().handlers):
        handler.flush()
        if getattr(handler, "baseFilename", None) == str(path):
            logging.getLogger().removeHandler(handler)
            handler.close()

    text = path.read_text(encoding="utf-8")
    assert "something nobody caught" in text
    assert "Unhandled exception" in text


# ---- the presentation swap ----------------------------------------------


def test_the_old_window_is_deleted_when_the_presentation_changes(
    qapp, classic_theme
) -> None:
    """Closing a window only hides it, so the old one is deleted.

    A window that is merely closed keeps its timers - the analyser's
    33 ms tick and the skull's own - and stays connected to the
    engine. Deleting it stops all of that.
    """
    import shiboken6
    from PySide6.QtCore import QEvent

    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.settings.manager import Settings

    engine = AudioEngine()
    playlist = Playlist()
    settings = Settings()
    host = PresentationHost(engine, playlist, classic_theme, settings)

    host.show_classic()
    first = host.window
    assert first is not None

    host.show_classic()
    # A deferred delete is carried out when the event loop goes idle.
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    assert not shiboken6.isValid(first), "the old window was not deleted"
