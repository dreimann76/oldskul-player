# The awakening soundtracks

Two cinematic audio tracks, built from the approved material and
nothing else.

* **`audio/coldskul-awakening.wav`** — the Frost Ritual's awakening.
  6.99 seconds.  A cold wind rises into a blizzard with the war horn
  over it, and then the wind subsides and the relic is frozen.
* **`audio/burnskul-awakening.wav`** — the Ember Ritual's awakening.
  12.70 seconds.  An ignition, the dark cinematic horn, the fire, and
  then the horn's reverberation and the embers going out.

### The version that ships

The ColdSkul soundtrack that is **in the player** is the **v4**, not
the 6.99-second mix above:

| | |
|---|---|
| `source/coldskul-awakening-v4.wav` | 7.65 s, 48 kHz, stereo, 24-bit — the approved file, byte for byte |
| `make_coldskul_v4.py` | the script that makes it, from the same approved sources |
| `COLD-SKUL-V4.md` | its own notes: the measurements, the handoff and the licensing |

It was made by the same recipe as the mix above, with the horn 4.5 dB
higher relative to the wind, the horn entering at 1.18 s rather than
0.60 s, and a set of short room reflections mixed in.  **The v4's own
notes are the record of it** — `COLD-SKUL-V4.md` — and the file in the
player is the file that script produces, unchanged.  The BurnSkul
soundtrack is unaffected.

**Nothing here is in the player.**  These are files to listen to and a
measurement of them.  The application is not touched, the executable
is not rebuilt, and the puzzle's timing is not altered.

---

## The sources

All four are **CC0 1.0** — public domain dedications — and each was
confirmed on its own Freesound page.  The originals are kept
unchanged: the two horns in `../horns/reserved/`, and the two
environmental beds in `source/`.

