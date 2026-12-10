# The sounds, and where they came from

Every sound in this folder is a recording, and every one of them is
**CC0 1.0** — a public domain dedication.  No attribution is required
by that licence; it is given here because the credit is part of the
record of where the sound came from, and because it travels with the
sound.

Full details, including what was changed to each recording, are in
`docs/ritual-cues.md` in the project's documentation.

---

## `bell/` — the bronze bell

One strike of a bronze bell, cut to the seven notes of the jaw's word.

| | |
|---|---|
| **Title** | Bronze Bell 2 |
| **By** | benboncan |
| **Where** | [Freesound, sound 62587](https://freesound.org/people/benboncan/sounds/62587/) |
| **Licence** | **CC BY 4.0** |
| **Original** | `62587__benboncan__bronze-bell-2.wav` |

**Changed.**  Pitch-shifted to each of the seven notes, and the end of
each note given a release.  **Not changed.**  The recording is
otherwise untouched; the shift resamples the waveform, so every
partial keeps its place.

---

## `shofar/` — the shofar

One call of a ram's horn, pitched to the same seven notes.

| | |
|---|---|
| **Title** | Small Shofar |
| **By** | Sauron974 |
| **Where** | [Freesound, sound 223368](https://freesound.org/people/sauron974/sounds/223368/) |
| **Licence** | **CC0 1.0** |
| **Original** | `223368__sauron974__small-shofar.wav` |

**Changed.**  Pitch-shifted to each of the seven notes, and the end of
each note given a release.  **Not changed.**  Otherwise untouched.

---

## `wrong/` — the wrong answer

The bell's own low note, with the ring taken out of it.

| | |
|---|---|
| **Made from** | the bronze bell above — `bell/2-c4.wav` |

**Changed.**  Low-passed at 900 Hz, given a 30 ms decay, and cut to
0.22 seconds at a quarter of the bell's level.

---

## `chime/` — the ritual cues

The chime that announces a ritual: one when the ritual begins and one
when a stage is finished.

| | |
|---|---|
| **Title** | Single Chime |
| **By** | steffcaffrey |
| **Where** | [Freesound, sound 449946](https://freesound.org/people/steffcaffrey/sounds/449946/) |
| **Licence** | **CC0 1.0** |
| **Original** | `449946__steffcaffrey__single-chime.wav` |

**Changed.**  Shortened, given a smooth release, and the two lower
versions made from the same strike by shifting it down (five semitones
for the burn initiation, three for the burn stage completion).  **Not
changed.**  Nothing else.  These four files are used as they were
supplied.

| File | For | Length |
|---|---|---:|
| `cold-init-chime.wav` | ColdSkul, the ritual begins | 1.48 s |
| `cold-stage-chime.wav` | ColdSkul, a stage is done | 1.28 s |
| `burn-init-chime.wav` | BurnSkul, the ritual begins | 1.48 s |
| `burn-stage-chime.wav` | BurnSkul, a stage is done | 1.28 s |

---

## `awakening/` — the awakening soundtracks

Two files, one for each ritual's awakening.  Each is a **new work**: a
horn and an environmental bed, placed, levelled and mixed into
something that was not recorded and does not exist on its own anywhere.

**These two files are shipped.  The material they were made from is
not**, and must not be: the raw recordings are the standalone works,
and one of them is under a licence that forbids exactly that.

| File | For | Length | Format |
|---|---|---:|---|
| `coldskul-awakening-v4.wav` | ColdSkul, the ritual is finished | 7.65 s | 48 kHz, stereo, 24-bit |
| `burnskul-awakening.wav` | BurnSkul, the ritual is finished | 12.70 s | 48 kHz, stereo, 16-bit |

### The ColdSkul soundtrack — what it is made of

| | By | Where | Licence |
|---|---|---|---|
| The war horn | adharca | [Freesound #539956](https://freesound.org/people/adharca/sounds/539956/) | **CC0 1.0** |
| The wind | HYPERBLOODHELL | [Freesound #693460](https://freesound.org/people/hyperbloodhell/sounds/693460/) | **CC0 1.0** |
| The blizzard transition | DRAGON-STUDIO | [Pixabay #463210](https://pixabay.com/sound-effects/film-special-effects-blizzard-transition-463210/) | **Pixabay Content License** |

**Changed.**  The three recordings were placed on one timeline and
mixed.  The horn enters at 1.18 s, over the blizzard's own rise, and
sits 4.5 dB above it; the wind's own curve is left as it was
recorded, and a narrow band of *that same recording* — filtered out
and mixed back in — is used as an accent, so no whistle was
synthesised.  Three short delayed copies of the horn are mixed in as
room reflections.  The whole mix is brought under a single peak
protection gain, and the last 0.85 s is faded out.  The result is at
about −15.5 LUFS with a true peak of about −2.9 dBTP.

**Not changed.**  The horn is **not** re-pitched, re-timed, filtered,
reverbed, compressed or shortened.  Its own rise from about 306 Hz to
about 408 Hz in its first second is the recording's, and it is there.

### The BurnSkul soundtrack — what it is made of

| | By | Where | Licence |
|---|---|---|---|
| The dark cinematic horn | anderson91santos | [Freesound #714562](https://freesound.org/people/anderson91santos/sounds/714562/) | **CC0 1.0** |
| The fire crackle | soundofsong | [Freesound #650574](https://freesound.org/people/soundofsong/sounds/650574/) | **CC0 1.0** |
| The Fire Trap | qubodup | [Freesound #739487](https://freesound.org/people/qubodup/sounds/739487/) | **CC0 1.0** |

**Changed.**  The three recordings were placed on one timeline and
mixed.  The bed is turned *up* two decibels rather than down — its
crackle was ten decibels under the horn and was not heard at all —
and is pulled down four decibels while the horn is loud.  The whole
track is brought to −16.5 LUFS and its peaks are shaped towards
−1.0 dBTP.

**Not changed.**  Neither recording is re-pitched, re-timed, filtered,
reverbed, compressed or shortened.  The **whole of the horn's swell
is there**, from its sharp attack through its long body to its
reverberation.

### The Pixabay licence, and what it means here

The **Pixabay Content License** allows commercial and personal use,
allows the content to be **modified or adapted into new works**, and
does **not** require attribution.  What it forbids is selling or
distributing the content **on a standalone basis** — that is,
essentially identical to the file on the website.

The finished soundtracks are new works — a horn and a bed mixed
together, shaped and levelled — so they may be used and shipped
with no attribution required.  What must **not** be shipped is the
material on its own: the raw blizzard file, and the environmental
bed as a bare loop, are both essentially the standalone content.

**So the rule is: ship the two mixes, and do not put the
environmental beds in the bundle beside them.**  The packaging check
(`scripts/check_what_is_packaged.py`) fails the build if the beds are
collected.

Full details, including the measurements and the mixing decisions, are
in `experiments/awakenings/README.md` and `docs/awakenings.md` in the
project's documentation.

---

## `encounter/` — the Third Encounter's voices

Two files: the voice the relic answers with, and the sound of the link
being lost.

| | |
|---|---|
| `first-contact.wav` | the First Contact — the relic answering | 7.10 s | 32 kHz, stereo, 24-bit |
| `lost-contact.wav` | the Lost Contact — the link dying | 2.65 s | 48 kHz, stereo, 24-bit |

### `final-transmission.wav` — the Final Transmission

The sound that plays when the conversation is won.  It is a **new
work**, made from the same horn-derived note masters the First Contact
is made from, and it is shipped as it was made.

| | |
|---|---|
| **File** | `final-transmission.wav` |
| **Length** | 18.45 s |
| **Format** | 32 kHz, stereo, 24-bit |
| **Licence** | **CC0 1.0** — the note masters are the First Contact's, and their licence is above |

**Changed.**  The five note masters are pitched and repeated into
twelve staggered voices, with the pitch, tempo and stereo position of
each varied; the voices accumulate into a cacophony over the first
ten seconds, fall silent for 1.75 seconds, and are answered by the
deep five-note phrase from the second version of the encounter.  The
whole is levelled, with the peaks kept below full scale.

**Not changed.**  No note master is re-recorded, and no third-party
recording is used.  The silence in the middle is **exact**: the
samples are zero, and they are what the game plays.

The audition version is **v3**.  The version number is not in the
game: the file is called `final-transmission.wav` in the application,
and nothing in the code knows which audition it came from.  The
sources, the recipe and the audition are in
`experiments/third-encounter/final-v3/`, outside the bundle.

### The First Contact — what it is made of

The First Contact is built from five **individually pitched** notes of
a dark cinematic war horn, over a synthesised fundamental with
harmonics and a little vibrato.  Each note is its own sample with its
own envelope; **there is no continuous horn behind them**.  That was
the point of the second version: the first one layered a horn swell
behind the melody and was rejected for it.

| | |
|---|---|
| **Title** | War Horn (Dark Cinematic Sound Effect) |
| **By** | anderson91santos |
| **Where** | [Freesound, sound 714562](https://freesound.org/people/anderson91santos/sounds/714562/) |
| **Licence** | **CC0 1.0** — checked against the original Freesound metadata on 2026-11-25, before Release 1: the page shows "Creative Commons 0", and the original file's name is the one recorded here |
| **Original** | `714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a` |

**Changed.**  An excerpt of the recording (about 1.32–2.67 s) was
retuned by resampling to each of the five notes — D3, E3, C3, C2, G2 —
and a synthesised fundamental, harmonics and vibrato were added to
each note.  **Not changed.**  The recordings are not mixed with
anything, and no note is a copy of another.

### The Lost Contact — what it is made of

The Lost Contact is **original synthesis**: a stereo signal that
descends and dies, made from nothing by a script.  There is no
third-party sample in it and no licence that goes with it.

**Not changed.**  The file is exactly what the script made.

The full provenance, the note masters and the scripts that rebuild
everything are in `experiments/third-encounter/README.md`.
