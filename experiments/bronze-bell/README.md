# The bronze bell audition

Seven rune notes made from **Bronze Bell 2** by **Benboncan**, as a
sound-design experiment.

**Nothing here is part of OldSkul Player.** The game's sounds are
untouched, the puzzle logic is untouched, the recorder is untouched,
and the build does not see this folder. These are files to listen to,
and a script to make them again.

---

## The source, and what has to be credited

| | |
|---|---|
| **Title** | Bronze Bell 2.wav |
| **Creator** | Benboncan |
| **Source** | <https://freesound.org/people/Benboncan/sounds/62587/> |
| **Licence** | [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0) |
| **Uploaded** | 6 November 2008 |
| **The creator's description** | "A stereo recording of a bronze bell (rescued clock bell) struck with a wooden striker. Long decay." "Rode NT 4 > FEL battery pre-amp > Zoom H2 line in." |
| **Tags** | bell, bronze, chime, clock, ding, percussion, ring, stereo, xy |
| **Pack** | Bells / Gongs |

The licence was confirmed on the source page itself, and it is
**CC BY 4.0** — share and adapt, with credit. A copy of the file that
is *not* this one is listed elsewhere as CC0; that is a different
upload and it is not what was used here.

**The original file is kept unchanged** in `source/`, byte for byte
(md5 `79db2b4ffc136868b3d550139ea5cb3c`). Everything in `notes/`,
`notes-long-decay/` and `demo/` is a **modification** of it.

**Credit, in the form CC BY asks for:**

> Bronze Bell 2 by Benboncan, from Freesound, licensed under
> Creative Commons Attribution 4.0. Modified: trimmed to the strike,
> pitch-shifted, faded and levelled. The recording here is a study
> for OldSkul Player and is not for sale.

**What was changed:** the leading silence was cut away, the strike
was pitch-shifted by a ratio, a two-millisecond fade was put on the
front and a fade on the back, and the level was set. No reverb was
added, no effects were added, and no part of the bell's own sound was
replaced or synthesised.

---

## What is here

| | |
|---|---|
| `source/62587__benboncan__bronze-bell-2.wav` | The original, unchanged. |
| `notes/1-g4.wav` … `notes/7-f4.wav` | The seven notes, half a second each, mono, 44.1 kHz. |
| `notes-long-decay/` | The same seven, with a little more ring. |
| `demo/all-seven-in-jaw-order.wav` | The seven, in jaw order. |
| `demo/close-encounters-five.wav` | The five-note sequence, 3 – 4 – 5 – 2 – 1. |
| `make_runes.py` | Makes all of it. |
| `check_the_samples.py` | Measures all of it. |
| `look_at_the_source.py` | What the source turned out to be. |
| `check_the_shift.py` | Proves the pitch shifter shifts. |

---

## The notes

The mapping from the brief, with the pitch each one was made at:

| Jaw | Note | Hz | Shift from the bell | The hum lands on |
|---|---|---|---|---|
| 1 | G4 | 392.00 | ×0.6125 (−8.49 semitones) | G4 |
| 2 | C4 | 261.63 | ×0.4088 (−15.49 semitones) | C4 |
| 3 | D5 | 587.33 | ×0.9177 (−1.49 semitones) | D5 |
| 4 | E5 | 659.26 | ×1.0301 (+0.51 semitones) | E5 |
| 5 | C5 | 523.25 | ×0.8176 (−3.49 semitones) | C5 |
| 6 | A4 | 440.00 | ×0.6875 (−6.49 semitones) | A4 |
| 7 | F4 | 349.23 | ×0.5457 (−10.49 semitones) | F4 |

The rune names in the brief repeat one glyph for two jaw positions;
the pitches are what was followed, since they are what the ear
judges.

### Which part of the bell is the note

This is the one judgement call, and it is worth being explicit about.

The bell is a small clock bell, and it is **inharmonic**: its modes
sit at 640 Hz (a hum), 1280, 1513, 2613, 3913 Hz and above, and the
1513 Hz mode is the loudest thing in the strike itself. So there is
no single obvious pitch.

What the measurements showed:

* the **strike** is bright — the 1513 Hz mode is the loudest for the
  first moments;
* but by **half a second** the 640 Hz hum has taken over, and it
  rings on for **seventeen seconds**;
* so the **sustain of the sample is a 640 Hz tone** — D♯5.

**640 Hz was used as the reference**, because that is what the sample
*is* for most of its length, and because it keeps every note within
about ten semitones of the original, which is what a pitch shifter
can do without smearing the strike.

