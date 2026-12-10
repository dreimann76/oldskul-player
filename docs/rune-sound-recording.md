# Putting the rune sounds into the recording

**This is the design, and it is built.** The sections below say what
was to be done and why; the *as built* notes say what turned out to
be true when it was done, and where the design had to change.

The approach is the one that was asked for: **the sounds are
reconstructed into the exported file from timestamped sound events,
mixed by FFmpeg.** The music is not captured from the sound card, the
music playback is not rewritten, and no loopback, microphone or
Windows audio hook is introduced.

---

## 1. What is missing today

The recording is made of two things:

* the **picture** — the frames the window painted, encoded live into a
  temporary MP4;
* the **music** — the part of the music *file* between two playback
  positions, muxed in afterwards with `adelay`.

The rune sounds are in neither. They are played through
`QSoundEffect`, which writes to its own audio device, and the
recorder has never heard of them. A recording of a ritual is therefore
silent at the moments the player is pressing runes, which are exactly
the moments worth hearing.

## 2. What has to be true of the result

| | |
|---|---|
| The taps are at the right moment | The tap the player heard at 12.4 s into the recording is at 12.4 s in the file. |
| They sound as they did | The same sample, at the same volume, mixed with the music rather than over the top of it. |
| The music is unaffected | The music in the file is the music from the file, not a recording of the speakers. |
| No drift | The tap and the picture it belongs to stay together for the whole recording. |
| Nothing breaks when there is no music | A recording made before the music starts may have taps and no music; a recording with neither has no sound at all and is said so. |
| The result is verified | The exported MP4 is decoded and the taps are found in it, not assumed to be there. |

## 3. The video timeline

Everything hangs on one fact: **the video's timeline is the frame
grid.**

Frame *k* of the recording is at video time *k* / 30 seconds, and
that is true in both halves of a recording:

* the **dormant** frames (before the music starts) are emitted on the
  wall clock, one every 1/30 s;
* the **music** frames are emitted on the music's clock, one every
  1/30 s of music, starting from the frame the music joined at.

The two halves share the grid, so the whole recording has one
timeline and the handover is seamless: the music begins at video time
`_music_start_frame` / 30, and the music *file* is delayed by exactly
that much (`adelay`), so the music and the picture agree.

That means an event does not need to know about the music at all. It
needs a **video time**, and the video time is the only timeline the
event ever has.

### Getting the video time

The recorder already knows where it is on the grid, so it can answer
"what time is it in the recording right now?":

```python
def video_time(self) -> float:
    """When 'now' is, in the recording being made."""
    if self._playing and self._music_start_position is not None:
        # The music's clock, which is the grid the frames are on.
        position = self._engine.position()
        return (self._music_start_frame / FRAME_RATE
                + max(0.0, position - self._music_start_position))
    # The wall clock, before the music has joined.
    return self._submitted / FRAME_RATE
```

The two halves agree at the handover: when the music begins, the
music's clock reads `_music_start_frame` / 30 and the frame counter
reads the same number.

The event is placed at the **middle of the frame that is on the
screen** when the sound is played, so that the tap belongs to the
picture the player was looking at and not to the one before it. In
practice that is a third of a frame (11 ms) of choice, which is well
inside the tolerance of what a listener could notice.

## 4. Where the events come from

`RuneSounds.play(name)` is the **only** place a rune sound is
actually sounded. It is the natural place to notice that one has
happened, and it has three things to hand:

* the **name** of the sample — the key into `rune_sounds.SAMPLES`;
* the **volume** it was played at — `RuneSounds.volume()`, which is
  the level from the settings, `volume_for_level()`;
* the fact that it was **audible at all** — `play()` returns early
  when the sounds are off or the volume is zero, and no event is
  recorded for a sound that nobody heard.

`RuneSounds` is given an optional **sink** — a callable that is told
about each sound:

```python
def set_event_sink(self, sink) -> None:
    """Be told about every sound that is played."""
```

and `play()` calls it on the way past. The sink is set by the window
while a recording is running and cleared when it stops, so nothing is
recorded outside a recording and no sound is delayed by being
recorded.

The sink is the window's, and the window knows the recorder:

```python
def _on_rune_sound(self, name: str) -> None:
    recorder = self._recorder
    if recorder is not None and recorder.is_recording():
        recorder.add_event(name)
```

`recorder.add_event(name)` reads the recorder's own video time and
the sounds' own volume, so the event is a complete record:

```python
@dataclass(frozen=True)
class SoundEvent:
    """One sound that was heard, and when it was heard."""
    name: str      # the sample's name
    time: float    # seconds into the recording
    volume: float  # how loud it was, from 0 to 1
```

