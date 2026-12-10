"""Audio-reactive spectrum analyser.

Phase 6: real FFT analysis of the decoded audio stream.

``QMediaPlayer`` decodes the track, and Qt hands the decoded PCM to
anything that registers a ``QAudioBufferOutput`` on the player. This
analyser registers one, keeps a rolling window of mono samples, runs an
FFT over it, and folds the result into :attr:`AudioAnalyzer.BIN_COUNT`
log-spaced frequency bands.

Wiring::

    analyzer = AudioAnalyzer()
    analyzer.attach_player(engine.player())
    analyzer.spectrum_changed.connect(visualizer.set_bins)

The signal contract is unchanged from Phase 5 - ``spectrum_changed`` still
carries a list of ``BIN_COUNT`` floats in ``[0.0, 1.0]`` - so the
visualizer widget needed no changes.

Cadence
-------
The player delivers decoded audio in large chunks (typically ~100 ms of
samples), so analysing once per chunk would cap the display at roughly
10 fps. Instead the samples are buffered and analysed on a fixed timer
(:attr:`AudioAnalyzer.ANALYSIS_INTERVAL_MS`), each pass taking the newest
FFT window. The bars therefore update at a steady ~30 fps no matter how
big the incoming buffers are.

Fallback
--------
``QMediaPlayer.setAudioBufferOutput`` only exists from Qt 6.9 onwards, and
``pyproject.toml`` allows PySide6 6.7+. On an older Qt the analyser cannot
tap the decoded stream, so it falls back to a synthesised pattern driven by
:meth:`tick` and keeps the visualiser alive. The fallback switches itself
off the moment real audio arrives, so the two never fight over the bars.
"""

from __future__ import annotations

import logging
import math
import random
import struct
from typing import List, Optional, Sequence

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat

from oldskul.audio.fft import hann_window, magnitude_spectrum

logger = logging.getLogger(__name__)

# Scale factor for each PCM sample format, applied after downmixing.
_INT16_SCALE = 1.0 / 32768.0
_INT32_SCALE = 1.0 / 2147483648.0
_UINT8_SCALE = 1.0 / 128.0


def _decode_pcm(data: bytes, fmt: QAudioFormat):
    """The raw interleaved samples, the channel count and the scale.

    Returns ``None`` for a format we do not know how to decode. The
    samples are *not* scaled - the scale is returned with them, because
    the unsigned 8-bit format needs its offset applied before its
    scale.
    """
    if not data:
        return None

    sample_format = fmt.sampleFormat()
    channels = max(1, fmt.channelCount())

    if sample_format == QAudioFormat.SampleFormat.Float:
        count = len(data) // 4
        if not count:
            return None
        values = struct.unpack(f"<{count}f", data[: count * 4])
        scale = 1.0
    elif sample_format == QAudioFormat.SampleFormat.Int16:
        count = len(data) // 2
        if not count:
            return None
        values = struct.unpack(f"<{count}h", data[: count * 2])
        scale = _INT16_SCALE
    elif sample_format == QAudioFormat.SampleFormat.Int32:
        count = len(data) // 4
        if not count:
            return None
        values = struct.unpack(f"<{count}i", data[: count * 4])
        scale = _INT32_SCALE
    elif sample_format == QAudioFormat.SampleFormat.UInt8:
        values = data  # iterating bytes yields ints in 0..255
        scale = _UINT8_SCALE
    else:
        logger.debug("Unsupported PCM sample format: %s", sample_format)
        return None

    return values, channels, scale


