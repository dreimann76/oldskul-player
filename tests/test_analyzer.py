"""Tests for AudioAnalyzer (real FFT spectrum + synthesized fallback)."""

from __future__ import annotations

import math
import struct

import pytest
from PySide6.QtMultimedia import QAudioFormat

from oldskul.audio.analyzer import (
    AudioAnalyzer,
    pcm_channel_rms,
    pcm_to_mono,
)

RATE = 44100


def _tone(freq: float, count: int, rate: int = RATE, amplitude: float = 0.8):
    """A sine wave as mono float samples."""
    return [
        amplitude * math.sin(2.0 * math.pi * freq * i / rate)
        for i in range(count)
    ]


def _fmt(sample_format, channels: int = 1) -> QAudioFormat:
    fmt = QAudioFormat()
    fmt.setSampleFormat(sample_format)
    fmt.setChannelCount(channels)
    fmt.setSampleRate(RATE)
    return fmt


# ---- Shape of the spectrum ------------------------------------------------


def test_bin_count_is_32() -> None:
    """AudioAnalyzer exposes a 32-bin spectrum (matches visualizer)."""
    a = AudioAnalyzer()
    assert a.BIN_COUNT == 32
    assert len(a.bins()) == 32


def test_initial_bins_are_zero(qapp) -> None:
    """Fresh analyzer has all-zero bins."""
    a = AudioAnalyzer()
    assert all(v == 0.0 for v in a.bins())


def test_process_samples_emits_spectrum_signal(qapp) -> None:
    """Once a full FFT window is fed, analyze() emits spectrum_changed."""
    a = AudioAnalyzer()
    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))

    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE), sample_rate=RATE)
    assert a.analyze() is True

    assert len(received) == 1
    bins = received[0]
    assert len(bins) == 32
    for v in bins:
        assert 0.0 <= v <= 1.0


def test_partial_window_does_not_emit(qapp) -> None:
    """Not enough samples for a window yet: nothing is emitted."""
    a = AudioAnalyzer()
    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))

    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE - 1), sample_rate=RATE)
    assert a.analyze() is False
    assert received == []


def test_spectrum_values_stay_in_range(qapp) -> None:
    """Across many frames, all bin values stay clamped to [0, 1]."""
    a = AudioAnalyzer()
    for i in range(40):
        a.process_samples(_tone(440.0 * (i + 1), 512), sample_rate=RATE)
        a.analyze()
    for v in a.bins():
        assert 0.0 <= v <= 1.0


# ---- The FFT actually discriminates ---------------------------------------


def test_tone_lands_in_the_matching_frequency_band(qapp) -> None:
    """A 1 kHz tone shows up in the band that covers 1 kHz.

    The bands are log-spaced from 30 Hz to 16 kHz across 32 bins, so
    1 kHz falls in band 17 (844 Hz - 1026 Hz).
    """
    a = AudioAnalyzer()
    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    a.analyze()

    bins = a.bins()
    peak = max(range(len(bins)), key=lambda i: bins[i])
    assert abs(peak - 17) <= 1


def test_different_tones_light_different_bands(qapp) -> None:
    """A low tone and a high tone must not land in the same band."""
    low = AudioAnalyzer()
    low.process_samples(_tone(100.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    low.analyze()
    low_peak = max(range(32), key=lambda i: low.bins()[i])

    high = AudioAnalyzer()
    high.process_samples(_tone(8000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    high.analyze()
    high_peak = max(range(32), key=lambda i: high.bins()[i])

    assert high_peak > low_peak + 5


def test_silence_produces_zero_bins(qapp) -> None:
    """Silence must not be amplified into a full-scale noise floor."""
    a = AudioAnalyzer()
    a.process_samples([0.0] * AudioAnalyzer.FFT_SIZE * 2, sample_rate=RATE)
    a.analyze()
    assert all(v == 0.0 for v in a.bins())


# ---- State ----------------------------------------------------------------


def test_disabled_process_is_noop(qapp) -> None:
    """A disabled analyzer ignores incoming samples."""
    a = AudioAnalyzer()
    a.set_enabled(False)
    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))

    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    a.analyze()

    assert received == []
    assert not a.is_enabled()


def test_set_enabled_round_trip(qapp) -> None:
    """set_enabled(True) re-enables analysis."""
    a = AudioAnalyzer()
    a.set_enabled(False)
    a.set_enabled(True)
    assert a.is_enabled()


def test_disabling_drops_buffered_audio(qapp) -> None:
    """Re-enabling must not briefly analyse stale audio."""
    a = AudioAnalyzer()
    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    a.set_enabled(False)
    a.set_enabled(True)
    assert a.analyze() is False


def test_reset_clears_bins(qapp) -> None:
    """reset() returns bins to zero and emits a zero spectrum."""
    a = AudioAnalyzer()
    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    a.analyze()
    assert any(v > 0.0 for v in a.bins())

    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))
    a.reset()

    assert all(v == 0.0 for v in a.bins())
    assert received and all(v == 0.0 for v in received[-1])


