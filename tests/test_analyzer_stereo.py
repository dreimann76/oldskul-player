"""Tests for the analyser's two channels, and the relic's two eyes.

The relic's eyes are separate emitters: each follows its own channel,
so a track that is low on the left and bright on the right shows the
two differently. There is no third emitter: the nasal cavity is lit
by the two eyes, down the sinuses.
"""

from __future__ import annotations

import math

import pytest
from PySide6.QtMultimedia import QAudioFormat

from oldskul.audio.analyzer import (
    AudioAnalyzer,
    mix_down,
    pcm_to_channels,
)

RATE = 44100


def _tone(freq: float, count: int, amplitude: float = 0.8):
    """A sine wave as float samples."""
    return [
        amplitude * math.sin(2.0 * math.pi * freq * i / RATE)
        for i in range(count)
    ]


# ---- Decoding --------------------------------------------------------------


def test_the_channels_are_split_apart() -> None:
    """The interleaved frames come apart into left and right."""
    import struct

    fmt = QAudioFormat()
    fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    fmt.setChannelCount(2)
    fmt.setSampleRate(RATE)
    data = struct.pack("<hh", 1000, -1000) + struct.pack("<hh", 2000, -2000)

    channels = pcm_to_channels(data, fmt)
    assert len(channels) == 2
    assert channels[0][0] == pytest.approx(1000 / 32768.0)
    assert channels[1][0] == pytest.approx(-1000 / 32768.0)
    assert channels[0][1] == pytest.approx(2000 / 32768.0)
    assert channels[1][1] == pytest.approx(-2000 / 32768.0)


def test_mono_material_gives_one_channel() -> None:
    """A mono source is never made to look like a stereo one."""
    import struct

    fmt = QAudioFormat()
    fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    fmt.setChannelCount(1)
    fmt.setSampleRate(RATE)
    channels = pcm_to_channels(struct.pack("<hh", 1000, 2000), fmt)
    assert len(channels) == 1


def test_the_combined_signal_is_the_average_of_the_channels() -> None:
    combined = mix_down([[1.0, 1.0], [-1.0, 3.0]])
    assert combined == pytest.approx([0.0, 2.0])


# ---- The two spectra ------------------------------------------------------


def test_the_two_channels_get_their_own_spectra(qapp) -> None:
    """A track that is low on the left and bright on the right shows the
    two differently.

    Each channel is transformed on its own, so the left eye's spectrum
    is the left channel's and the right eye's is the right's.
    """
    analyzer = AudioAnalyzer()
    left = _tone(80.0, AudioAnalyzer.FFT_SIZE * 2)
    right = _tone(6000.0, AudioAnalyzer.FFT_SIZE * 2)

    analyzer.process_samples(mix_down([left, right]), sample_rate=RATE)
    analyzer.process_channels([left, right], sample_rate=RATE)
    analyzer.analyze()
    # The channels are worked out every other pass.
    analyzer.analyze()

    left_bins, right_bins = analyzer.channel_bins()
    assert left_bins and right_bins
    assert left_bins.index(max(left_bins)) < 8, "the left is not the low one"
    assert right_bins.index(max(right_bins)) > 20, "the right is not the bright one"


def test_a_mono_source_has_only_one_channel(qapp) -> None:
    """Nothing is invented for the second eye."""
    analyzer = AudioAnalyzer()
    tone = _tone(1000.0, AudioAnalyzer.FFT_SIZE * 2)
    analyzer.process_samples(tone, sample_rate=RATE)
    analyzer.process_channels([tone], sample_rate=RATE)
    analyzer.analyze()
    analyzer.analyze()

    left_bins, right_bins = analyzer.channel_bins()
    assert left_bins, "the mono channel was not analysed"
    assert right_bins == [], "a stereo difference was invented"


def test_the_channel_spectra_are_bounded(qapp) -> None:
    """The buffers do not grow without bound."""
    analyzer = AudioAnalyzer()
    tone = _tone(1000.0, 4096)
    for _ in range(20):
        analyzer.process_channels([tone, tone], sample_rate=RATE)
    assert len(analyzer._pending_channels[0]) <= AudioAnalyzer.FFT_SIZE * 2


# ---- The relic's two eyes -------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine
    window.close()


BASS = [0.95, 0.9, 0.8, 0.6, 0.4, 0.25, 0.15, 0.1] + [0.05] * 24
TREBLE = [0.05] * 24 + [0.1, 0.15, 0.25, 0.4, 0.6, 0.8, 0.9, 0.95]


def test_each_eye_follows_its_own_channel(skull) -> None:
    """The two eyes show the two channels' own distributions."""
    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_spectra(BASS, TREBLE)

    left, right = window._eye_lights()
    assert left.bands.index(max(left.bands)) < 8, "the left eye is not the bass"
    assert right.bands.index(max(right.bands)) > 24, "the right eye is not the treble"


def test_a_mono_source_gives_the_eyes_the_same_colours(skull) -> None:
    """Nothing is invented for a mono source."""
    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_spectra([], [])

    left, right = window._eye_lights()
    assert left.bands == right.bands


def test_the_two_eyes_glow_with_different_colours(skull) -> None:
    """The colour an eye glows with follows its own channel.

    The emission is the music's own colour, so a track that is low and
    loud on the left and bright on the right shows the two eyes in two
    different colours - which is the whole point of analysing the
    channels apart.
    """
    from oldskul.skull.spectrum import mixed_colour

    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_spectra(BASS, TREBLE)

    left, right = window._eye_lights()
    left_hue = mixed_colour(left.bands).hueF()
    right_hue = mixed_colour(right.bands).hueF()
    assert left_hue is not None and right_hue is not None
    # Red is at both ends of the hue circle, so the bass is measured by
    # how close it is to either of them.
    assert min(left_hue, 1.0 - left_hue) < 0.1, (
        f"the left eye is not red: {left_hue}"
    )
    assert right_hue > 0.5, f"the right eye is not cool: {right_hue}"
