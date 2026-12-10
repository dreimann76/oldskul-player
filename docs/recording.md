# Record Demo

The relic can record itself: the picture it is drawing, and the music
that is playing with it, into a shareable MP4.

It is not an approximation of the skull. The frames are the pictures
the window has just painted - the same paint path, the same light, the
same pitch, the same breath, the same runes - and the sound is the
part of the music file that was playing while they were painted.

---

## 1. Using it

Right-click the skull and choose **Record Demo ▸ Start Recording**.

While it is recording, the same menu entry becomes **Stop & Save**. A
small label appears beside the skull - a red dot and the time so far -
and the recording goes on until it is stopped.

When it is stopped, the file is written and OldSkul Player says where
it went, and offers to open the folder.

The recording is saved in the user's Videos folder as
`oldskul-demo-YYYYMMDD-HHMMSS.mp4`. A name that is already taken gets
a number on the end rather than overwriting anything.

There is nothing to configure. There has to be a music *file* on this
computer - the sound is taken from the file rather than from the sound
card, so a stream cannot be recorded - but the music does **not** have
to be playing yet. See *Recording before the music starts* below.

### Recording before the music starts

The recording may be started while the relic is dormant: a track is
loaded, the player is stopped, and the recording begins anyway. What
is recorded is the dormant skull, silently, until the music starts.

When the user presses play, the music **joins the recording where it
really began**. The seconds of silence and the dormant picture that
came before it are kept, in their place:

* the video and the sound share one timeline;
* the silence before the music is not trimmed away;
* the music is not shifted forward to the start of the video.

So a recording begun two seconds before the play button is pressed
opens on two seconds of the dormant skull, and the music starts on the
frame the music started on.

**Stop & Save** works before the music has started too. The file is
then the dormant relic with no sound at all - a silent video. The
player is asked about it first, because a silent file in the Videos
folder with nothing said about it looks like a fault, and because
"Record Demo" usually means a demo with sound in it:

> The recording has no sound.
>
> The music is taken from the file that is playing, and it was not
> playing while the recording was being made - so there is nothing to
> put beside the picture.
>
> Keep the recording without sound?

**No** is the default, so the answer has to be a deliberate one. If
the recording is kept, the file is saved and the player says that it
has no sound; if it is not, nothing is written to the Videos folder
at all.

The music is noticed starting by two things together: the player
saying that it is playing, and the playback position moving on from
where it was. A player that has only just been told to play may take
a moment to say that it is playing, and waiting for the word alone
would lose the beginning of the song - and with it the awakening,
which is the moment the music starts.

The safety handling described in *When the music stops making sense*
applies once the music has started: seeking, changing track, changing
the playback speed and stopping the music all end the recording, and
the part that was made is kept.

### Framing

**Record Demo ▸ Framing** chooses how the recording is framed:

| | |
|---|---|
| **Cinematic** | 1920 × 1080, the whole skull as the window draws it |
| **Close-up** | 1080 × 1080, the skull as large as it can be without clipping |

The choice is remembered in the settings file (schema version 6, the
`framing` key), so it only has to be made once. It takes effect on the
next recording: a recording that has started keeps the framing it
began with.

The close-up is a **square crop of the same picture**, scaled up to
fill the square canvas. The square is measured on the artwork itself,
so the skull is not distorted by it, and it is the largest square that
holds the whole skull. The pitch does not clip it either: the head
going down is scaled back into the frame it started in, so the skull
only ever gets smaller and stays centred. Both framings are the same
window's painting - the bronze texture, the spectral light and the eye
readouts are all there in both, and the close-up is simply closer.

---

## 2. FFmpeg

**FFmpeg is not part of OldSkul Player.** It is not bundled, and it
is not downloaded.

That is deliberate. FFmpeg's licence depends on how it was built - a
build with `--enable-gpl` is GPL, a build without it is LGPL - and
either way it is somebody else's program to redistribute. Shipping a
copy inside the executable would be a decision about someone else's
licence, and a silently bundled executable is not something to do
quietly.

The recorder looks for FFmpeg in this order:

1. the **`OLDSKUL_FFMPEG`** environment variable - the way to say
   "this one" for one run;
2. **the path the user chose** with the Browse button, which is the
   same thing said once and remembered;