# ---- Fallback -------------------------------------------------------------


def test_fallback_tick_produces_bins(qapp) -> None:
    """With no real audio, the synthesized fallback keeps the bars alive."""
    a = AudioAnalyzer()
    assert a.is_fallback_active()

    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))
    a.tick()

    assert len(received) == 1
    assert any(v > 0.0 for v in a.bins())


def test_fallback_retires_once_real_audio_arrives(qapp) -> None:
    """After real samples arrive, the fallback stops driving the bars."""
    a = AudioAnalyzer()
    a.process_samples(_tone(1000.0, AudioAnalyzer.FFT_SIZE * 2), sample_rate=RATE)
    assert a.is_fft_active()
    assert not a.is_fallback_active()

    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))
    a.tick()

    assert received == []


# ---- PCM decoding ---------------------------------------------------------


def test_pcm_to_mono_int16() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Int16)
    data = struct.pack("<4h", 0, 16384, -16384, 32767)
    samples = pcm_to_mono(data, fmt)

    assert len(samples) == 4
    assert samples[0] == pytest.approx(0.0, abs=1e-6)
    assert samples[1] == pytest.approx(0.5, abs=1e-4)
    assert samples[2] == pytest.approx(-0.5, abs=1e-4)
    assert samples[3] == pytest.approx(1.0, abs=1e-4)


def test_pcm_to_mono_float() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Float)
    data = struct.pack("<3f", 0.0, 0.25, -0.75)
    samples = pcm_to_mono(data, fmt)

    assert samples == pytest.approx([0.0, 0.25, -0.75])


def test_pcm_to_mono_downmixes_stereo() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Int16, channels=2)
    data = struct.pack("<4h", 32767, 32767, -32768, 0)
    samples = pcm_to_mono(data, fmt)

    assert len(samples) == 2
    assert samples[0] == pytest.approx(1.0, abs=1e-3)
    assert samples[1] == pytest.approx(-0.5, abs=1e-4)


def test_pcm_to_mono_rejects_unknown_format() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Unknown)
    assert pcm_to_mono(b"\x00\x01\x02\x03", fmt) == []


def test_pcm_to_mono_handles_empty_data() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Int16)
    assert pcm_to_mono(b"", fmt) == []


def test_pcm_channel_rms_separates_the_channels() -> None:
    """The meter needs the channels apart, not mixed down."""
    fmt = _fmt(QAudioFormat.SampleFormat.Int16, channels=2)
    # Two frames: the left channel loud, the right channel silent.
    data = struct.pack("<4h", 16384, 0, 16384, 0)
    levels = pcm_channel_rms(data, fmt)

    assert len(levels) == 2
    assert levels[0] == pytest.approx(0.5, abs=1e-3)
    assert levels[1] == pytest.approx(0.0, abs=1e-6)


def test_pcm_channel_rms_of_mono_is_one_level() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Int16, channels=1)
    data = struct.pack("<2h", 16384, 16384)
    levels = pcm_channel_rms(data, fmt)

    assert len(levels) == 1
    assert levels[0] == pytest.approx(0.5, abs=1e-3)


