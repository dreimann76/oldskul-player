"""Theme data layer.

Defines :class:`Theme` (and its sub-dataclasses), plus :class:`ThemeError`
and the :meth:`Theme.qss` generator.

This is the pure-data layer. Asset *resolution* (locating the SVG/JSON
files on disk or inside a wheel via ``importlib.resources``) lives in
:mod:`oldskul.ui.theme_manager`. Widgets that consume a theme live under
:mod:`oldskul.ui.widgets`.

Schema evolution
----------------
``theme.json`` grew a ``widgets`` section in Phase 7 (advanced skin
architecture). Every key in it is **optional** and falls back to a
documented default, so a theme written against the original four-section
format still loads and renders exactly as it did. The legacy defaults are
reproduced from the theme's own colours - see the ``legacy_*`` helpers.

Skins stay declarative: a theme package holds a ``theme.json`` and asset
files, and nothing else. No skin may ship executable code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence


class ThemeError(Exception):
    """Raised when a theme JSON cannot be parsed or fails validation."""


# ---- Parsing helpers ------------------------------------------------------


def _require_mapping(raw: Any, what: str) -> Mapping[str, Any]:
    if not isinstance(raw, Mapping):
        raise ThemeError(f"{what} must be an object, got {type(raw).__name__}")
    return raw


def _opt_str(raw: Mapping[str, Any], key: str, default: Optional[str]) -> Optional[str]:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if not isinstance(value, str) or not value.strip():
        raise ThemeError(f"{key!r} must be a non-empty string, got {value!r}")
    return value


def _opt_int(
    raw: Mapping[str, Any],
    key: str,
    default: int,
    *,
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
) -> int:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ThemeError(f"{key!r} must be a number, got {value!r}")
    value = int(value)
    if minimum is not None and value < minimum:
        raise ThemeError(f"{key!r} must be >= {minimum}, got {value}")
    if maximum is not None and value > maximum:
        raise ThemeError(f"{key!r} must be <= {maximum}, got {value}")
    return value


def _opt_float(
    raw: Mapping[str, Any],
    key: str,
    default: float,
    *,
    minimum: Optional[float] = None,
    maximum: Optional[float] = None,
) -> float:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ThemeError(f"{key!r} must be a number, got {value!r}")
    value = float(value)
    if minimum is not None and value < minimum:
        raise ThemeError(f"{key!r} must be >= {minimum}, got {value}")
    if maximum is not None and value > maximum:
        raise ThemeError(f"{key!r} must be <= {maximum}, got {value}")
    return value


def _opt_bool(raw: Mapping[str, Any], key: str, default: bool) -> bool:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if not isinstance(value, bool):
        raise ThemeError(f"{key!r} must be true or false, got {value!r}")
    return value


def _reject_unknown(raw: Mapping[str, Any], known: set[str], what: str) -> None:
    """Raise if ``raw`` contains a key the schema does not define.

    A typo in a skin manifest would otherwise be silently ignored and
    the skin would simply render wrong, which is far harder to diagnose.
    """
    unknown = set(raw) - known
    if unknown:
        raise ThemeError(
            f"Unknown {what} option(s): {', '.join(sorted(unknown))}"
        )


def _parse_gradient(raw: Any, what: str) -> tuple["GradientStop", ...]:
    """Parse a gradient stop list.

    Accepts a list of ``{"position": 0.0, "color": "#rrggbb"}`` objects.
    """
    if raw is None:
        return ()
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise ThemeError(f"{what} must be a list of gradient stops")
    stops: list[GradientStop] = []
    for entry in raw:
        entry = _require_mapping(entry, f"{what} entry")
        position = _opt_float(entry, "position", 0.0, minimum=0.0, maximum=1.0)
        color = _opt_str(entry, "color", None)
        if not color:
            raise ThemeError(f"{what} entry is missing a color")
        stops.append(GradientStop(position=position, color=color))
    return tuple(stops)


# ---- Core data ------------------------------------------------------------


@dataclass(frozen=True)
class Colors:
    """Palette.

    The first nineteen entries are the original, required set. The rest
    were added in Phase 7 and are optional - ``None`` means "derive this
    from another colour" and is resolved at render time.
    """

    window_bg: str
    panel_bg: str
    text_primary: str
    text_secondary: str
    accent: str
    button_bg: str
    button_hover_bg: str
    button_pressed_bg: str
    button_disabled_fg: str
    button_disabled_bg: str
    border: str
    menu_bg: str
    status_bg: str
    lcd_bg: str
    lcd_fg: str
    lcd_inset_top: str
    lcd_inset_bottom: str
    scanline: str

    # --- optional (Phase 7) ---
    slider_track: Optional[str] = None
    slider_handle: Optional[str] = None
    spectrum_bg: str = "#0a0a0a"
    peak_indicator: str = "#ffffff"
    accent_hover: Optional[str] = None
    selection_bg: Optional[str] = None
    selection_fg: Optional[str] = None


@dataclass(frozen=True)
class Fonts:
    ui_family: str
    ui_size: int
    mono_family: str
    title_size: int
    time_size: int
    meta_size: int


@dataclass(frozen=True)
class Assets:
    """Asset filenames, relative to the theme subpackage root.

    The eight original entries are required. A skin may declare any
    number of extra assets; they are kept in :attr:`extras` and looked up
    with :meth:`get`. That is how optional art - per-state transport
    icons, slider track and handle images - is declared without this
    dataclass having to know every possible name.
    """

    background_tile: str
    icon_prev: str
    icon_play: str
    icon_pause: str
    icon_stop: str
    icon_next: str
    icon_speaker: str
    icon_muted: str

    extras: Mapping[str, str] = field(default_factory=dict)

    #: The assets every theme must declare.
    REQUIRED = (
        "background_tile",
        "icon_prev",
        "icon_play",
        "icon_pause",
        "icon_stop",
        "icon_next",
        "icon_speaker",
        "icon_muted",
    )

    @classmethod
    def from_dict(cls, data: Any) -> "Assets":
        raw = _require_mapping(data, "assets")
        missing = [key for key in cls.REQUIRED if key not in raw]
        if missing:
            raise ThemeError(f"Missing required theme key: {missing[0]}")
        base = {key: str(raw[key]) for key in cls.REQUIRED}
        extras = {
            str(key): str(value)
            for key, value in raw.items()
            if key not in cls.REQUIRED
        }
        return cls(**base, extras=extras)

    def get(self, key: str) -> Optional[str]:
        """Return the filename for ``key``, or None if it is not declared."""
        if key in self.REQUIRED:
            return getattr(self, key)
        return self.extras.get(key)

    def has(self, key: str) -> bool:
        return self.get(key) is not None


@dataclass(frozen=True)
class GradientStop:
    """One stop of a gradient: a position in 0..1 and a colour."""

    position: float
    color: str


@dataclass(frozen=True)
class PanelStyle:
    """Appearance of a skinnable panel.

    Used by the LCD bezel, the spectrum visualiser and anything else that
    paints its own background. A panel can have a solid fill, a vertical
    gradient, per-edge borders and an optional tiled texture.
    """

    background: Optional[str] = None
    gradient: tuple[GradientStop, ...] = ()
    border_top: Optional[str] = None
    border_bottom: Optional[str] = None
    border_left: Optional[str] = None
    border_right: Optional[str] = None
    border_width: int = 1
    #: Asset key of a tiled texture overlay, e.g. ``"panel_texture"``.
    texture: Optional[str] = None
    texture_alpha: float = 1.0
    #: Scale factor applied to the texture tile before tiling.
    texture_scale: float = 1.0

    @classmethod
    def from_dict(cls, data: Any) -> "PanelStyle":
        raw = _require_mapping(data, "panel")
        _reject_unknown(
            raw,
            {"background", "gradient", "border_top", "border_bottom",
             "border_left", "border_right", "border_width", "texture",
             "texture_alpha", "texture_scale"},
            "panel",
        )
        return cls(
            background=_opt_str(raw, "background", None),
            gradient=_parse_gradient(raw.get("gradient"), "panel gradient"),
            border_top=_opt_str(raw, "border_top", None),
            border_bottom=_opt_str(raw, "border_bottom", None),
            border_left=_opt_str(raw, "border_left", None),
            border_right=_opt_str(raw, "border_right", None),
            border_width=_opt_int(raw, "border_width", 1, minimum=0, maximum=16),
            texture=_opt_str(raw, "texture", None),
            texture_alpha=_opt_float(
                raw, "texture_alpha", 1.0, minimum=0.0, maximum=1.0
            ),
            texture_scale=_opt_float(
                raw, "texture_scale", 1.0, minimum=0.05, maximum=10.0
            ),
        )


@dataclass(frozen=True)
class LcdStyle:
    """The LCD readout's appearance."""

    bezel: PanelStyle = field(default_factory=PanelStyle)
    well_color: str = "#0a0a0a"
    well_inset: int = 1
    scanlines: bool = True
    scanline_color: str = "#000000"
    scanline_alpha: float = 0.06
    scanline_spacing: int = 2
    text_color: Optional[str] = None
    #: Asset key of a 9-sliced frame graphic drawn over the bezel.
    frame_art: Optional[str] = None
    #: Slice thickness in source pixels for :attr:`frame_art`.
    frame_slice: int = 0

    @classmethod
    def from_dict(cls, data: Any, colors: Colors) -> "LcdStyle":
        raw = _require_mapping(data, "lcd")
        _reject_unknown(
            raw,
            {"bezel", "well_color", "well_inset", "scanlines",
             "scanline_color", "scanline_alpha", "scanline_spacing",
             "text_color", "frame_art", "frame_slice"},
            "lcd",
        )
        return cls(
            bezel=PanelStyle.from_dict(raw.get("bezel", {}) or {}),
            well_color=_opt_str(raw, "well_color", colors.lcd_bg) or colors.lcd_bg,
            well_inset=_opt_int(raw, "well_inset", 1, minimum=0, maximum=64),
            scanlines=_opt_bool(raw, "scanlines", True),
            scanline_color=_opt_str(raw, "scanline_color", colors.scanline)
            or colors.scanline,
            scanline_alpha=_opt_float(
                raw, "scanline_alpha", 0.06, minimum=0.0, maximum=1.0
            ),
            scanline_spacing=_opt_int(raw, "scanline_spacing", 2, minimum=1, maximum=32),
            text_color=_opt_str(raw, "text_color", None),
            frame_art=_opt_str(raw, "frame_art", None),
            frame_slice=_opt_int(raw, "frame_slice", 0, minimum=0, maximum=512),
        )

    @classmethod
    def legacy(cls, colors: Colors) -> "LcdStyle":
        """The pre-Phase-7 look, derived from the theme's own colours."""
        return cls(
            bezel=PanelStyle(
                gradient=(
                    GradientStop(0.0, colors.lcd_inset_top),
                    GradientStop(1.0, colors.lcd_inset_bottom),
                )
            ),
            well_color=colors.lcd_bg,
            well_inset=1,
            scanlines=True,
            scanline_color=colors.scanline,
            scanline_alpha=0.06,
            scanline_spacing=2,
            text_color=None,
        )