Nothing else needs to change in `rune_sounds.py` beyond the sink: the
samples, the levels and the playback are untouched, and the rune
sounds keep playing through their own device exactly as they do now.

## 5. Mixing them in with FFmpeg

The export is already a second FFmpeg pass that muxes the music with
the picture. The events join that pass.

The music alone:

```
[1:a]aformat=channel_layouts=stereo,adelay=2000|2000[a]
```

With events it becomes a graph with one branch per event, all mixed
together:

```
[1:a]aformat=channel_layouts=stereo,adelay=2000|2000,apad,atrim=0:41.200,asetpts=N/SR/TB[m];
[2:a]aformat=channel_layouts=stereo,adelay=12400|12400,volume=0.5000,apad,atrim=0:41.200,asetpts=N/SR/TB[e0];
[3:a]aformat=channel_layouts=stereo,adelay=31000|31000,volume=0.5000,apad,atrim=0:41.200,asetpts=N/SR/TB[e1];
[m][e0][e1]amix=inputs=3:duration=longest:dropout_transition=0,volume=3,
    alimiter=limit=0.95:level=disabled,atrim=0:41.200,asetpts=N/SR/TB[a]
```

and the output takes `[a]`:

```
-map 0:v:0 -map "[a]" -c:v copy -c:a aac -b:a 192k -ac 2
```

Each piece of it is there for a reason:

* **`adelay`** puts the event at its video time. The delay has to be
  *in the samples* rather than a timestamp offset, for the same
  reason the music's delay is: a stream that starts later is a stream
  a player may trim away.
* **`aformat=channel_layouts=stereo`** makes the mono sample stereo
  before the delay, because `adelay` takes one delay per channel. A
  one-entry list would delay the left channel and leave the right
  where it was, which throws the stereo image to one side.
* **`volume`** is the level the sound was heard at. The sample's own
  gain is already inside the WAV; this is the *player's* level on top
  of it, which is what `QSoundEffect.setVolume` did.
* **`apad` and `atrim`** make every branch exactly as long as the
  picture. If one branch ran out early the mixer would renormalise,
  and the music would swell up at that moment — the sort of thing a
  recording must not do.
* **`amix` and then `volume=N`** mixes without turning anything
  down. See *as built* below: the mixer divides by the number of
  things it is mixing, and the result is multiplied back up.
* **`alimiter`** is only there for the peaks. Two taps together can
  be louder than one, and the file must not fall apart when they are.
  It does not turn anything down that is within range.
* **`atrim` / `asetpts`** cut the mixed sound to the length of the
  picture, so the file's sound does not outlast its video.

### As built: the mixer divides, and the weights cannot undo it

The plan assumed `amix` had a `normalize` option. **FFmpeg 4.2 does
not**: it has `inputs`, `duration`, `dropout_transition` and
`weights`, and it always divides the sum by the total weight.

The weights cannot undo it, either. The output is

```
sum(weight_i × sample_i) / sum(weight_i)
```

so scaling every weight scales the divisor by the same amount and
nothing changes. This was measured, not assumed: mixing two
different sines with the weights `1 1`, `2 2` and `4 4` gave
*identical* results.

So the sum is put back up afterwards: the mix is multiplied by the
number of branches. The music therefore keeps the level it had, and
each sound keeps its own — which is what "the music is not turned
down by the sounds" means in practice.

The `aformat=channel_layouts=stereo` on every branch costs three
decibels, because that is what making a mono signal stereo costs in
this FFmpeg. It is applied to *every* branch, so it changes nothing
about the balance between them.

### As built: the limit, and what happens past it

Each event is one input to FFmpeg and one branch of the filter
graph, and the graph is written into the command line — which is not
endless. A limit of `MAX_EVENTS = 128` was set.

Past the limit the sounds are **not** left out. They are mixed into
one file first, by `rune_sounds.mix_events()`, and FFmpeg is given
that one file instead of a hundred and twenty-eight. The mixing there
compresses the peaks rather than cutting them off, so that two taps
together do not turn into a crack.

So there are two ways to mix the sounds and both are tested: one
input each, and one file for all of them.

### When there is no music

Two cases, and they are different:

* **Events but no music.** The music never started (the relic was
  dormant the whole time), but runes were pressed. The file still
  gets an audio track, holding the events only. `amix` is given the
  event branches alone.
* **Neither.** No music and no events. The file has no audio track at
  all, and this is the case the current code already reports.

