"""Whether the player should be quiet.

The tests must not make a sound, and neither must a script that is
being run on someone's machine while they are working.  The music is
already a mock in the tests; the *sound effects* are not, and the
relic's voice is a sound effect.

This is the one place that decides whether anything is heard.  It is
set by hand, for one run:

    $env:OLDSKUL_SILENT = "1"

Nothing is written out, and the recordings are not affected: a
recording is made from the files that were played, mixed at the level
they were played at, and not from what came out of the speakers.
"""

from __future__ import annotations

import os

#: The environment variable that silences everything.
SILENT_ENV_VAR = "OLDSKUL_SILENT"

#: The values that mean "yes".
_TRUTHY = ("1", "true", "yes", "on")


def silent() -> bool:
    """Whether nothing should be heard."""
    return os.environ.get(SILENT_ENV_VAR, "").strip().lower() in _TRUTHY


def volume(level: float) -> float:
    """A volume, or no volume at all.

    This is the level a sound is played at, after the silence has had
    its say.  Everything that makes a sound goes through here, so
    that there is one place to turn the noise off.
    """
    if silent():
        return 0.0
    return max(0.0, min(1.0, float(level)))
