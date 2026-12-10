# The Final Transmission

Increment 2 of the Third Encounter: what the conversation is worth.

The player has found the five-note secret, heard the skull answer, and
played four rounds of the communication game.  When the last round is
answered correctly, the relic says the last thing it has to say — in a
voice that is not a voice — and it changes while it says it.  What it
becomes is **AlienSkul**, and it is wearing it for good.

---

## The soundtrack

The approved file is `sounds/encounter/final-transmission.wav`: 18.45
seconds, 32 kHz, stereo, 24-bit.

| | |
|---|---|
| The file | `final-transmission.wav` |
| Its mark (md5) | `0200a9ae9442b37827100b0de531cce5` |
| Its length | 18.45 s |
| Where it came from | the v3 audition, `experiments/third-encounter/final-v3/` |

**The file is unchanged.**  It was taken out of the audition
folder byte for byte and put into the package under a name that says
what it is.  Nothing in the code knows which audition it came from: the game
asks for `final-transmission.wav` and that is all.

The sources, the recipe that made it and the audition itself are in
`experiments/third-encounter/final-v3/`, **outside the bundle**.  The
licence and the provenance are in `sounds/LICENSES.md`.

---

## The shape of the piece

The transformation follows the soundtrack's **own position**, read from
the media player — not from a clock.  A machine that is slow, a sound
card that stutters, a window that is busy: the sight is still in step
with the sound, because both of them are reading the same thing.

The table is in `src/oldskul/skull/final_transmission.py`, and it is a
table of the **file**, not of the clock: the times are scaled to the
player's own length, so the shape is kept whatever the file turns out
to be.

| Phase | In the file | What happens |
|---|---:|---|
| Recognition | 0.00–1.14 s | One deep emerald light begins in the eyes. The jaw and the forehead answer the opening notes. Restrained. |
| Accelerating | 1.14–7.08 s | The voices come in. Both eyes get busier, the runes get livelier, the lights travel between the jaw and the forehead, and the metal goes blacker. |
| The cacophony | 7.08–10.00 s | Twelve voices at once. The eyes blaze green, the jaw runs through its patterns quickly, the forehead flares with them. The peak — and not a flat green wash. |
| **The silence** | 10.00–11.75 s | Nothing. The light falls away, the runes go out, the skull is almost still. The lights **stop where they were** and do not travel. |
| The declaration | 11.75–18.45 s | The deep five-note phrase. The eyes flare, a pulse goes through the skull, the head comes forward once and settles back, and the grade is finished. |

Each phase has its own levels, and they are tables like the phases:
the eyes, the darkening, the runes, the head's pitch, and how far the
relic has become the alien.

---

## The AlienSkul look

AlienSkul is a **mode**: it is in `PALETTES`, the relic can wear it, and
it is remembered.  It is **not** in `MODES`, so the ordinary options do
not offer it — the encounter is a secret, and so is the look it gives.
The selector that offers it is increment 3.

| | |
|---|---|
| Nearly black, textured bronze | `bronze_grade` (0.26, 0.40, 0.34) — the texture, the cracks and the engraving are all still there |
| Charcoal and forest-green shadows | `shadow` (1, 3, 2) |
| Rich emerald illumination | `key` (0.20, 0.95, 0.55), `heart_core` (46, 196, 116) |
| Phosphor-green highlights | `heart_glow` (120, 246, 168), `heart_bevel` (140, 248, 182) |
| Restrained pale mint | `heart_reflection` (168, 255, 198) |

**The encounter wears the look only part of the way** — 45% of the way —
and the transmission is where the rest of it is.  That is deliberate:
the encounter shows that something is happening, and the transmission
is where the change is finished.  What moves is the bronze's grade, so
the metal goes blacker and the green comes out of it.

> The *dormant* relic is bronze in every mode — the grade is only
> applied to artwork that is being darkened, and a sleeping relic is
> not darkened.  That is how Blizzard and Inferno have always behaved,
> and AlienSkul is no different.  The alien look is what the player
> sees while the relic is awake, and during the encounter.

---

## The unlock

The reward is recorded **when the conversation is won**, before the
transmission is even started:

```
the encounter is won  →  alien_unlocked = True, relic_mode = AlienSkul
                      →  the settings are written out
                      →  the transmission starts
```

A transmission that cannot be played — the file missing, the player
stopping it, the window going away — does not take the reward away.
The unlock is in the settings (`alien_unlocked`, schema version 10),
and it survives a restart.

