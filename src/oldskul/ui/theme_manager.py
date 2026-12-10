"""Theme asset manager.

Resolves theme names to :class:`oldskul.ui.themes.Theme` instances and
locates the bundled asset files via ``importlib.resources``.

Asset resolution works for editable installs (current Phase 2 mode),
pip-installed wheels (Phase 5), and PyInstaller bundles (Phase 5) -
no relative-path guessing.

Since Phase 7 themes are *discovered* rather than hard-coded: every
subdirectory of the themes package that contains a ``theme.json`` is
offered in the View > Theme menu. Skin packages stay declarative - they
hold a ``theme.json`` plus asset files and are never imported as code.
"""

from __future__ import annotations

import json
import logging
import os
from importlib.resources import files
from pathlib import Path
from typing import Optional

from .themes import Theme, ThemeError

_log = logging.getLogger(__name__)

#: The theme used when discovery fails for any reason.
FALLBACK_THEME = "classic"

#: The same name, under the name it used to have.
_FALLBACK_THEME = FALLBACK_THEME

#: Interaction states a skin may provide alternate transport artwork for.
STATE_NAMES = ("hover", "pressed", "disabled")


class ThemeManager:
    """Discover themes and resolve their bundled asset paths.

    Parameters
    ----------
    themes_pkg
        Dotted package name under which theme subpackages live.
        Defaults to ``"oldskul.themes"``.
    """

    def __init__(self, themes_pkg: str = "oldskul.themes") -> None:
        self._themes_pkg = themes_pkg

    # ---- Discovery -------------------------------------------------------

    def available(self) -> list[str]:
        """Return the names of the installed themes.

        A theme is a subdirectory of the themes package containing a
        ``theme.json``. The subpackage is *not* imported - only its
        manifest is read - so a skin can never execute code.
        """
        try:
            root = files(self._themes_pkg)
            names = []
            for entry in root.iterdir():
                try:
                    if not entry.is_dir():
                        continue
                    if not entry.joinpath("theme.json").is_file():
                        continue
                except (OSError, NotADirectoryError, ValueError):
                    continue
                names.append(entry.name)
            if names:
                return sorted(names)
        except Exception as exc:  # pragma: no cover - defensive
            _log.warning("Theme discovery failed (%s); using %r", exc, _FALLBACK_THEME)
        return [_FALLBACK_THEME]

    # ---- Theme loading ---------------------------------------------------

    def get(self, name: str) -> Theme:
        """Load a theme by name.

        Raises :class:`ThemeError` if the name is unknown or the manifest
        cannot be read or parsed.
        """
        if name not in self.available():
            raise ThemeError(f"Unknown theme: {name!r}")

        try:
            manifest = files(self._themes_pkg).joinpath(name, "theme.json")
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (ModuleNotFoundError, OSError) as exc:
            raise ThemeError(
                f"Could not load manifest for theme {name!r}: {exc}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise ThemeError(
                f"Theme manifest for {name!r} is not valid JSON: {exc}"
            ) from exc

        try:
            return Theme.from_dict(data)
        except ThemeError:
            raise
        except Exception as exc:
            raise ThemeError(f"Could not build theme {name!r}: {exc}") from exc

    # ---- Asset resolution -----------------------------------------------

    def asset_path(self, theme: Theme, key: str) -> Path:
        """Resolve an asset entry from the theme to a filesystem Path.

        Looks up ``theme.assets`` for the filename, then joins it with
        the theme's subpackage directory on disk.

        Returns
        -------
        pathlib.Path
            Absolute or relative path usable by Qt (e.g. ``QIcon(str(path))``).
        """
        filename = theme.assets.get(key)
        if filename is None:
            raise ThemeError(f"Asset {key!r} not declared in theme {theme.name!r}")

        resource = files(self._themes_pkg).joinpath(theme.name)
        # Asset filenames may be nested ("assets/panel.svg"), so walk the
        # path segment by segment - joinpath() does not accept a path
        # containing a separator.
        for part in filename.replace("\\", "/").split("/"):
            if part:
                resource = resource.joinpath(part)
        # importlib.resources returns a Traversable; for editable installs
        # and extracted wheels this resolves to a real filesystem path.
        return Path(os.fspath(resource))

    def maybe_asset_path(self, theme: Theme, key: str) -> Optional[Path]:
        """Like :meth:`asset_path`, but None when the asset is not declared.

        Use this for optional artwork - a slider track image, say - where
        a skin that omits it simply gets the default appearance.
        """
        if not theme.assets.has(key):
            return None
        try:
            return self.asset_path(theme, key)
        except ThemeError:  # pragma: no cover - defensive
            return None

    def state_icon_paths(self, theme: Theme, icon_key: str) -> dict[str, Path]:
        """Resolve per-state artwork for a transport icon.

        A skin declares ``icon_play_hover`` (and optionally
        ``icon_play_pressed`` / ``icon_play_disabled``) in its assets.
        The returned mapping is ``{"hover": Path(...)}`` and omits states
        the skin does not provide.
        """
        found: dict[str, Path] = {}
        for state in STATE_NAMES:
            path = self.maybe_asset_path(theme, f"{icon_key}_{state}")
            if path is not None and path.exists():
                found[state] = path
        return found

    # ---- Styling ---------------------------------------------------------

    def qss(self, theme: Theme) -> str:
        """The full application stylesheet for ``theme``.

        :meth:`oldskul.ui.themes.Theme.qss` covers everything that can be
        expressed from the palette alone. Rules that reference an asset
        file - a slider handle image - need the file's location, which is
        only known here.
        """
        parts = [theme.qss()]

        slider = theme.widgets.slider
        rules: list[str] = []

        track_path = self.maybe_asset_path(theme, slider.track_asset) if slider.track_asset else None
        if track_path is not None and track_path.exists():
            url = track_path.as_posix()
            rules.append(
                f"QSlider::groove:horizontal {{"
                f" background-image: url({url});"
                f" background-repeat: repeat-x;"
                f" border: none;"
                f" }}"
            )

        handle_path = self.maybe_asset_path(theme, slider.handle_asset) if slider.handle_asset else None
        if handle_path is not None and handle_path.exists():
            url = handle_path.as_posix()
            rules.append(
                f"QSlider::handle:horizontal {{"
                f" background-image: url({url});"
                f" background-repeat: no-repeat;"
                f" background-position: center;"
                f" border: none;"
                f" }}"
            )

        if rules:
            parts.append("\n".join(rules))
        return "\n".join(parts)

    def playlist_frame_url(self, theme: Theme) -> Optional[str]:
        """The URL of the playlist's frame graphic, if the skin has one.

        The graphic is a 9-slice: the corners and edges are cut out of
        the source at ``frame_slice`` pixels and the middle is stretched,
        so a square source can frame a widget of any shape.
        """
        style = theme.widgets.playlist
        if not style.frame_art or style.frame_slice <= 0:
            return None
        path = self.maybe_asset_path(theme, style.frame_art)
        if path is None or not path.exists():
            return None
        return path.as_posix()
