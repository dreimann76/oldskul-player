"""Build the skull artwork with the donor's lower jaw, and no crown.

This is the builder that replaced the jaw, before the crown's Dagaz was
transplanted.  It is kept because the jaw-only artwork is a useful
thing to have: it is the composite the jaw was approved as, and it is
kept in the source tree as ``source/skull_base_jaw.png``.

The artwork that ships now carries both transplants, and it is
committed.  ``scripts/build_artwork.py`` is the builder for it, and
this script is a thin call into that one with the crown left out, so
that the two cannot drift apart.

    python scripts/build_jaw_artwork.py              # a candidate
    python scripts/build_jaw_artwork.py --install    # the artwork

Without ``--install`` the artwork is written to ``build/artwork/``,
outside the source tree, so that no run of this script can change the
artwork that ships by accident.  Installing the jaw-only artwork would
lose the crown's Dagaz, which is why it takes an explicit word.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_artwork  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    return build_artwork.main(["--skip-crown"] + list(argv or []))


if __name__ == "__main__":
    raise SystemExit(main())
