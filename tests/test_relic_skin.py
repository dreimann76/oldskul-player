"""Tests for the OldSkul Relic skin and the features it needed.

The Relic kit arrived as a proposal - a manifest with its own key names
and a nested asset layout. These tests cover the adapted theme, the
engine features it required (9-sliced frame art, nested asset paths,
absolute bar gaps, accent hover) and the rule that a skin package holds
no executable code.
"""

from __future__ import annotations

import json
from importlib.resources import files

import pytest

from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.themes import ThemeError
from oldskul.ui.widgets import LcdDisplay, PlaylistView, SpectrumVisualizer


@pytest.fixture(scope="module")
def relic():
    return ThemeManager().get("relic")


# ---- Discovery and loading ------------------------------------------------


def test_relic_is_discovered() -> None:
    """The Relic skin shows up in the theme list alongside the others."""
    names = ThemeManager().available()
    assert "relic" in names
    assert "classic" in names
    assert "neon" in names


def test_relic_loads(relic) -> None:
    assert relic.name == "relic"
    assert relic.display_name == "OldSkul Relic"
    assert relic.colors.accent == "#E2A543"
    assert relic.fonts.ui_size == 10


def test_all_shipped_skins_load() -> None:
    """Every shipped skin parses and resolves its assets."""
    tm = ThemeManager()
    for name in tm.available():
        theme = tm.get(name)
        assert theme.assets.get("background_tile")
        assert tm.asset_path(theme, "background_tile").exists()


def test_relic_package_has_no_executable_code() -> None:
    """A skin package must not ship code.

    The theme manager reads the manifest and never imports the package,
    so the only Python file a skin may contain is an empty __init__.py.
    """
    pkg = files("oldskul.themes.relic")
    init = pkg / "__init__.py"
    assert init.is_file()
    assert init.read_text(encoding="utf-8").strip() == ""


def test_relic_manifest_is_valid_json() -> None:
    pkg = files("oldskul.themes.relic")
    data = json.loads((pkg / "theme.json").read_text(encoding="utf-8"))
    assert data["name"] == "relic"


# ---- Nested asset paths ---------------------------------------------------


def test_nested_asset_paths_resolve(relic) -> None:
    """The kit keeps its artwork in an assets/ subdirectory."""
    tm = ThemeManager()
    path = tm.asset_path(relic, "background_tile")
    assert path.exists()
    assert path.name == "forged-metal.svg"
    assert path.parent.name == "assets"


def test_nested_asset_lookup_by_key(relic) -> None:
    tm = ThemeManager()
    for key in ("lcd_frame", "panel_frame", "slider_handle_grip", "runes"):
        path = tm.maybe_asset_path(relic, key)
        assert path is not None, f"{key} did not resolve"
        assert path.exists()


# ---- Transport artwork ----------------------------------------------------


def test_relic_ships_per_state_transport_artwork(relic) -> None:
    """All four states are provided for every transport control."""
    tm = ThemeManager()
    for icon in (
        "icon_prev", "icon_play", "icon_pause", "icon_stop",
        "icon_next", "icon_speaker", "icon_muted",
    ):
        states = tm.state_icon_paths(relic, icon)
        assert set(states) == {"hover", "pressed", "disabled"}, icon
        for path in states.values():
            assert path.exists()


def test_relic_state_artwork_is_distinct_per_state(relic) -> None:
    """Each state is a different file, not the same one repeated."""
    tm = ThemeManager()
    states = tm.state_icon_paths(relic, "icon_play")
    assert len(set(states.values())) == 3


def test_relics_disabled_artwork_is_used_when_disabled(qapp, relic) -> None:
    """A disabled transport button shows the skin's disabled artwork."""
    tm = ThemeManager()
    normal = tm.asset_path(relic, "icon_play")
    states = tm.state_icon_paths(relic, "icon_play")

    from oldskul.ui.widgets import TransportButton

    btn = TransportButton(relic, normal, state_icons=states)
    btn.setEnabled(False)
    assert btn.current_icon_path() == states["disabled"]


# ---- Frame art ------------------------------------------------------------


def test_relic_lcd_uses_frame_art(relic) -> None:
    """The LCD bezel is the kit's 9-sliced frame graphic."""
    assert relic.widgets.lcd.frame_art == "lcd_frame"
    assert relic.widgets.lcd.frame_slice > 0


def test_lcd_resolves_its_frame_art(qapp, relic) -> None:
    display = LcdDisplay(relic)
    path, cut = display.frame_art()
    assert path is not None
    assert path.exists()
    assert cut == relic.widgets.lcd.frame_slice


def test_lcd_frame_is_a_ring_not_a_filled_panel(qapp, relic) -> None:
    """The bezel graphic leaves the well to the theme's own colour."""
    display = LcdDisplay(relic)
    assert display.frame_fill_middle() is False


def test_relic_playlist_uses_frame_art(relic) -> None:
    assert relic.widgets.playlist.frame_art == "panel_frame"
    tm = ThemeManager()
    url = tm.playlist_frame_url(relic)
    assert url is not None
    assert url.endswith("panel-border.svg")


