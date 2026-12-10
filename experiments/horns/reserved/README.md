# The reserved final-unlock cues

**These two are not in the player.**  They are the selected foundations
for the ColdSkul and BurnSkul awakening cinematics, and they are kept
here until that work exists.

They are *not* packaged, *not* in the sound mapping, and *not*
played.  The specification that collects the bundle does not reach
this folder, and `scripts/check_what_is_packaged.py` says so.

| File | For | Length | Source |
|---|---|---:|---|
| `cold-final-war-horn.wav` | the ColdSkul awakening | 4.36 s | the adharca war horn, CC0 1.0 |
| `burn-final-cinematic-horn.wav` | the BurnSkul awakening | 12.45 s | the anderson91santos dark cinematic horn, CC0 1.0 |

Both are the same recordings that are in `../source/`, prepared for
use: the boundaries are gentle and the level is down.

---

## Why they are not played yet

**They do not fit the moment they would be played in.**

The gap between one stage of a ritual finishing and the next one
beginning is `COMPLETE_SECONDS` - **1.4 seconds**.  A 4.36 s horn and
a 12.45 s swell are four and twelve times that.

A cue that runs on into the next stage's first note would sit on top
of a shofar the player has to be able to hear, and a cue that is
cut off at 1.4 s is a horn that was stopped rather than one that
ended.

So the final unlock needs a timeline of its own - the **transformation
and reveal** - and that timeline does not exist yet.  When it does,
these two cues are what it will play, and they will be given the room
they need.

The intermediate stage cues are the ones that are in the player now.
They are the short chimes, and they fit the gap they have to.

---

## The environmental sounds are not here yet

The awakenings are also going to have weather in them:

* **ColdSkul** - rising icy wind, and the blizzard that follows it.
* **BurnSkul** - the catching of the fire, the roar of it, and the
  embers going out.

**None of those has been chosen.**  No substitute has been invented
for them and no placeholder has been written.  When they are picked
they will be curated and prepared the way these two were, and they
will live here beside them until the cinematics need them.

---

## The provenance

Both cues are **CC0 1.0** - public domain dedications - and the
originals are in `../source/`, unchanged, with their full credits in
the [README](../README.md).

| | The war horn | The dark cinematic horn |
|---|---|---|
| Title | war horn.wav | War Horn Dark Cinematic Sound Effect |
| By | adharca | anderson91santos |
| Where | [Freesound #539956](https://freesound.org/people/adharca/sounds/539956/) | [Freesound #714562](https://freesound.org/people/anderson91santos/sounds/714562/) |
| Licence | **CC0 1.0** | **CC0 1.0** |
| Uploaded | 16 October 2020 | 10 December 2023 |
| Original | `../source/539956__adharca__war-horn.wav` | `../source/714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a` |

### What was changed to make them

**The war horn.**  A 25 ms fade in and a 350 ms fade out, and the
gain turned down.  The whole call is there, with its natural decay.

**The dark cinematic horn.**  The whole sound is there.  The
boundaries are gentle and the gain is down.  It was resampled to
48 kHz, because that is the rate the prepared package is in.

No pitch shift, no equalisation, no reverb, no time-stretch.  Both are
pieces of a real horn being blown, with a fade at each end so that
they can be started and stopped without a click.

### Their measured levels

| | Loudness | True peak | Format |
|---|---|---|---|
| The war horn | -17.8 LUFS | -5.5 dBTP | 44.1 kHz stereo 16-bit |
| The dark cinematic horn | -15.2 LUFS | -4.3 dBTP | 48 kHz stereo 16-bit |

For comparison, the sounds that *are* in the player: the bronze bell
is at -16.2 LUFS, the shofar at -16.7, and the two chimes at -24.1
and -21.8.

---

## The measurement

The two cues here are the same recordings that were auditioned in
[`../README.md`](../README.md), prepared rather than auditioned.  The
eighteen candidates in `../candidates/` are what the ears were asked
to choose between; these two are the answer, held back until there
is a moment that can hold them.
