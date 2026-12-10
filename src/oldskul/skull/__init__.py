"""Skull Relic - a skull-shaped presentation mode for OldSkul Player.

The skull is not a skin: it is a different window that paints itself
from the artwork instead of laying out standard widgets. It reuses the
existing audio engine, playlist model and settings.

Public surface::

    from oldskul.skull import SkullPlayerWindow
"""

from __future__ import annotations

from .assets import asset_dir, asset_path, load_base_image, load_layout
from .debug_overlay import SkullDebugOverlay
from .geometry import Region, SkullGeometry, SkullGeometryError
from .renderer import SkullRenderer, region_path

__all__ = [
    "Region",
    "SkullDebugOverlay",
    "SkullGeometry",
    "SkullGeometryError",
    "SkullPlayerWindow",
    "SkullRenderer",
    "asset_dir",
    "asset_path",
    "load_base_image",
    "load_layout",
    "region_path",
]


def __getattr__(name: str):
    """Import the window lazily.

    ``SkullPlayerWindow`` pulls in the playlist window and the audio
    engine, so importing the package should stay cheap.
    """
    if name == "SkullPlayerWindow":
        from .window import SkullPlayerWindow

        return SkullPlayerWindow
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