`has_sound()` decides which of the two the user is in, so it has to
grow a second condition:

```python
def has_sound(self) -> bool:
    """Whether the recording will have any sound in it."""
    return self._music_start_position is not None or bool(self._events)
```

The window's message has to grow with it. "It has no sound: the music
never started" is not the whole story once the runes are in it — the
message should say which of the two happened.

## 6. Keeping the picture and the sound together

The drift risk is not in the mixing; it is in the two clocks.

The **music** is cut from the file by position (`-ss` / `-t`) and
delayed by the number of frames that came before it
(`_music_start_frame` / 30). The **events** are placed at video times
read from the same grid. The **picture** is on the frame grid. All
three are the same grid, so there is nothing to drift.

Two things would break that, and both are worth a test:

* **An event placed on the wall clock while the music is on the
  music's clock.** That is why `video_time()` has two branches and
  not one: the branch is chosen by whether the music has joined.
* **An event recorded after the last frame.** The last frame is at
  `(_written - 1)` / 30; an event later than that would be in a part
  of the file that has no picture. Events are clamped to the last
  frame's time, and the mixing is trimmed to the video's length
  anyway.

The accuracy of the placement is bounded by two things: the frame
grid (33 ms) and `adelay`'s resolution (1 ms). The event is placed
within a third of a frame of the truth, and `adelay` adds no more
than half a millisecond. That is well inside what is audible.

### As built: the ruler is the music, not the wall

The events are placed on the recording's own clock, and the
recording's clock is the *music's* clock once the music is playing.
That is not the same as the wall's clock, and the difference is
worth knowing about: **the player takes a moment to start the
music.** Between the play button and the first sound there is a
delay of a tenth of a second or so — the player has to spin up and
the position has to move — and the recording's music is placed where
the music's *position* says it is, not where the button was pressed.

So a sound played two and a half seconds into a recording lands a
little earlier than the wall's clock says, and that is correct: it
lands with the music that was sounding at the moment it was played.
The recording's ruler is the music, because the music is what the
player heard.

Before the music starts there is no music to be in step with, so the
dormant frames are on the wall clock and so are the sounds played
during them.

### As built: lost frames do not move the sounds

The recorder can lose the *picture* of a frame when the encoder
cannot keep up. That frame is not dropped: it still happens and it
still counts, and it shows the picture before it again. So:

* the recording keeps its length — the frame grid is untouched;
* the sounds are placed on that grid, so they do not move either.

This is tested by giving the recorder no room at all for a picture,
so that *every* frame is a repeated one, and then checking that the
exported file is exactly as long as thirty frames of music and that
the sound in it is still where it was played.

The number of repeated frames is counted and logged, so a loss can
be reported rather than passed over in silence. On the development
machine the encoder kept up with every frame of a thirty-second
recording, so the loss was nil; on a busier machine it will not be.

**A recording that loses frames is not a shorter recording.** If it
were, the sound would slide against the picture — and the sound
matters more than the picture does.

### Pausing, seeking and changing track

All three end the recording, and what was made is kept. That is the
rule the recorder already had — a recording whose sound does not
match its picture is worse than no recording — and the rune sounds
follow the same rule:

| | What happens |
|---|---|
| **Pausing the music** | The recording ends as soon as the player says it is no longer playing. A sound played after the pause is not in a recording, because there is no recording to put it in. |
| **Seeking** | The recording ends. The position is watched, and a jump that the passage of time cannot account for is a seek. |
| **Changing track** | The recording ends. The track is checked as well as the position, because a new track usually moves the position — but it need not, and the part of the music that would be cut out of a different file would be the wrong part. |
| **Changing the speed** | The recording ends. The music would no longer be at the rate the frames were made for. |

The one thing that does *not* end a recording is the music not having
started yet: a recording made while the relic is dormant is waiting
for the music, and that is not a broken recording. The sounds played
during that wait are on the wall's clock, and they are in the
recording.

## 7. Verifying it

The exported file is **decoded and measured**, not assumed.

| | Check |
|---|---|
| There is an audio stream | `ffprobe` reports one, and it is stereo AAC. |
| It is not silence | The decoded sound has energy where the sound was played. |
| The sound is where it should be | The decoded sound is measured in a band the music is not in, and the onset is compared with where the sound was played. |
| The music is still there | The music's own content is still present and in the right place; the sounds are mixed *with* it, not over it. |
| The music is not turned down | The music's level in a recording with sounds in it is the same as in one without. |
| Nothing clips | The peak of the decoded sound is below full scale, even when several sounds are at once. |
| No drift | The last sound's measured position and its expected position differ by less than a frame or two. |

