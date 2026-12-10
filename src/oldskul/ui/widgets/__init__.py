"""Reusable themed widgets for the OldSkul Player UI.

Widgets in this subpackage consume a :class:`oldskul.ui.themes.Theme`
in their constructors. None of them know how to *load* a theme - the
caller resolves the theme (typically via ``ThemeManager``) and passes
it in.

Every widget here also exposes ``set_theme(theme)`` so a theme can be
swapped at runtime without rebuilding the UI.
"""

from .lcd_display import LcdDisplay
from .panel import SkinnedPanel
from .playlist_model import (
    ArtistRole,
    CurrentTrackRole,
    DurationRole,
    FileNameRole,
    PlaylistModel,
    PlaylistProxyModel,
)
from .playlist_pane import PlaylistPane
from .playlist_view import PlaylistView
from .scrolling_label import ScrollingLabel
from .seek_slider import SeekSlider
from .spectrum_visualizer import SpectrumVisualizer
from .transport_button import IconSet, TransportButton

__all__ = [
    "ArtistRole",
    "CurrentTrackRole",
    "DurationRole",
    "FileNameRole",
    "IconSet",
    "LcdDisplay",
    "PlaylistModel",
    "PlaylistPane",
    "PlaylistProxyModel",
    "PlaylistView",
    "ScrollingLabel",
    "SeekSlider",
    "SkinnedPanel",
    "SpectrumVisualizer",
    "TransportButton",
]