3. **`ffmpeg.exe` beside the application** - where a copy put there
   deliberately would live, both for the packaged executable and for
   the project itself;
4. **`bin/ffmpeg.exe`** in a source checkout;
5. **the places FFmpeg is usually installed**;
6. **the PATH**.

The fifth is the one that matters in practice. Most people who have
FFmpeg have it because something else put it there, so the recorder
looks in:

| | |
|---|---|
| `C:\Program Files\ffmpeg\bin\ffmpeg.exe` | the usual manual install |
| `C:\Program Files\Shotcut\ffmpeg.exe` | Shotcut ships one |
| `C:\Program Files\HandBrake\ffmpeg.exe` | HandBrake ships one |
| `C:\ProgramData\chocolatey\bin\ffmpeg.exe` | Chocolatey |
| `~\scoop\shims\ffmpeg.exe` | Scoop |
| `%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe` | WinGet |
| `C:\ffmpeg\bin\ffmpeg.exe` | the other usual manual install |

The 32-bit versions of the Program Files paths are looked in too.

### Being there is not the same as working

A file that exists is not an FFmpeg that runs: a copy of the wrong
architecture, or one whose libraries are missing, is there and does
nothing. Every candidate is therefore **run** - `ffmpeg -version` -
and one that does not answer is passed over and the search goes on.
The answer is remembered, so the check is made once rather than on
every recording.

A path that was *asked for* - the environment variable, or the one
the user chose - is not passed over. If it does not work, that is
what the user is told, rather than being given a different one
without being told.

### When there is none

The recording does not start, and the message says so plainly:

> FFmpeg is needed to record, and it could not be found.
>
> It is looked for in the OLDSKUL_FFMPEG environment variable, beside
> OldSkul Player, in the places it is usually installed (Shotcut and
> HandBrake both ship a copy) and on the PATH.
>
> Browse for it, and the choice is remembered.

The message offers **Browse for FFmpeg...**, which asks for the file
and remembers it. The chosen file is run before it is accepted, so a
file that would not work is refused there and then, with the reason,
rather than failing later in the middle of a recording.

The choice is saved in the settings file (schema version 5, the
`ffmpeg_path` key), so it is only needed once. The framing is
remembered the same way (schema version 6, the `framing` key).

Any FFmpeg with `libx264` and the `aac` encoder will do. The
`ffmpeg.exe` and `ffprobe.exe` that come with a normal FFmpeg build
are enough; `ffprobe` is only used by the tests.

---

## 3. What is in the file

| | |
|---|---|
| Container | MP4 |
| Picture | H.264, 1920 × 1080 (Cinematic) or 1080 × 1080 (Close-up), 30 frames a second |
| Sound | AAC, stereo, 192 kbit/s |
| The rune sounds | Mixed in with the music, at the moments they were played, at the level they were played at |
| The music | In as many pieces as there were stretches of it - see *The awakening in the recording* |
| The awakening's soundtrack | Mixed in at the moment it sounded, at the level it sounded at, and only for as long as it was heard |
| Background | dark charcoal (`#14161A`) |
| Length | up to 60 seconds |

The skull is drawn in the middle of the canvas with its shape kept: it
is scaled to fit and centred, never stretched. The artwork's soft
edges sit against the background rather than against the desktop. The
close-up is the one exception to "scaled to fit": it is a square crop
of the picture, scaled up to fill the canvas, with the crop measured
on the artwork so that nothing is distorted and nothing is clipped.

Only the skull is recorded. The desktop, the pointer, the playlist
window, the lighting options dialog and the recording indicator are
not in the picture, because the picture is the window's own painting
rather than a photograph of the screen.

---

## 4. How the picture is taken

Three ways of getting at the window's picture were considered:

| | |
|---|---|
| `QWidget.grab()` | Paints the window a second time. The paint is the expensive part, and doing it twice for every frame is exactly what the recording must not do. |
| `QWidget.render()` | The same problem, and it draws into a device rather than sharing the window's own output. |
| **A shared renderer output** | **What is used.** |

The window now composes its picture into an image of its own and
shows *that*, so the recorder can take the picture that was just
painted without the window being painted again:

```python
picture = self._picture_image()      # the picture, composed away from the screen
...
painter.drawImage(0, 0, picture)
self._capture_picture(picture)       # the recorder takes a copy
```

The recording indicator is a window of its own, so it is never part
of the picture the recorder takes.

### When the skull is not on the screen

A window that is not on the screen is **not painted at all**, and the
pictures a recording is made of come from the paint event - so a
recording made with the skull in the tray used to have nothing in it,
and said so in a way that only mentioned the picture.

The picture is now asked for instead of waited for. The relic is
drawn into an image of its own - the very same drawing that ends up
on the screen, with the same light, the same pitch and the same
runes - and the recorder is given that image whether the window is
showing or not.

So a recording keeps working with the skull in the tray, and the
picture in the file is the picture the player was watching a moment
before they hid it. The cost is one more drawing of the relic per
frame while the skull is hidden: about 2.6 ms, measured.

### When the recording is too short

A recording of a fraction of a second is not a recording - it is the
space between pressing the button and letting go. Fewer than three
frames is refused, and nothing is written:

> The recording was too short to keep: it was 0.0 seconds long.
>
> Hold on for a moment before stopping it.

A file that cannot be played is worse than no file, so a recording
that FFmpeg fails to finish is taken away rather than left in the
Videos folder to be found later.

The picture the recorder receives is the window's own size - 500
pixels wide by default - and it is scaled onto the canvas. That keeps
the recording cheap, but it also means the recording is as sharp as
the window is. **Setting the scale to 150 % before recording gives a
sharper recording**; the Scale menu does that.

---

## 5. The rune sounds in the recording

The rune sounds are played through Qt's own sound effects, which
write to their own audio device — so the recorder does not hear
them, and a recording of a ritual used to be silent at exactly the
moments the player was pressing runes.

They are now put into the recording. While a recording is running,
every rune sound that is played is reported to the recorder, with
the moment it was played and the volume it was played at; the
recorder puts each one at that moment on the recording's own
timeline, and the export mixes them into the file with the music.

| | |
|---|---|
| Where a sound goes | On the recording's timeline — the frame grid — so that it is in step with the picture and with the music. |
| How loud it is | The level the player set for the rune sounds, which is the level it was played at. |
| How it is mixed | By FFmpeg, with the music, at the export. The music is not turned down by the sounds. |
| With no music | A recording made while the relic was dormant, with runes pressed in it, has the sounds in it and no music — and it is not refused as a silent recording, because it is not silent. |

The sounds are not captured from the sound card and nothing about
the music playback changes. The file that was played is the file
that goes into the recording.

### The sounds themselves

The rune sounds are **recordings** now, not made tones. A rune that
is touched sounds a short bronze bell, and the skull's demonstration
of a pattern sounds a shofar at the same pitch — the same seven
notes in two instruments, so that the pattern the skull shows and
the pattern the player gives are the same pattern.

| Moment | The sound |
|---|---|
| A rune is touched | The short bronze bell, at the note the rune holds, made the moment the rune is touched. |
| The skull demonstrates | The shofar, at the same pitch, 0.90 seconds long. |
| The answer is right | Nothing more. The bell note of the rune just given is the confirmation. |
| The answer is wrong | A short, damped knock, made out of the bell's own low note with the ring taken out of it. |
| A ritual begins | Its chime — 1.48 seconds, over the sweep across the jaw. |
| A stage is done | Its chime — 1.28 seconds, and over before the next stage's first note. |

**Nothing is generated any more.** The cascade of struck notes that
used to end a stage has been retired: every sound the rituals make is
now a recording.

**The samples ship in the package**, under
`assets/skull_relic/sounds/`, and the frozen build collects them.
`scripts/make_the_rune_samples.py` makes the bell and the shofar
again from the two auditions if those change. The four chimes are
curated recordings, supplied ready-made and used as they are.

**One touch is one sound.** The note is played when the rune is
touched, not when it is let go of, and nothing is stacked on it. The
old synthesized click is gone: it was the casino-like tick that
played under every touch, and a bell note is the feedback now.

The recorder hears about the recordings exactly as it heard about the
made tones — by name, and through the same file that was played. One
thing changed: the mixed sounds now stop short of full scale,
because the file is encoded again afterwards and a lossy encode of a
sound that is already at full scale overshoots. Without that room a
pile of overlapping sounds came out of the recording cracking.