def test_pcm_channel_rms_rejects_unknown_format() -> None:
    fmt = _fmt(QAudioFormat.SampleFormat.Unknown)
    assert pcm_channel_rms(b"\x00\x01\x02\x03", fmt) == []


# ---- The level -------------------------------------------------------------


def test_the_level_is_emitted_with_the_spectrum(qapp) -> None:
    """The eyes glow with the level, so it has to be published."""
    analyzer = AudioAnalyzer()
    seen: list[float] = []
    analyzer.level_changed.connect(seen.append)

    analyzer.process_samples(_tone(440.0, 2048))
    analyzer.analyze()

    assert seen, "no level was emitted"
    assert 0.0 <= seen[-1] <= 1.0
    assert seen[-1] > 0.0, "a tone should light the eyes"


def test_silence_gives_no_level(qapp) -> None:
    analyzer = AudioAnalyzer()
    seen: list[float] = []
    analyzer.level_changed.connect(seen.append)

    analyzer.process_samples([0.0] * 2048)
    analyzer.analyze()

    assert seen[-1] == 0.0


def test_the_level_falls_when_the_music_stops(qapp) -> None:
    """A louder signal has to give a higher level."""
    analyzer = AudioAnalyzer()
    levels: list[float] = []
    analyzer.level_changed.connect(levels.append)

    analyzer.process_samples(_tone(440.0, 2048, amplitude=0.2))
    analyzer.analyze()
    quiet = levels[-1]

    analyzer.process_samples(_tone(440.0, 2048, amplitude=0.9))
    analyzer.analyze()
    loud = levels[-1]

    assert loud > quiet, f"loud was {loud}, quiet was {quiet}"


def test_the_channel_levels_are_emitted(qapp) -> None:
    """The S's meter reads the channel levels."""
    analyzer = AudioAnalyzer()
    seen: list[list[float]] = []
    analyzer.channel_levels_changed.connect(seen.append)

    analyzer.process_samples(_tone(440.0, 2048))
    analyzer.analyze()

    assert seen, "no channel levels were emitted"
    assert all(0.0 <= v <= 1.0 for v in seen[-1])


def test_reset_clears_the_level(qapp) -> None:
    analyzer = AudioAnalyzer()
    analyzer.process_samples(_tone(440.0, 2048))
    analyzer.analyze()
    assert analyzer.level() > 0.0

    analyzer.reset()
    assert analyzer.level() == 0.0


# ---- The full buffer path -------------------------------------------------


def test_audio_buffer_path_produces_the_expected_band(qapp) -> None:
    """A real QAudioBuffer carrying a 1 kHz tone lights the right band.

    This covers the whole seam the player uses: buffer -> PCM decode ->
    rolling window -> FFT -> bands, without needing an audio device.
    """
    from PySide6.QtMultimedia import QAudioBuffer

    a = AudioAnalyzer()
    fmt = _fmt(QAudioFormat.SampleFormat.Int16)
    data = struct.pack(
        f"<{AudioAnalyzer.FFT_SIZE}h",
        *[int(v * 32767) for v in _tone(1000.0, AudioAnalyzer.FFT_SIZE)],
    )

    buffer = QAudioBuffer(data, fmt)
    a.process_buffer(buffer)
    assert a.analyze() is True

    bins = a.bins()
    peak = max(range(len(bins)), key=lambda i: bins[i])
    assert abs(peak - 17) <= 1
    assert a.is_fft_active()


def test_invalid_buffer_is_ignored(qapp) -> None:
    """A buffer with an unusable format must not raise or emit."""
    from PySide6.QtMultimedia import QAudioBuffer

    a = AudioAnalyzer()
    received: list = []
    a.spectrum_changed.connect(lambda bins: received.append(bins))

    empty = QAudioBuffer()
    a.process_buffer(empty)

    assert received == []
    assert not a.is_fft_active()


# ---- Auto-gain ------------------------------------------------------------


def _feed(a: AudioAnalyzer, samples, frames: int = 1) -> float:
    """Feed the same block of samples repeatedly; return the peak bin."""
    for _ in range(frames):
        a.process_samples(samples, sample_rate=RATE)
        a.analyze()
    return max(a.bins())


