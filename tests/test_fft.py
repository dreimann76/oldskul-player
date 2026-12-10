"""Tests for the pure-Python FFT helpers."""

from __future__ import annotations

import math

import pytest

from oldskul.audio.fft import fft, hann_window, is_power_of_two, magnitude_spectrum


def test_is_power_of_two() -> None:
    assert is_power_of_two(1)
    assert is_power_of_two(2)
    assert is_power_of_two(1024)
    assert not is_power_of_two(0)
    assert not is_power_of_two(3)
    assert not is_power_of_two(1000)


def test_hann_window_length_and_range() -> None:
    w = hann_window(1024)
    assert len(w) == 1024
    assert all(0.0 <= v <= 1.0 for v in w)
    # Periodic Hann starts at 0 and peaks in the middle.
    assert w[0] == pytest.approx(0.0, abs=1e-12)
    assert max(w) == pytest.approx(1.0, abs=1e-12)


def test_hann_window_edge_cases() -> None:
    assert hann_window(0) == []
    assert hann_window(1) == [1.0]


def test_fft_of_zeros_is_zeros() -> None:
    out = fft([0.0] * 64)
    assert len(out) == 64
    assert all(abs(v) == pytest.approx(0.0) for v in out)


def test_fft_of_dc_is_all_in_bin_zero() -> None:
    """A constant signal has all its energy at DC."""
    out = fft([1.0] * 64)
    assert abs(out[0]) == pytest.approx(64.0)
    for k in range(1, 64):
        assert abs(out[k]) == pytest.approx(0.0, abs=1e-9)


def test_fft_peaks_at_the_expected_bin() -> None:
    """A sine that sits exactly on an FFT bin peaks in that bin."""
    n = 1024
    rate = 44100
    k = 23
    freq = k * rate / n  # bin-centred frequency
    samples = [math.sin(2.0 * math.pi * freq * i / rate) for i in range(n)]

    mags = magnitude_spectrum(samples)
    peak = max(range(len(mags)), key=lambda i: mags[i])
    assert peak == k


def test_fft_peak_is_within_one_bin_for_a_real_frequency() -> None:
    """A tone between bins still peaks in the right neighbourhood."""
    n = 1024
    rate = 44100
    freq = 1000.0
    samples = [math.sin(2.0 * math.pi * freq * i / rate) for i in range(n)]

    mags = magnitude_spectrum(samples)
    peak = max(range(len(mags)), key=lambda i: mags[i])
    assert abs(peak - round(freq * n / rate)) <= 1


def test_fft_rejects_non_power_of_two() -> None:
    with pytest.raises(ValueError):
        fft([0.0] * 1000)
    with pytest.raises(ValueError):
        fft([])


def test_magnitude_spectrum_length() -> None:
    """Only the lower half of the spectrum is returned, plus DC."""
    mags = magnitude_spectrum([0.0] * 256)
    assert len(mags) == 129


def test_magnitude_spectrum_is_symmetric_for_real_input() -> None:
    """For real input the upper half mirrors the lower half."""
    n = 64
    samples = [math.sin(2.0 * math.pi * 3 * i / n) for i in range(n)]
    full = [abs(v) for v in fft(samples)]
    mags = magnitude_spectrum(samples)
    for k in range(len(mags)):
        assert mags[k] == pytest.approx(full[k], rel=1e-9)