@dataclass(frozen=True)
class TransportStyle:
    """Transport button geometry."""

    width: int = 44
    height: int = 36
    icon_size: int = 28

    @classmethod
    def from_dict(cls, data: Any) -> "TransportStyle":
        raw = _require_mapping(data, "transport")
        _reject_unknown(raw, {"width", "height", "icon_size"}, "transport")
        return cls(
            width=_opt_int(raw, "width", 44, minimum=16, maximum=256),
            height=_opt_int(raw, "height", 36, minimum=16, maximum=256),
            icon_size=_opt_int(raw, "icon_size", 28, minimum=8, maximum=128),
        )


@dataclass(frozen=True)
class SliderStyle:
    """Slider geometry and optional skin artwork."""

    track_asset: Optional[str] = None
    handle_asset: Optional[str] = None
    groove_height: int = 6
    handle_width: int = 12
    handle_height: int = 12

    @classmethod
    def from_dict(cls, data: Any) -> "SliderStyle":
        raw = _require_mapping(data, "slider")
        _reject_unknown(
            raw,
            {"track_asset", "handle_asset", "groove_height",
             "handle_width", "handle_height"},
            "slider",
        )
        return cls(
            track_asset=_opt_str(raw, "track_asset", None),
            handle_asset=_opt_str(raw, "handle_asset", None),
            groove_height=_opt_int(raw, "groove_height", 6, minimum=1, maximum=64),
            handle_width=_opt_int(raw, "handle_width", 12, minimum=2, maximum=64),
            handle_height=_opt_int(raw, "handle_height", 12, minimum=2, maximum=64),
        )


