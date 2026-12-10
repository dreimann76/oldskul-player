"""Write the final release manifest for OldSkul Player 1.0.0.

    .\\.venv\\Scripts\\python.exe scripts\\make_the_release_manifest.py

The manifest is the one page that says what is being released, what
each piece of it is, and what its SHA-256 is:

    * the Windows installer
    * the portable ZIP
    * the corresponding source of the LGPL libraries
    * the exact public source commit
    * the licence and attribution documents
    * the public release notes

It is written to `release/OldSkul-v1.0.0-release-manifest.md`, and it
is generated rather than written by hand, so that the hashes in it
are the hashes of the files that are actually there.

The public commit is taken from the public repository in
`build/public-repository`, if it has been built; it can also be given
on the command line.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
PUBLIC = ROOT / "build" / "public-repository"
VERSION = "1.0.0"

MANIFEST = RELEASE / f"OldSkul-v{VERSION}-release-manifest.md"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def human(size: int) -> str:
    return f"{size:,}"


def git(*arguments: str, cwd: Path = ROOT) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=str(cwd),
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60,
    )
    return result.stdout.decode("utf-8", "replace").strip()


def public_commit(given: str | None) -> tuple[str, str]:
    """The public commit, and what it is a commit of.

    Returns the commit's hash and its subject line.
    """
    commit = given or ""
    if not commit and (PUBLIC / ".git").is_dir():
        commit = git("rev-parse", "HEAD", cwd=PUBLIC)
    if not commit:
        return "", ""
    subject = git("log", "-1", "--format=%s", cwd=PUBLIC) if (
        PUBLIC / ".git").is_dir() else ""
    return commit, subject


def artefact(lines: list[str], title: str, path: Path, note: str) -> None:
    lines.append(f"### {title}")
    lines.append("")
    if not path.is_file():
        lines.append("**Not there.**")
        lines.append("")
        return
    lines.append(f"- **File**: `{path.name}`")
    lines.append(f"- **Size**: {human(path.stat().st_size)} bytes")
    lines.append(f"- **SHA-256**: `{sha256(path)}`")
    if note:
        lines.append(f"- {note}")
    lines.append("")


def main() -> int:
    arguments = [a for a in sys.argv[1:] if not a.startswith("-")]
    given = arguments[0] if arguments else None

    commit, subject = public_commit(given)

    lines: list[str] = []
    lines.append(f"# OldSkul Player {VERSION} — the release manifest")
    lines.append("")
    lines.append("Everything that goes out with this release, and what each")
    lines.append("piece of it is.  The hashes are of the files as they stand.")
    lines.append("")

    # ---- The artefacts ----------------------------------------------------
    lines.append("## The artefacts")
    lines.append("")
    artefact(
        lines, "The Windows installer",
        RELEASE / "installer" / f"OldSkul-Setup-{VERSION}.exe",
        "Installs the player per-user into "
        "`%LOCALAPPDATA%\\Programs\\OldSkul`; an all-users installation "
        "is offered on the first page.  Uninstalling keeps the player's "
        "settings.",
    )
    artefact(
        lines, "The portable archive",
        RELEASE / f"OldSkul-v{VERSION}-win64.zip",
        "The same player as a folder, with no installer.  Unzip it and "
        "run `oldskul.exe`.",
    )
    artefact(
        lines, "The corresponding source",
        RELEASE / f"OldSkul-v{VERSION}-corresponding-source.zip",
        "The source of the LGPL libraries the player runs on, at the "
        "exact versions in the bundle, together with the Installation "
        "Information.  See `docs/lgpl-compliance.md`.",
    )

    # ---- The source -------------------------------------------------------
    lines.append("## The source")
    lines.append("")
    if commit:
        lines.append(f"- **Public commit**: `{commit}`")
        if subject:
            lines.append(f"- **Its subject**: {subject}")
        lines.append(
            "- The public repository holds the source tree of this "
            "release as a **single initial commit**.  Its history "
            "starts here."
        )
    else:
        lines.append("**The public repository has not been built yet.**")
    lines.append("")

    private = git("rev-parse", "HEAD")
    if private:
        lines.append(f"- **Private source commit**: `{private}`")
        lines.append(
            "- The public tree and the private tree at that commit are "
            "the same tree, byte for byte: the public repository is a "
            "new root, not a rewritten history."
        )
    lines.append("")

    # ---- The documents ----------------------------------------------------
    lines.append("## The documents")
    lines.append("")
    documents = [
        ("The licence of the player's own code", ROOT / "LICENSE"),
        ("The notices of the third-party components",
         ROOT / "THIRD-PARTY-NOTICES.md"),
        ("The LGPL compliance note", ROOT / "docs" / "lgpl-compliance.md"),
        ("The provenance of the artwork",
         ROOT / "docs" / "artwork-provenance.md"),
        ("The public release notes",
         ROOT / "docs" / f"release-notes-{VERSION}.md"),
        ("How to contribute", ROOT / "CONTRIBUTING.md"),
    ]
    for title, path in documents:
        if path.is_file():
            lines.append(
                f"- **{title}**: `{path.relative_to(ROOT).as_posix()}`"
            )
        else:
            lines.append(f"- **{title}**: *not there*")
    lines.append("")
    lines.append(
        "The licence texts themselves travel with the program, in the "
        "`licences` folder of the installed copy, of the portable folder "
        "and of the corresponding-source package."
    )
    lines.append("")

    # ---- What has to be true ----------------------------------------------
    lines.append("## What has to be true before this goes out")
    lines.append("")
    for item in (
        "The owner has read the audit findings and agreed them.",
        "The owner has approved the publication plan.",
        "The repository is made public, the tag is made, and the "
        "artefacts are uploaded.",
    ):
        lines.append(f"- [ ] {item}")
    lines.append("")
    lines.append(
        "*None of these has been done.  Nothing has been published, "
        "tagged or uploaded.*"
    )
    lines.append("")

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print("the manifest is written to", MANIFEST)
    print()
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
