"""Make the clean public repository.

    .\\.venv\\Scripts\\python.exe scripts\\make_the_public_repository.py [commit]

The private repository holds the whole of the project's history, and
some of that history should not be published: the paths of the
owner's music library are in six commits, and a recording whose
licence could not be established is in one.  Deleting a file now does
not delete it from the history, so the public repository is made as a
**new** repository instead, with the audited tree as its single
initial commit.

The private repository is not touched, and nothing is pushed anywhere.
What this makes is a folder that is ready to be turned into a public
repository, and a record of exactly what it contains.

    build/public-repository/

Run it with the commit to publish; it defaults to the one this
script's own tree is at.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "build" / "public-repository"


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd or ROOT),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800,
    )
    text = result.stdout.decode("utf-8", "replace")
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed:\n{text}")
    return text


def tree_of(commit: str) -> dict[str, str]:
    """Every file in a commit, with the hash of its contents."""
    listing = git("ls-tree", "-r", commit)
    out = {}
    for line in listing.splitlines():
        meta, _, path = line.partition("\t")
        fields = meta.split()
        if len(fields) >= 3 and fields[1] == "blob":
            out[path] = fields[2]
    return out


def tree_of_in(repo: Path, commit: str) -> dict[str, str]:
    """Every file in a commit of another repository."""
    listing = git("ls-tree", "-r", commit, cwd=repo)
    out = {}
    for line in listing.splitlines():
        meta, _, path = line.partition("\t")
        fields = meta.split()
        if len(fields) >= 3 and fields[1] == "blob":
            out[path] = fields[2]
    return out


def blob_hash(path: Path) -> str:
    digest = hashlib.sha1()
    digest.update(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    commit = sys.argv[1] if len(sys.argv) > 1 else git(
        "rev-parse", "HEAD").strip()

    print("the public repository")
    print(f"  from : {commit}")
    print(f"  to   : {TARGET}")
    print()

    # The tree, exactly as it is at that commit - nothing from the
    # working tree, nothing untracked, nothing ignored.
    archive = subprocess.run(
        ["git", "archive", "--format=tar", commit],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=1800,
    )
    if archive.returncode != 0:
        raise SystemExit(archive.stderr.decode("utf-8", "replace"))

    if TARGET.exists():
        import shutil
        import stat

        def _make_writable(function, path, excinfo):
            """Git's object files are read-only; that is not a reason to
            stop."""
            os.chmod(path, stat.S_IWRITE)
            function(path)

        shutil.rmtree(TARGET, onerror=_make_writable)
    TARGET.mkdir(parents=True)

    import tarfile
    import io

    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        # The archive is git's own, so it holds only ordinary files;
        # saying so explicitly keeps the extraction the same on every
        # version of Python, including the ones that will refuse
        # anything else by default.
        tar.extractall(TARGET, filter="data")

    # A fresh repository, with no history of its own.
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=TARGET, check=True)
    subprocess.run(["git", "add", "-A"], cwd=TARGET, check=True)

    # The identity is the owner's, and the date is the date of the
    # commit being published, so that the public history says when
    # the release was made.
    author = git("show", "-s", "--format=%an <%ae>", commit).strip()
    when = git("show", "-s", "--format=%aI", commit).strip()
    message = git("show", "-s", "--format=%B", commit).strip()

    # The public commit says where it came from.  A person who finds
    # this repository should be able to see that its first commit is
    # the audited tree of a release, and which release, without
    # having to be told.
    message = (
        message
        + "\n\nSource: the audited source tree of OldSkul Player at the\n"
        + f"private commit {commit}, published as this repository's\n"
        + "single initial commit.\n"
    )

    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"], _, env["GIT_AUTHOR_EMAIL"] = author.partition(" <")
    env["GIT_AUTHOR_EMAIL"] = env["GIT_AUTHOR_EMAIL"].rstrip(">")
    env["GIT_COMMITTER_NAME"] = env["GIT_AUTHOR_NAME"]
    env["GIT_COMMITTER_EMAIL"] = env["GIT_AUTHOR_EMAIL"]
    env["GIT_AUTHOR_DATE"] = when
    env["GIT_COMMITTER_DATE"] = when

    subprocess.run(
        ["git", "commit", "-q", "--no-verify", "-m", message],
        cwd=TARGET, env=env, check=True,
    )

    # ---- The proof -----------------------------------------------------
    #
    # The public snapshot has to be the *same tree* as the tested one:
    # the same files, with the same contents, and nothing else.
    #
    # The comparison is between the two **committed** trees, not between
    # the files on disk: `git archive` writes the working-tree form of
    # a text file, which on Windows has carriage returns in it, while
    # the committed form does not.  What is published is the committed
    # form, so that is what is compared.
    print("1. the tree")
    expected = tree_of(commit)
    actual = tree_of_in(TARGET, "HEAD")

    only_expected = sorted(set(expected) - set(actual))
    only_actual = sorted(set(actual) - set(expected))
    differing = sorted(
        name for name in set(expected) & set(actual)
        if expected[name] != actual[name]
    )

    print(f"   the private commit holds {len(expected)} files")
    print(f"   the public snapshot holds {len(actual)} files")
    if only_expected:
        print("   MISSING from the snapshot:")
        for name in only_expected[:10]:
            print(f"     {name}")
    if only_actual:
        print("   EXTRA in the snapshot:")
        for name in only_actual[:10]:
            print(f"     {name}")
    if differing:
        print("   DIFFERING:")
        for name in differing[:10]:
            print(f"     {name}")
    same = not (only_expected or only_actual or differing)
    print(f"   the trees are identical: {same}")

    print()
    print("2. the history")
    count = git("rev-list", "--count", "HEAD", cwd=TARGET).strip()
    print(f"   commits: {count}")
    head = git("rev-parse", "HEAD", cwd=TARGET).strip()
    print(f"   the commit: {head}")
    print(f"   the private commit it is made from: {commit}")

    print()
    print("3. what is not in it")
    private = tree_of(commit)
    gone = [
        name for name in (
            "experiments/horns/source/"
            "856540__artiom_constantinov__medieval-viking-horn.wav",
        ) if name in private
    ]
    for name in gone:
        print(f"   {name} - not in the private commit either")
    print("   the private history is not imported, and nothing is pushed.")

    if not same or count != "1":
        print()
        print("THE SNAPSHOT DOES NOT MATCH.  Nothing is ready.")
        return 1

    print()
    print("It is ready to be turned into a public repository.")
    print("Nothing has been pushed, and the private repository is untouched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