@dataclass(frozen=True)
class PlaylistStyle:
    """The playlist panel's appearance."""

    #: Asset key of a 9-sliced frame graphic drawn around the list.
    frame_art: Optional[str] = None
    #: Slice thickness in source pixels for :attr:`frame_art`.
    frame_slice: int = 0

    @classmethod
    def from_dict(cls, data: Any) -> "PlaylistStyle":
        raw = _require_mapping(data, "playlist")
        _reject_unknown(raw, {"frame_art", "frame_slice"}, "playlist")
        return cls(
            frame_art=_opt_str(raw, "frame_art", None),
            frame_slice=_opt_int(raw, "frame_slice", 0, minimum=0, maximum=512),
        )


@dataclass(frozen=True)
class SpectrumStyle:
    """The spectrum visualiser's appearance."""

    background: str = "#0a0a0a"
    border_top: Optional[str] = None
    border_bottom: Optional[str] = None
    gradient: tuple[GradientStop, ...] = ()
    bar_gap_ratio: float = 0.10
    #: Absolute gap in pixels. When set, it overrides :attr:`bar_gap_ratio`.
    bar_gap_px: Optional[int] = None
    bar_min_height: int = 0
    #: Gradient across each bar. Empty means "flat accent colour".
    bar_gradient: tuple[GradientStop, ...] = ()
    bar_gradient_alpha: float = 1.0
    peak_indicator: bool = False
    peak_color: str = "#ffffff"
    peak_height: int = 2
    peak_decay: float = 0.92

    @classmethod
    def from_dict(cls, data: Any, colors: Colors) -> "SpectrumStyle":
        raw = _require_mapping(data, "spectrum")
        _reject_unknown(
            raw,
            {"background", "border_top", "border_bottom", "gradient",
             "bar_gap_ratio", "bar_gap_px", "bar_min_height",
             "bar_gradient", "bar_gradient_alpha", "peak_indicator",
             "peak_color", "peak_height", "peak_decay"},
            "spectrum",
        )
        return cls(
            background=_opt_str(raw, "background", colors.spectrum_bg)
            or colors.spectrum_bg,
            border_top=_opt_str(raw, "border_top", None),
            border_bottom=_opt_str(raw, "border_bottom", None),
            gradient=_parse_gradient(raw.get("gradient"), "spectrum gradient"),
            bar_gap_ratio=_opt_float(
                raw, "bar_gap_ratio", 0.10, minimum=0.0, maximum=0.9
            ),
            bar_gap_px=(
                _opt_int(raw, "bar_gap_px", 0, minimum=0, maximum=64)
                if raw.get("bar_gap_px") is not None
                else None
            ),
            bar_min_height=_opt_int(raw, "bar_min_height", 0, minimum=0, maximum=64),
            bar_gradient=_parse_gradient(
                raw.get("bar_gradient"), "spectrum bar gradient"
            ),
            bar_gradient_alpha=_opt_float(
                raw, "bar_gradient_alpha", 1.0, minimum=0.0, maximum=1.0
            ),
            peak_indicator=_opt_bool(raw, "peak_indicator", False),
            peak_color=_opt_str(raw, "peak_color", colors.peak_indicator)
            or colors.peak_indicator,
            peak_height=_opt_int(raw, "peak_height", 2, minimum=1, maximum=32),
            peak_decay=_opt_float(
                raw, "peak_decay", 0.92, minimum=0.0, maximum=1.0
            ),
        )

    @classmethod
    def legacy(cls, colors: Colors) -> "SpectrumStyle":
        """The pre-Phase-7 look, derived from the theme's own colours."""
        return cls(
            background=colors.spectrum_bg,
            border_top="#000000",
            border_bottom="#2a2a2a",
            gradient=(),
            bar_gap_ratio=0.10,
            bar_min_height=0,
            bar_gradient=(),
            bar_gradient_alpha=1.0,
            peak_indicator=False,
            peak_color=colors.peak_indicator,
            peak_height=2,
            peak_decay=0.92,
        )