def pcm_to_channels(data: bytes, fmt: QAudioFormat) -> List[List[float]]:
    """The decoded samples, one list per channel.

    The first list is the left channel and the second the right, in
    the order the interleaved frames arrive in. Mono material gives one
    list, so that a mono source is never made to look like a stereo
    one.

    The samples are scaled to ``[-1, 1]``.
    """
    if not data:
        return []

    decoded = _decode_pcm(data, fmt)
    if decoded is None:
        return []
    values, channels, scale = decoded

    frames = len(values) // channels
    if frames == 0:
        return []

    if channels == 1:
        return [_scaled(values[:frames], scale)]
    if channels == 2:
        # The common case, and a slice is a good deal quicker than a
        # loop over every frame.
        return [
            _scaled(values[0::2][:frames], scale),
            _scaled(values[1::2][:frames], scale),
        ]

    split: List[List[float]] = [[] for _ in range(channels)]
    for index in range(frames):
        base = index * channels
        for channel in range(channels):
            split[channel].append(values[base + channel])
    return [_scaled(channel, scale) for channel in split]


def _scaled(values: Sequence[float], scale: float) -> List[float]:
    """The samples, scaled to ``[-1, 1]``."""
    if scale == 1.0:
        return [float(value) for value in values]
    if scale == _UINT8_SCALE:
        return [(value - 128) * scale for value in values]
    return [value * scale for value in values]


def mix_down(channels: Sequence[Sequence[float]]) -> List[float]:
    """The channels, averaged into one.

    This is the combined signal: what the nose is lit by, and what the
    spectrum display shows.
    """
    if not channels:
        return []
    if len(channels) == 1:
        return list(channels[0])
    frames = min(len(channel) for channel in channels)
    return [
        sum(channel[index] for channel in channels) / len(channels)
        for index in range(frames)
    ]


def channel_rms(channels: Sequence[Sequence[float]]) -> List[float]:
    """The RMS of each channel, in ``[0.0, 1.0]``."""
    return [
        math.sqrt(sum(value * value for value in channel) / len(channel))
        if channel else 0.0
        for channel in channels
    ]


def pcm_to_mono(data: bytes, fmt: QAudioFormat) -> List[float]:
    """Convert interleaved PCM bytes to mono float samples in ``[-1, 1]``.

    Multi-channel frames are averaged down to mono, which is what the
    spectrum analysis wants. Returns an empty list for a format we do not
    know how to decode.
    """
    return mix_down(pcm_to_channels(data, fmt))


def pcm_channel_rms(data: bytes, fmt: QAudioFormat) -> List[float]:
    """The RMS of each channel, in ``[0.0, 1.0]``.

    Mono material gives one level; stereo gives two, left then right.
    These are the raw levels - the caller decides how to scale them for
    display.
    """
    return channel_rms(pcm_to_channels(data, fmt))


