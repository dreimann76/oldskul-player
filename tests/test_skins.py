"""Tests for the Phase 7 skin architecture.

Covers the extended theme schema: defaults, validation, backward
compatibility with the original four-section format, theme discovery,
and the widgets' responsiveness to a skin.
"""

from __future__ import annotations

import json
from importlib.resources import files

import pytest

from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.themes import Theme, ThemeError
from oldskul.ui.widgets import LcdDisplay, SpectrumVisualizer, TransportButton


def _legacy_dict() -> dict:
    """A theme in the ORIGINAL format: no ``widgets`` section."""
    return {
        "name": "legacy",
        "display_name": "Legacy Theme",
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


# ---- Backward compatibility ------------------------------------------------


def test_legacy_theme_without_widgets_section_loads() -> None:
    """A theme written before Phase 7 still parses."""
    theme = Theme.from_dict(_legacy_dict())
    assert theme.name == "legacy"
    assert theme.widgets.transport.width == 44


def test_legacy_defaults_reproduce_the_original_appearance() -> None:
    """Without a widgets section the defaults match the old hard-coded look."""
    theme = Theme.from_dict(_legacy_dict())
    c = theme.colors

    # The LCD bezel came from the lcd_inset_* colours.
    stops = theme.widgets.lcd.bezel.gradient
    assert [(s.position, s.color) for s in stops] == [
        (0.0, c.lcd_inset_top),
        (1.0, c.lcd_inset_bottom),
    ]
    assert theme.widgets.lcd.well_color == c.lcd_bg
    assert theme.widgets.lcd.scanline_color == c.scanline
    assert theme.widgets.lcd.scanlines is True
    assert theme.widgets.lcd.scanline_alpha == pytest.approx(0.06)

    # Transport geometry was 44x36 with a 28px icon.
    assert theme.widgets.transport.width == 44
    assert theme.widgets.transport.height == 36
    assert theme.widgets.transport.icon_size == 28

    # The visualiser's background was the hard-coded #0a0a0a.
    assert theme.widgets.spectrum.background == "#0a0a0a"
    assert theme.widgets.spectrum.peak_indicator is False


def test_shipped_classic_theme_has_no_widgets_section() -> None:
    """The classic theme.json is untouched by Phase 7 - proof it still works."""
    pkg = files("oldskul.themes.classic")
    data = json.loads((pkg / "theme.json").read_text(encoding="utf-8"))
    assert "widgets" not in data

    theme = Theme.from_dict(data)
    assert theme.widgets.transport.width == 44
    assert theme.widgets.spectrum.background == "#0a0a0a"


def test_partial_widgets_section_uses_defaults_for_the_rest() -> None:
    """Specifying one widget does not reset the others to their base values."""
    data = _legacy_dict()
    data["widgets"] = {"transport": {"width": 60, "height": 50, "icon_size": 40}}
    theme = Theme.from_dict(data)

    assert theme.widgets.transport.width == 60
    assert theme.widgets.transport.height == 50
    # Everything else falls back to the legacy derivation.
    assert theme.widgets.spectrum.background == "#0a0a0a"
    assert theme.widgets.lcd.well_color == theme.colors.lcd_bg


# ---- Validation ------------------------------------------------------------


def test_invalid_gradient_position_raises() -> None:
    data = _legacy_dict()
    data["widgets"] = {
        "spectrum": {"gradient": [{"position": 5.0, "color": "#fff"}]}
    }
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_gradient_stop_without_color_raises() -> None:
    data = _legacy_dict()
    data["widgets"] = {"spectrum": {"gradient": [{"position": 0.5}]}}
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_non_numeric_widget_value_raises() -> None:
    data = _legacy_dict()
    data["widgets"] = {"transport": {"width": "wide"}}
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_non_boolean_widget_value_raises() -> None:
    data = _legacy_dict()
    data["widgets"] = {"spectrum": {"peak_indicator": "yes"}}
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_widgets_section_must_be_an_object() -> None:
    data = _legacy_dict()
    data["widgets"] = ["not", "an", "object"]
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_out_of_range_value_raises() -> None:
    data = _legacy_dict()
    data["widgets"] = {"transport": {"width": 4}}
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


# ---- Assets ----------------------------------------------------------------


def test_extra_assets_are_kept_and_resolvable() -> None:
    """A skin may declare assets the core has never heard of."""
    data = _legacy_dict()
    data["assets"]["icon_play_hover"] = "icon_play_hover.svg"
    data["assets"]["slider_handle"] = "slider_handle.svg"
    theme = Theme.from_dict(data)

    assert theme.assets.get("icon_play_hover") == "icon_play_hover.svg"
    assert theme.assets.has("slider_handle") is True
    assert theme.assets.has("icon_nothing") is False
    assert theme.assets.get("icon_nothing") is None


def test_required_assets_are_still_required() -> None:
    data = _legacy_dict()
    del data["assets"]["icon_stop"]
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


# ---- Discovery -------------------------------------------------------------


def test_discovery_finds_the_shipped_skins() -> None:
    """Themes are discovered from the package, not hard-coded."""
    names = ThemeManager().available()
    assert "classic" in names
    assert "neon" in names


def test_neon_skin_loads_with_its_new_features() -> None:
    theme = ThemeManager().get("neon")
    assert theme.name == "neon"
    assert theme.widgets.transport.width == 52
    assert theme.widgets.slider.handle_asset == "slider_handle"
    assert theme.widgets.spectrum.peak_indicator is True
    assert len(theme.widgets.spectrum.bar_gradient) == 2


def test_state_icon_paths_resolve_per_state_artwork() -> None:
    tm = ThemeManager()
    theme = tm.get("neon")
    states = tm.state_icon_paths(theme, "icon_play")
    assert "hover" in states
    assert "pressed" in states
    assert states["hover"].exists()


def test_state_icon_paths_empty_when_the_skin_has_none() -> None:
    """The classic skin ships no per-state artwork."""
    tm = ThemeManager()
    theme = tm.get("classic")
    assert tm.state_icon_paths(theme, "icon_play") == {}


def test_manager_qss_adds_slider_asset_rules() -> None:
    """Asset-dependent stylesheet rules only appear when a skin asks."""
    tm = ThemeManager()
    neon = tm.qss(tm.get("neon"))
    assert "slider_handle.svg" in neon
    assert "background-image" in neon

    classic = tm.qss(tm.get("classic"))
    assert "background-image" not in classic


def test_unknown_asset_key_raises() -> None:
    tm = ThemeManager()
    theme = tm.get("classic")
    with pytest.raises(ThemeError):
        tm.asset_path(theme, "icon_not_a_thing")


# ---- Widgets respond to a skin ---------------------------------------------


def test_lcd_display_uses_the_theme_bezel(qapp) -> None:
    theme = ThemeManager().get("neon")
    display = LcdDisplay(theme)
    stops = display.panel_style().gradient
    assert [(s.position, s.color) for s in stops] == [
        (0.0, "#141430"),
        (0.5, "#0d0d1c"),
        (1.0, "#1c1c38"),
    ]


def test_lcd_display_follows_a_theme_change(qapp) -> None:
    """A live theme swap restyles the custom-painted LCD."""
    tm = ThemeManager()
    display = LcdDisplay(tm.get("classic"))
    assert display.theme().name == "classic"

    display.set_theme(tm.get("neon"))
    assert display.theme().name == "neon"
    assert display.panel_style().gradient[0].color == "#141430"


def test_visualiser_background_comes_from_the_theme(qapp) -> None:
    """The visualiser's background is theme-driven, not hard-coded."""
    theme = ThemeManager().get("neon")
    viz = SpectrumVisualizer(theme)
    assert viz.panel_style().background == "#04040c"

    classic = SpectrumVisualizer(ThemeManager().get("classic"))
    assert classic.panel_style().background == "#0a0a0a"


def test_visualiser_follows_a_theme_change(qapp) -> None:
    tm = ThemeManager()
    viz = SpectrumVisualizer(tm.get("classic"))
    viz.set_theme(tm.get("neon"))
    assert viz.theme().name == "neon"
    assert viz.panel_style().background == "#04040c"


def test_visualiser_tracks_peaks_when_enabled(qapp) -> None:
    """The peak indicator keeps a decaying marker above the bar."""
    tm = ThemeManager()
    viz = SpectrumVisualizer(tm.get("neon"))
    viz.set_bins([1.0] + [0.0] * 31)
    assert viz.peaks()[0] == pytest.approx(1.0)
    assert viz.peaks()[1] == pytest.approx(0.0)


def test_transport_button_uses_the_theme_geometry(qapp) -> None:
    theme = ThemeManager().get("neon")
    btn = TransportButton(theme, theme.assets.get("icon_play"))
    assert btn.width() == 52
    assert btn.height() == 44
    assert btn.iconSize().width() == 34


def test_transport_button_geometry_follows_a_theme_change(qapp) -> None:
    tm = ThemeManager()
    btn = TransportButton(tm.get("classic"), "icon_play.svg")
    assert btn.width() == 44

    btn.set_theme(tm.get("neon"))
    assert btn.width() == 52


def test_transport_button_uses_disabled_state_artwork(qapp) -> None:
    """A skin's per-state icon is used when the button is disabled."""
    tm = ThemeManager()
    theme = tm.get("neon")
    normal = tm.asset_path(theme, "icon_play")
    states = tm.state_icon_paths(theme, "icon_play")

    btn = TransportButton(
        theme, normal, state_icons=states
    )
    assert btn.current_icon_path() == normal

    btn.setEnabled(False)
    assert btn.current_icon_path() == states.get("disabled", normal) or (
        "disabled" not in states and btn.current_icon_path() == normal
    )


def test_transport_button_alt_artwork_is_independent(qapp) -> None:
    """The alt (play/pause) icon has its own per-state artwork."""
    tm = ThemeManager()
    theme = tm.get("neon")
    normal = tm.asset_path(theme, "icon_play")
    alt = tm.asset_path(theme, "icon_pause")

    btn = TransportButton(
        theme,
        normal,
        alt_icon_path=alt,
        state_icons=tm.state_icon_paths(theme, "icon_play"),
        alt_state_icons=tm.state_icon_paths(theme, "icon_pause"),
    )
    btn.setPlaying(True)
    assert btn.current_icon_path() == alt


# ---- Live switching --------------------------------------------------------


def test_main_window_applies_a_new_theme_to_custom_widgets(
    qapp, fake_qt, classic_theme
) -> None:
    """Switching themes at runtime reaches every custom-painted widget."""
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.main_window import MainWindow

    engine = AudioEngine()
    window = MainWindow(engine, theme=classic_theme)
    assert window.analyzer() is not None

    window._on_theme_changed("neon")

    assert window._theme.name == "neon"
    # The LCD, visualiser and buttons all moved with it.
    assert window._lcd_display.theme().name == "neon"
    assert window._spectrum_visualizer.theme().name == "neon"
    assert window._play_btn.width() == 52
    # The stylesheet mentions the skin's asset.
    assert "slider_handle.svg" in window.styleSheet()