@dataclass(frozen=True)
class Widgets:
    """Per-widget appearance overrides.

    Entirely optional. When a theme omits the ``widgets`` section these
    defaults reproduce the original hard-coded appearance exactly.
    """

    lcd: LcdStyle = field(default_factory=LcdStyle)
    transport: TransportStyle = field(default_factory=TransportStyle)
    slider: SliderStyle = field(default_factory=SliderStyle)
    spectrum: SpectrumStyle = field(default_factory=SpectrumStyle)
    playlist: PlaylistStyle = field(default_factory=PlaylistStyle)

    @classmethod
    def from_dict(cls, data: Any, colors: Colors) -> "Widgets":
        raw = _require_mapping(data, "widgets")
        _reject_unknown(
            raw, {"lcd", "transport", "slider", "spectrum", "playlist"}, "widgets"
        )
        return cls(
            lcd=(
                LcdStyle.from_dict(raw["lcd"], colors)
                if "lcd" in raw
                else LcdStyle.legacy(colors)
            ),
            transport=(
                TransportStyle.from_dict(raw["transport"])
                if "transport" in raw
                else TransportStyle()
            ),
            slider=(
                SliderStyle.from_dict(raw["slider"])
                if "slider" in raw
                else SliderStyle()
            ),
            spectrum=(
                SpectrumStyle.from_dict(raw["spectrum"], colors)
                if "spectrum" in raw
                else SpectrumStyle.legacy(colors)
            ),
            playlist=(
                PlaylistStyle.from_dict(raw["playlist"])
                if "playlist" in raw
                else PlaylistStyle()
            ),
        )


