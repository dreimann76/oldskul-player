# The developer's panel

A bench, not a menu.

The panel is opened by **Ctrl+Shift+F12** while the Skull Relic
window has the focus, and by nothing else.  There is no environment
variable to set, nothing to install and nothing to write down: the
key is the whole of the gate, and it works in the packaged player
exactly as it does in the source tree.

```powershell
.\dist\oldskul.exe
```

---

## What is in it

The three rituals — ColdSkul, BurnSkul and the Third Encounter — and,
for each of them, the numbers that decide how the game is *played*.

| | The knobs |
|---|---|
| **ColdSkul** | how long a rune is held to start it, how long each rune of a clue is lit, the gap between them, how much longer the last one is, and how long the sweep across the jaw is |
| **BurnSkul** | the same |
| **The Third Encounter** | the rounds, the mistakes, the answer clock, and the moment between the rounds |

The encounter's rounds and mistakes go through **the existing
controls** — the same setters the encounter itself uses — so there is
one place the difficulty is set and one place it is checked.

Beside the settings there are the **actions**: start a ritual, start
the encounter without finding the secret, jump to a stage, show the
clue again, preview an awakening, give up on the attempts, and — after
asking — take every secret back.

There is a **Reset to Defaults** beside them.

And there is a **Developer** group with the **debug overlay** in it —
the one that draws the relic's layout regions and where the pointer
is.  It used to be in the relic's own right-click menu, which is the
one place a player is sure to look; it is a development aid, so it
lives here with the rest of them.  The overlay is put out again when
the panel is closed: it is not a look the player should find
afterwards.

---

## What is kept apart

The developer's settings are **not** the player's progress.

| | |
|---|---|
| `config.json` | what the player has found: the rituals, the look the relic is wearing, the volume, the queue |
| `developer.json` | how a developer has the game set up to play |

The panel **cannot** unlock a ritual, cannot change what the relic is
wearing, and cannot take anything away.  It changes how the game is
played, and never what it has given.

The developer's settings are remembered between runs, so that a
developer does not have to set the same numbers up every morning,
and there is a Reset to Defaults beside them.

---

## What is not advertised

The panel is not in a menu, it has no tooltip, and the ordinary
options do not offer it.  A player who does not know it is there is
not shown it.

(The ordinary options do not have the developer's **tools** in them
either.  They used to, behind a switch that is off by default; they
are in the panel now, and the panel is the only place that has them.
The ordinary options say nothing about the rituals, the conversation,
the appearances or the resets — before anything has been found, and
after.)

---

## The picture

`docs/images/developer/the-developer-panel.png` is the panel, with
the player's own theme on it.

---

## The files

| | |
|---|---|
| `src/oldskul/skull/developer_panel.py` | the panel |
| `src/oldskul/settings/developer.py` | the settings, and the table of the knobs |
| `src/oldskul/skull/puzzle_controller.py` | `PuzzleTimings`: the timings a ritual is played at |
| `src/oldskul/skull/encounter.py` | the encounter's clock and its moment, as numbers |
| `tests/test_skull_developer_panel.py` | the nineteen tests of the gate, the settings, the separation and the overlay |
