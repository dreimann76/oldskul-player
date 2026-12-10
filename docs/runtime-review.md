# The relic, running

An end-to-end review of the Awakened Relic as a running program:
the real `SkullPlayerWindow` over the real `AudioEngine`, playing real
files through the real audio output, with the frames taken from the
window itself.

This is not a rendering experiment. Nothing here changed a pixel of
the artwork or a line of the lighting; it is a check on whether the
thing works when it is played.

---

## What was played

| | |
|---|---|
| a spoken-word recording | *How the Universe Got Its Spots* by Janna Levin - an audiobook, 13:31, MP3 64 kbps, stereo |
| a music-like file | a synthesised stereo WAV: a walking bass, a pad in the middle, a hat on the right, 24 seconds |

The second one exists because the first one is mostly speech, and
speech has long pauses in it. Both were played through the real
`QMediaPlayer`, the real `QAudioSink` and the real `QAudioBufferOutput`,
so the analyser was working on genuinely decoded audio.

## 1. The awakening

Pressing play wakes the relic over **2.6 seconds**, eased. The bronze
comes up first and the eyes follow it.

![dormant](images/lighting/review-dormant.png)

The first frame is taken 0.35 s in, with the relic still dormant: the
bronze is there and the eyes are not.

![awake at 28%](images/lighting/review-awake-28.png)

At 28% the eyes have begun to show a colour and the socket's own light
is starting to fill. The bone has not settled yet.

![awake at 57%](images/lighting/review-awake-57.png)

At 57% the eyes are clearly lit and the cavity has begun to glow
under the nose.

![awake at 92%](images/lighting/review-awake-92.png)

At 92% it is the finished thing, and by 2.6 s it is fully awake.

| | |
|---|---|
| 0.35 s | awake 0.000 |
| 0.39 s | awake 0.071 |
| 1.55 s | awake 0.284 |
| 1.96 s | awake 0.569 |
| 2.43 s | awake 0.924 |
| 2.92 s | awake 1.000 |

## 2. The two eyes

Both eyes carry the spectrum's own colours, and they carry their own
channels: the O follows the left and the S the right.

![awake](images/lighting/review-awake.png)

The S also does its other job - it is the readout. The frame shows the
real file's metadata: **STEREO**, **0:01 / 13:31**, **MP3 64k** - and
the O carries the title marquee, which is the track's own title
scrolling along the O's inner curve.

## 3. The brow's occlusion

The brow is in front of the socket, and the light does not get under
it. Measured on the running window by differencing an awake frame
against a dormant one, over the columns of the brow's own crease:

| | light above the crease | light below it |
|---|---|---|
| the left brow | 108 408 | 1 765 376 |
| the right brow | 327 843 | 1 926 225 |

So the crease stops **94%** of the light on the left and **85%** on the
right. The brow's shadow is the artwork's own shadow, traced from the
artwork, and it holds.

## 4. The nasal cavity

The cavity is lit by the two eyes, down the sinuses, and the septum
divides it. Measured on the running window's own nasal layer:

| | the cavity's left side | the cavity's right side |
|---|---|---|
| above the septum | rgb(141, 91, 129) | rgb(127, 106, 148) |
| below it | rgb(192, 41, 62) | rgb(77, 154, 212) |

Above the septum the two chambers are open to each other and the light
is mixed. Below it they are separate, and each one carries its own
channel: crimson on the left, blue on the right.

The cavity is dimmer than the eyes - 92 of the letters' 216 - and it
is not a light of its own.

## 5. The body pulse

The bronze answers the music's own energy, without the analyser's
automatic gain, so a quiet passage really is quieter.

| | |
|---|---|
| the audiobook | 0.64 |
| the music-like file | 0.34 to 1.00, following the music |

## 6. Real playback

The file loads, plays, seeks, reports its position and reports its
metadata. The pause and play glyphs follow the transport, and the seek
bar fills.

**With music-like material the relic is steady.** Over 400 samples of
the running window, the eyes were dark in **5 of them (1%)**, and
where they were lit the levels held between 0.75 and 0.93 on the left
and 0.70 and 0.87 on the right.

### One thing worth knowing

With the *spoken-word* recording the eyes were dark in **38%** of the
samples.

That is not the relic. The decoded buffers themselves are near-silent
in those moments - the analyser was measured at an RMS of 6e-05 against
0.02 to 0.10 in the speech - and they last 0.4 to 1.2 seconds at a
time, which is the shape of a pause between sentences. The analyser
reports the silence faithfully and the relic goes dark with it.

The consequence is worth stating plainly: **the relic's eyes snap to
fully dark the instant the music drops below the analyser's noise
gate.** For music that is rarely noticed. For speech it means the
eyes blink off between every phrase, which is faithful and is also
noisy.

If that is to change, the change is in what the relic does with a
level of zero rather than in the lighting: the eyes could hold a
residual glow through a short gap, the way they hold their posture
when the player is paused. That is a decision about the relic's
character, not about the light, and it has not been made.

## 7. The performance

Every figure is a real repaint of the running window.

| | best | average |
|---|---|---|
| dormant | 2.23 ms | 2.78 ms |
| awake | 4.60 ms | 5.81 ms |
| awake, pitched 12 degrees | 6.36 ms | 8.11 ms |

The light itself is 2.78 ms of that. The window redraws when the
analyser asks it to, about thirty times a second, so the pitched frame
uses about a quarter of the budget. It is comfortable, and the pitch is
the dearer half of it - the whole picture is resampled to make the
12 degrees.

## The verdict

| | |
|---|---|
| the awakening | eases in over 2.6 s and lands cleanly |
| the two eyes | lit in the spectrum's colours, each following its own channel |
| the brow's occlusion | holds - the crease stops 94% and 85% of the light |
| the nasal cavity | lit by the two eyes, divided by the septum's shadow |
| the body pulse | follows the music's own energy |
| real playback | plays, seeks, reports position and metadata |
| performance | 6.4 to 8.1 ms a frame pitched, 4.6 to 5.8 unpitched |

Nothing is broken. The one observation is the eyes' reaction to a
pause in the music, and that is a decision about the relic's
character rather than a fault.