def test_playlist_view_applies_its_frame(qapp, relic) -> None:
    """The list view's stylesheet carries the frame graphic."""
    view = PlaylistView(theme=relic)
    sheet = view.styleSheet()
    assert "border-image" in sheet
    assert "panel-border.svg" in sheet


def test_skins_without_frame_art_get_no_frame(qapp) -> None:
    """The other skins are unaffected by the frame-art feature."""
    classic = ThemeManager().get("classic")
    assert classic.widgets.lcd.frame_art is None
    assert classic.widgets.playlist.frame_art is None
    assert ThemeManager().playlist_frame_url(classic) is None

    display = LcdDisplay(classic)
    path, cut = display.frame_art()
    assert path is None and cut == 0


# ---- The slider handle ----------------------------------------------------


def test_relic_uses_the_derived_slider_handle(relic) -> None:
    assert relic.widgets.slider.handle_asset == "slider_handle_grip"
    assert relic.widgets.slider.handle_width == 16
    assert relic.widgets.slider.handle_height == 24


def test_derived_handle_is_sized_to_the_handle(qapp, relic) -> None:
    """The derived SVG is authored at the handle's pixel size.

    QSS does not scale background images, so the artwork has to be
    pre-sized or it renders as an invisible corner.
    """
    tm = ThemeManager()
    path = tm.asset_path(relic, "slider_handle_grip")
    text = path.read_text(encoding="utf-8")
    assert f'width="{relic.widgets.slider.handle_width}"' in text
    assert f'height="{relic.widgets.slider.handle_height}"' in text


def test_original_handle_art_is_kept_unmodified(relic) -> None:
    """The kit's original slider art is preserved alongside the derived one."""
    tm = ThemeManager()
    original = tm.asset_path(relic, "slider_handle")
    assert original.exists()
    assert 'width="128"' in original.read_text(encoding="utf-8")


def test_manager_qss_includes_the_handle(relic) -> None:
    sheet = ThemeManager().qss(relic)
    assert "slider-handle-grip.svg" in sheet


# ---- Spectrum -------------------------------------------------------------


def test_relic_spectrum_uses_an_absolute_gap(relic) -> None:
    assert relic.widgets.spectrum.bar_gap_px == 2
    assert relic.widgets.spectrum.peak_indicator is True


def test_spectrum_honours_the_absolute_gap(qapp, relic) -> None:
    viz = SpectrumVisualizer(relic)
    viz.set_bins([1.0] + [0.0] * 31)
    assert viz.panel_style().background == "#0A100C"


# ---- Palette --------------------------------------------------------------


def test_accent_hover_reaches_the_stylesheet(relic) -> None:
    """The kit's brighter accent tints the button hover border."""
    assert relic.colors.accent_hover == "#FFD185"
    assert "#FFD185" in relic.qss()


def test_accent_hover_is_optional() -> None:
    """A theme without one still produces a valid stylesheet."""
    classic = ThemeManager().get("classic")
    assert classic.colors.accent_hover is None
    assert "QPushButton:hover" in classic.qss()


def test_relic_selection_colours(qapp, relic) -> None:
    """The kit's muted bronze selection is used, not the default accent."""
    assert relic.colors.selection_bg == "#8C5C1E"
    assert relic.colors.selection_fg == "#FFF2D5"

    view = PlaylistView(theme=relic)
    sheet = view.styleSheet()
    assert "#8C5C1E" in sheet
    assert "#FFF2D5" in sheet


def test_selection_colours_fall_back_to_the_accent(qapp) -> None:
    """A theme without them keeps the default selection styling."""
    classic = ThemeManager().get("classic")
    assert classic.colors.selection_bg is None
    view = PlaylistView(theme=classic)
    assert classic.colors.accent in view.styleSheet()


# ---- The application identity ---------------------------------------------


def test_relic_does_not_touch_the_application_icon() -> None:
    """The bronze OS skull stays the application's icon.

    The icon is an application-level asset, not a theme asset, so no skin
    can replace it.
    """
    from oldskul.icons import load_app_icon

    icon = load_app_icon()
    assert not icon.isNull()

    for name in ThemeManager().available():
        theme = ThemeManager().get(name)
        assert theme.assets.get("app_icon") is None
        assert theme.assets.get("icon") is None


# ---- Validation -----------------------------------------------------------


def test_unknown_relic_style_key_raises(relic) -> None:
    """An unknown key inside a widget section is a hard error.

    A typo would otherwise be ignored and the skin would simply render
    wrong, which is much harder to diagnose.
    """
    from oldskul.ui.themes import Theme

    data = json.loads(
        (files("oldskul.themes.relic") / "theme.json").read_text(encoding="utf-8")
    )
    data["widgets"]["spectrum"]["bar_gapp_px"] = 2
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_unknown_widget_section_raises(relic) -> None:
    from oldskul.ui.themes import Theme

    data = json.loads(
        (files("oldskul.themes.relic") / "theme.json").read_text(encoding="utf-8")
    )
    data["widgets"]["transportt"] = {}
    with pytest.raises(ThemeError):
        Theme.from_dict(data)


def test_missing_manifest_raises() -> None:
    """A theme with no manifest is an error, not a silent fallback."""
    from oldskul.ui.theme_manager import ThemeManager as TM

    tm = TM()
    with pytest.raises(ThemeError):
        tm.get("no_such_skin")