def test_auto_gain_lifts_quiet_material(qapp) -> None:
    """A very quiet track is brought up to a usable display level."""
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(0.0)
    peak = _feed(
        a, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.01), 120
    )

    assert 0.8 < peak <= 1.0
    # It really did apply a large boost rather than the display being
    # bright for some other reason.
    assert a.gain_db() > 20.0


def test_auto_gain_off_leaves_quiet_material_dim(qapp) -> None:
    """With auto-gain off the same material stays dim."""
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(0.0)
    a.set_auto_gain(False)
    peak = _feed(
        a, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.01), 120
    )

    assert 0.2 < peak < 0.5
    assert a.gain_db() == 0.0


def test_auto_gain_normalises_across_levels(qapp) -> None:
    """Quiet and loud material end up at a similar display level."""
    quiet = AudioAnalyzer()
    loud = AudioAnalyzer()
    quiet.set_tilt_db_per_octave(0.0)
    loud.set_tilt_db_per_octave(0.0)

    q = _feed(quiet, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.01), 120)
    l = _feed(loud, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.8), 120)

    assert q > 0.8 and l > 0.8
    assert abs(q - l) < 0.1


def test_transients_stay_visible(qapp) -> None:
    """A transient pushes the display above its steady-state level.

    Without the auto-gain the loudest band is pinned at full scale in
    every frame, so a transient is indistinguishable from the material
    around it.
    """
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(0.0)
    steady = _feed(a, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.05), 120)
    assert 0.8 < steady <= 0.95

    a.process_samples(
        _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.9), sample_rate=RATE
    )
    a.analyze()
    assert max(a.bins()) > steady


def test_silence_is_gated_out(qapp) -> None:
    """Silence must not be boosted into visible noise."""
    a = AudioAnalyzer()
    _feed(a, [0.0] * AudioAnalyzer.FFT_SIZE, 60)
    assert all(v == 0.0 for v in a.bins())


def test_reset_restarts_the_gain_at_the_reference(qapp) -> None:
    """A track change does not leave the display wildly mis-scaled."""
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(0.0)
    _feed(a, _tone(1000.0, AudioAnalyzer.FFT_SIZE, amplitude=0.01), 120)
    assert a.gain_db() > 20.0

    a.reset()
    # The gain is re-seated on the reference rather than left boosting.
    assert a.gain_db() == pytest.approx(
        -(a.reference_db() + AudioAnalyzer.AGC_HEADROOM_DB), abs=1e-6
    )


# ---- Spectral tilt --------------------------------------------------------


def test_tilt_evens_out_the_bands(qapp) -> None:
    """The tilt raises the upper bands relative to the lower ones."""
    def read(freq: float, tilt: float) -> float:
        a = AudioAnalyzer()
        a.set_auto_gain(False)
        a.set_tilt_db_per_octave(tilt)
        return _feed(a, _tone(freq, AudioAnalyzer.FFT_SIZE, amplitude=0.02), 1)

    # Without a tilt a low and a high tone of the same amplitude read the
    # same, which is exactly the flatness the tilt exists to fix.
    flat_low = read(100.0, 0.0)
    flat_high = read(8000.0, 0.0)
    assert abs(flat_high - flat_low) < 0.08

    tilted_low = read(100.0, 3.0)
    tilted_high = read(8000.0, 3.0)
    assert tilted_high > tilted_low + 0.1


def test_band_tilt_is_monotonic(qapp) -> None:
    """The tilt rises with band index."""
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(1.5)
    tilt = a._band_tilt()

    assert len(tilt) == AudioAnalyzer.BIN_COUNT
    assert tilt == sorted(tilt)
    assert tilt[-1] > tilt[0]


def test_zero_tilt_disables_the_tilt(qapp) -> None:
    a = AudioAnalyzer()
    a.set_tilt_db_per_octave(0.0)
    assert a._band_tilt() == [0.0] * AudioAnalyzer.BIN_COUNT
