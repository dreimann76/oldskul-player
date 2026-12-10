# OldSkul — The Third Encounter / the audio

The voices the relic speaks with, and where they came from.

| | |
|---|---|
| `audio/first-contact-v2.wav` | 7.10 s, 32 kHz, stereo, 24-bit — **the approved First Contact** |
| `audio/lost-contact.wav` | 2.65 s, 48 kHz, stereo, 24-bit — **the approved Lost Contact** |
| `audio/first-contact-deep-reply.wav` | 5.40 s, 48 kHz, stereo, 24-bit — the earlier concept, kept for comparison |
| `audio/final-transmission-v3.wav` | 18.45 s, 32 kHz, stereo, 24-bit — the Final Transmission, for the second increment |
| `source/1_D3_horn_synth.wav` … `5_G2_horn_synth.wav` | the five note masters the voices are built from |

The scripts that made them are here too: `make_horn_notes.py` (the
First Contact), `make_assets.py` (the original concept, which made
the Lost Contact), `make_exchange.py` (the exchange that was
auditioned) and `make_final_v3.py` (the Final Transmission).

`reproduce_the_retry.py` is not a maker: it is the script that
**reproduced the retry bug** — the encounter lost, the secret played
again, and the encounter hanging in the first contact because the
voice's flag had been left behind from the first attempt.  It plays
the whole thing with the controller alone, and says what the encounter
did.

**Only the two approved files are in the package**, under
`src/oldskul/skull/assets/skull_relic/sounds/encounter/`, with the
names the game uses:

| | |
|---|---|
| `first-contact.wav` | `first_contact` — the First Contact |
| `lost-contact.wav` | `lost_contact` — the Lost Contact |

The names are stable on purpose: replacing the file later must not
mean changing anything in the game.

---

## The music in the voices

The five notes are the ones the First Contact answers with, an octave
below the runes: **D3, E3, C3, C2, G2** — the same interval
structure as the secret the player has to find (jaw 3, 4, 5, 2, 1),
which is D5, E5, C5, C4, G4.

The Lost Contact is a two-second signal that descends and dies: a
stereo alien sound that falls away rather than stopping.

The Final Transmission is the second increment's: a single voice that
is joined by others, then a cacophony, then **1.75 seconds of exact
digital silence**, and then the deep five-note statement. The
silence is the point: the communication has stopped, and then it
starts again.

---

## Where the sound came from, and what may be shipped

**The First Contact and the Final Transmission are built from a
sample of a dark cinematic war horn** —
`714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a`
from Freesound (714562, anderson91santos).  The excerpt was retuned
by resampling to each of the five notes, and a synthesised
fundamental with harmonics and a little vibrato was added to each
note individually.

**There is no continuous horn behind the notes.**  Each note is its
own sample, with its own envelope and a note-local stereo echo; that
was the whole point of the second version, after the first one was
rejected for layering a horn swell behind the melody.

**The licence was checked before Release 1, on 2026-11-25.**  The
sample was identified as CC0 when it was auditioned, and the check
against the original Freesound metadata confirmed it: the page shows
"Creative Commons 0", and the original file's name is the one
recorded above.  The five note masters in `source/` are the
derivatives; the original `.m4a` is not in this repository and is not
needed to rebuild them.

**The Lost Contact is original synthesis** — `make_assets.py` builds
it from nothing, and there is no third-party sample in it.  The same
is true of the original concept reel and of the audition files that
are not derived from the horn.

Nothing here is a transcription or a sampling of any film's score.

---

## What is *not* here

* The environmental beds of the awakenings — those are another
  experiment entirely, and they are not shipped.
* The MP3 audition copies — the WAV masters are the reference, and
  the package carries only the WAV.
* The Final Transmission **in the package** — it belongs to the
  second increment, and only the files that are played at runtime are
  packaged.