class AudioAnalyzer(QObject):
    """Folds the decoded audio stream into a 32-band spectrum."""

    spectrum_changed = Signal(list)  # List[float] in [0.0, 1.0]

    #: The two channels' own spectra, left first. Each is a list of
    #: 32 values in ``[0.0, 1.0]``, or an empty list when the material
    #: is mono - so that a mono source is never given a stereo
    #: difference it does not have.
    spectrum_channels_changed = Signal(list, list)

    #: The overall loudness of the stream, in ``[0.0, 1.0]``. It follows
    #: the same auto-gain as the bands, so it moves with the material
    #: rather than with the recording's absolute loudness.
    level_changed = Signal(float)

    #: The loudness of the stream *without* the automatic gain, in
    #: ``[0.0, 1.0]``.
    #:
    #: The automatic gain exists so that the spectrum display reacts to
    #: the shape of the music rather than to how loud the recording
    #: happens to be, and it does its job: the level it reports sits
    #: close to full most of the time and barely moves.
    #:
    #: The relic's pulse is the opposite of that. It is the *bronze*
    #: that answers the music, and a bronze that is always the same
    #: brightness is not answering anything. So the pulse needs the
    #: energy as it really is, and this is it.
    raw_level_changed = Signal(float)

    #: The loudness of each channel, left first, in ``[0.0, 1.0]``.
    channel_levels_changed = Signal(list)

    BIN_COUNT = 32
    FFT_SIZE = 1024
    MIN_FREQ = 30.0     # Hz - below this there is nothing worth showing
    MAX_FREQ = 16000.0  # Hz - above this is inaudible anyway
    DB_FLOOR = 60.0     # dB below the reference level that maps to 0.0
    SMOOTHING = 0.72    # peak-hold decay per frame
    ANALYSIS_INTERVAL_MS = 33  # ~30 spectra/sec, decoupled from buffer size

    # Auto-gain. The reference level follows the material slowly; the gain
    # that puts the material at that reference adapts fast when the signal
    # gets louder and slowly when it gets quieter, so the display reacts
    # to transients instead of flattening them.
    AGC_HEADROOM_DB = 6.0   # dB of headroom above the reference level
    AGC_ATTACK = 0.5        # gain reduction per frame (fast)
    AGC_RELEASE = 0.08      # gain increase per frame (slow, ~1.5 s)
    REFERENCE_RATE = 0.05   # how fast the reference follows the material
    NOISE_GATE_DB = -55.0   # below this a frame counts as silence

    # The loudness, in decibels, that reads as full on the *raw* level.
    # The raw level is the music's own energy rather than the display's
    # normalised one, and a loud passage is around twelve decibels
    # below the reference - which is where it reads as full.
    RAW_LEVEL_TOP = -12.0

    # Music spectra fall off roughly 3 dB per octave, which would make the
    # display a bass-only blob. A gentle upward tilt evens the bands out.
    DEFAULT_TILT_DB_PER_OCTAVE = 1.5

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._bins: List[float] = [0.0] * self.BIN_COUNT
        self._level = 0.0
        self._raw_level = 0.0
        self._channel_rms: List[float] = []
        self._channel_levels: List[float] = []
        self._window = hann_window(self.FFT_SIZE)
        # Turns an FFT magnitude back into an amplitude. For a sine of
        # amplitude A sitting on a bin centre, |X[k]| is about
        # A * N * window_coherent_gain / 2, so this inverts that.
        self._window_gain = (sum(self._window) / self.FFT_SIZE) or 1.0
        self._amplitude_scale = 2.0 / (self.FFT_SIZE * self._window_gain)
        self._pending: List[float] = []
        # The two channels' own spectra, for the relic's two eyes. The
        # buffers are bounded, exactly as the combined one is.
        self._pending_channels: List[List[float]] = [[], []]
        self._bins_channels: List[List[float]] = [[], []]
        self._channel_turn = 0
        self._enabled = True
        self._fft_active = False
        self._sample_rate = 44100
        self._buffer_output: Optional[QAudioBufferOutput] = None
        self._t = 0

        # Auto-gain state.
        self._gain_db = 0.0       # dB of gain applied to the display
        self._reference_db = 0.0  # dB level this material normally sits at
        self._auto_gain = True
        self._tilt_db_per_octave = self.DEFAULT_TILT_DB_PER_OCTAVE

        # The player hands us audio in large chunks (typically ~100 ms of
        # samples at a time), so analysing once per chunk would cap the
        # display at about 10 fps. A timer instead re-analyses the newest
        # window on a fixed cadence, which keeps the bars smooth whatever
        # size the incoming buffers are.
        self._timer = QTimer(self)
        self._timer.setInterval(self.ANALYSIS_INTERVAL_MS)
        self._timer.timeout.connect(self.analyze)

    # ---- Wiring ---------------------------------------------------------

    def attach_player(self, player) -> bool:
        """Tap the player's decoded audio.

        Returns True when the real FFT path is available. When it is not
        (Qt older than 6.9), the synthesised fallback stays in charge.
        """
        self._buffer_output = None
        try:
            output = QAudioBufferOutput(self)
            player.setAudioBufferOutput(output)
            output.audioBufferReceived.connect(self._on_audio_buffer)
            self._buffer_output = output
        except (AttributeError, RuntimeError, TypeError) as exc:
            logger.warning(
                "Real FFT unavailable (%s); using the synthesized spectrum", exc
            )

        # Drives the fallback: keeps the bars moving when no real audio
        # arrives. Harmless once the FFT path takes over.
        try:
            player.positionChanged.connect(self.tick)
        except (AttributeError, TypeError):  # pragma: no cover - odd player
            pass

        # Fixed-cadence analysis of the buffered audio.
        self._timer.start()

        return self._buffer_output is not None

    def is_fft_active(self) -> bool:
        """True once real decoded audio has been analysed."""
        return self._fft_active

    def is_fallback_active(self) -> bool:
        """True when the synthesised fallback is driving the bars."""
        return not self._fft_active

    # ---- Analysis -------------------------------------------------------

    def process_samples(
        self, samples: Sequence[float], sample_rate: Optional[int] = None
    ) -> None:
        """Feed mono float samples into the analyser.

        The samples are buffered; analysis happens on the analyser's own
        cadence (see :meth:`analyze`) so the display rate does not depend
        on how large the incoming buffers are.
        """
        if not self._enabled or not samples:
            return
        if sample_rate:
            self._sample_rate = sample_rate

        # Feeding real samples means we are running on real audio, so the
        # synthesised fallback retires from here on.
        self._fft_active = True

        self._pending.extend(samples)
        # Only the newest window is ever analysed, so keep a bounded
        # rolling buffer rather than the whole stream.
        if len(self._pending) > self.FFT_SIZE * 2:
            del self._pending[:-self.FFT_SIZE]

    def process_channels(
        self, channels: Sequence[Sequence[float]], sample_rate: Optional[int] = None
    ) -> None:
        """The per-channel samples, for the relic's two eyes.

        Each channel's buffer is bounded, exactly as the combined one
        is. A mono source only fills the first buffer, so the second
        eye has nothing of its own to show.

        The channels' own levels are worked out here, so that anything
        fed in this way is seen whole: a voice that is not the music
        still has to be able to say how loud it is.
        """
        if not self._enabled:
            return
        if sample_rate:
            self._sample_rate = sample_rate

        for index, samples in enumerate(channels[:2]):
            buffer = self._pending_channels[index]
            buffer.extend(samples)
            if len(buffer) > self.FFT_SIZE * 2:
                del buffer[:-self.FFT_SIZE]

        self._channel_rms = channel_rms(list(channels))

    def analyze(self) -> bool:
        """Analyse the newest window of buffered audio.

        Emits ``spectrum_changed`` and returns True if a spectrum was
        produced. Does nothing until a full FFT window is available.
        """
        if not self._enabled or len(self._pending) < self.FFT_SIZE:
            return False
        window = self._pending[-self.FFT_SIZE:]
        self._emit_spectrum(window)
        # The two channels are worked out at half the rate: the eye's
        # colour changes slowly, and a transform is the most expensive
        # thing the analyser does.
        self._channel_turn += 1
        if self._channel_turn % 2 == 0:
            self._emit_channel_spectra()
        return True

    def channel_bins(self) -> List[List[float]]:
        """The two channels' spectra, left first.

        Each is a list of 32 values in ``[0.0, 1.0]``, or an empty list
        when the material is mono.
        """
        return [list(bands) for bands in self._bins_channels]

    def bins(self) -> List[float]:
        """Return a copy of the current bin values (in ``[0.0, 1.0]``)."""
        return self._bins[:]

    def level(self) -> float:
        """The current loudness, in ``[0.0, 1.0]``."""
        return self._level

    def set_enabled(self, enabled: bool) -> None:
        """Pause / resume analysing.

        When disabled, incoming audio is ignored and the bins keep their
        last values until re-enabled. The buffered samples are dropped so
        that re-enabling does not briefly analyse stale audio.
        """
        self._enabled = bool(enabled)
        if not self._enabled:
            self._pending.clear()

    def is_enabled(self) -> bool:
        return self._enabled

    # ---- Auto-gain ------------------------------------------------------

    def set_auto_gain(self, enabled: bool) -> None:
        """Turn the auto-gain on or off.

        With auto-gain off the bands are shown at their absolute level, so
        quiet material stays dim and loud material fills the display.
        """
        self._auto_gain = bool(enabled)

    def is_auto_gain(self) -> bool:
        return self._auto_gain

    def set_tilt_db_per_octave(self, db_per_octave: float) -> None:
        """Set the spectral tilt, in dB added per octave of frequency.

        0.0 disables the tilt and shows the raw spectrum. The default
        compensates the natural slope of music so the upper bands are
        visible instead of being drowned by the bass.
        """
        self._tilt_db_per_octave = float(db_per_octave)

    def tilt_db_per_octave(self) -> float:
        return self._tilt_db_per_octave

    def band_tilt_db(self) -> List[float]:
        """The tilt applied to the bands, in decibels, band by band.

        The display tilts the spectrum up, so that the treble is
        visible against the bass rather than being a footnote under it.
        A caller that wants the music's own balance - rather than the
        display's - takes the tilt back off with this.
        """
        return self._band_tilt()

    def gain_db(self) -> float:
        """The gain currently applied by the auto-gain, in dB."""
        return self._gain_db

    def reference_db(self) -> float:
        """The level this material normally sits at, in dB."""
        return self._reference_db

    def reset(self) -> None:
        """Clear all bins back to zero. Call on track change or stop."""
        self._bins = [0.0] * self.BIN_COUNT
        self._level = 0.0
        self._channel_rms = []
        self._channel_levels = []
        self._pending.clear()
        self._pending_channels = [[], []]
        self._bins_channels = [[], []]
        self._t = 0
        # Start the new track already scaled to the reference level instead
        # of at 0 dB, so it does not have to converge from scratch. The
        # reference itself keeps adapting to the new material.
        self._gain_db = -(self._reference_db + self.AGC_HEADROOM_DB)
        self.spectrum_changed.emit(self._bins[:])
        self.level_changed.emit(self._level)
        self.channel_levels_changed.emit(self._channel_levels[:])
        self.spectrum_channels_changed.emit([], [])

    # ---- Fallback -------------------------------------------------------

    def tick(self) -> None:
        """Synthesised spectrum, used when no real audio is available.

        Bars decay each tick and new peaks appear, modulated over time so
        the pattern looks musical. Once real audio has been analysed this
        becomes a no-op, so the two sources never fight over the bars.
        """
        if not self._enabled or self._fft_active:
            return

        # 1. Decay existing bars (mimics FFT peak release).
        self._bins = [max(0.0, b * 0.78) for b in self._bins]

        # 2. Generate new peaks, shaped to look musical:
        #    - lower indices (bass) get more amplitude than higher (treble),
        #    - each bar is modulated by a slow sine so peaks rise and fall
        #      over time rather than appearing all-at-once,
        #    - random multiplier so it never looks like a static pattern.
        new: List[float] = []
        for i in range(self.BIN_COUNT):
            weight = max(0.05, 1.0 - i / self.BIN_COUNT)
            wave = (math.sin(self._t * 0.3 + i * 0.4) + 1.0) / 2.0
            peak = weight * (0.4 + 0.6 * wave) * random.random()
            new.append(peak)

        # 3. Take the max of the old and new so peaks don't drop instantly
        #    when a new tick lands (gives the "sticky" feel of real FFT).
        self._bins = [max(o, n) for o, n in zip(self._bins, new)]

        # The level follows the bars, so the eye's glow moves with them
        # even when there is no real FFT to read.
        self._level = max(0.0, min(1.0, sum(self._bins) / self.BIN_COUNT * 1.6))

        self.spectrum_changed.emit(self._bins[:])
        self.level_changed.emit(self._level)
        self._t += 1

    # ---- Internals ------------------------------------------------------

    def _values_from(
        self, bands: Sequence[float], tilt: Optional[Sequence[float]] = None
    ) -> List[float]:
        """The bands, on the analyser's own scale.

        The gain and the tilt are shared with the combined spectrum, so
        that the two eyes and the nose are all reading the same
        spectrum - only from different places in it.
        """
        if tilt is None:
            tilt = self._band_tilt()
        values: List[float] = []
        for mag, tilt_db in zip(bands, tilt):
            db = 20.0 * math.log10(mag + 1e-9) + self._gain_db + tilt_db
            scaled = (db + self.DB_FLOOR) / self.DB_FLOOR
            values.append(max(0.0, min(1.0, scaled)))
        return values

    def _emit_channel_spectra(self) -> None:
        """The two channels' own spectra.

        Each channel is transformed on its own, so that a track which
        is loud on the left and bright on the right shows the two
        differently in the two eyes. A mono source has only one
        channel, so the second eye is given nothing of its own.
        """
        for index, buffer in enumerate(self._pending_channels):
            if len(buffer) < self.FFT_SIZE:
                self._bins_channels[index] = []
                continue
            window = buffer[-self.FFT_SIZE:]
            weighted = [s * w for s, w in zip(window, self._window)]
            bands = self._fold_to_bands(magnitude_spectrum(weighted))
            values = self._values_from(bands)
            previous = self._bins_channels[index]
            if len(previous) == len(values):
                # Peak-hold with decay, as the combined spectrum has.
                values = [
                    max(value, old * self.SMOOTHING)
                    for value, old in zip(values, previous)
                ]
            self._bins_channels[index] = values
        self.spectrum_channels_changed.emit(
            list(self._bins_channels[0]), list(self._bins_channels[1])
        )

    def _on_audio_buffer(self, buffer) -> None:
        """Slot: a decoded audio buffer arrived from the player."""
        self.process_buffer(buffer)

    def process_buffer(self, buffer) -> None:
        """Analyse a decoded audio buffer.

        Public so the buffer path can be exercised without an audio device.
        """
        if not self._enabled:
            return
        try:
            fmt = buffer.format()
            if not fmt.isValid():
                return
            data = bytes(buffer.data())
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Could not read audio buffer: %s", exc)
            return

        if not data:
            return

        # The samples are decoded once and then split three ways: the
        # combined signal, the two channels' own, and the per-channel
        # levels.  The levels are read from the raw buffer rather than
        # the downmixed samples, so the two channels stay apart.
        channels = pcm_to_channels(data, fmt)
        if not channels:
            return

        rate = fmt.sampleRate() or None
        self.process_samples(mix_down(channels), sample_rate=rate)
        self.process_channels(channels, sample_rate=rate)

    def _emit_spectrum(self, window: Sequence[float]) -> None:
        """Run the FFT over ``window`` and emit the resulting bands."""
        count = len(window)
        rms = math.sqrt(sum(s * s for s in window) / count)
        level_db = 20.0 * math.log10(rms + 1e-9)

        if level_db < self.NOISE_GATE_DB:
            # Below the noise gate there is nothing worth showing, and
            # boosting it would only amplify hiss. The gain is left alone
            # so the display recovers quickly when sound comes back.
            self._bins = [0.0] * self.BIN_COUNT
            self._level = 0.0
            self._raw_level = 0.0
            self._channel_levels = []
            self.spectrum_changed.emit(self._bins[:])
            self.level_changed.emit(self._level)
            self.raw_level_changed.emit(self._raw_level)
            self.channel_levels_changed.emit(self._channel_levels[:])
            return

        weighted = [s * w for s, w in zip(window, self._window)]
        magnitudes = magnitude_spectrum(weighted)
        bands = self._fold_to_bands(magnitudes)

        peak_db = 20.0 * math.log10(max(bands) + 1e-9)

        if self._auto_gain:
            # The reference level follows the material slowly, so it
            # tracks "how loud this track usually is" rather than
            # "how loud is this instant".
            self._reference_db += (
                peak_db - self._reference_db
            ) * self.REFERENCE_RATE

            target_db = -(self._reference_db + self.AGC_HEADROOM_DB)
            # Pull the gain down quickly when the signal gets louder so a
            # transient cannot slam the display, and push it up slowly
            # when it gets quieter so the bars do not pump.
            rate = self.AGC_ATTACK if target_db < self._gain_db else self.AGC_RELEASE
            self._gain_db += (target_db - self._gain_db) * rate

        values = self._values_from(bands)

        # Peak-hold with decay: bars fall back slowly instead of
        # flickering frame to frame.
        self._bins = [
            max(value, previous * self.SMOOTHING)
            for value, previous in zip(values, self._bins)
        ]

        # The level is the loudness of the window, scaled the same way
        # as the bands - so it sits around the same place whatever the
        # recording's absolute level is.
        scaled = (level_db + self._gain_db + self.DB_FLOOR) / self.DB_FLOOR
        self._level = max(0.0, min(1.0, scaled))

        # The energy as it really is, without the automatic gain: the
        # relic's pulse follows this, so the bronze answers how loud
        # the music actually is.
        raw = (level_db - self.NOISE_GATE_DB) / (
            self.RAW_LEVEL_TOP - self.NOISE_GATE_DB
        )
        self._raw_level = max(0.0, min(1.0, raw))

        # The same goes for each channel, so the meter reads in step
        # with the rest of the display.
        self._channel_levels = [
            max(
                0.0,
                min(
                    1.0,
                    (20.0 * math.log10(rms + 1e-9) + self._gain_db
                     + self.DB_FLOOR)
                    / self.DB_FLOOR,
                ),
            )
            for rms in self._channel_rms
        ]

        self.spectrum_changed.emit(self._bins[:])
        self.level_changed.emit(self._level)
        self.raw_level_changed.emit(self._raw_level)
        self.channel_levels_changed.emit(self._channel_levels[:])

    def _band_edges(self) -> tuple[float, float]:
        """The frequency range the bands cover, in Hz."""
        rate = float(self._sample_rate)
        nyquist = rate / 2.0
        max_hz = min(self.MAX_FREQ, nyquist)
        min_hz = min(self.MIN_FREQ, max_hz / 2.0)
        if max_hz <= min_hz:
            return 0.0, 0.0
        return min_hz, max_hz

    def _band_tilt(self) -> List[float]:
        """Per-band tilt in dB, compensating the natural spectral slope.

        Music falls off by roughly 3 dB per octave, so without a tilt the
        bottom bands dominate and the display looks like a bass blob. The
        bands are log-spaced, so the tilt is simply linear in band index.
        """
        min_hz, max_hz = self._band_edges()
        if max_hz <= min_hz or self._tilt_db_per_octave == 0.0:
            return [0.0] * self.BIN_COUNT

        octaves = math.log2(max_hz / min_hz)
        total = self._tilt_db_per_octave * octaves
        return [
            total * ((i + 0.5) / self.BIN_COUNT) for i in range(self.BIN_COUNT)
        ]

    def _fold_to_bands(self, magnitudes: Sequence[float]) -> List[float]:
        """Fold FFT magnitudes into ``BIN_COUNT`` log-spaced bands.

        Log spacing matches how the ear groups frequencies, so the display
        spends its width on the range that matters instead of wasting
        bands on the empty top octave. The magnitudes are converted back
        to amplitudes so they can be compared against an absolute level.
        """
        min_hz, max_hz = self._band_edges()
        if max_hz <= min_hz:
            return [0.0] * self.BIN_COUNT

        rate = float(self._sample_rate)
        ratio = max_hz / min_hz
        count = len(magnitudes)
        out: List[float] = []

        for i in range(self.BIN_COUNT):
            low_hz = min_hz * (ratio ** (i / self.BIN_COUNT))
            high_hz = min_hz * (ratio ** ((i + 1) / self.BIN_COUNT))
            first = int(low_hz * self.FFT_SIZE / rate)
            last = int(high_hz * self.FFT_SIZE / rate)
            first = max(0, min(first, count - 1))
            last = max(first + 1, min(last, count))
            band = magnitudes[first:last]
            # The loudest partial in the band wins, which keeps narrow
            # tones visible instead of being averaged away.
            peak = max(band) if band else 0.0
            out.append(peak * self._amplitude_scale)

        return out