`docs/rune-sound-recording.md` has the design in full, including
why the sounds are mixed the way they are and what was measured.

### Lost frames

The recorder can lose the *picture* of a frame when the encoder
cannot keep up with the painting. That frame is not dropped: it
still happens and it still counts, and it shows the picture before it
again.

So a recording that loses frames is **not a shorter recording**. The
frame grid is untouched, the sound is placed on that grid, and the
sound does not move. The number of repeated frames is counted and
written to the log, so a loss is reported rather than passed over in
silence.

The sound matters more here than the picture does: a recording that
is a fraction of a second shorter would slide its sound against its
picture, and that is the thing a recording must not do.

### Pausing, seeking and changing track

Pausing the music, seeking it, changing the track and changing the
speed all end the recording, and what was made is kept — the sound
of a recording must match its picture. A rune sound played after
any of those is not in a recording, because by then there is no
recording to put it in.

The music not having *started* is different: a recording made while
the relic is dormant is waiting for the music, and that is not a
broken recording. The rune sounds played during that wait are in the
recording, on the wall's clock.

---

## 6. How the sound is lined up

The sound is not captured from the sound card. It is taken from the
music file, using the playback position at two moments:

* the position when the **music started** - that is where the sound
  begins, and
* the position when the **last frame** was captured - that is where it
  ends.

Neither is the moment the button was pressed. Between the click and
the first frame there is FFmpeg starting up and a frame being
painted, and the recording starts when the picture is actually there.

So the recording is made in two passes:

1. the frames are encoded into a temporary file with no sound;
2. that file is muxed with the part of the music file between the two
   positions, and the temporary file is thrown away.

The second pass copies the picture without re-encoding it, and encodes
the sound as AAC.

### The frame schedule

The frames are on the **music's** clock, not on the wall's and not on
the painting's.

Every frame of the recording covers one thirtieth of a second of the
music, and it shows the relic as it was at that moment - the last
picture that had been painted by then. The schedule is therefore
derived from the playback position, and the picture and the sound are
on one timeline rather than two. A busy machine, a slow paint or a
slow encoder cannot make them drift apart.

The wall clock is still watched, but only for one thing: to notice
that the music has been **seeked**. The position is compared with the
position that the time since the last frame would account for, and a
jump that it cannot is a seek - which ends the recording, because a
recording of a seeked track has sound that does not match it.

If the encoder cannot keep up, the frame that was missed shows the
picture before it again - the recording still has the same number of
frames, and the sound still lines up - rather than the video running
short and the sound drifting ahead of it.

The drift is measured, not assumed: the clicks of the synthetic track
are on the seconds in the **decoded** audio of a six-second
recording, to within a frame.  A sound that ran ahead of its picture
would still line up at the beginning and be out at the end.

### When the recording starts before the music

Before the music starts there is nothing to be in step with, so the
dormant frames are on the **wall clock** instead: a frame every
thirtieth of a second, showing the dormant skull. What matters is not
the moment but the **count** - the number of frames is the length of
the silence that comes before the music.

When the music starts it joins the recording at the frame the
recording is already at. The music's own position in the file is
remembered, so the part of the file that is muxed in is the part that
was playing, and the sound is delayed by exactly the frames that came
before it.

The delay is a **filter**, not a timestamp:

```
[1:a]aformat=channel_layouts=stereo,adelay=2000|2000[a]
```

The delay has to be *in* the samples. A stream that simply starts
later is a stream a player may trim away, and the whole point is that
the leading silence is *in* the file, in front of the music. The audio
is made stereo first, because `adelay` takes one delay per channel and
an older FFmpeg has no way of saying "all of them": a one-entry list
would delay the left channel and leave the right where it was, which
would throw the stereo image to one side.

The delay is counted in frames rather than in wall-clock milliseconds,
so the sound and the frame grid cannot disagree about where the music
begins.

If the music never starts at all there is nothing to delay: the
recording is muxed with no sound track and saved as a silent video -
but only if the user has said they want it. See *Recording before the
music starts* above.

### When the music stops making sense

