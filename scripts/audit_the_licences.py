"""The licences of the packages that go into the bundle.

Every runtime dependency is listed with the licence its own metadata
says it has, so that the release notices are written from the
packages themselves rather than from memory.

    python scripts/audit_the_licences.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from importlib.metadata import distributions  # noqa: E402

#: The packages the player needs at runtime, and the ones it can do
#: without.
#:
#: PySide6-WebEngine and PySide6-Pdf are **not** in this list, and
#: they are not in the bundle either: the player uses neither, and
#: `oldskul.spec` leaves the Qt PDF module out on purpose - the
#: investigation is written down in `docs/lgpl-compliance.md`.
RUNTIME = [
    "PySide6",
    "PySide6-Essentials",
    "PySide6-Addons",
    "shiboken6",
    "mutagen",
    "tinytag",
    "winrt-runtime",
    "winrt-Windows.Foundation",
    "winrt-Windows.Foundation.Collections",
    "winrt-Windows.Media",
    "winrt-Windows.Media.Control",
    "winrt-Windows.Media.Playback",
    "winrt-Windows.Storage.Streams",
]

#: The licences that are known by their SPDX name.  Anything else is
#: printed as it is, so that it can be looked at.
SPDX = {
    "MIT": "MIT",
    "LGPL-3.0-only": "GNU Lesser General Public License v3.0 only",
    "LGPL-3.0-or-later": "GNU Lesser General Public License v3.0 or later",
    "GPL-2.0-or-later": "GNU General Public License v2.0 or later",
    "GPL-3.0-or-later": "GNU General Public License v3.0 or later",
    "PSF-2.0": "Python Software Foundation License 2.0",
    "Apache-2.0": "Apache License 2.0",
    "BSD-3-Clause": "BSD 3-Clause",
}


def main() -> int:
    found = {}
    for dist in distributions():
        name = (dist.metadata["Name"] or "").strip()
        if name:
            # A distribution may spell its name with dashes or with
            # underscores; the two are the same name.
            found[name.lower().replace("-", "_")] = dist

    print(f"{'package':<34} {'version':<12} licence")
    print("-" * 78)
    problems = []
    for name in RUNTIME:
        dist = found.get(name.lower().replace("-", "_"))
        if dist is None:
            print(f"{name:<34} {'-':<12} NOT INSTALLED")
            continue
        version = (dist.metadata["Version"] or "?").strip()
        # A modern wheel states its licence as an SPDX expression; an
        # older one puts it in the free-text field or in a classifier.
        expression = (dist.metadata["License-Expression"] or "").strip()
        raw = (dist.metadata["License"] or "").strip()
        classifiers = [
            value for value in dist.metadata.get_all("Classifier") or []
            if value.startswith("License ::")
        ]
        licence = expression or raw or "; ".join(
            value.replace("License ::", "").replace(" OSI Approved :: ", "")
            for value in classifiers
        )
        print(f"{name:<34} {version:<12} {licence or '(not stated)'}")

        # A licence the project cannot ship under is a finding, not a
        # detail.  The project itself is MIT.
        upper = licence.upper()
        if "GPL" in upper and "LGPL" not in upper:
            problems.append(
                f"{name} {version} is {licence} - a copyleft licence, and "
                "the player is MIT licensed"
            )
        elif "LGPL" in upper or "Apache" in upper or "BSD" in upper:
            problems.append(
                f"{name} {version} is {licence} - it has obligations of "
                "its own that the release notices must cover"
            )

    print()
    if problems:
        print("FINDINGS:")
        for problem in problems:
            print(f"  - {problem}")
    else:
        print("nothing to report")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
