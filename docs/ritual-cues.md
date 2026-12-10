# The ritual cues

The rituals used to announce themselves with a cascade of struck
notes — a made tone, three of them in quick succession, which sounded
unpleasantly arcade-like.  They are now announced with **four curated
recordings**: a chime for the beginning of a ritual and a chime for
the end of a stage, one of each for each of the two rituals.

This is what went in, what was retired, and what was measured.

---

## 1. What plays, and when

| The moment | The sound | The file | Length |
|---|---|---|---:|
| ColdSkul begins | the cold initiation chime | `chime/cold-init-chime.wav` | 1.48 s |
| ColdSkul, a stage is done | the cold stage chime | `chime/cold-stage-chime.wav` | 1.28 s |
| BurnSkul begins | the burn initiation chime | `chime/burn-init-chime.wav` | 1.48 s |
| BurnSkul, a stage is done | the burn stage chime | `chime/burn-stage-chime.wav` | 1.28 s |

The four are in the package, under
`src/oldskul/skull/assets/skull_relic/sounds/chime/`, and the frozen
build collects them like every other sound.

**One cue per event.**  Nothing is stacked on a chime: the retired
cascade is not played underneath it, and no second cue is asked for at
the same moment.

### Where they are decided

`sound_for()` in `rune_sounds.py` is the one place that decides what a
moment sounds like.  It gained one purpose, `init`, and the two
existing ones now point at the chimes:

```python
if purpose in (PURPOSE_INIT, PURPOSE_COMPLETE):
    style = BURN if str(puzzle_key or "").startswith("burn") else COLD
    moment = "init" if purpose == PURPOSE_INIT else "stage"
    return f"{style}_{moment}"
```

The controller asks for the initiation chime in `_begin_puzzle()`, and
for the stage chime in `_stage_finished()` — which is where the
cascade used to be asked for.  Nothing else changed.

---

## 2. What was retired

**`cold_complete` and `burn_complete`** — the two generated cascades.
They were the only sounds in the game that were still *made* rather
than played back.

They are gone from the sound table, so they cannot be asked for and
nothing is generated into the scratch folder at run time.  The means of
making a sound is kept — a sound with no recording of it would need it
— but `SAMPLES` is empty.

---

## 3. The licences

**All three sources are CC0 1.0** — public domain dedications — and
each was confirmed on its own Freesound page, in the same way as the
bronze bell and the shofar before them.

### The Single Chime

The brief asked for this one to be checked before anything derived
from it was put in a distributed executable.

