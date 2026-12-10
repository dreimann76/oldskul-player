"""Look at what a Final Transmission recording actually contains.

    python scripts/check_the_transmission_recording.py <recording> [track]

A recording of the revelation is only worth keeping if the sound in it
is the sound that was heard: the music stopping for the conversation,
the transmission in its place - silence and all - and the music coming
back where it left off.

**The stream's metadata says nothing about any of that.**  An audio
stream of the right length can be silent from end to end.  So the file
is decoded and the samples are looked at.

The transmission is *found* rather than assumed: the file that was
played is correlated against the whole of the recording, and the place
where the two agree best is where it is.  The silence inside it is
looked for in the recording at the place it was found, so that the
1.75 seconds of nothing is known to be nothing in the recording too
and not only in the master.

Nothing here touches the desktop or plays anything: the file is read.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _checker():
    """The encounter's checker, which has the machinery."""
    script = Path(__file__).resolve().parent / "check_the_encounter_recording.py"
    spec = importlib.util.spec_from_file_location("the_check", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main_for(argv: list[str]) -> int:
    """The check, with the arguments given."""
    check = _checker()
    recording = Path(argv[0])
    if not recording.is_file():
        print(f"There is no recording at {recording}")
        return 1
    track = Path(argv[1]) if len(argv) > 1 else None

    from oldskul.skull.rune_sounds import sample_file

    print(f"the recording is {recording}")
    samples = check.decode(recording)
    length = samples.size / check.RATE
    print(f"   it is {length:.2f} seconds long")

    # ---- The transmission -------------------------------------------------
    source = sample_file("final_transmission")
    if source is None:
        print("   the final transmission is not in the package")
        return 1
    print("\nthe final transmission:")
    piece = check.decode(source)
    score, offset = check.find(piece, samples)
    print(f"   it is found at {offset:.2f} s, agreeing at {score:.3f}")
    if score < 0.5:
        print("   THE TRANSMISSION IS NOT IN THE RECORDING")

    # ---- The silence inside it --------------------------------------------
    # The silence is 10.00 to 11.75 seconds into the file, and it is
    # exact: the samples are zero.  In the recording it has to be
    # quiet at the same place, or something has been put in it.
    print("\nthe silence inside the transmission:")
    quiet_at = offset + 10.0
    rows = check.envelope(check.decode(recording, quiet_at, 1.75))
    loudest = max((level for _when, level in rows), default=-99.0)
    print(f"   the loudest window between {quiet_at:.2f} s and "
          f"{quiet_at + 1.75:.2f} s is {loudest:.1f} dB")
    if loudest > check.SILENCE:
        print("   THERE IS SOMETHING IN THE SILENCE")
    else:
        print("   the silence is silent in the recording too")

    # ---- The music --------------------------------------------------------
    if track is not None:
        print("\nthe music:")
        # The music is looked for in the tail of the recording - after
        # the transmission - and not in the whole of it, so that the
        # loudness of the transmission cannot confuse the search.
        tail = check.decode(recording, offset + 19.0)
        music = check.decode(track, 4.0, 2.0)
        score, where = check.find(music, tail)
        print(f"   it is found at {offset + 19.0 + where:.2f} s, "
              f"agreeing at {score:.3f}")
        if score < 0.5:
            print("   THE MUSIC DID NOT COME BACK")

        # And it must not be under the transmission: the music is
        # looked for there, and it must not be there.
        under = check.decode(recording, offset + 0.5, 9.0)
        score, _where = check.find(music, under)
        print(f"   under the transmission it agrees at {score:.3f}")
        if score > 0.5:
            print("   THE MUSIC IS UNDER THE TRANSMISSION")

    print("")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    return main_for(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