The last one is the one worth being strict about, because drift is
the failure that a file that merely *plays* would not reveal.

### As built: the measurements

`scripts/validate_rune_audio.py` makes six recordings through the
real window and measures each one. The music it records against is
quiet, with a click on every second at a frequency none of the rune
sounds reach, so that the two can be told apart in the finished file
and each measured on its own.

| | Measured |
|---|---|
| A rune-only recording | The three sounds were heard at 0.522 s, 1.210 s and 2.021 s, and were played at 0.515 s, 1.203 s and 2.015 s. |
| A recording with music and four sounds | Every sound was within **1 ms** of where the music says it should be. |
| A recording spanning the music starting | The sound heard while dormant was within 7 ms of the wall clock; the one heard while the music played was within **1 ms** of where the music says it should be. |
| Four sounds at once | The peak was 21 628 of 32 767 — loud, but not clipping — and the music kept its level. |
| A thirty-second recording, a sound every two seconds | All fourteen were found; the worst was **36 ms** out and the drift over the whole recording was **16 ms**. |
| A recording stopped while a sound was ringing | The sound is in it, the sound does not outlast the picture, and it was not stretched. |

The worst error anywhere was 36 ms — a little over one frame — and
the drift over half a minute was 16 ms, so the timing is steady
rather than sliding.

No frames were lost on the development machine: the encoder kept up
with every frame, including all 840 of the thirty-second recording.

## 8. What changed

| File | Change |
|---|---|
| `src/oldskul/skull/rune_sounds.py` | The event sink, and a `play()` that tells it. Plus `sample_file()`, which says where a sound's file is, and `mix_events()`, which mixes a great many sounds into one file. |
| `src/oldskul/skull/recording.py` | `SoundEvent`; `add_event()`; `video_time()`; `has_music()` and `has_sound()`; `repeated_frames()`; the export builds the mixed graph. |
| `src/oldskul/skull/window.py` | The window wires the sink to the recorder while a recording is running and unwires it when the recording ends; the "saved" message says which kind of silence it is. |
| `tests/test_skull_rune_audio.py` | The event schedule, the placement, the mixing, the level, the clipping, the limit and the lost frames. |
| `scripts/validate_rune_audio.py` | The six recordings, measured. |
| `docs/recording.md` | The recording's documentation gains a section on the rune sounds. |

Nothing about the music playback, the audio engine, the puzzle state
machine or the artwork changes. The rune sounds are still played
live, through their own device, exactly as they are now; the
recording simply hears about them and puts them in the file.

**The sounds themselves are not touched.** The mechanism works with
whatever the rune sounds are: they are looked up by name in
`rune_sounds.SAMPLES` and the file that was played is the file that
goes into the recording. Replacing the tones with samples of horn
or of anything else is a change to the table of sounds, and nothing
else.

## 9. The questions, and how they were settled

1. **How loud should the taps be against the music?** The live
   level is used unchanged: the sound is mixed in at the volume it
   was played at, so a user who sets the runes loud gets a loud
   recording. A user who finds that too much has the level to turn
   down, and the recording follows it.
2. **Should the click sound be included?** It is not, because it is
   gone. The click was a synthesized tick played under every touch of
   a rune, and the short bronze bell that sounds a rune now is the
   feedback instead. There is nothing under it and nothing on top of
   it, so one touch is one sound.
3. **Should the events be mixed or replaced?** Mixed. Replacing
   would mean the music is not heard at all during the ritual, which
   is not what the player heard.
4. **What happens when the recording is stopped mid-tap?** The tap
   is cut off at the video's end, because the mixing is trimmed to
   the video's length. That is the same as hearing it cut off in
   the room. The six recordings include one stopped in the middle of
   a sound, and the file is well formed.

## 10. Why not the alternatives

| | Why not |
|---|---|
| **WASAPI loopback** | It would capture the room's output, which is exactly what the current design avoids: the music is taken from the *file*, so the recording is unaffected by the player's volume and by what else is playing. It also needs a Windows audio hook, which the brief says needs explaining first. |
| **A microphone** | The same objection, worse: it captures the room, not the app. |
| **Recording the sound card's output through FFmpeg's `dshow`** | Same objection, and it is Windows-specific and needs a device that may not exist. |
| **Rewriting the music playback** | The music is not re-recorded, so there is nothing to rewrite. |
| **Re-encoding the picture in the second pass** | The picture is copied (`-c:v copy`) and only the sound is built. Mixing the events in does not change that. |