A recording whose sound does not match its picture is worse than no
recording, so the recording ends - and keeps what it has - when:

* the music is paused or stopped **after it has started**;
* the music is **seeked**: the position is watched, and a jump that
  the passage of time cannot account for is a seek;
* the track changes;
* the playback speed changes;
* the recording reaches its maximum length.

A recording that is *waiting* for the music is not a broken
recording, so a player that is still stopped does not end it.

The user is told why, and the part that was recorded is saved.

---

## 7. The awakening in the recording

An awakening is the one thing the player does that changes the sound:
the music is faded out and stopped, the horn sounds, and the music
comes back faded in.  A recording made across one used to have the
music running straight through it and **no horn in it at all**, because
the recorder's sound was built at the end of the recording from the
music file and the rune sounds - and the horn is neither of those.

The recorder knows about the awakening now.  The cinematic
**announces** what it does to the music, and the recorder puts each of
those in the file where it happened.  Nothing is inferred from watching
the playback position: a recorder that polls the position cannot see a
fade that is happening, only one that has happened.

### The music is in as many pieces as there were

The music is no longer one stretch of the file.  It is a **span** per
stretch of music, and a cinematic makes two of them: the music from
where it started to where it was stopped, and the music from where it
was put back to the end of the recording.

| | |
|---|---|
| Where a span starts | On the recording's own timeline, at the frame the music began there |
| Where the music came from | The position in the track the music was at - so the right part of the file is used |
| The gap between the spans | Silence, because the music really was stopped |
| The fade out | Over the last 0.4 s of the first span |
| The fade in | Over the first 0.4 s of the second span |

Each span is its own FFmpeg input and its own branch of the mixing
graph:

```
-ss 2.600 -t 5.760 -i music.mp3
[1:a]aformat=channel_layouts=stereo,afade=t=out:st=5.360:d=0.400:curve=hsin,adelay=0|0,apad,atrim=0:21.233,asetpts=N/SR/TB[m0]
```

The fade is a **filter**, and it is in the samples rather than in the
level of the branch, so that it happens at the right moment *in the
piece of music*: the source is cut with `-ss` **before** it is read,
so the piece of music starts at zero and the fade's start is counted
from there.  (A trim that does not trim leaves the fade fading the
whole excerpt to nothing.)

The curve is a raised cosine, which is within a hundredth of the
smoothstep the cinematic fades the music with - the two are the same
shape to the ear.

The mixer still divides by the number of things it is mixing and
multiplies the result back up, and every branch is padded to the
length of the picture, so every one of them is playing for the whole
of it: the silence between the pieces of music is silence *in* a
branch, and not a branch that has stopped.

### The recording does not stop when the music does

The frames of a recording are on the music's clock, so that the
picture and the sound are on one timeline.  A cinematic stops the
music - and a recording that stopped there would be a few seconds
long with nothing in it.

So there are three clocks, and the recorder knows which one it is on:

| | |
|---|---|
| Before the music starts | The wall clock - the dormant frames are a frame every thirtieth of a second |
| While the music plays | The music's clock - a frame covers a thirtieth of a second of music |
| While a cinematic has the music stopped | The wall clock again - the recording keeps its length |

The music's clock is joined again where it left off when the music
comes back, so the recording does not jump.

### The horn is an ordinary sound

The soundtrack is put into the recording the way a rune sound is: it
is a file, it is placed at the moment it was heard, and it is mixed in
at the level it was heard at.

| | |
|---|---|
| Where it goes | At the moment the cinematic says the horn began - not when it was loaded |
| How loud it is | The level the sound effects are set to, which is the level it sounds at |
| How long it is | The length of the approved mix: 7.65 s for ColdSkul and 12.70 s for BurnSkul |
| The file | The approved mix itself, byte for byte - it is not remixed and not normalised |

A soundtrack that was loaded and never played is not in the recording
at all: the horn is announced when it **begins to sound**, and not
when it is loaded.

The horn is a sound effect, and it sounds at the level the other sound
effects sound at.  A player who has turned the effects down gets an
awakening that is turned down too, and a recording of it says so.
This is the one live change the increment makes, and it is made so
that the recording and the awakening are the same thing.

### When the awakening is interrupted

