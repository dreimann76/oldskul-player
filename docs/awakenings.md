# The awakenings — Blizzard and Inferno

A ritual that is finished for the first time does not simply end.  The
music is faded out and paused, the skull is held still and dark for a
moment, and then the awakening runs: the approved soundtrack, and the
skull changing into the mode the ritual has unlocked.  When it is over
the music comes back, faded in over the same shape it faded out with.

This is the documentation for that increment: the two new looks, the
cinematic that brings them about, and the recorder that follows it.

| | |
|---|---|
| `src/oldskul/skull/palette.py` | the three looks, as one palette each |
| `src/oldskul/skull/cinematic.py` | the five-phase awakening |
| `src/oldskul/skull/window.py` | the wiring: the unlock, the mode, the cancellation |
| `src/oldskul/audio/player.py` | the temporary gain, and the commands the player issues |
| `src/oldskul/skull/appearance_selector.py` | the selector the forehead note opens |
| `src/oldskul/skull/recording.py` | the recorder, and the pieces of music it is made of |
| `scripts/capture_the_modes.py` | the pictures below |
| `scripts/capture_the_hover_artifacts.py` | the hover pictures below |
| `scripts/record_an_awakening.py` | records an awakening, and measures it |
| `scripts/probe_the_shine.py` | records a demo **inside the frozen build** |
| `scripts/probe_the_awakening.py` | records an awakening **inside the frozen build** |

---

## One renderer, three looks

A mode is **not** a second renderer.  It is a different
`RelicPalette`: a set of colours and a grade, and nothing else.  The
renderer asks the palette for the colour it wants at each point
rather than deciding for itself, so the same geometry, the same masks,
the same analyser and the same rune lighting serve all three looks.

| | Standard | Blizzard | Inferno |
|---|---|---|---|
| The key | — | icy cyan | ember orange |
| How far the music's colour is pulled | 0 | 0.8 | 0.8 |
| The bronze's grade | 1, 1, 1 | 0.38, 0.66, 1.32 | 0.58, 0.44, 0.38 |

**The light still follows the music.**  In every mode the eyes and the
runes take their colour from the spectrum, as they always have; the
palette pulls that colour towards its own key, so the music is still
there but the relic is unmistakably the mode it is in.  The *grade* is
a multiply on the artwork's three channels, so the bronze's texture,
its shading and its three-dimensional character all survive it — a
mode is a change of light, not a grey card laid over the skull.

The grade is applied to the artwork's bytes, and the bytes of a
32-bit image are in memory order — blue, green, red, alpha — while
the grade is written in red, green, blue order.  Getting that wrong
tints the bronze the wrong colour entirely, and quietly; it is
commented in the renderer.

### The two looks

**Blizzard** is midnight blue, desaturated gunmetal and cold
metallic highlights: the red is taken out of the bronze and the blue
put in, so that the highlights read as cold steel and the shadows as
midnight.  The eyes glow icy blue-white, the jaw and forehead runes
burn blue-white, and the nasal cavity is lit cold.

**Inferno** is blackened bronze and charcoal: the bronze is burnt
rather than cold, its shadows are nearly black, and the light is deep
crimson and ember orange.  The eyes glow crimson, the runes burn
ember orange, and the bass moves the relic harder than the blizzard
does.

---

## The five phases

```
idle → fading_out → holding → playing → settling → fading_in → idle
```

| | | |
|---|---|---|
| **fading_out** | 0.40 s | the music fades to nothing and is paused, keeping its place |
| **holding** | 0.25 s | the skull is still and dark; nothing sounds |
| **playing** | the soundtrack's own length | the horn sounds and the relic changes with it |
| **settling** | 0.60 s | the transformation comes to rest |
| **fading_in** | 0.40 s | the music comes back, at the place it left, and fades in |

**Nothing about the music's state is permanent.**  The pause is
`QMediaPlayer`'s own pause, so the position is kept and the playlist
and the shuffle state are untouched.  The fade is a **gain** on the
audio output — a multiplier, not a level — so the level the player
chose is never changed and never has to be put back, and the volume
dial does not move.  The dial reads a separate `listening_level()`,
which is the level the player chose rather than the level coming out
of the speakers.

**The horn does not sound until the hold is over.**  The soundtrack's
player is given its source when the awakening starts, but it is not
*played* until the music has faded and the hold has passed and the
media has actually loaded.  A cinematic that starts the horn under
the fade-out has the two sounds on top of each other, and the relic
begins to change before anything is heard.

**What is seen is locked to what is heard.**  The transformation is
read off the soundtrack's *own position*, not off a clock, so the
relic cannot drift away from the horn.  The clock is put back to zero
when the horn starts, and the keyframes are read off the approved
soundtracks:

| | ColdSkul | BurnSkul |
|---|---|---|
| The soundtrack | 7.65 s | 12.70 s |
| The transformation | 0.0 s → 7.65 s | 0.0 s → 12.7 s |
| The runes are lit | from 1.18 s, the horn's entrance | from 0.6 s |
| The light is at its strongest | 3.0–5.5 s | 3.5–7.0 s |
| It settles | the last 2 s | the last 2.2 s |

