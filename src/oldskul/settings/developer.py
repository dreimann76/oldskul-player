"""The developer's settings: kept apart from the player's.

There are two kinds of thing in this player: what the player has
found, and what a developer has set up to look at.  They are kept in
different files, because one of them is a record of a person's
progress and the other is a bench.

The player's progress lives in ``config.json`` and is written out when
something is found.  **Nothing in this file is a player's progress**,
and nothing here can unlock a ritual, change what the relic is
wearing, or take anything away: the developer's settings are a way
of changing how the game is *played*, and never what it has *given*.

The developer's settings are remembered between runs, so that a
developer does not have to set the same numbers up every morning.
There is a **Reset to Defaults** beside them.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

#: The file the developer's settings are kept in, beside the player's.
FILE_NAME = "developer.json"

#: The version of the file's shape.
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Knob:
    """One setting a developer can change.

    ``kind`` is ``"text"`` for a piece of text and ``"number"`` for a
    number; a number has its own range, so that a value that would
    make the game unplayable is refused with a message that says so.
    """

    #: The setting's key, as it is stored.
    key: str

    #: What the panel calls it.
    label: str

    #: ``"text"`` or ``"number"``.
    kind: str

    #: What it is when nothing has been set.
    default: Any

    #: The smallest a number may be.
    low: float = 0.0

    #: The largest a number may be.
    high: float = 1000.0


#: What each ritual is called in the panel.
_NAME_OF = {
    "coldskul": "ColdSkul",
    "burnskul": "BurnSkul",
}

#: The settings there are, and what they are for.
#:
#: They are a table and not a set of fields, so that the panel, the
#: settings file and the defaults cannot disagree with each other.
KNOBS: tuple[Knob, ...] = (
    # ---- The Third Encounter --------------------------------------------
    Knob(
        "encounter.round_lengths",
        "The encounter's rounds",
        "text",
        "4, 5, 6, 7",
    ),
    Knob(
        "encounter.failures_allowed",
        "The encounter's mistakes",
        "number",
        5,
        0,
        20,
    ),
    Knob(
        "encounter.input_timeout",
        "The encounter's answer clock",
        "number",
        3.0,
        0.5,
        60.0,
    ),
    Knob(
        "encounter.inter_round",
        "The moment between the rounds",
        "number",
        2.0,
        0.0,
        30.0,
    ),
    # ---- The rituals -----------------------------------------------------
    Knob(
        "coldskul.hold",
        "coldskul: holding a rune to start",
        "number",
        1.0,
        0.05,
        30.0,
    ),
    Knob(
        "coldskul.clue_step",
        "ColdSkul: a rune of the clue",
        "number",
        0.62,
        0.05,
        10.0,
    ),
    Knob(
        "coldskul.clue_gap",
        "ColdSkul: the gap between runes",
        "number",
        0.22,
        0.0,
        10.0,
    ),
    Knob(
        "coldskul.clue_tail",
        "ColdSkul: the last rune",
        "number",
        0.5,
        0.0,
        10.0,
    ),
    Knob(
        "coldskul.sweep",
        "ColdSkul: the sweep across the jaw",
        "number",
        1.6,
        0.1,
        30.0,
    ),
    Knob(
        "burnskul.hold",
        "burnskul: holding a rune to start",
        "number",
        1.0,
        0.05,
        30.0,
    ),
    Knob(
        "burnskul.clue_step",
        "BurnSkul: a rune of the clue",
        "number",
        0.62,
        0.05,
        10.0,
    ),
    Knob(
        "burnskul.clue_gap",
        "BurnSkul: the gap between runes",
        "number",
        0.22,
        0.0,
        10.0,
    ),
    Knob(
        "burnskul.clue_tail",
        "BurnSkul: the last rune",
        "number",
        0.5,
        0.0,
        10.0,
    ),
    Knob(
        "burnskul.sweep",
        "BurnSkul: the sweep across the jaw",
        "number",
        1.6,
        0.1,
        30.0,
    ),
)

#: The settings, by their key.
BY_KEY: dict[str, Knob] = {knob.key: knob for knob in KNOBS}


@dataclass
class DeveloperSettings:
    """The developer's settings, as they are at this moment."""

    #: The values, by their key.  A key that is not here has its
    #: default.
    values: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str) -> Any:
        """The value of a setting, or its default."""
        knob = BY_KEY.get(key)
        if knob is None:
            raise KeyError(f"there is no setting called {key!r}")
        value = self.values.get(key, knob.default)
        if knob.kind == "number":
            return float(value)
        return str(value)

    def set(self, key: str, value: Any) -> Any:
        """Set a setting, and say what it is now.

        Raises :class:`ValueError` when the value is not one the
        setting can take.
        """
        knob = BY_KEY.get(key)
        if knob is None:
            raise KeyError(f"there is no setting called {key!r}")
        if knob.kind == "number":
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{knob.label} must be a number") from None
            if not (knob.low <= number <= knob.high):
                raise ValueError(
                    f"{knob.label} must be between {knob.low:g} and "
                    f"{knob.high:g}"
                )
            self.values[key] = number
            return number
        text = str(value).strip()
        if not text:
            raise ValueError(f"{knob.label} must not be empty")
        self.values[key] = text
        return text

    def reset(self) -> None:
        """Put every setting back to what it was."""
        self.values.clear()

    def as_dict(self) -> dict[str, Any]:
        """Every setting, as it is now."""
        return {key: self.get(key) for key in BY_KEY}


class DeveloperSettingsManager:
    """Read and write the developer's settings.

    The file is beside the player's own, and it is written whole.
    """

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self._file = (
            Path(config_path).with_name(FILE_NAME)
            if config_path
            else _default_path()
        )
        self._settings = DeveloperSettings()
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        """Where the settings are kept."""
        return self._file

    @property
    def settings(self) -> DeveloperSettings:
        """The settings as they are at this moment."""
        return self._settings

    def load(self) -> DeveloperSettings:
        """Read the settings from the file.

        A file that is not there, or that cannot be read, is not an
        error: the defaults are the settings.
        """
        try:
            with self._lock:
                data = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        values = data.get("values")
        settings = DeveloperSettings()
        if isinstance(values, dict):
            for key, value in values.items():
                if key not in BY_KEY:
                    continue
                try:
                    settings.set(key, value)
                except ValueError:
                    # A value that is no longer sensible is ignored,
                    # and the default stands.
                    continue
        self._settings = settings
        return settings

    def save(self, settings: Optional[DeveloperSettings] = None) -> None:
        """Write the settings out."""
        settings = settings if settings is not None else self._settings
        with self._lock:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "schema_version": SCHEMA_VERSION,
                "values": settings.as_dict(),
            }
            self._file.write_text(
                json.dumps(payload, indent=2, sort_keys=True),
                encoding="utf-8",
            )

    def reset(self) -> DeveloperSettings:
        """Put every setting back to what it was, and write it out."""
        self._settings.reset()
        self.save()
        return self._settings


def _default_path() -> Path:
    """Where the developer's settings are kept by default."""
    from .manager import _default_config_path

    return _default_config_path().with_name(FILE_NAME)