| | |
|---|---|
| The recording stops during the fade-out | The music is faded out at the end of the recording, because the fade is announced when it begins |
| The recording stops during the horn | The horn is cut to the end of the recording - it is only in the file for as long as it was heard |
| The awakening is cancelled | The horn is cut short where it was cut, and the music stays stopped |
| The awakening is cancelled during the fade | The fade is taken out again, because the gain goes back - and the recording says that the dip in the music is not in it |
| The player starts the music again after a cancellation | The music comes back in the recording, at the place it was put back |
| The track changes | The recording ends, as it always did - the part of the music that would be cut out of it would be the wrong part |

A recording that is **not quite what was heard says so**: the notes
are kept and given to the player with the finished recording.

### What it looks like

`scripts/record_an_awakening.py` makes such a recording - a real
awakening, the real soundtracks - and measures it:

```
.\.venv\Scripts\python.exe scripts\record_an_awakening.py coldskul --tone
```

The `--tone` records a steady tone instead of the real music.  A tone
is not music, but it makes the recording *measurable*: the fade out
and the fade in can be seen in the level, and the horn can be told from
the music by its pitch.

The ColdSkul recording, measured a quarter of a second at a time:

| | The music | The horn |
|---|---:|---:|
| 0.00 s | 4 915 | 0 |
| 5.00 s | 4 915 | 0 |
| 5.25 s | 4 673 | 1 |
| 5.50 s | 1 493 | 3 |
| 5.75 s | 0 | 0 |
| 6.25 s | 0 | 0 — the horn's wind has begun |
| 7.25 s | 27 | 13 — the horn's note |
| 12.75 s | 1 | 0 |
| 13.00 s | 0 | 0 |
| 15.00 s | 1 238 | 0 — the music coming back |
| 15.50 s | 4 915 | 0 |
| 21.25 s | 4 915 | 0 |

The music is at full level, fades out over 0.4 s, is silent while the
horn sounds, and fades back in over 0.4 s.

The *sync* is measured against the sound itself: the horn is found in
the decoded audio, and it is where the cinematic said it would be, to
within a frame or two.

---

## 7a. The Third Encounter in the recording

The Third Encounter stops the music and puts it back, the same way an
awakening does, and the recorder is told about it in the same way: the
fade is announced, the pause is announced, and the music's return is
announced with the position it was put back at.

The difference is the **voice**, which is a sound like any other, and
goes into the recording at the moment it began to sound, at the level
it sounded at, and for as long as it was heard.

```
.\.venv\Scripts\python.exe scripts\play_the_encounter.py
.\.venv\Scripts\python.exe scripts\check_the_encounter_recording.py <recording> <track>
```

The second script looks inside the recording and measures it: the
music is *found* in the decoded audio and compared with the track it
was made from, and the voice is found and compared with the file in
the package.  A stream that is the right length can be silent from
end to end, so the samples are what is read, not the metadata.

The whole of the encounter is in `docs/third-encounter.md`.

---

## 8. Performance

The recording's work is kept off the GUI thread and out of the
painting:

| | |
|---|---|
| The window's paint | unchanged: the picture is composed once and shown |
| Copying a frame | 0.3 ms |
| Composing the canvas and turning it into bytes | 3.3 ms, on the writer thread |
| The encoder | a separate FFmpeg process |

The frames waiting for the encoder are bounded by **memory** rather
than by their number: at most 24 MB of pictures may be waiting at
once. A slow encoder costs the *picture* of a frame, not the frame
itself and not the memory, and it never holds up the painting - the
queue is filled without waiting, and the painting thread never blocks
on the encoder.

An encoder that falls more than two seconds behind ends the
recording, with a message: a recording whose picture is seconds behind
its music is worse than no recording.

Measured on the development machine, the window's own paint is 4.6 ms
a frame at 500 × 457 and 9.7 ms at 1181 × 1079 - which is why the
recording scales the window's picture onto the canvas rather than
painting the relic again at full size.

---

## 9. The tests

`tests/test_skull_recording.py` covers:

* where FFmpeg is looked for, and that an environment that points at
  nothing is not papered over;
* that a recording refuses - with a message - when there is no FFmpeg,
  no music, or no music *file*;