@dataclass(frozen=True)
class Theme:
    """A fully-resolved theme.

    Build via :meth:`from_dict` from the theme's JSON file, or obtain an
    instance from :class:`oldskul.ui.theme_manager.ThemeManager`.
    """

    name: str
    display_name: str
    colors: Colors
    fonts: Fonts
    assets: Assets
    widgets: Widgets = field(default_factory=Widgets)

    # ---- Construction ----------------------------------------------------

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Theme":
        try:
            colors = Colors(**data["colors"])
            fonts = Fonts(**data["fonts"])
            assets = Assets.from_dict(data["assets"])
        except KeyError as exc:
            raise ThemeError(f"Missing required theme key: {exc.args[0]}") from exc
        except TypeError as exc:
            raise ThemeError(f"Invalid theme structure: {exc}") from exc

        widgets = (
            Widgets.from_dict(data["widgets"], colors)
            if data.get("widgets") is not None
            else Widgets.from_dict({}, colors)
        )

        return cls(
            name=str(data["name"]),
            display_name=str(data["display_name"]),
            colors=colors,
            fonts=fonts,
            assets=assets,
            widgets=widgets,
        )

    # ---- Styling ---------------------------------------------------------

    def qss(self) -> str:
        """Render this theme as a Qt Style Sheet (QSS) string.

        The output covers every selector present in the Phase 1 hard-coded
        block (see ``src/oldskul/ui/main_window.py`` historical ``_apply_style``),
        with colors and fonts interpolated from the theme.

        Asset-dependent rules (a slider handle image, say) are *not*
        emitted here - this method has no idea where the theme's files
        live on disk. :meth:`oldskul.ui.theme_manager.ThemeManager.qss`
        adds those.
        """
        c = self.colors
        f = self.fonts
        s = self.widgets.slider
        track = c.slider_track or c.button_bg
        handle = c.slider_handle or c.accent
        return (
            f"QMainWindow, QWidget {{"
            f" background-color: {c.window_bg};"
            f" color: {c.text_primary};"
            f" font-family: '{f.ui_family}';"
            f" font-size: {f.ui_size}pt;"
            f" }}\n"
            f"QLabel#titleLabel {{"
            f" font-family: '{f.mono_family}';"
            f" font-size: {f.title_size}pt;"
            f" color: {c.accent};"
            f" }}\n"
            f"QLabel#timeLabel, QLabel#metaLabel {{"
            f" font-family: '{f.mono_family}';"
            f" color: {c.text_secondary};"
            f" font-size: {f.time_size}pt;"
            f" }}\n"
            f"QPushButton {{"
            f" background-color: {c.button_bg};"
            f" color: {c.text_primary};"
            f" border: 1px solid {c.border};"
            f" padding: 4px 12px;"
            f" }}\n"
            f"QPushButton:hover {{ background-color: {c.button_hover_bg};"
            + (
                f" border-color: {c.accent_hover};"
                if c.accent_hover
                else ""
            )
            + " }\n"
            f"QPushButton:pressed {{ background-color: {c.button_pressed_bg}; }}\n"
            f"QPushButton:disabled {{"
            f" color: {c.button_disabled_fg};"
            f" background-color: {c.button_disabled_bg};"
            f" }}\n"
            f"QSlider::groove:horizontal {{"
            f" background: {track};"
            f" height: {s.groove_height}px;"
            f" border: 1px solid {c.border};"
            f" }}\n"
            f"QSlider::sub-page:horizontal {{"
            f" background: {c.accent};"
            f" height: {s.groove_height}px;"
            f" }}\n"
            f"QSlider::handle:horizontal {{"
            f" background: {handle};"
            f" width: {s.handle_width}px;"
            f" height: {s.handle_height}px;"
            f" margin: -{s.handle_height // 2}px 0;"
            f" border-radius: {s.handle_width // 2}px;"
            f" }}\n"
            f"QMenuBar {{"
            f" background-color: {c.menu_bg};"
            f" color: {c.text_primary};"
            f" }}\n"
            f"QMenuBar::item:selected {{"
            f" background-color: {c.accent};"
            f" color: {c.window_bg};"
            f" }}\n"
            f"QStatusBar {{"
            f" background-color: {c.status_bg};"
            f" color: {c.text_secondary};"
            f" }}"
        )


# The thirteen selectors the qss() output is required to cover.
# Mirrors the block that lived hard-coded in main_window.py:171-214 pre-Phase 2.
_REQUIRED_SELECTORS: tuple[str, ...] = (
    "QMainWindow",
    "QLabel#titleLabel",
    "QLabel#timeLabel, QLabel#metaLabel",
    "QPushButton",
    "QPushButton:hover",
    "QPushButton:pressed",
    "QPushButton:disabled",
    "QSlider::groove:horizontal",
    "QSlider::sub-page:horizontal",
    "QSlider::handle:horizontal",
    "QMenuBar",
    "QMenuBar::item:selected",
    "QStatusBar",
)


def required_selectors() -> tuple[str, ...]:
    """Return the QSS selectors that ``Theme.qss()`` must cover.

    Used by tests to assert coverage of the legacy stylesheet surface.
    """
    return _REQUIRED_SELECTORS
