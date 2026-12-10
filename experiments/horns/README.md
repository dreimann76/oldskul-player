# The horn audition

A sound-design experiment, and nothing more.  **Nothing here is used
by OldSkul Player yet.**  These are files to listen to, and a
measurement of them, so that a decision can be made about which horn
should replace the generated completion cascades.

The question put was what a real horn should sound like at the three
moments of a ritual: when the ritual begins, when a stage is finished,
and when the last stage is finished.

---

## What is not here, and why

**The medieval viking horn is not redistributed.**  Its Freesound
page does not state its licence in the page itself, and it could not
be confirmed from the source, so it is not published - neither the
original recording nor the candidates cut from it, since an excerpt of
a recording is a copy of it.

The three recordings this audition compared are all Creative Commons,
and the two whose licences could be checked against their source
pages are here in full:

| | Where | Licence | Here? |
|---|---|---|---|
| The medieval viking horn | [Freesound #856540](https://freesound.org/people/artiom_constantinov/sounds/856540/) | recorded here as CC0; **not confirmed at the source** | **no** |
| The war horn, dark cinematic | [Freesound #714562](https://freesound.org/people/anderson91santos/sounds/714562/) | **CC0 1.0**, checked against the source page | yes |
| The war horn | [Freesound #539956](https://freesound.org/people/adharca/sounds/539956/) | **CC0 1.0**, checked against the source page | yes |

The horn that actually ships is the dark cinematic one, and it is
credited in the licence file that travels inside the player.

The scripts that cut the candidates still work; they want the
recording to be in `source/` first.

---

## The sources

All three were supplied for this audition.  Two of them are **CC0 1.0**
- public domain dedications - confirmed against their source pages -
and no attribution is required by that licence.  It is given anyway,
because the credit is part of the record
of where the sound came from.

### 1. The medieval viking horn

| | |
|---|---|
| **Title** | medieval viking horn |
| **By** | Artiom_Constantinov |
| **Where** | [Freesound, sound 856540](https://freesound.org/people/artiom_constantinov/sounds/856540/) |
| **Licence** | **CC0 1.0** (Creative Commons Zero, public domain dedication) |
| **Uploaded** | 1 June 2026 |
| **Description** | "recorded with Sennheiser MKE 600 + zoom h6" |
| **Original file** | `source/856540__artiom_constantinov__medieval-viking-horn.wav` (md5 `0ea842e62f6e65cb1d313e514969f5a4`) |

### 2. The war horn, dark cinematic

| | |
|---|---|
| **Title** | War Horn Dark Cinematic Sound Effect |
| **By** | anderson91santos |
| **Where** | [Freesound, sound 714562](https://freesound.org/people/anderson91santos/sounds/714562/) |
| **Licence** | **CC0 1.0** (Creative Commons Zero, public domain dedication) |
| **Uploaded** | 10 December 2023 |
| **Description** | "War Horn Dark Cinematic Sound Effect" |
| **Original file** | `source/714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a` (md5 `046a64ae0f219662013a03acf9bc027e`) |

### 3. The war horn

| | |
|---|---|
| **Title** | war horn.wav |
| **By** | adharca |
| **Where** | [Freesound, sound 539956](https://freesound.org/people/adharca/sounds/539956/) |
| **Licence** | **CC0 1.0** (Creative Commons Zero, public domain dedication) |
| **Uploaded** | 16 October 2020 |
| **Description** | "Ancient war-horn type sound, made with plastic water pipe. Recorded on Samsung phone, reverb added in Audacity." |
| **Original file** | `source/539956__adharca__war-horn.wav` (md5 `c8b860a012504542b80cba7f374647ca`) |

The licences were confirmed on the source pages, in the same way as
the bronze bell and the shofar before them.

The three originals are included **unchanged**, byte for byte, so that
the licences' terms are satisfied and so that they can be checked
against what was supplied at any time.

### What was changed, and what was not

**Changed.**  The excerpts were cut, faded at the edges, and brought
to a common loudness.  Nothing else.

**Not changed.**  The recordings themselves are untouched.  There is
no reverb, no equalisation, no denoising, no pitch shift, no
synthetic partials, no artificial warble, and no synthetic arpeggio or
electronic tone anywhere in this set.  Every sound here is a piece of
a real horn being blown.

The loudness was set with a **plain gain**, measured rather than
guessed: the loudness of each cut excerpt was read with `ebur128`, and
the difference between that and the target was applied.  Where the
result would have come too close to full scale, a true-peak limiter
was put in - which happened to be needed for one candidate and no
other.

---

## The three instruments, as measured

| | The viking horn | The dark cinematic horn | The war horn |
|---|---|---|---|
| Length | 53.98 s | 12.45 s | 4.36 s |
| Format | 48 kHz mono 24-bit | 44.1 kHz stereo AAC | 44.1 kHz stereo 16-bit |
| Peak | 0.943 | 0.799 | 0.388 |
| Structure | **13 separate calls** with real silence between them | **one long swell**, no silence in it | **one short call** with a reverberant tail |
| Fundamental | **232 Hz** (three lines at 230 / 232 / 234) | **78 Hz** | **308 Hz** (three lines at 306 / 308 / 310) |
| Partials | harmonic, 1 : 2 : 3 | 2×, 6×, 7×, 10×, 11× all strong | 2× at 0.149 |
| Character | a real instrument, played thirteen times | dark, dense, cinematic | an older, rougher horn, with a room on it |

The viking horn is the only one of the three that was played as a
series of separate calls, and that is what makes it usable: each call
can be taken on its own, and the silence between two calls is real
silence, not a fade.

The dark cinematic horn is one swell with no silence in it at all.  It
can only be shortened from the front.

---

## The timing constraint

This is the thing that has to be known before anything is chosen, and
it is in the game's own code rather than in the audio.

| Moment | What happens next | The gap |
|---|---|---|
| The ritual begins | a sweep across the jaw (`SWEEP_SECONDS`), then the first note of the demonstration | **1.6 s** |
| A stage is finished | the next stage's demonstration begins (`COMPLETE_SECONDS`) | **1.4 s** |
| The last stage is finished | nothing follows it | no limit |

The first note of a demonstration is a **shofar note that the player
has to hear**, because it is the pattern they are being asked to
remember.  A horn that is still sounding when that note arrives will
sit on top of it.

So the practical rule is this:

> **A stage-completion horn has 1.4 seconds before it has to stop,
> and a ritual-initiation horn has 1.6 seconds.**

That is in tension with the request for a "restrained ceremonial horn
phrase, ideally 1-3 seconds".  The candidates below are marked with
whether they fit the gap they have, so that the choice can be made
with the constraint in view rather than by accident.

Two ways out, and both are the user's to pick:

1. **Choose a candidate that fits.**  Five of the eighteen fit; the
   other seven that have a gap to fill run over it.
2. **Let the horn run over the gap.**  A horn that is still ringing
   into the next stage's first note may sound ceremonial - a real
   horn call would be heard over the beginning of the next one - or it
   may make the first note of the pattern hard to hear.  That is a
   listening judgement, and it is exactly why the long candidates are
   in the set.

The puzzle timing itself has not been changed, and should not be.

---

## The candidates

Eighteen of them: three for each of the six moments.  They are in
`candidates/`.

### ColdSkul - the ritual begins

*Short, natural Viking horn call.*  All three are the viking horn.
The first two fit the 1.6 s gap; the third does not.

| | File | Length | Source | The gap | What it is |
|---|---|---|---|---|---|
| a | `cold-init-a-short-blast.wav` | 0.94 s | viking | fits | the short blast the player made between two long calls - a whole call, and the shortest one in the recording |
| b | `cold-init-b-rising.wav` | 1.48 s | viking | fits | the first call in the recording, up to the moment it is loudest |
| c | `cold-init-c-whole-call.wav` | 2.10 s | viking | over by 0.50 s | the last call in the recording, whole, with its own ending |

### ColdSkul - a stage is finished

*A restrained ceremonial horn phrase.*  The first two are the natural
length of a viking horn phrase and both run over the gap; the third
is a different instrument, cut short so that it finishes in time.

| | File | Length | Source | The gap | What it is |
|---|---|---|---|---|---|
| a | `cold-stage-a-one-call.wav` | 3.08 s | viking | over by 1.68 s | a single call, let go the way the horn lets go |
| b | `cold-stage-b-the-pair.wav` | 3.44 s | viking | over by 2.04 s | the recording's own two-blast phrase: the short call and the long one that follows it |
| c | `cold-stage-c-the-war-horn.wav` | 1.36 s | war horn | fits | the war horn and its room, cut short so that it finishes inside the gap |

### BurnSkul - the ritual begins

*A shortened dark horn call.*  The dark cinematic horn is one swell
with no silence in it, so it can only be shortened from the front:
these are three lengths of the same natural call.  The first two fit
the 1.6 s gap.

| | File | Length | Source | The gap | What it is |
|---|---|---|---|---|---|
| a | `burn-init-a-short.wav` | 1.15 s | dark | fits | the dark horn, from its own attack, cut short |
| b | `burn-init-b-medium.wav` | 1.60 s | dark | fits | the same call, a little longer |
| c | `burn-init-c-to-the-peak.wav` | 2.10 s | dark | over by 0.50 s | the same call, through its peak |

### BurnSkul - a stage is finished

*Heavier and more ominous.*  All three run over the gap.

| | File | Length | Source | The gap | What it is |
|---|---|---|---|---|---|
| a | `burn-stage-a-from-the-attack.wav` | 2.90 s | dark | over by 1.50 s | the swell from its attack through its peak |
| b | `burn-stage-b-the-heavy-body.wav` | 3.00 s | dark | over by 1.60 s | the heavy middle of the swell, cut out of it, with no rise |
| c | `burn-stage-c-the-war-horn.wav` | 2.66 s | war horn | over by 1.26 s | the war horn and its room - a rougher and older-sounding horn than the dark one |

### ColdSkul - the last stage is finished

*Something fuller and more atmospheric.*  Nothing follows these, so
nothing is cut short.

| | File | Length | Source | What it is |
|---|---|---|---|---|
| a | `cold-final-a-one-long-call.wav` | 3.04 s | viking | the viking horn at full length |
| b | `cold-final-b-two-calls.wav` | 7.66 s | viking | the first two calls of the recording, with the real silence between them left in |
| c | `cold-final-c-the-war-horn.wav` | 4.30 s | war horn | the war horn whole, with the reverberance it was recorded with |

### BurnSkul - the last stage is finished

*A fuller section of the Dark Cinematic War Horn.*

| | File | Length | Source | What it is |
|---|---|---|---|---|
| a | `burn-final-a-the-peak.wav` | 3.30 s | dark | the dark horn through its peak |
| b | `burn-final-b-the-body.wav` | 6.30 s | dark | the whole body of the swell |
| c | `burn-final-c-the-whole-swell.wav` | 11.90 s | dark | the whole thing, through its long tail |

---

## The measurements

Every candidate is at **-16.0 LUFS**, which is where the game already
is: the bronze bell measures -16.2 LUFS and the shofar -16.7.  The
three instruments will therefore sit together rather than one of them
sitting on top of the others.

| | Loudness | True peak |
|---|---|---|
| The bronze bell (in the game) | -16.2 LUFS | -0.4 dBTP |
| The shofar (in the game) | -16.7 LUFS | -9.1 dBTP |
| **The eighteen candidates** | **-16.0 LUFS** | **-2.3 to -9.5 dBTP** |

No candidate reaches within 2 dB of full scale, and none of them
clips.  One of them (`burn-init-a-short`) needed a true-peak limiter
to get there; the other seventeen did not.

Every candidate **starts and ends at silence** - below -40 dBFS, with
the first and last sample themselves at zero - so that none of them
can click when it is played.

### The previews

| File | What is in it |
|---|---|
| `preview/cold-init.wav` | the three ColdSkul initiation candidates |
| `preview/cold-stage.wav` | the three ColdSkul stage-completion candidates |
| `preview/burn-init.wav` | the three BurnSkul initiation candidates |
| `preview/burn-stage.wav` | the three BurnSkul stage-completion candidates |
| `preview/cold-final.wav` | the three ColdSkul final candidates |
| `preview/burn-final.wav` | the three BurnSkul final candidates |
| `preview/all-the-candidates.wav` | all eighteen, in order (87.8 s) |
| `preview/CUES.txt` | which candidate is which, and when it starts |

Each candidate is **1.5 seconds** after the one before it.  The cue
sheet gives the start time of every one.

---

## What could not be decided by measuring

Three things, and all three are listening judgements.

**Does a horn running over the gap into the next stage's first clue
note help or hurt?**  This is the central question in the set, and it
is the reason the long candidates are here.  The measurement can only
say how long the overlap is.

**Does the war horn sound ceremonial or does it sound like a
water pipe?**  It was made with a plastic water pipe and it has a
room on it.  That is either an asset or a liability, and it is a
judgement about the game's world, not about the sound.

**Does the dark cinematic horn read as a horn at all?**  Its
fundamental is at 78 Hz and most of its energy is in partials at 6×, 7×,
10× and 11× - it is a swell more than it is an instrument.  It may
read as ominous and ceremonial, or it may read as a film effect.  The
name of the source is a warning.

---

## The files

```
source/                    the three originals, unchanged
candidates/                the eighteen excerpts
preview/                   the six previews, the whole set, and the cue sheet
look_at_the_source.py      describes the three recordings
find_the_calls.py          finds the calls inside them
show_the_region.py         the fine shape of any stretch of a source
make_the_candidates.py     cuts the eighteen candidates
make_the_previews.py       builds the previews
measure_loudness.py        the loudness measurement
check_the_candidates.py    checks all of it
```

### Reproducing it

```
python experiments/horns/look_at_the_source.py
python experiments/horns/find_the_calls.py
python experiments/horns/make_the_candidates.py
python experiments/horns/make_the_previews.py
python experiments/horns/check_the_candidates.py
```

`check_the_candidates.py` exits non-zero if anything is wrong, so it
can be used as a check.  It verifies that every candidate is where it
should be and the length it should be, that every one of them is at
the same loudness and none of them is close to clipping, that every
one starts and ends at silence, and that every preview contains
exactly the candidates it should, in the right order, with silence
between them and nothing overlapping.

The cutting needs FFmpeg.  It is found at
`C:/Program Files/Shotcut/ffmpeg.exe`, at `C:/Program Files/ffmpeg/bin/ffmpeg.exe`,
at `C:/ffmpeg/bin/ffmpeg.exe`, or on the path; or set `OLDSKUL_FFMPEG`
to point at one.  Nothing in this folder is part of the OldSkul build,
and none of it is wired into the player.

---

## The next step

This stops here.  The audition set is for listening review, and the
production executable has not been touched.

**What was chosen, afterwards.**  The audition was listened to and the
decision was made: the short **chimes** are in the player for the
beginning of a ritual and the end of a stage, and the two long horns
are held back for the awakenings.  See `docs/ritual-cues.md` for what
went in and `reserved/` for what was held back.

The final-unlock sounds are **not** in the player.  A 4.36 s horn and
a 12.45 s swell are four and twelve times the 1.4 s gap between one
stage and the next, and they need the transformation and reveal
timeline, which does not exist yet.  They are kept in `reserved/`
with their credits.

**The recording will capture the exact sample that was played.**  The
recorder does not record the sound card; it mixes the sample files
themselves into the recording, each one delayed to the moment it was
heard, at the player's own level.  So whatever horn file is chosen is
the file that will be in the recording, and a twelve-second horn will
be in it just as exactly as a quarter-second bell is.