* that the **frame schedule is the music's**: that a frame is made
  when the music moves on rather than when the clock does, that the
  frames are one thirtieth of a second of music apart, that a frame is
  given the picture that was on the screen at its own moment, and that
  an encoder that cannot keep up costs the *picture* of a frame rather
  than the frame - so that the recording keeps its length and the
  sound still lines up;
* **that a recording may begin before the music does**: that the
  dormant skull is recorded while the player is stopped, that the
  music joins the recording at the frame it really began on, that a
  recording which never played is saved without sound, and that a
  recording which was already playing has its sound from the first
  frame;
* **that the sound is where the picture is after a leading silence**:
  a synthetic track with a click on every second is recorded after a
  known delay before the music starts, and the recording is decoded -
  the picture with one decoder and the sound with another - to check
  that the sound starts on its click at the moment the picture starts
  to move, and not at the beginning of the video;
* that the file is a playable MP4 with an H.264 picture at 1920 × 1080
  and 30 frames a second, and an AAC stereo sound;
* that the sound **does not drift**: the clicks in the decoded audio
  are on the seconds, to within a frame, all the way through the
  recording — a sound that ran ahead of its picture would still line
  up at the beginning and be out at the end;
* **the two framings**: that there are two of them, that an unknown
  name falls back to the cinematic one, that the cinematic one shows
  the whole picture, that the close-up is a square that holds the
  whole skull, that the close-up does not zoom the skull in (the
  crop is the artwork's own content, so the head going down still
  fits), that the close-up is recorded as a 1080 × 1080 square, and
  that the choice is remembered;
* that the recording ends when the music stops, is seeked, or is
  played at another speed;
* that a recording with **no pictures** and a recording of **one
  frame** are both refused, with a message that says what to do, and
  that neither leaves a file behind;
* that a recording with **no sound** is refused unless it is asked
  for, and kept when it is;
* that **one recording does not spoil the next**: a second recording
  on the same recorder has pictures in it, and so does one made after
  a recording was cancelled;
* that cancelling throws the temporary file away, and that a failed
  recording leaves nothing behind;
* that the menu offers to start and to stop, that the framing is
  offered in the menu and can be chosen, that the indicator is a
  window of its own, that the recording is saved in the Videos folder
  without overwriting anything;
* that the **real window**, painting headlessly, records the picture it
  painted, and that it keeps painting while the recording runs - the
  dormant skull has to be recorded too.

`tests/test_skull_recording_window.py` covers the window's side of it:

* that a **hidden** skull still gives the recorder pictures, and that a
  visible one does too;
* that a recording with no sound is kept only when the user wants it,
  thrown away when they do not, and not asked about when it has a
  sound;
* that a second recording works after the first, and that a recording
  can be made after a cancelled one.

`scripts/validate_recordings.py` proves the whole thing end to end,
headlessly, with `ffprobe`:

| Case | What it proves |
|---|---|
| the music playing, the skull showing | a playable MP4 with a picture and a sound |
| the music playing, the skull hidden | the same, with the skull out of sight |
| the music starting after the recording | the silence before the music is *in* the file - the sound begins 1.5 s in, not at the start |
| the music never starting | refused with a message, no file left behind; kept as a video-only file when it is asked for |
| a recording of nothing | refused with a message, no file left behind |
| two recordings in a row | both are made, with pictures and sound |

`tests/test_skull_recording_cinematic.py` covers the awakening in the
recording:

* that the music is in **two pieces** across an awakening, and that the
  middle of it is silent;
* that the music **fades out** at the end of the first piece and **fades
  in** at the start of the second;
* that the soundtrack is in the recording, and that it is **where the
  cinematic said it would be** - measured against the decoded audio,
  to within a frame or two;
* that there is **no music under the horn**, and no horn under the
  music;
* that a horn cut short is only in the recording for as long as it was
  heard, and that a recording that ends with the horn sounding ends
  with the horn;
* that a recording begun in the middle of an awakening has the music
  join it when the music comes back, and silence before that;
* that the music that comes back by itself - the player pressing play
  after cancelling an awakening - is in the recording too;
* that a cancelled awakening leaves the music stopped;
* that a recording that stops during the fade-out still has the fade;
* that the mixing graph has a branch for each piece of music, with its
  own delay and its own fades.