The other reading — treating the bright 1513 Hz mode as the note —
would need a shift of −15 to −28 semitones depending on which mode
you pick, and that does not survive the shift. **If the bright
attack should carry the note instead, that is a different set and it
should be made and listened to.** It is not made here.

---

## How it was made

1. **The strike was found.** The file is one strike with a very long
   decay: 29.56 seconds long, the bell struck at 0.587 seconds, and
   the room silent before it at −80 dB. There is no second strike to
   choose from, and nothing to choose between them.
2. **The strike was cut out**, with two and a half seconds of it, so
   that the shift has room to work.
3. **The pitch was shifted** by FFmpeg: the sound is resampled — which
   changes the pitch *and* the speed — and the speed is then put back
   by a time-stretch that does not touch the pitch. The stretch is
   done on the waveform rather than on the spectrum, so every partial
   keeps its exact relationship to every other one. A bell's partials
   are not in step with each other, and a method that treated each of
   them on its own would set them drifting apart and the bell would
   warble. Big shifts are done in two smaller stages, because
   FFmpeg's time-stretch is at its best near one.
4. **The samples were cut** to half a second, with a
   two-millisecond fade on the front and a fade over the last fifth
   at the back.
5. **The level was set** so that all seven are equally loud, with the
   very top compressed gently where a sharp strike would otherwise
   reach full scale.

---

## What the measurements say

Measured by `check_the_samples.py`, on the finished files:

| Jaw | Note | Pitch error | Mode width vs. an ideal shift | Attack | Level | Peak |
|---|---|---|---|---|---|---|
| 1 | G4 | +5.9 cents | 1.92× | 7.0 ms | 0.140 | 0.950 |
| 2 | C4 | +11.2 cents | 3.74× | 10.5 ms | 0.140 | 0.776 |
| 3 | D5 | +7.9 cents | 1.05× | 4.7 ms | 0.140 | 0.961 |
| 4 | E5 | +10.7 cents | 1.01× | 4.2 ms | 0.140 | 0.964 |
| 5 | C5 | +0.3 cents | 1.11× | 5.3 ms | 0.140 | 0.963 |
| 6 | A4 | +13.1 cents | 1.78× | 6.3 ms | 0.140 | 0.945 |
| 7 | F4 | −12.8 cents | 2.30× | 7.9 ms | 0.140 | 0.734 |

* **Pitch** — every note is within 13 cents of the one asked for.
* **Loudness** — all seven are at the same level, to three decimal
  places. None is louder than another.
* **Clipping** — the highest peak is 0.964 of full scale.
* **Clicks** — every sample starts and ends at exactly zero, and the
  step into the sound is at most 0.030.
* **The strike** — the source's own attack reaches its peak in
  4.0 ms. The samples reach theirs in 4.2 to 10.5 ms, so the strike
  is still a strike.
* **Warbling** — the mode width against what an ideal shift would
  give. The three notes with small shifts (D5, E5, C5) are at 1.01
  to 1.11 times, which is as good as it gets. The notes with big
  shifts are worse, and the worst is C4 at 3.74 times.

### The honest part

**The two lowest notes are the weakest.** C4 needs a shift of −15.5
semitones and F4 −10.5, and the splice that restores the length
smears the strike a little and broadens the hum as it goes:

* C4's hum is 3.7 times wider than an ideal shift would leave it, and
  its strike takes 10.5 ms instead of 4;
* F4 is at 2.3 times and 7.9 ms;
* while E5, half a semitone down, is indistinguishable from perfect.

So the set falls into two groups: **D5, E5 and C5 are as good as a
pitch shifter gets**, and **G4, A4, F4 and C4 carry the cost of the
shift**. Whether the cost is audible as a waver or only as a slightly
softer strike is a thing for the ear to say, not for a measurement.

If the low notes turn out to be too soft, the way out is not to
process them harder — it is to **use a lower bell**. A bell with a
hum an octave lower would need no shift at all for C4 and G4. That
is a matter of finding another sample, not of over-processing this
one.

**Whether the lower notes still sound convincing is the one question
this measurement cannot answer.** That is what the audition is for.

---

## Making it again

```
python experiments/bronze-bell/make_runes.py     # makes the files
python experiments/bronze-bell/check_the_samples.py  # measures them
```

FFmpeg is needed for the pitch shift. It is looked for in
`OLDSKUL_FFMPEG`, then in the places it is usually installed.

`python experiments/bronze-bell/look_at_the_source.py` will tell you what
the source file turned out to be, if you want to see the reasoning
rather than the conclusion.
