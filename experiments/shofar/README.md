# The shofar against the bronze bell

A sound-design experiment, and nothing more.  Nothing here is used by
OldSkul Player yet.  These are files to listen to, and a measurement
of them, so that a decision can be made about which instrument the
rune sounds should be.

The question put was whether a real ram's horn makes a better seven-note
rune instrument than the bronze bell that has already been auditioned
in [`../bronze-bell/`](../bronze-bell/).

---

## The source

| | |
|---|---|
| **Title** | Small Shofar |
| **By** | Sauron974 |
| **Where** | [Freesound, sound 223368](https://freesound.org/people/sauron974/sounds/223368/) |
| **Licence** | **CC0 1.0** (Creative Commons Zero, public domain dedication) |
| **Uploaded** | 17 March 2014 |
| **Description** | "An 18" ram's horn shofar being sounded from a few feet away. Three long blasts." Recorded on a Zoom H4n using an Earthworks SR69. 16bit / 44.1Khz WAV. |
| **Tags** | horn, instrument, jewish, middle-eastern, shofar, sound-effect, unprocessed |
| **Original file** | `source/223368__sauron974__small-shofar.wav` (md5 `7fd0850f3c4c86bfddd9b423789d39b9`) |

The licence was confirmed on the source page: **Creative Commons 0
(CC0 1.0)**.  No attribution is required by that licence.  It is given
here anyway, because it is the polite thing to do and because the
credit is part of the record of where the sound came from.

The original file is included **unchanged**, byte for byte, so that the
licence's terms are satisfied and so that the excerpt in
`source/` can be checked against it at any time.

### What was changed, and what was not

**Changed.** The second natural call (13.405–15.500 s of the
original) was cut out and pitch-shifted to the seven notes.  A
release curve was applied to let the sound go.  The two ends were
faded.  The level was set.

**Not changed.** The original recording is untouched.  There is no
reverb, no equalisation, no denoising, no de-noise, no synthetic
partials and no artificial warble.  The pitch shift is a resampling
plus a time-stretch, so every partial keeps its exact relationship to
every other one — nothing was re-synthesised.  The attack is the
recording's own.

`source/EXTRACTION-NOTES.md` records how the excerpts in `source/`
were cut, and `source/extract_shofar.py` recreates them.

---

## The two variants

Both variants are made from the same 2.095 seconds of horn, and both
keep the recording's own attack.  They differ only in how long the
note is and how much of the horn's sustain is left in it.

| | **Responsive** | **Resonant** |
|---|---|---|
| Length | 0.90 s | 1.20 s |
| For | rune clicks, and sequences played quickly | slower clue demonstrations |
| Notes | `notes-responsive/` | `notes-resonant/` |
| Demonstrations | `demo/responsive-*.wav` | `demo/resonant-*.wav` |

The seven notes, by jaw position, are the provisional mapping:

| Jaw | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Note | G4 | C4 | D5 | E5 | C5 | A4 | F4 |

### How the release was made

This is the one thing worth explaining, because it is where the
honesty of the result rests.

**The horn has no gradual release of its own.**  In the recording the
level holds steady at −13.7 dB right through to 1.9 s and then falls
17.6 dB in twenty milliseconds — the player simply stopped blowing.
That is a cut, not a fade.

The **gentle excerpt** that was supplied with the source is different:
its level falls smoothly from 0.30 s to 1.20 s, reaching −36 dB by the
end.  That fade was *designed*, not recorded — it is why the gentle
excerpt and the master differ by as much as 0.31.

So the release used here is a designed one, and it is not guessed: the
ratio between the two files, moment by moment, **is** the release
shape, and applying it to the master reproduces the supplied excerpt
to **0.0000**.

* The **resonant** variant (1.20 s) runs that shape at the speed it
  was recorded at.
* The **responsive** variant (0.90 s) runs it **1.5 times faster**,
  which is what a shorter blow does.

The two variants therefore differ in the same way as two lengths of the
same gesture — not as two different sounds.

---

## The measurements

Everything below is produced by the scripts in this folder and can be
re-run.

### The horn, as recorded

| | |
|---|---|
| Pitch | **714.00 Hz** (lines at 711.44, 714.29 and 716.01 Hz) |
| Second partial | 0.346 of the first |
| Third partial | 0.141 of the first |
| Time to speak | **182 ms** |
| Band width | 1.63 Hz |

### The seven notes

Every note, in both variants, was measured the same way.

**Responsive** (0.90 s)

| Jaw | Note | Wanted | Measured | Error | 2nd | 3rd | Rise | RMS | Peak |
|---|---|---|---|---|---|---|---|---|---|
| 1 | G4 | 392.00 | 392.22 | +1.0 c | 0.318 | 0.125 | 180 ms | 0.140 | 0.352 |
| 2 | C4 | 261.63 | 262.22 | +3.9 c | 0.316 | 0.141 | 181 ms | 0.140 | 0.352 |
| 3 | D5 | 587.33 | 587.78 | +1.3 c | 0.307 | 0.114 | 181 ms | 0.140 | 0.354 |
| 4 | E5 | 659.26 | 660.00 | +1.9 c | 0.310 | 0.117 | 179 ms | 0.140 | 0.352 |
| 5 | C5 | 523.25 | 523.33 | +0.3 c | 0.307 | 0.127 | 182 ms | 0.140 | 0.352 |
| 6 | A4 | 440.00 | 440.00 | +0.0 c | 0.299 | 0.130 | 184 ms | 0.140 | 0.353 |
| 7 | F4 | 349.23 | 348.89 | −1.7 c | 0.352 | 0.132 | 181 ms | 0.140 | 0.351 |

**Resonant** (1.20 s)

| Jaw | Note | Wanted | Measured | Error | 2nd | 3rd | Rise | RMS | Peak |
|---|---|---|---|---|---|---|---|---|---|
| 1 | G4 | 392.00 | 392.50 | +2.2 c | 0.360 | 0.125 | 180 ms | 0.140 | 0.360 |
| 2 | C4 | 261.63 | 261.67 | +0.2 c | 0.317 | 0.126 | 181 ms | 0.140 | 0.360 |
| 3 | D5 | 587.33 | 587.50 | +0.5 c | 0.297 | 0.094 | 181 ms | 0.140 | 0.362 |
| 4 | E5 | 659.26 | 660.00 | +1.9 c | 0.334 | 0.107 | 179 ms | 0.140 | 0.360 |
| 5 | C5 | 523.25 | 523.33 | +0.3 c | 0.305 | 0.108 | 182 ms | 0.140 | 0.360 |
| 6 | A4 | 440.00 | 440.00 | +0.0 c | 0.314 | 0.116 | 184 ms | 0.140 | 0.361 |
| 7 | F4 | 349.23 | 349.17 | −0.3 c | 0.313 | 0.112 | 181 ms | 0.140 | 0.360 |

**Worst pitch error: 3.9 cents** (responsive), **2.2 cents** (resonant).
Both are inaudible — a quarter of a cent is the threshold of hearing,
and three cents is well inside the width of a semitone.

**The ends.**  Every sample in both variants starts and ends at
**0.0000**.  There is no step at either end, so there is no click.

**The character survived the shift.**  The horn's own second partial
is 0.346 of the first and its third is 0.141.  After shifting — and
the C4 is shifted down by **17.4 semitones**, a factor of 0.37 — the
second partial is still 0.30–0.36 and the third still 0.09–0.14.  That
is because the shift resamples the waveform rather than the spectrum,
so every partial keeps its place.  The low notes are not synthetic
sounds wearing a horn's name; they are the horn.

**The attack was not stretched.**  The horn takes 182 ms to speak, and
the samples take 179–184 ms.  Shifting the pitch did not slow the
attack down, which was the risk.

### The runs of notes

| Demonstration | Notes told apart | Level build-up |
|---|---|---|
| responsive, all seven in jaw order | 7 of 7 | −0.0 dB |
| responsive, the five-note sequence | 5 of 5 | −0.1 dB |
| responsive, the fast five, tails overlapping | 5 of 5 | −0.1 dB |
| resonant, all seven in jaw order | 7 of 7 | −0.0 dB |
| resonant, the five-note sequence | 5 of 5 | −0.0 dB |
| resonant, the fast five, tails overlapping | 5 of 5 | −0.0 dB |

**Every note can still be told apart** — including the fast run, where
the horns overlap.  And the level does not build up: the last note in
a run is the same loudness as the first (−0.1 dB to +0.1 dB across
every demonstration).  **The overlapping tails do not make a horn run
muddy.**

### Loudness, against the bell

The two instruments do not have the same shape — the bell is a strike
and the horn is a swell — so the loudness was measured on the EBU R128
scale, which is what is actually heard, rather than on the peak.

| | Loudness | True peak |
|---|---|---|
| The bronze bell | −14.8 LUFS | **−0.3 dBTP** |
| The horn, responsive | −14.4 LUFS | −9.0 dBTP |
| The horn, resonant | −14.1 LUFS | −8.8 dBTP |

Within 0.8 LU of each other, which is a fair comparison.  But note the
true peak: **the bell's demonstration is running at essentially full
scale**, while the horn sits nine decibels below it.  A level-matched
set of comparisons was therefore also made, in which the horn is turned
down by 0.4 dB (responsive) or 0.7 dB (resonant) to sit at exactly the
bell's loudness:

```
demo/ab-all-seven-level-matched-responsive.wav
demo/ab-all-seven-level-matched-resonant.wav
demo/ab-close-encounters-level-matched-responsive.wav
demo/ab-close-encounters-level-matched-resonant.wav
```

---

## The bronze bell, for comparison

| | Bronze bell | Shofar |
|---|---|---|
| Pitch of the G4 sample | measured **928 Hz** for a wanted 392 Hz | measured 392.22 Hz |
| Pitch error | **+1491 cents** — the note is ambiguous | **+1.0 cent** |
| Attack | **5–10 ms** | **182 ms** |
| Sustain | inharmonic — a hum at half, a tierce at 1.2× | harmonic — partials at 1 : 2 : 3 |
| True peak in the demonstration | −0.3 dBTP | −9.0 dBTP |

The bell's figure is not a mistake in the measurement.  A bell is
inharmonic: it has a hum, a prime, a tierce and a nominal, and they
are not in simple ratios.  Its *fundamental* is not what a listener
hears as the note.  The bell cannot be said to be in tune with
anything, and the note it plays has to be agreed rather than heard.

The horn is the opposite: a harmonic tone, definite pitch, and the
pitch is right to within three cents in every one of the seven.

### Where the horn is worse

Two things, and both are real.

**The attack is slow.**  182 ms from the tap to the note speaking.
The bell answers in 5–10 ms.  For a rune that is clicked on, that is
not a small difference — it is the difference between a sound that
answers you and a sound that answers you a fifth of a second later.

**The beating slows in the low notes.**  The horn's three lines are
about two hertz apart and beat against each other, and that shimmer is
much of the brass character.  Pitching down spreads the lines apart by
exactly the shift factor, so the beating slows by the same factor.
(Which of the lines the analysis can pick out changes from run to
run, because they beat against each other and so grow and fade in
turn — so the figures below are the range, not a single number.)

| Note | Shift | The beat |
|---|---|---|
| E5 | ×0.92 | ≈ 1.6–2.1 Hz |
| D5 | ×0.82 | ≈ 1.4–1.9 Hz |
| C5 | ×0.73 | ≈ 1.3–1.7 Hz |
| A4 | ×0.62 | ≈ 1.1–1.4 Hz |
| G4 | ×0.55 | ≈ 0.9–1.3 Hz |
| F4 | ×0.49 | ≈ 0.8–1.1 Hz |
| **C4** | **×0.37** | **≈ 0.6–0.8 Hz** |

Below about one time a second the shimmer becomes a slow drift rather
than a glow.  **The C4 — the lowest note — is where the horn is least
like a horn.**  It is still in tune and it still has the horn's
partial structure, but it has lost some of the sparkle.

---

## The assessment

**Pitch accuracy.**  The horn wins outright.  Three cents against the
bell's ambiguous fundamental.

**Timbre after shifting.**  The horn wins.  The partial structure is
preserved to within 0.03 of the source's, even seventeen semitones
down.

**Attack.**  The bell wins.  182 ms is a long time to wait, and it is
the horn's real weakness.

**Release.**  The horn is not natural here — but it was never going to
be, because a horn has no natural gradual release to keep.  The horn's
own release is a 120 ms cut.  What is in these samples is a designed
fade, and the shortening to 0.90 s does not introduce any new
discontinuity: the biggest single step in the release is −15.0 dB in
the responsive variant and −15.2 dB in the resonant one, which is the
same step.  The responsive variant simply reaches the same ending
sooner.

**Clarity in succession.**  Both work.  Every note in every
demonstration can be told apart, and the level does not build up.

**Tiring or muddy.**  Neither.  The level build-up across a run is
within ±0.1 dB in all six demonstrations, including the fast one where
the horns overlap.

**Does it get worse in the low notes?**  Slightly, and in a specific
way: the beating slows to a drift in the C4.

### The one question I could not answer by measuring

Whether the 0.90 s release **sounds** natural.  The measurement says
the shortening introduces no discontinuity and no click — but whether a
fade that runs 1.5 times fast reads as "a horn let go quickly" or as
"a horn that was cut" is a listening judgement, and it is the one
thing here that no number will settle.

Listen to these two, in this order:

```
demo/responsive-all-seven-in-jaw-order.wav      the 0.90 s note
demo/resonant-all-seven-in-jaw-order.wav        the 1.20 s note
```

If the short one sounds cut rather than released, the answer is that
the horn cannot be shortened much below 1.2 s and the responsive
variant should be dropped in favour of the resonant one, at the cost of
the notes overlapping more.

The same question applies to the attack: a 182 ms rise may feel late
for an interactive tap, and no measurement can predict that.

---

## The recommendation

**The horn is the better rune instrument, with one reservation.**

The case for it is that a rune instrument has to be *in tune*.  The
bell cannot be: its fundamental is nowhere near the note it stands
for, and the sequence 3–4–5–2–1 is a sequence of agreed pitches rather
than heard ones.  The horn's seven notes are in tune to within three
cents, keep the horn's partials intact seventeen semitones down, and
tell themselves apart cleanly in a fast run.  For a puzzle that asks a
player to *hear* a sequence, that is the whole game.

The reservation is the **182 ms attack**, and it is not a small thing.
A rune clicked on should answer immediately, and the horn does not
answer for a fifth of a second.  So the horn should not be used as a
bare sample.

What I would do, if the decision goes this way:

1. **Take the horn as the rune instrument**, and the **responsive**
   variant (0.90 s) for the rune clicks, with the **resonant** variant
   (1.20 s) kept for the slower clue demonstrations.
2. **Shorten the attack** rather than the whole note.  The horn's
   characteristic slow swell is a problem at the *start* of the note,
   not at the end of it, and the attack is the one part of the sound
   that can be attacked without changing what the instrument *is*.
   `source/shofar_short_rune_preview.wav` is an existing cut of the
   same call that goes this way, and it is there to be tried.
3. **Listen hardest to the C4 and F4**, where the shimmer has slowed
   to a drift.  If they sound thin, they are the notes to rework, and
   the bell's brighter low notes are the obvious alternative for those
   two positions alone.

But the decision is not mine to make, and it is not one that should be
made on measurements alone.  **The files are ready to listen to.**

---

## The files

```
notes-responsive/          the seven notes, 0.90 s
notes-resonant/            the seven notes, 1.20 s
demo/                      the demonstrations and the comparisons
source/                    the original, the excerpts, the notes on them
make_runes.py              makes everything above
check_the_samples.py       measures the seven notes
check_the_demonstrations.py measures the runs and the comparisons
check_the_release.py       measures the release
check_the_beating.py       measures the beating
compare_the_excerpts.py    compares the master call and the gentle excerpt
look_at_the_source.py      describes the source recording
```

### Reproducing it

```
python experiments/shofar/look_at_the_source.py
python experiments/shofar/compare_the_excerpts.py
python experiments/shofar/make_runes.py
python experiments/shofar/check_the_samples.py
python experiments/shofar/check_the_demonstrations.py
python experiments/shofar/check_the_release.py
python experiments/shofar/check_the_beating.py
```

The pitch shifting needs FFmpeg.  It is found at
`C:/Program Files/Shotcut/ffmpeg.exe`, at `C:/Program Files/ffmpeg/bin/ffmpeg.exe`,
at `C:/ffmpeg/bin/ffmpeg.exe`, or on the path; or set `OLDSKUL_FFMPEG`
to point at one.  Nothing in this folder is part of the OldSkul build,
and none of it is wired into the player.
