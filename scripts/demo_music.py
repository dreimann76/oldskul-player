"""Where the demonstration scripts find a piece of music to play.

    $env:OLDSKUL_DEMO_MUSIC = "D:\\Music\\One;D:\\Music\\Two"
    .\\.venv\\Scripts\\python.exe scripts\\capture_the_modes.py

Several of the scripts want a **real recording** to look at the relic
against, or to record the relic with.  Where that recording comes from
is the business of the person running the script, and it is not this
repository's business at all: a public repository should not carry
somebody's music library in its source, and a hard-coded path would
only ever have worked on one machine.

So there is no default.  ``OLDSKUL_DEMO_MUSIC`` holds a list of
folders, separated by the path separator - a semicolon on Windows -
and the first music file in the first folder that has one is used.
MP3 and FLAC are looked for, in that order.

With it unset, the scripts that need a recording say so and stop.
They do not fall back to a tone: the point of a real recording is
that it is a real recording, and a tone would quietly change what
the pictures look like.
"""

from __future__ import annotations

import os
from pathlib import Path

#: The environment variable that says where the music is.
ENV_VAR = "OLDSKUL_DEMO_MUSIC"


def demo_music_folders() -> list[Path]:
    """The folders the environment variable names."""
    raw = os.environ.get(ENV_VAR, "")
    return [
        Path(part.strip())
        for part in raw.split(os.pathsep)
        if part.strip()
    ]


def a_demo_track() -> Path | None:
    """A piece of music to play, if there is one to be had."""
    for folder in demo_music_folders():
        if not folder.is_dir():
            continue
        found = sorted(folder.glob("*.mp3")) or sorted(folder.glob("*.flac"))
        if found:
            return found[0]
    return None


def say_where_the_music_is() -> None:
    """Say how to point the scripts at a recording."""
    print(
        f"No music to play.  Set {ENV_VAR} to a folder holding the "
        f"recordings, separated by '{os.pathsep}' if there is more "
        f"than one, and run this again."
    )
