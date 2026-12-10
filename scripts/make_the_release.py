"""Finish a release folder: the checksums, and the archive.

The folder is built by hand - the executable and the documents are put
in place - and this makes the two things that have to be exact: the
checksums of what is in it, and the archive itself.

    python scripts/make_the_release.py release/OldSkul-v1.0.0-win64
"""

from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        ROOT / "release" / "OldSkul-v1.0.0-win64"
    )
    if not folder.is_dir():
        print(f"the folder is not there: {folder}")
        return 1

    # ---- The checksums --------------------------------------------------
    files = sorted(
        path for path in folder.iterdir()
        if path.is_file() and path.name != "SHA256SUMS.txt"
    )
    lines = []
    for path in files:
        lines.append(f"{sha256(path)}  {path.name}")
    sums = folder / "SHA256SUMS.txt"
    # Written with Unix line endings on purpose: the file is meant to be
    # read by tools that are not particular about Windows - `sha256sum
    # -c` on it, for one - and a carriage return at the end of a file
    # name is part of the name to them.
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print("the checksums:")
    for line in lines:
        print(f"  {line}")

    # ---- The archive ----------------------------------------------------
    archive = folder.parent / f"{folder.name}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zipped.write(
                    path, str(Path(folder.name) / path.relative_to(folder))
                )

    print()
    print(f"the archive: {archive}")
    print(f"  {archive.stat().st_size:,} bytes")
    print(f"  sha256 {sha256(archive)}")
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
    print(f"  it holds {len(names)} files:")
    for name in names:
        print(f"    {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