`tests/test_skull_awakenings.py` covers the other half of it - the
cinematic's side:

* that the fade, the pause, the resumption, the soundtrack and the
  cutting short of the soundtrack are all **announced**;
* that a fade that is abandoned is announced as abandoned;
* that the soundtrack follows the level of the other sound effects;
* and that the **window tells the recorder** all of it.

`tests/test_skull_rune_audio.py` covers the rune sounds in the recording:

* that a sound heard while the relic is dormant goes on the wall's
  clock, and one heard while the music is playing goes on the
  music's;
* that a sound heard outside a recording is not kept;
* that the sound is in the **decoded** file at the moment it was
  played — the file is decoded and measured, not assumed;
* that several sounds are all in the file, each where it was played;
* that a recording with no music but with sounds in it is made, and
  is not refused as a silent recording;
* that **the music keeps its level** when the sounds are mixed in,
  and is not turned down by them;
* that several sounds at once do not clip the file;
* that a sound with no picture to go with is left out rather than
  moved back into the recording;
* that past the limit of what FFmpeg can be given an input each, the
  sounds are mixed into one file instead — and none of them is lost;
* that a recording which **lost every frame's picture** is still
  exactly as long as it should be, and its sound is still where it
  was played.

`scripts/validate_rune_audio.py` makes six recordings through the
real window and measures each one: a rune-only recording, a
recording with music and several rune interactions, one that spans
the music starting, one with overlapping sounds, a thirty-second one
for the drift, and one stopped while a sound was still ringing.

`tests/test_skull_ffmpeg.py` covers:

* the order of the search, and that the places FFmpeg is usually
  installed - Shotcut, HandBrake, Chocolatey, Scoop, WinGet - are in
  it;
* that the packaged executable searches its own folder;
* that a file which is there but would not run is passed over, and
  that one which was *asked for* is not;
* that a chosen path which has gone, or which would not run, is
  reported as such;
* that the chosen path is remembered in the settings file, and that a
  settings file written before it existed still loads.

The tests that need FFmpeg are skipped when there is none:

```
OLDSKUL_FFMPEG="C:\Program Files\Shotcut\ffmpeg.exe" pytest tests/test_skull_recording.py
```

Everything runs headlessly: the suite sets `QT_QPA_PLATFORM=offscreen`,
so the skull is painted into a buffer and no window is ever shown.

---

## 10. Limitations

* **One local file.** The sound comes from the music file, so a
  stream cannot be recorded, and there is no recording of anything but
  the track that is playing.
* **The picture is the window's size.** A recording is as sharp as
  the window is; set the scale to 150 % for a sharper one. The
  close-up makes the skull larger in the frame, but it is still the
  window's own picture being scaled up.
* **Sixty seconds at most.** The length is a limit, not a setting.
* **No audio processing.** The sound is the file's own, taken
  between two positions; the volume the user set is not applied to it.
* **The rune sounds are placed on the music's clock.** Once the
  music is playing, a sound played at a moment is placed where the
  music's position says that moment is — which is a little before
  the wall clock would say, because the player takes a moment to
  start. That is deliberate: the sound belongs with the music that
  was sounding when it was played.
* **A sound with no picture to go with is left out.** A sound heard
  after the last frame is not moved back into the recording; a sound
  in the wrong place is worse than a sound that is not there.
* **The frames can lose their pictures.** When the encoder cannot
  keep up, a frame shows the picture before it again. The recording
  keeps its length and the sound does not move, but the picture is
  repeated rather than new. The count is written to the log.
* **One output format, two framings.** MP4, H.264 and AAC. The size
  of the frame is the only choice: 1920 × 1080 or 1080 × 1080.
* **A fade that is abandoned is not in the recording.** If an
  awakening is cancelled while the music is fading, the gain goes back
  and the music carries on at full level. The recording cannot show
  that - the dip would have to be a dip that does not reach silence,
  and there is no such thing in the filter graph - so the fade is
  taken out again, and the recording **says so** rather than passing
  for one that is exactly what was heard.
* **The music's level in the recording is the file's own.** The
  listening volume is not applied to it, as it never was; the
  cinematic's fade is, because the fade is a separate thing from the
  volume and the recording keeps the two apart.