| | |
|---|---|
| **Title** | Single Chime |
| **By** | steffcaffrey |
| **Where** | [Freesound, sound 449946](https://freesound.org/people/steffcaffrey/sounds/449946/) |
| **Licence** | **CC0 1.0** (Creative Commons Zero, public domain dedication) |
| **Uploaded** | 3 December 2018 |
| **Description** | "Single chime strike from metal garden chimes. Low cut and X Noise already done 4 ya. Rode NTK mic. Hard mallet." |

The licence page states that users may "copy, modify, distribute and
perform the sound", and that this applies "even for commercial
purposes", without needing the author's permission.  **Derivative
works and redistribution are therefore covered**, and the four chimes
are derivatives of this recording — shortened, given a release, and
two of them shifted down in pitch.

### The other two

The two reserved final-unlock cues are from the same two recordings
that were auditioned in `experiments/horns/`, and their licences were
confirmed in the same way: the adharca war horn (#539956) and the
anderson91santos dark cinematic horn (#714562), both **CC0 1.0**.

### The sounds that were already in the game

| Sound | By | Where | Licence |
|---|---|---|---|
| The bronze bell | benboncan | [Freesound #62587](https://freesound.org/people/benboncan/sounds/62587/) | **CC BY 4.0** — attribution given |
| The shofar | Sauron974 | [Freesound #223368](https://freesound.org/people/sauron974/sounds/223368/) | **CC0 1.0** |
| The wrong answer | — | made from the bronze bell | — |

### Where the credits live

**`src/oldskul/skull/assets/skull_relic/sounds/LICENSES.md`** — the
credits, and what was changed to each recording, travel with the
sounds inside the shipped executable.

**`experiments/horns/reserved/README.md`** — the same for the two
cues that are held back.

---

## 4. What was changed to the chimes

**Nothing, in the app.**  The four files are used exactly as they
were supplied: 16-bit PCM, stereo, at 44.1 kHz (the cold ones) and
48 kHz (the burn ones).

The preparation was done before they arrived, and is recorded here
for the sake of the record:

* The strike was **shortened** and given a **smooth release**.
* The two lower versions were made **from the same strike**, shifted
  down: **five semitones** for the burn initiation and **three** for
  the burn stage completion.

That is measured, not taken on trust:

| Cue | The strike | Shift | Measured |
|---|---:|---:|---:|
| `cold-init-chime.wav` | 1572.5 Hz | — | 1572.5 Hz |
| `cold-stage-chime.wav` | 1572.5 Hz | — | 1572.5 Hz |
| `burn-init-chime.wav` | 1572.5 Hz | −5 semitones | 1175.0 Hz (a semitone off by 0.1) |
| `burn-stage-chime.wav` | 1572.5 Hz | −3 semitones | 1315.0 Hz (a semitone off by 0.2) |

---

## 5. The timing

**The chime has to be over before the next note of the pattern.**

The first note of a demonstration is a **shofar**, and the player
has to be able to hear it to remember the pattern they are being
shown.  So the chime has to fit the gap the game leaves.

| The moment | The gap | The cue | The margin |
|---|---:|---:|---:|
| The ritual begins | `SWEEP_SECONDS` — 1.6 s | 1.48 s | **0.12 s** |
| A stage is done | `COMPLETE_SECONDS` — 1.4 s | 1.28 s | **0.12 s** |

The puzzle's timing has **not** been changed.

The cues also **end at silence**: the loudest sample in the last
50 ms of each of them is below −74 dBFS.  There is no ring left
running into the next sound.

`tests/test_skull_ritual_cues.py` checks all of this, and checks it
*through the controller* — the chime is timed against the moment the
next stage's first shofar is actually asked for, not against a number
in a table.

---

## 6. The levels

| | Loudness | True peak | Peak |
|---|---|---|---|
| The bronze bell | −16.2 LUFS | −0.4 dBTP | |
| The shofar | −16.7 LUFS | −9.1 dBTP | |
| `cold-init-chime.wav` | **−24.1 LUFS** | −10.9 dBTP | 0.286 |
| `cold-stage-chime.wav` | **−21.8 LUFS** | −8.8 dBTP | 0.364 |
| `burn-init-chime.wav` | **−25.3 LUFS** | −5.1 dBTP | 0.549 |
| `burn-stage-chime.wav` | **−22.8 LUFS** | −4.2 dBTP | 0.594 |

Nothing clips, and nothing is near full scale.

**But the chimes are 5 to 8 LU quieter than the rune sounds**, and
they are used as they were supplied, so that is how they will be
heard.  A chime at the same volume setting as the bell will sit
behind it.  That may well be right — a chime that announced a ritual
should not shout over the notes of the pattern — but it is a
listening judgement, and it is the one thing in this increment that
was not settled by the brief.

The burn chimes have a higher crest factor than the cold ones, which
is why their loudness is lower while their peaks are higher.

---

## 7. The recording

The recorder is told a sound **by name**, and it looks the name up to
find the file.  So the file that was played is the file that goes
into the recording — and the cue in the MP4 is the cue that was
heard, at the level it was heard at.

**One thing had to be fixed.**  `mix_events()` — the path taken when a
recording holds more than 128 sounds — assumed every recording was at
44.1 kHz.  The two burn chimes are at 48 kHz, and playing them at the
wrong rate would have put them **a tone and a half out of tune**.  The
mix now reads each sound at its own rate and steps it along at the
mix's.  There is a test for it.

The ordinary path — FFmpeg given the file as an input — was always
right, because FFmpeg resamples by itself.

---

## 8. The demonstration recording

`experiments/ritual-cues/demo/demo-ritual-cues.mp4`, made through the
real window by `scripts/demo_the_ritual_cues.py`.

| | When | In the recording |
|---|---|---|
| The initiation chime | 1.05 s | 1572 Hz is **55 439 times** the level of the quiet stretch |
| The pattern, in shofar notes | 1.62 / 2.81 / 4.09 s | 262, 659 and 440 Hz are there |
| The stage chime | 6.17 s | 1572 Hz is **71 767 times** the quiet level |
| The next pattern's first note | 8.14 s | 261.6 Hz is there, **+1.02 s** after the chime is over |

The cold chime is at 1572 Hz and nothing else in the recording is near
that pitch, so the chime can be looked for by its own pitch — and the
shofar notes by theirs.  The highest sample in the file is 16 339 of
32 767: nothing clips.

**The chime is over before the next note.**  That is the measurement
that matters, and it was made on the recording rather than on the
table.

## 9. What was not done

* **The final unlock sounds are not in the player.**  They are in
  `experiments/horns/reserved/`, with their credits, and they are
  neither packaged nor played.  A 4.36 s horn and a 12.45 s swell
  are four and twelve times the 1.4 s gap there is, so they need the
  transformation and reveal timeline, which does not exist yet.
* **No environmental sounds.**  The icy wind and the blizzard for
  ColdSkul, and the catching, roaring and dying embers for BurnSkul,
  have not been chosen.  No substitute has been invented for them.
* **No sound-theme selector.**  The replacement is reversible through
  the existing mapping: point `sound_for()` at the old names and the
  old sounds come back.
* **No change to the puzzle's timing, its visual feedback, its
  sequence logic or the unlock persistence.**
* **No change to the skull artwork.**

---

## 10. The files

| File | What it is |
|---|---|
| `src/oldskul/skull/assets/skull_relic/sounds/chime/` | the four cues |
| `src/oldskul/skull/assets/skull_relic/sounds/LICENSES.md` | the credits, which travel with the sounds |
| `src/oldskul/skull/rune_sounds.py` | the mapping, and the retired cascade |
| `src/oldskul/skull/puzzle_controller.py` | the initiation cue |
| `tests/test_skull_ritual_cues.py` | the tests for all of it |
| `scripts/demo_the_ritual_cues.py` | the demonstration recording |
| `experiments/ritual-cues/` | the recording, and what was measured in it |
| `experiments/horns/reserved/` | the two cues held back, and why |
| `docs/recording.md` | the sounds table, updated |
