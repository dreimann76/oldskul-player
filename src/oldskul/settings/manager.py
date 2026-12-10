"""Persistent user settings stored as JSON in the per-user app data dir.

The location is resolved at construction time so tests can inject a custom
path. On Windows the default is ``%APPDATA%\\OldSkulPlayer\\config.json``.

Settings are versioned via ``schema_version``. On load, a missing file
yields defaults; a corrupt file is backed up to ``config.json.bak`` and
defaults are returned. Older ``schema_version`` values are migrated in
memory before the load completes (no data loss). The app never crashes
on a broken config.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 10

#: The name of the file that holds the last known-good settings.
#:
#: It is kept beside the settings themselves, and is only ever written
#: from a settings file that was written successfully - so a file that
#: has been corrupted can never become the known-good copy.
GOOD_SUFFIX = ".good"


def _as_bool(value, default: bool) -> bool:
    """A setting that is meant to be true or false."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "yes", "on", "1"):
            return True
        if text in ("false", "no", "off", "0", ""):
            return False
    return default


def _as_int(value, default: int, low=None, high=None) -> int:
    """A setting that is meant to be a whole number."""
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    if low is not None:
        number = max(low, number)
    if high is not None:
        number = min(high, number)
    return number


def _as_float(value, default: float, low=None, high=None) -> float:
    """A setting that is meant to be a number."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if low is not None:
        number = max(low, number)
    if high is not None:
        number = min(high, number)
    return number


def _as_str(value, default: str) -> str:
    """A setting that is meant to be text."""
    if isinstance(value, str):
        return value
    return default


def _as_choice(value, default: str, allowed) -> str:
    """A setting that is meant to be one of a few words."""
    text = _as_str(value, default)
    return text if text in allowed else default


def _as_str_list(value) -> list:
    """A setting that is meant to be a list of paths."""
    if not isinstance(value, (list, tuple)):
        return []
    return [item for item in value if isinstance(item, str)]


def _as_dict(value) -> dict:
    """A setting that is meant to be a table of options."""
    return value if isinstance(value, dict) else {}


#: How each setting is read back. Anything not listed here is unknown
#: and is dropped, and anything that cannot be read as its own type is
#: replaced by its default.
_NORMALISERS = {
    "schema_version": lambda v: _as_int(v, SCHEMA_VERSION),
    "volume": lambda v: _as_int(v, 80, 0, 100),
    "muted": lambda v: _as_bool(v, False),
    "last_directory": lambda v: _as_str(v, ""),
    "window_geometry_b64": lambda v: _as_str(v, ""),
    "theme": lambda v: _as_str(v, "classic") or "classic",
    "playlist_paths": _as_str_list,
    "loop_mode": lambda v: _as_choice(v, "off", ("off", "all", "one")),
    "shuffle": lambda v: _as_bool(v, False),
    "presentation": lambda v: _as_choice(v, "classic", ("classic", "skull")),
    "skull_scale": lambda v: _as_float(v, 1.0, 0.25, 4.0),
    "skull_x": lambda v: _as_int(v, -1),
    "skull_y": lambda v: _as_int(v, -1),
    "skull_playlist_visible": lambda v: _as_bool(v, False),
    "skull_playlist_x": lambda v: _as_int(v, -1),
    "skull_playlist_y": lambda v: _as_int(v, -1),
    "skull_playlist_w": lambda v: _as_int(v, 0, 0),
    "skull_playlist_h": lambda v: _as_int(v, 0, 0),
    "skull_debug_overlay": lambda v: _as_bool(v, False),
    "skull_relic_options": _as_dict,
    "ffmpeg_path": lambda v: _as_str(v, ""),
    "framing": lambda v: _as_choice(v, "cinematic", ("cinematic", "close-up")),
    "current_track_path": lambda v: _as_str(v, ""),
    "current_track_index": lambda v: _as_int(v, -1, -1),
    "playback_position": lambda v: _as_float(v, 0.0, 0.0),
    "playlist_visible": lambda v: _as_bool(v, True),
    "always_on_top": lambda v: _as_bool(v, False),
    # The hidden rituals: whether each has been found, and how loud the
    # runes are.
    "coldskul_unlocked": lambda v: _as_bool(v, False),
    "burnskul_unlocked": lambda v: _as_bool(v, False),
    # The Third Encounter's reward: the relic wears AlienSkul for good
    # once the conversation has been won.
    "alien_unlocked": lambda v: _as_bool(v, False),
    # Which appearance the relic is wearing: "standard", "coldskul",
    # "burnskul" or "thirdencounter".  The last three are only
    # reachable once the thing that unlocks them has been found.
    "relic_mode": lambda v: _as_choice(
        v,
        "standard",
        ("standard", "coldskul", "burnskul", "thirdencounter"),
    ),
    "rune_sounds_enabled": lambda v: _as_bool(v, True),
    "rune_sounds_level": lambda v: _as_choice(
        v, "medium", ("off", "low", "medium", "high")
    ),
}


def normalise(data: dict) -> dict:
    """Read the loaded settings back as the types the app expects.

    A settings file is written by the app, but it can be edited by
    hand, and it can be left over from a version that stored something
    else. A value that is not what the app expects is replaced by its
    default rather than being allowed to break the player later on -
    the volume is the one that matters most: a volume of "loud" would
    otherwise take the player down on the way in.
    """
    defaults = asdict(Settings())
    result = {}
    for key, value in data.items():
        normaliser = _NORMALISERS.get(key)
        if normaliser is None:
            continue
        try:
            result[key] = normaliser(value)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(
                "Setting %r could not be read (%s); using the default",
                key,
                exc,
            )
            result[key] = defaults.get(key)
        if result[key] != value:
            logger.info(
                "Setting %r was %r; read as %r", key, value, result[key]
            )
    return result


def _default_config_path() -> Path:
    """Resolve the platform-appropriate config path.

    Windows: ``%APPDATA%\\OldSkulPlayer\\config.json``.
    Other: ``~/.config/OldSkulPlayer/config.json`` (fallback only).

    ``OLDSKUL_CONFIG_DIR`` overrides the folder, for a portable
    install or for a test that must not touch the real settings.
    """
    override = os.environ.get("OLDSKUL_CONFIG_DIR")
    if override:
        return Path(override) / "config.json"
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OldSkulPlayer" / "config.json"
    return Path.home() / ".config" / "OldSkulPlayer" / "config.json"


@dataclass
class Settings:
    """Versioned, JSON-serializable user settings.

    Phase 4 additions: ``playlist_paths`` for last-session restoration,
    ``loop_mode`` / ``shuffle`` for playback state.

    Phase 8 (Skull Relic) additions: ``presentation`` selects between
    the conventional window and the skull-shaped one, and the ``skull_*``
    keys remember where the skull was and how it was scaled.
    """

    schema_version: int = SCHEMA_VERSION
    volume: int = 80
    muted: bool = False
    last_directory: str = ""
    window_geometry_b64: str = ""
    theme: str = "classic"
    # Phase 4:
    playlist_paths: list[str] = field(default_factory=list)
    loop_mode: str = "off"  # "off" | "all" | "one"
    shuffle: bool = False
    # Phase 8 - Skull Relic presentation mode:
    presentation: str = "classic"  # "classic" | "skull"
    skull_scale: float = 1.0
    skull_x: int = -1
    skull_y: int = -1
    skull_playlist_visible: bool = False
    skull_playlist_x: int = -1
    skull_playlist_y: int = -1
    skull_playlist_w: int = 0
    skull_playlist_h: int = 0
    skull_debug_overlay: bool = False
    # Phase 8 - the Awakened Relic's live tuning. The keys are the
    # names of the fields in ``RelicOptions``; anything missing or
    # malformed falls back to the default when they are read.
    skull_relic_options: dict = field(default_factory=dict)
    # The FFmpeg that records the demos, when the user has chosen one.
    # Empty means "find one the usual way".
    ffmpeg_path: str = ""
    # How the demos are framed: "cinematic" or "close-up".
    framing: str = "cinematic"
    # The listening session: the track that was playing, where in the
    # queue it was, and how far into it the music had got.
    current_track_path: str = ""
    current_track_index: int = -1
    playback_position: float = 0.0
    # Whether the conventional window's playlist dock was showing.
    # It shows by default, so an older settings file - which has no
    # say in the matter - leaves it showing.
    playlist_visible: bool = True
    # Whether the player stays above ordinary windows.  Off by
    # default: a player that was never asked to stay on top should
    # not start floating above everything else.
    always_on_top: bool = False
    # The hidden rituals.  These are remembered only once a ritual has
    # been finished; until then the player has not found it, and
    # nothing in the interface says that it is there.
    coldskul_unlocked: bool = False
    burnskul_unlocked: bool = False
    # The Third Encounter's reward.  Remembered once the conversation
    # has been won, so that the relic is still wearing it after a
    # restart.
    alien_unlocked: bool = False
    # Which appearance the relic is wearing.  "standard" until a
    # ritual has been found.
    relic_mode: str = "standard"
    # The runes' own sounds, which are separate from the music and have
    # their own level.
    rune_sounds_enabled: bool = True
    rune_sounds_level: str = "medium"  # "off" | "low" | "medium" | "high"


class SettingsManager:
    """Load / save :class:`Settings` to disk with corrupt-file recovery."""

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self._file = Path(config_path) if config_path else _default_config_path()
        self._settings = Settings()
        # Only one writer at a time: the settings file is replaced
        # whole, and two writers must not be halfway through it.
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._file

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def log_path(self) -> Path:
        """Where the application's log lives: beside the settings."""
        return self._file.with_name("oldskul.log")

    @property
    def good_path(self) -> Path:
        """Where the last known-good settings are kept.

        It is a separate file from the backup of a corrupt settings
        file: one is what the player fell back to, the other is what
        the player is using.
        """
        return self._file.with_name(self._file.name + GOOD_SUFFIX)

    def load(self) -> Settings:
        """Load settings from disk, falling back to defaults on any error.

        Older ``schema_version`` values are migrated in memory to the
        current version. Future (unrecognised) versions are backed up
        to ``.bak`` and defaults are returned.
        """
        if not self._file.is_file():
            logger.info("No settings file at %s; using defaults", self._file)
            return self._settings

        try:
            raw = self._file.read_text(encoding="utf-8")
            data = json.loads(raw)
        except Exception as exc:
            # Catches OSError, json.JSONDecodeError, ValueError (bad path /
            # encoding), and anything else. A broken config must never
            # crash the app.
            logger.warning(
                "Settings file unreadable (%s); backing up and recovering", exc
            )
            self._backup_corrupt()
            return self._recover()

        if not isinstance(data, dict):
            logger.warning("Settings root is not a dict; backing up and recovering")
            self._backup_corrupt()
            return self._recover()

        # Migrate older versions in place. Migration is forward-only:
        # newer-than-current means we don't know the format, so bail.
        version_in_file = data.get("schema_version", 0)
        if version_in_file > SCHEMA_VERSION:
            logger.warning(
                "Settings schema version %s > %s; backing up and recovering",
                version_in_file,
                SCHEMA_VERSION,
            )
            self._backup_corrupt()
            return self._recover()
        return self._apply(data)

    def _apply(self, data: dict) -> Settings:
        """Read a table of settings, migrating it if it is an old one."""
        version_in_file = data.get("schema_version", 0)
        if version_in_file < SCHEMA_VERSION:
            data = self._migrate(data, version_in_file)
            logger.info(
                "Migrated settings from v%s to v%s",
                version_in_file,
                SCHEMA_VERSION,
            )

        # Start from the defaults, so that a setting that is not in
        # the file keeps its default rather than an earlier value.
        self._settings = Settings()
        for key, value in normalise(data).items():
            self._settings.__dict__[key] = value
        return self._settings

    def save(
        self,
        settings: Optional[Settings] = None,
        *,
        known_good: bool = True,
    ) -> None:
        """Atomically write settings to disk (write to .tmp, then replace).

        The last known-good copy is written as well, and only from a
        file that was written successfully - so a settings file that
        has been corrupted can never become the known-good copy.

        ``known_good`` may be turned off for a write that changes
        nothing but the place in the music: the copy is there to fall
        back on when the settings themselves cannot be read, and the
        place in the music is not part of that.
        """
        if settings is not None:
            self._settings = settings

        with self._lock:
            text = json.dumps(asdict(self._settings), indent=2)
            try:
                self._file.parent.mkdir(parents=True, exist_ok=True)
                tmp = self._file.with_suffix(self._file.suffix + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(self._file)
            except Exception as exc:
                # OSError (disk full, permission), ValueError (bad path), etc.
                # Logging is enough; the app must keep running.
                logger.error("Failed to save settings: %s", exc)
                return
            if not known_good:
                return
            # The file on disk is good, so it is worth keeping.
            try:
                good = self.good_path.with_suffix(self.good_path.suffix + ".tmp")
                good.write_text(text, encoding="utf-8")
                good.replace(self.good_path)
            except Exception as exc:
                logger.warning("Could not write the known-good settings: %s", exc)

    def _recover(self) -> Settings:
        """Fall back to the last known-good settings, if there are any.

        The primary settings file could not be read, so the player is
        given the last copy that was written successfully. Without one
        it starts with the defaults - which is all it can do.
        """
        good = self.good_path
        if not good.is_file():
            logger.warning(
                "No known-good settings to recover from; using the defaults"
            )
            return self._settings
        try:
            data = json.loads(good.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(
                "The known-good settings could not be read either (%s); "
                "using the defaults",
                exc,
            )
            return self._settings
        if not isinstance(data, dict):
            logger.warning(
                "The known-good settings are not a table; using the defaults"
            )
            return self._settings
        logger.info("Recovered the settings from %s", good)
        return self._apply(data)

    def _backup_corrupt(self) -> None:
        if not self._file.is_file():
            return
        backup = self._file.with_suffix(self._file.suffix + ".bak")
        try:
            shutil.copy2(self._file, backup)
            logger.info("Backed up corrupt settings to %s", backup)
        except OSError as exc:
            logger.warning("Could not back up corrupt settings: %s", exc)

    def _migrate(self, data: dict, from_version: int) -> dict:
        """In-place schema migration. Returns ``data`` with version bumped.

        v1 -> v2: additive. New optional fields get defaults.
        v2 -> v3: additive. Skull Relic presentation settings.
        v3 -> v4: additive. The Awakened Relic's live tuning.
        v4 -> v5: additive. The FFmpeg the user chose for recording.
        v5 -> v6: additive. How the demos are framed.
        v6 -> v7: the brow's drawn shadow, which the pitch now needs.
        v7 -> v8: additive. The listening session: the track that was
        playing, where in the queue it was, and how far into it the
        music had got.
        v8 -> v9: additive. Whether the player stays above ordinary
        windows.
        v9 -> v10: additive. The Third Encounter's reward, and the
        appearance it gives.
        """
        if from_version < 2:
            # v1 had: schema_version, volume, muted, last_directory,
            # window_geometry_b64, theme. v2 adds playlist_paths,
            # loop_mode, shuffle.
            data.setdefault("playlist_paths", [])
            data.setdefault("loop_mode", "off")
            data.setdefault("shuffle", False)
        if from_version < 3:
            # v3 adds the Skull Relic presentation mode and its state.
            data.setdefault("presentation", "classic")
            data.setdefault("skull_scale", 1.0)
            data.setdefault("skull_x", -1)
            data.setdefault("skull_y", -1)
            data.setdefault("skull_playlist_visible", False)
            data.setdefault("skull_playlist_x", -1)
            data.setdefault("skull_playlist_y", -1)
            data.setdefault("skull_playlist_w", 0)
            data.setdefault("skull_playlist_h", 0)
            data.setdefault("skull_debug_overlay", False)
        if from_version < 4:
            # v4 adds the Awakened Relic's live tuning. It is a
            # dictionary of the option names and their values; an
            # empty one means "all the defaults".
            data.setdefault("skull_relic_options", {})
        if from_version < 5:
            # v5 adds the FFmpeg the user chose to record with. An
            # empty one means "find one the usual way".
            data.setdefault("ffmpeg_path", "")
        if from_version < 6:
            # v6 adds how the demos are framed. The cinematic framing
            # is what they always were.
            data.setdefault("framing", "cinematic")
        if from_version < 7:
            # v7 turns the brow's drawn shadow on. It was off while
            # the pitch did the work on its own; now that the head
            # comes down over the socket, the shadow has to come with
            # it. The setting was never a slider, so this takes back
            # the value it had rather than adding one.
            options = data.get("skull_relic_options")
            if isinstance(options, dict):
                options["hooding"] = 0.55
        if from_version < 8:
            # v8 adds the listening session: the track that was
            # playing, where in the queue it was, and how far into it
            # the music had got. A player that has never been closed
            # cleanly has no session to remember, so these start out
            # empty.
            data.setdefault("current_track_path", "")
            data.setdefault("current_track_index", -1)
            data.setdefault("playback_position", 0.0)
            # The playlist dock has always shown, so it keeps showing.
            data.setdefault("playlist_visible", True)
        if from_version < 10:
            # v10 adds the Third Encounter's unlock, and the look it
            # gives the relic.
            data.setdefault("alien_unlocked", False)
        if from_version < 9:
            # v9 adds whether the player stays above ordinary windows.
            # It was never asked to, so it does not.
            data.setdefault("always_on_top", False)
        data["schema_version"] = SCHEMA_VERSION
        return data
