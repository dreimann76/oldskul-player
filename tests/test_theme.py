"""Tests for the Theme data layer."""

from __future__ import annotations

import json

import pytest

from oldskul.ui.themes import Theme, ThemeError, required_selectors


def _full_dict() -> dict:
    """A complete, valid theme dict for tests that don't depend on the shipped JSON."""
    return {
        "name": "test",
        "display_name": "Test Theme",
        "colors": {
            "window_bg": "#1e1e1e",
            "panel_bg": "#222222",
            "text_primary": "#e0e0e0",
            "text_secondary": "#a0a0a0",
            "accent": "#ffb000",
            "button_bg": "#2a2a2a",
            "button_hover_bg": "#353535",
            "button_pressed_bg": "#1a1a1a",
            "button_disabled_fg": "#555555",
            "button_disabled_bg": "#222222",
            "border": "#3a3a3a",
            "menu_bg": "#181818",
            "status_bg": "#181818",
            "lcd_bg": "#0a0a0a",
            "lcd_fg": "#ffb000",
            "lcd_inset_top": "#000000",
            "lcd_inset_bottom": "#2a2a2a",
            "scanline": "#000000",
        },
        "fonts": {
            "ui_family": "Segoe UI, Inter, sans-serif",
            "ui_size": 9,
            "mono_family": "Consolas, Courier New, monospace",
            "title_size": 14,
            "time_size": 10,
            "meta_size": 10,
        },
        "assets": {
            "background_tile": "background.svg",
            "icon_prev": "icon_prev.svg",
            "icon_play": "icon_play.svg",
            "icon_pause": "icon_pause.svg",
            "icon_stop": "icon_stop.svg",
            "icon_next": "icon_next.svg",
            "icon_speaker": "icon_speaker.svg",
            "icon_muted": "icon_muted.svg",
        },
    }


def test_load_classic_theme_from_json() -> None:
    """The shipped classic theme.json parses into a complete Theme."""
    from importlib.resources import files

    pkg = files("oldskul.themes.classic")
    text = (pkg / "theme.json").read_text(encoding="utf-8")
    theme = Theme.from_dict(json.loads(text))

    assert theme.name == "classic"
    assert theme.display_name == "OldSkul Classic"
    assert theme.colors.accent == "#ffb000"
    assert theme.colors.window_bg == "#1e1e1e"
    assert theme.colors.lcd_bg == "#0a0a0a"
    assert theme.fonts.ui_size == 9
    assert theme.assets.icon_play == "icon_play.svg"


def test_theme_qss_contains_color_values() -> None:
    """qss() output interpolates theme colors verbatim."""
    theme = Theme.from_dict(_full_dict())
    qss = theme.qss()
    assert "#ffb000" in qss
    assert "#1e1e1e" in qss
    assert "#e0e0e0" in qss


def test_theme_qss_includes_all_required_selectors() -> None:
    """qss() output covers every required Qt selector."""
    theme = Theme.from_dict(_full_dict())
    qss = theme.qss()
    for sel in required_selectors():
        assert sel in qss, f"qss() missing required selector: {sel}"


def test_theme_missing_key_raises() -> None:
    """Theme.from_dict raises ThemeError when a required field is absent."""
    data = _full_dict()
    del data["fonts"]
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_theme_invalid_color_field_raises() -> None:
    """Theme.from_dict raises ThemeError on a malformed nested structure."""
    data = _full_dict()
    data["colors"] = {"accent": "#ffb000"}  # missing every other color
    with pytest.raises(ThemeError):
        Theme.from_dict(data)
