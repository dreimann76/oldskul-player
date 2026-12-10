"""Tests for ThemeManager (asset resolution via importlib.resources)."""

from __future__ import annotations

import pytest

from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.themes import Theme, ThemeError


def test_manager_resolves_classic() -> None:
    """ThemeManager().get('classic') returns a fully-loaded Theme with resolvable assets."""
    tm = ThemeManager()
    theme = tm.get("classic")

    assert isinstance(theme, Theme)
    assert theme.name == "classic"

    # Asset map exposes every key declared in theme.json.
    for key in (
        "background_tile",
        "icon_prev",
        "icon_play",
        "icon_pause",
        "icon_stop",
        "icon_next",
        "icon_speaker",
        "icon_muted",
    ):
        assert hasattr(theme.assets, key), f"theme.assets missing key {key!r}"

    # Asset resolution yields a real file on disk.
    play_path = tm.asset_path(theme, "icon_play")
    assert play_path.exists(), f"asset_path returned a missing path: {play_path}"
    assert play_path.suffix == ".svg"

    bg_path = tm.asset_path(theme, "background_tile")
    assert bg_path.exists()


def test_manager_unknown_theme_raises() -> None:
    """ThemeManager().get('matrix') raises ThemeError."""
    with pytest.raises(ThemeError):
        ThemeManager().get("matrix")


def test_manager_available_lists_classic() -> None:
    """ThemeManager().available() includes 'classic' for Phase 2."""
    names = ThemeManager().available()
    assert "classic" in names