The light is **not** flat at its maximum: it comes up, holds, and goes
down again as the fire or the blizzard goes out, so that the last
seconds are the relic settling rather than the relic blazing.

---

## The player can interrupt any of it

A stop, a pause, a change of track, a change of presentation or a
quit cancels the awakening, and **a cancelled awakening never resumes
the music**: a cancellation is the player saying no.  The gain goes
back, the relic keeps whatever look it has reached, and the music
stays where the player left it.

The engine tells the two kinds of operation apart.  The player's own
commands are announced on `command_issued`; the engine's own doing —
the cinematic pausing the music and putting it back — is wrapped in
`engine.internal()` and is **not** announced, or the cinematic would
cancel itself.  A change of track announces *one* command, "next",
and not the play that goes with it; and a track that reaches its end by
itself announces nothing at all.

If an awakening fails partway — the soundtrack cannot be played — the
cinematic is cancelled, the music is left alone, and the ritual is
still complete: the mode is unlocked either way.

---

## Unlocking, choosing and persisting

* The first successful play of a ritual runs its cinematic, unlocks
  its mode and **activates it at once**.
* The mode is then chosen through **the skull itself**: the musical
  note engraved in the forehead is held for a second and a half, and
  the selector opens with the looks that have been found — the
  Standard one, and Blizzard or Inferno once the ritual that gives
  them has been found.  Nothing is said about the others.  It is in
  `docs/appearances.md`.
* Switching is **immediate**: the look changes at once, no cinematic
  is played again, and the music is not interrupted.
* Replaying a finished puzzle lets its cinematic run again, and the
  awakening can be replayed on its own without the puzzle being
  played at all.
* **A full reset clears the unlocks** and returns the relic to the
  Standard look; an ordinary replay keeps them.  The reset is in the
  developer's panel.
* The mode is saved with the rest of the state and is restored with
  it.

---

## What the recorder does with it

**The recorder follows the awakening now.**  It did not, once: the
recorder's audio is built at the end of the recording, from files, and
until this increment it knew of two kinds of file — the music and the
rune sounds.  The awakening's soundtrack is neither, and the music was
one unbroken stretch of the track, so a recording made across an
awakening had the music running straight through it and no horn in it
at all.

The recorder is now told what the cinematic does, and it puts each of
those things in the file where it happened:

| | |
|---|---|
| The music | In as many pieces as there were stretches of it — two across an awakening — each taken from the track where it was, and each delayed to where it belongs |
| The fade out | Over the last 0.4 s of the first piece |
| The fade in | Over the first 0.4 s of the second piece |
| The silence | Where the music really was stopped |
| The soundtrack | As an ordinary sound: the approved file, at the moment it began to sound, at the level it sounded at, and only for as long as it was heard |

The transitions are **announced**, not inferred.  A recorder that
watches the playback position cannot see a fade that is happening, only
one that has happened — so the cinematic says when the fade begins,
when the music is stopped, when it is put back, and when the horn
begins to sound.

The whole of it is in `docs/recording.md`, and the measurements are
there too: the music is at full level, fades out over 0.4 s, is
silent while the horn sounds, and fades back in over 0.4 s, with the
horn where the cinematic said it would be, to within a frame or two.

**One live change was made, and it was made on purpose.**  The horn is
a sound effect, and it now sounds at the level the other sound effects
sound at — so that a player who has turned the effects down gets an
awakening that is turned down too, and a recording of it says so.
Without that, the recording and the awakening would not be the same
thing.

**One thing is still not in the recording**, and it says so: if an
awakening is cancelled while the music is fading, the gain goes back
and the music carries on at full level.  The dip cannot be shown — it
would have to be a dip that does not reach silence — so the recording
says that the dip is not in it rather than passing for one that is
exactly what was heard.

---

## The pictures

`scripts/capture_the_modes.py` makes them.  The window is built and
never shown, and the pictures are composed into the window's own
image — the same paint path the recorder takes.  The music is a **real
recording** from the library, because that is the thing the relic has
to look right on; the awakenings are captured with a stand-in for the
soundtrack's player, so that each moment can be looked at on its own.

```
.\.venv\Scripts\python.exe scripts\capture_the_modes.py captures
```

The pictures below are in `docs/images/awakenings/`, and the script
writes them wherever it is told to.

| | |
|---|---|
| `look-standard.png` | the relic as it has always looked |
| `look-blizzard.png` | the Blizzard look |
| `look-inferno.png` | the Inferno look |
| `awakening-coldskul-*.png` | the ColdSkul awakening at 0.0, 1.18, 3.5 and 7.65 s |
| `awakening-burnskul-*.png` | the BurnSkul awakening at 0.0, 0.6, 1.8, 7.0 and 12.7 s |

---

## The soundtracks

The two files in `src/oldskul/skull/assets/skull_relic/sounds/awakening/`
are the approved soundtracks, byte for byte:

| | |
|---|---|
| `coldskul-awakening-v4.wav` | 7.65 s, 48 kHz, stereo, **24-bit**, md5 `94f9840f8c6266e211c7db0a20c947b2` |
| `burnskul-awakening.wav` | 12.70 s, 48 kHz, stereo, 16-bit, md5 `e23d706c2f36af6e9a2cba8e8378ba02` |

Their provenance, their licences and what was and was not changed to
them are in the package's own `LICENSES.md` and in
`experiments/awakenings/README.md`.  **Only the two mixes are
shipped**: the environmental beds they were made from are standalone
works and one of them is under a licence that forbids shipping it
alone, so `scripts/check_what_is_packaged.py` fails the build if the
beds are collected.

The 24-bit ColdSkul soundtrack was checked against FFmpeg's own
decoding of the same file: **the correlation is +1.000000**, the peak
is 0.539869 against FFmpeg's 0.539856, the RMS is 0.071231 against
0.071231, and both are 367 200 frames.  The amplitude and the polarity
are both right — twenty-four bits is three bytes, little-endian, with
the sign in the top bit, and a mistake in any of that is either a
wrong pitch or a sound played backwards.

---

## The cost of it

A mode is a palette, and a palette is a lookup: the renderer's cost
does not change with the mode.  Measured on this machine, painting the
whole relic into a 1080 × 1080 picture:

| | A frame |
|---|---|
| Standard | 4.60 ms |
| Blizzard | 4.51 ms |
| Inferno | 4.48 ms |

The grade is baked into the artwork's cached pixmaps, so a change of
palette throws those away and they are made again — which is why the
blend is quantised to **32 steps** rather than being made fresh every
frame.  A frame that follows a change of palette costs 4.56 ms, the
same as one that does not, so the whole of an awakening's thirty-two
changes cost less than a fifth of a second spread over its seven
seconds.

## The polish pass

Three things were left behind by the picture, and all three of them
were invisible on the desktop and obvious in a recording — because a
recording is made over a dark backdrop and the desktop is not.

**The glow on the control stayed on.**  `leaveEvent` put the heart
back and cleared the rune the pointer was over, but it did not clear
the *control* the pointer was over.  So the amber glow stayed on the
volume knob — as a rectangle, because that is the shape of the
control's region — until the pointer came back and moved.  A
recording, where the pointer never moves, has it in every frame.

**The flat frame was never cleared.**  The picture is drawn flat and
then warped by whatever the pose is, and the flat frame is the same
buffer every time.  A frame that is not cleared keeps the last
picture's light, and that light is then warped by the *next* pose — a
smear of light across the picture that belongs to no moment at all.
Measured: **36 983 sampled pixels** retained from the pose before.

**The band along the jaw reached past the teeth.**  The sweep is a
band of light that runs along the jaw, and the jaw tapers, so the band
reaches out past the outline of the teeth.  It was painted *before*
the clip was set; it is painted inside it now.

### What the recording says

The demo recording the polish pass was checked against was made by
the **packaged** application, so the check was made with the packaged
application too: `scripts/probe_the_shine.py` is a console probe,
built from a copy of the packaging specification, that records a demo
the way the player records one — the same window, the same paint path,
the same recorder — inside the frozen build.

The bottom of the skull, in the two recordings:

| | The mean of the band | The spot at (240, 965) |
|---|---:|---:|
| Before | **63.4** | **243.8** — the white shine |
| After | 29.5 | **22.3** — the backdrop |

The spot that read 244 — near white — now reads 22, which is the
backdrop.  The pictures are `docs/images/polish/shine-after.png` and
`shine-after-frame.png`.

### The Inferno look

The look was too washed out, and it is darker and hotter now.  The
grade is cut hard — the bronze is nearly black — and the key is a
deep blood-ember rather than an orange, so that the light and the
metal are far apart.

| | Before | After |
|---|---:|---:|
| The shadow on the temple | 21.4 | **16.3** |
| The eye, red over green | 2.40 | **2.63** |
| The lit cheek | 45.4 | 35.6 |
| The lit over the unlit | 2.12 | **2.18** |
| The play glyph over its button | 3.58 | 3.50 |

The shadows are a quarter deeper, the crimson is a tenth more
saturated, and the controls keep their contrast against the metal
they sit on: they are dimmer in absolute terms, because the whole
skull is, but they read exactly as they did.

The pictures are in `docs/images/polish/`: the knob with the residue
and without it, close up, the Inferno look before and after, and the
bottom of the skull in the new recording.

## What was not done

* **The puzzle's difficulty and sequences were not touched.**
* **The Third Encounter was not started** — that was the point of this
  increment, and it is now its own: see `docs/third-encounter.md`.
* **The playlist was not redesigned.**
* **The approved soundtracks were not remixed or normalised.**
* **No wind or fire ambience plays during ordinary playback.**
* **The production skull artwork was not modified, regenerated or
  transplanted.**
* **No new audio engine and no new animation framework.**
* **Nothing was captured from the sound card.**  The recording is
  built from files, as it always was; there is no loopback device and
  no microphone.
* **The listening volume was not changed, and the saved settings were
  not touched.**  The cinematic's fade is a gain on top of the
  volume, and it is the volume that is in the player's own settings.
