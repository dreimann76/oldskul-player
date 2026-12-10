"""Say exactly what the PyInstaller specification collects.

    python scripts/check_what_is_packaged.py

The specification is Python, but it cannot be run as it is - it names
PyInstaller's own objects.  So the parts of it that decide *what goes
into the bundle* are taken out and run on their own: the three
functions that collect the theme files, the application icon and the
skull assets.

That is the answer to "does the bundle have the rune sounds in it,
and does it have anything in it that it should not".
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "oldskul.spec"


def collected() -> list[tuple[str, str]]:
    """The (source, destination) pairs the specification collects."""
    tree = ast.parse(SPEC.read_text(encoding="utf-8"))
    wanted = {
        "collect_theme_data",
        "collect_app_assets",
        "collect_skull_data",
    }
    body = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            body.append(node)
        elif isinstance(node, ast.Assign):
            names = {
                target.id for target in node.targets
                if isinstance(target, ast.Name)
            }
            if "PROJECT_ROOT" in names:
                body.append(node)
    if not body:
        raise SystemExit("the specification has no collectors in it")
    namespace = {"os": __import__("os")}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SPEC), "exec"),
         namespace)
    pairs = []
    for name in ("collect_theme_data", "collect_app_assets", "collect_skull_data"):
        pairs.extend(namespace[name]())
    return pairs


def main() -> int:
    pairs = collected()
    print(f"the specification collects {len(pairs)} files")

    sounds = [(src, dst) for src, dst in pairs if "sounds" in src]
    print(f"\nthe rune sounds ({len(sounds)} files):")
    for src, dst in sorted(sounds):
        print(f"  {Path(src).relative_to(ROOT)}  ->  {dst}")

    print("\nthe rest of the skull assets:")
    for src, dst in sorted(pairs):
        if "sounds" in src or "themes" in src:
            continue
        print(f"  {Path(src).relative_to(ROOT)}  ->  {dst}")

    # Nothing from the experiments, and nothing from the tree that is
    # not the player's own.  The production samples live in
    # ``sounds/shofar/`` and are wanted; the auditions live in
    # ``experiments/`` and are not.
    strays = [
        src for src, _ in pairs
        if "experiments" in src
        or "notes-long-decay" in src
        or "bronze-bell" in src
        or "shofar_master" in src
        or "shofar_gentle" in src
    ]
    print()
    if strays:
        print("THESE SHOULD NOT BE IN THE BUNDLE:")
        for src in strays:
            print(f"  {src}")
        return 1
    print("nothing from the auditions is collected")

    # The environmental beds are the one thing that must never be
    # shipped: the Pixabay licence does not allow the content to be
    # distributed on its own, and only the finished mixes may go out.
    beds = [
        src for src, _dst in pairs
        if "03_cold_wind_to_blizzard" in src
        or "07_burn_ignition_to_embers" in src
        or "wind_to_blizzard" in src
        or "ignition_to_embers" in src
    ]
    print()
    if beds:
        print("THE ENVIRONMENTAL BEDS MUST NOT BE IN THE BUNDLE:")
        for src in beds:
            print(f"  {src}")
        return 1
    print("the environmental source recordings are not collected")

    # Every sound the player needs must be there.  A destination is a
    # folder, and the file keeps its own name inside it.
    needed = []
    for position, slug in ((1, "g4"), (2, "c4"), (3, "d5"), (4, "e5"),
                           (5, "c5"), (6, "a4"), (7, "f4")):
        needed.append(f"bell/{position}-{slug}.wav")
        needed.append(f"shofar/{position}-{slug}.wav")
    needed.append("wrong/damped-metal.wav")
    for style in ("cold", "burn"):
        needed.append(f"chime/{style}-init-chime.wav")
        needed.append(f"chime/{style}-stage-chime.wav")
    needed.append("awakening/coldskul-awakening-v4.wav")
    needed.append("awakening/burnskul-awakening.wav")
    needed.append("encounter/first-contact.wav")
    needed.append("encounter/lost-contact.wav")
    inside = {
        (dst.replace("\\", "/"), Path(src).name)
        for src, dst in pairs
    }
    missing = []
    for name in needed:
        folder, filename = name.rsplit("/", 1)
        want = f"oldskul/skull/assets/skull_relic/sounds/{folder}"
        if (want, filename) not in inside:
            missing.append(name)
    print()
    if missing:
        print("MISSING FROM THE BUNDLE:")
        for name in missing:
            print(f"  {name}")
        return 1
    print(f"all {len(needed)} samples the player needs are collected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