| | By | Where | Licence |
|---|---|---|---|
| The war horn | adharca | [Freesound #539956](https://freesound.org/people/adharca/sounds/539956/) | **CC0 1.0** |
| The dark cinematic horn | anderson91santos | [Freesound #714562](https://freesound.org/people/anderson91santos/sounds/714562/) | **CC0 1.0** |
| The wind | HYPERBLOODHELL | [Freesound #693460](https://freesound.org/people/hyperbloodhell/sounds/693460/) | **CC0 1.0** |
| The fire crackle | soundofsong | [Freesound #650574](https://freesound.org/people/soundofsong/sounds/650574/) | **CC0 1.0** |
| The Fire Trap | qubodup | [Freesound #739487](https://freesound.org/people/qubodup/sounds/739487/) | **CC0 1.0** |
| The blizzard transition | DRAGON-STUDIO | [Pixabay #463210](https://pixabay.com/sound-effects/film-special-effects-blizzard-transition-463210/) | **Pixabay Content License** |

The environmental package records its own provenance in
`source/ENVIRONMENT-CUES-README.md`, and its measurements in
`source/ENVIRONMENT-MEASUREMENTS.json`.  Both are kept here so that
the record of where the two beds came from travels with them.

### The two licences the brief asked about

**The Fire Trap** (qubodup, #739487) was marked *not verified* in the
package's own README.  It is now verified: **CC0 1.0**, uploaded 6
June 2024, described as "Flame magic trap burning a careless goblin".
There is no restriction on it at all.

**The Pixabay blizzard transition** (DRAGON-STUDIO, #463210) is under
the **Pixabay Content License**.  Its terms:

* commercial and personal use are both allowed;
* the content may be **modified or adapted into new works**;
* attribution is **not required**, though it is appreciated;
* the content may **not be sold or distributed on a standalone
  basis** — that is, unmodified, substantially identical to the file
  on the website.

**What this means for OldSkul.**  The finished soundtracks are new
works — a horn and a bed mixed together, shaped and levelled — so
they may be used and shipped, including commercially, with no
attribution required.  What must **not** be shipped is the material on
its own: the raw blizzard file, and the environmental bed as a bare
loop, are both essentially the standalone content.

**So the rule for the increment that packages these is: ship the two
mixes, and do not put the environmental beds in the bundle beside
them.**  That is a constraint on the next increment, not on this one;
nothing is packaged here.

---

## What was changed, and what was not

**Changed.**  The layers were placed, levelled, and mixed.  The peaks
were shaped.  Nothing else.

**Not changed.**  Neither horn is re-pitched, re-timed, filtered,
reverbed, compressed or shortened.  Neither bed is re-shaped: the
wind's own rise into the blizzard and its own fade are left exactly as
they were recorded, and the fire's own ignition and ember tail are
left alone.  **The whole of the dark cinematic swell is there**, with
its progression from the sharp attack through the long body to the
reverberation intact — it is not squeezed into a shorter animation
timer that does not exist yet.

There are no synthesised notes, no electronic effects and no added
music anywhere in either track.

---

## The mixing

Both tracks are made the same way.  The numbers are named constants
at the top of `make_the_awakenings.py`.

### The horn

The horn is the centrepiece, so it is laid down **at its own level** —
0 dB — and it is not touched afterwards.  Its own dynamics are the
dynamics of the track.

| | When it enters | Its level |
|---|---|---|
| ColdSkul | 0.60 s | 0 dB |
| BurnSkul | 0.25 s | 0 dB |

The ColdSkul horn is placed at 0.60 s so that it enters in the
0.5–1.0 s the brief asks for, and the BurnSkul horn at 0.25 s so that
it enters at about 0.65 s — after the ignition, which is the first
thing that happens.

### The environment

The environment is turned down, so that it sits **below** the horn
rather than over it.

| | Its level | Its gain |
|---|---|---|
| ColdSkul — the wind and the blizzard | −11 dB | from 0.0 s |
| BurnSkul — the ignition and the embers | **+2 dB** | from 0.0 s |

The BurnSkul bed is turned **up**, not down, and that is deliberate.
Its integrated loudness is −22.3 LUFS against the horn's −15.2, so it
was already seven decibels below; but its *fire bed* — the crackle
under the roar — is another ten decibels below that again, and at
that level it is not heard at all.  Two decibels brings the crackle
up to where it can be heard as texture under the horn.  The ignition
is loud and sharp, and that is the point of it.

### The duck

The environment is pulled down while the horn is loud, and let go as
the horn fades.  The pull follows the horn's own level, normalised so
that its loudest moment is zero, and it lets go entirely once the
horn is more than 14 dB below that.  It is smoothed with a 120 ms
attack and a 500 ms release, so it moves gently and never pumps.

| | The deepest the pull is |
|---|---|
| ColdSkul | 3 dB |
| BurnSkul | 4 dB |

The duck is deliberately shallow.  A deeper one would flatten the
wind's own rise and its own climax, and those are the recording's
dynamics, not ours to reshape.

### The level of the whole track

Both tracks are brought to **−16.5 LUFS**, which is where the game's
own sounds are: the bronze bell is at −16.2 and the shofar at −16.7.
A cinematic that is dramatic without being painful sits in the same
place as the sounds the player hears all the time.

### The peaks

The peaks are **shaped**, not cut off, and they are shaped with the
same pair the game's own sound mixer uses: nothing below −3.1 dBFS is
touched at all, and what is above it is drawn towards a ceiling of
−1.0 dBTP, which leaves room for the encode that will follow.  The
ColdSkul track never reaches that ceiling; the BurnSkul track's
ignition does, and 171 samples are shaped.

---

## The measurements

| | ColdSkul | BurnSkul |
|---|---|---|
| Duration | **6.99 s** | **12.70 s** |
| Loudness | **−16.5 LUFS** | **−16.5 LUFS** |
| True peak | **−4.2 dBTP** | **−1.9 dBTP** |
| Highest sample | 0.6178 | 0.6436 |
| Format | 48 kHz, stereo, 16-bit | 48 kHz, stereo, 16-bit |

**Nothing clips**, and neither track comes within a decibel of full
scale.

**Neither end can click.**  The check is not that the tracks are
silent at their edges — the BurnSkul track opens with an ignition on
purpose — but that neither end has a *step* in it.  The largest
single-sample step is 0.0000 at both ends of the ColdSkul track and
0.0052 at the head of the BurnSkul one, which is the ignition rising
smoothly.  A click is a step; a smooth rise is not.

**The loudness never jumps.**  The biggest step between neighbouring
tenths of a second is 16.2 dB, and it is at 0.60 s — the horn's own
strike, which is a real transient in the recording.  Everything else
moves by less than 12 dB.

### The horn above the environment

This is the measurement that matters most, and it is not made on the
overall loudness.  A horn is a tone and the wind and the fire are
broadband, so what has to be compared is how much of each is **at the
horn's own pitch**.

The cold war horn is not a steady tone, and this was worth finding
out: it starts near **306 Hz** and rises to about **408 Hz** within
its first second, and then stays there.  The measurement follows the
horn rather than looking at a fixed pitch.

| | The horn above the environment, in the horn's own band |
|---|---|
| ColdSkul | **20× to 36 000×**, throughout |
| BurnSkul | **500× to 450 000×**, from the moment the horn enters |

So the horn is never masked: the blizzard is a texture the horn cuts
through, and the fire is a bed the horn sits on top of.

---

## The timing

`TIMING.md` has the markers for the visual work that comes next,
measured from the finished tracks.

| | The environment | The horn enters | The horn's peak | The horn is over | It settles |
|---|---|---|---|---|---|
| ColdSkul | 0.50 s | 0.60 s | 1.00 s | 4.90 s | 6.40 s |
| BurnSkul | 0.00 s | 0.60 s | 1.20 s | 12.50 s | 12.40 s |

---

## The files

```
audio/                     the two finished soundtracks
source/                    the two approved beds, and the package's own
                           README and measurements
make_the_awakenings.py     makes both soundtracks
make_coldskul_v4.py        makes the ColdSkul v4 that ships
COLD-SKUL-V4.md            the v4's own notes
measure_the_separation.py  how clearly the horn stands above the bed
check_the_awakenings.py    checks all of it, and writes TIMING.md
TIMING.md                  the timing sheet
```

### Reproducing it

```
python experiments/awakenings/make_the_awakenings.py
python experiments/awakenings/check_the_awakenings.py
```

`check_the_awakenings.py` exits non-zero if anything is wrong.  It
checks the format, the duration, the loudness, the headroom, the
clicks, the jumps and the separation of horn and environment, and it
writes `TIMING.md` from what it measured.

The cutting needs FFmpeg.  It is found at
`C:/Program Files/Shotcut/ffmpeg.exe`, at `C:/Program Files/ffmpeg/bin/ffmpeg.exe`,
at `C:/ffmpeg/bin/ffmpeg.exe`, or on the path; or set `OLDSKUL_FFMPEG`
to point at one.  Nothing in this folder is part of the OldSkul build,
and none of it is wired into the player.

---

## What was not done

* **The soundtracks are not in the executable**, and are not in the
  sound mapping.
* **No application code was changed.**  The puzzle state machines, the
  rune inputs, the shofar clues and the stage chimes are all as they
  were.
* **The 1.4-second stage-completion timing is untouched.**  These
  soundtracks are for the final unlock only.
* **No visuals.**  No Blizzard or Inferno palettes, no cinematic
  animations, no crown work, no artwork of any kind.
* **The recorder was not changed**, and the executable was not
  rebuilt.
* **No other sound effects were made.**  Nothing was searched for and
  nothing was substituted.
