# The ritual cues, in the player

A demonstration recording of the four curated chimes as they are
played in the game.  It is made by
`scripts/demo_the_ritual_cues.py`, through the real window, with the
recorder hearing about every sound the way it hears about every other
sound.

```
demo/demo-ritual-cues.mp4
```

---

## What is in it

| | |
|---|---|
| **0.0 s** | the recording starts |
| **1.05 s** | **the initiation chime** — ColdSkul is begun by holding a rune |
| **1.62 / 2.81 / 4.09 s** | the pattern is demonstrated, in shofar notes |
| **5.55 s** | the pattern is given back, in bell notes |
| **6.17 s** | **the stage chime** — the stage is finished |
| **8.14 s** | the next stage demonstrates its pattern, and the first shofar note is at **+1.02 s** after the chime is over |

The music under it is a quiet 220 Hz drone, so that nothing in the
recording can be mistaken for the chime.

---

## What was measured

The cold chime is at **1572 Hz**, and nothing else in the recording is
near that pitch — the shofar notes are at 262, 659 and 440 Hz, and the
drone is at 220 Hz.  So the chime can be looked for in the recording
by its own pitch, and the shofar notes by theirs.

| | Where it was asked for | In the recording |
|---|---|---|
| The initiation chime | 1.05 s | 1572 Hz is **55 439 times** the level of the quiet stretch |
| The stage chime | 6.17 s | 1572 Hz is **71 767 times** the level of the quiet stretch |
| The first note of the next pattern | 8.14 s | 261.6 Hz is **918** there |

**The chime is over before the next note.**  The stage chime's own
pitch falls to a tenth of its own level at **7.12 s**, and the first
note of the next pattern is at **8.14 s** — a gap of **+1.02 s**.  The
player is not being asked to remember a pattern that has a chime
sitting on top of it.

Nothing clips: the highest sample in the file is **16 339** of 32 767.

---

## Reproducing it

```
python scripts/demo_the_ritual_cues.py
```

It writes into `build/ritual-cues/`, and the copy kept here is made
by hand from that.

To record against a track of your own, give `--music` the path to it.
