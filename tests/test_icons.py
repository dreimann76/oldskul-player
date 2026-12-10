"""Tests for the application icon."""

from __future__ import annotations

from pathlib import Path

from oldskul.icons import ICON_FILENAME, app_icon_path, load_app_icon


def test_icon_resource_exists() -> None:
    """The icon ships with the package."""
    path = app_icon_path()
    assert path.is_file()
    assert path.name == ICON_FILENAME


def test_icon_loads(qapp) -> None:
    """The icon is a real image, not a null icon."""
    icon = load_app_icon()
    assert not icon.isNull()
    assert not icon.availableSizes() == []


def test_icon_file_is_a_png() -> None:
    """The bundled file really is a PNG (checked by its magic bytes)."""
    data = app_icon_path().read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"


def test_ico_is_bundled_for_the_executable() -> None:
    """The .ico used to stamp the exe lives beside the PNG."""
    ico = Path(app_icon_path()).parent / "oldskul.ico"
    assert ico.is_file()
    # ICONDIR: reserved 0, type 1 (icon), at least one image.
    header = ico.read_bytes()[:6]
    assert header[0] == 0 and header[1] == 0
    assert header[2] == 1 and header[3] == 0