It survives a restart: the relic comes back **wearing** the look, not
merely remembering that it was earned.  A look that was never earned is
not put on — a settings file edited by hand must not give the player
the alien look.

Forgetting everything forgets it too: `reset_puzzle_progress` clears
the unlock and puts the relic back to the standard look.

**Selecting another mode does not erase it.**  The unlock and the
appearance are two different things, and only the appearance changes
when the player chooses a look.

---

## The music

The encounter stopped the music.  The transmission is played **over
that pause** — it does not stop the music again, and it does not put
it back at the end of the encounter either.  There is one pause and
one fade.

When the transmission is over, the music comes back with the
**encounter's own fade** — 0.4 seconds, at the level the player chose,
which is never changed.  A music that was already paused stays paused;
a music the player stopped stays stopped.

**A player's own command comes first.**  A stop, a pause, a change of
track or a play during the transmission stops it, and the music is
left where the player put it.  What has been earned is not taken back.

---

## The recording

The transmission is a sound like any other, so the recorder is given
it: the file that was played, at the moment it was heard, at the level
it was heard at.  A transmission that is stopped is cut short in the
recording too.

What is in the recording is **measured**, not assumed:

```
the final transmission:
   it is found at 51.51 s, agreeing at 0.992

the silence inside the transmission:
   the loudest window between 61.51 s and 63.26 s is -180.0 dB
   the silence is silent in the recording too
```

The 1.75 seconds of silence are **exact** in the master and they are
exact in the recording: nothing is put in them, and no phantom music
is under the transmission.

`scripts/check_the_transmission_recording.py` does the check.

---

## The pictures

They are in `docs/images/transmission/`:

| | |
|---|---|
| `00-the-conversation.png` | the conversation, before the reward |
| `01-recognition.png` | the first voice, and the first light in the eyes |
| `02-accelerating.png` | the voices coming in, the metal going blacker |
| `03-cacophony.png` | the peak — and the eye's own geometry still under it |
| `04-the-silence.png` | the light gone, the skull almost still |
| `05-the-declaration.png` | the deep five-note phrase |
| `06-the-relic-is-alien.png`, `07-alien-skul.png` | the finished look |
| `the-looks-compared.png` | standard, blizzard, inferno and AlienSkul side by side |

The text in the eye readouts comes out as blocks in the pictures that
were taken offscreen: the offscreen platform has no fonts to draw
with.  The ones taken with the real platform have real text.

---

## The files

| | |
|---|---|
| `src/oldskul/skull/final_transmission.py` | the transmission: the player, the phases, the levels |
| `src/oldskul/skull/palette.py` | the AlienSkul palette |
| `src/oldskul/skull/encounter.py` | the hand-over: the reward may take the music over |
| `src/oldskul/skull/window.py` | the wiring: the sight, the unlock, the recorder |
| `src/oldskul/audio/silent.py` | the switch that silences everything |
| `tests/test_skull_final_transmission.py` | the twenty-six tests of the reward |
| `scripts/play_the_transmission.py` | plays it through, and records it |
| `scripts/check_the_transmission_recording.py` | looks inside the recording, and measures it |
| `scripts/capture_the_modes.py` | the four looks, awake and dormant |
| `scripts/compare_the_looks.py` | the four looks on one picture, to be compared |
| `scripts/probe_the_encounter.py` | plays the encounter **inside the frozen build**, and the transmission with it |

---

## Nothing is heard

The tests must not make a sound, and neither must a script that is
being run on someone's machine while they are working.  The music was
already a mock in the tests; the **sound effects** were not, and the
relic's voice is one.  Now every sound effect in the tests is a
silent one, and there is one switch for the rest:

```
$env:OLDSKUL_SILENT = "1"
```

It is honoured by the music, by the rune sounds, by the relic's voice
and by the transmission's own soundtrack.  **The recordings are not
affected**: a recording is made from the files that were played, mixed
at the level they were played at, and not from what came out of the
speakers.

---

## What was not done

- **The hidden appearance selector** was increment 3, and it is now
  here: the note on the forehead opens it, and the Final Transmission
  can be replayed from it on its own.  AlienSkul is still not in the
  ordinary options, and nothing in the interface says that it exists.
  See `docs/appearances.md`.
- **The conversation's difficulty** was not touched: it is still the
  developer's tools, and the rounds and the mistakes are as they were.
- **The artwork** was not changed.  The production PNG is
  byte-identical, and nothing in the build regenerates it.
- **The alien look is not a new renderer.**  It is a palette, and the
  one renderer that was already there draws it.
