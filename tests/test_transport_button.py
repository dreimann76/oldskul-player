"""Tests for TransportButton."""

from __future__ import annotations

from importlib.resources import files

from oldskul.ui.widgets import TransportButton


def _icons_dir():
    """Return the filesystem directory holding the classic SVGs."""
    from pathlib import Path

    return Path(str(files("oldskul.themes.classic")))


def test_transport_button_loads_icon(qapp, classic_theme) -> None:
    """A primary SVG path yields a non-null QIcon."""
    icons = _icons_dir()
    btn = TransportButton(classic_theme, icons / "icon_play.svg")
    assert not btn.icon().isNull()


def test_play_pause_swap(qapp, classic_theme) -> None:
    """setPlaying(True) flips the active icon to the alt path."""
    icons = _icons_dir()
    btn = TransportButton(
        classic_theme,
        icons / "icon_play.svg",
        alt_icon_path=icons / "icon_pause.svg",
    )

    assert btn.is_alt_active() is False
    assert btn.current_icon_path() == icons / "icon_play.svg"

    btn.setPlaying(True)
    assert btn.is_alt_active() is True
    assert btn.current_icon_path() == icons / "icon_pause.svg"

    btn.setPlaying(False)
    assert btn.is_alt_active() is False
    assert btn.current_icon_path() == icons / "icon_play.svg"


def test_mute_swap_uses_alt(qapp, classic_theme) -> None:
    """setMuted(True) flips to the alt icon (speaker -> muted)."""
    icons = _icons_dir()
    btn = TransportButton(
        classic_theme,
        icons / "icon_speaker.svg",
        alt_icon_path=icons / "icon_muted.svg",
    )

    btn.setMuted(False)
    assert btn.current_icon_path() == icons / "icon_speaker.svg"

    btn.setMuted(True)
    assert btn.current_icon_path() == icons / "icon_muted.svg"
