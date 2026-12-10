"""Pure-Python FFT helpers for the spectrum analyser.

Dependency-free on purpose. OldSkul Player ships PySide6 + tinytag and
nothing else, and a 1024-point radix-2 FFT costs about 2.4 ms in CPython -
cheap enough at the visualiser's update rate (~40 analyses/sec). Pulling in
numpy would add tens of megabytes to the frozen executable for no useful
gain at this size.
"""

from __future__ import annotations

import math
from typing import Sequence


def is_power_of_two(n: int) -> bool:
    """True if ``n`` is a positive power of two."""
    return n > 0 and (n & (n - 1)) == 0


def hann_window(size: int) -> list[float]:
    """Hann window coefficients (periodic form).

    Reduces spectral leakage when the analysis window does not contain a
    whole number of cycles - without it, a strong bass note smears energy
    across every neighbouring band.
    """
    if size <= 0:
        return []
    if size == 1:
        return [1.0]
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * i / size) for i in range(size)]


#: The twiddle factors, one table per butterfly length.
#:
#: The transform used to work its way along the twiddle factors one
#: complex multiply at a time, which is a sixth of the work of the
#: transform itself and pure overhead: the factors are the same for
#: every transform of the same length, so they are worked out once.
#: There are ten of them for a thousand-point transform, and they are
#: bounded by the length.
_TWIDDLES: dict[int, list[complex]] = {}


def _twiddles(length: int) -> list[complex]:
    """The twiddle factors for one butterfly length."""
    factors = _TWIDDLES.get(length)
    if factors is None:
        angle = -2.0 * math.pi / length
        factors = [
            complex(math.cos(angle * k), math.sin(angle * k))
            for k in range(length >> 1)
        ]
        _TWIDDLES[length] = factors
    return factors


#: The sample positions in bit-reversed order, by transform length.
#:
#: The permutation is the same for every transform of the same length,
#: so it is worked out once and kept. It is a fifth of the transform's
#: cost when it is worked out afresh for every transform, and reading
#: the samples straight into their places is quicker still than
#: swapping them afterwards.
_REVERSED: dict[int, list[int]] = {}


def _reversed(n: int) -> list[int]:
    """The sample positions in bit-reversed order."""
    positions = _REVERSED.get(n)
    if positions is None:
        bits = n.bit_length() - 1
        positions = [0] * n
        for index in range(1, n):
            positions[index] = (
                (positions[index >> 1] >> 1) | ((index & 1) << (bits - 1))
            )
        _REVERSED[n] = positions
    return positions


def fft(samples: Sequence[float]) -> list[complex]:
    """Iterative radix-2 Cooley-Tukey FFT.

    Returns the discrete Fourier transform of ``samples``. The length must
    be a power of two; other lengths are rejected rather than silently
    producing nonsense.
    """
    n = len(samples)
    if not is_power_of_two(n):
        raise ValueError(f"FFT length must be a power of two, got {n}")

    # The samples, read straight into bit-reversed order.
    if n == 1:
        a = [complex(samples[0], 0.0)]
    else:
        a = [complex(samples[index], 0.0) for index in _reversed(n)]

    # Butterflies, doubling the span each pass.
    length = 2
    while length <= n:
        factors = _twiddles(length)
        half = length >> 1
        for start in range(0, n, length):
            for k in range(half):
                index = start + k
                u = a[index]
                v = a[index + half] * factors[k]
                a[index] = u + v
                a[index + half] = u - v
        length <<= 1

    return a


def magnitude_spectrum(samples: Sequence[float]) -> list[float]:
    """Magnitudes of the DFT bins 0..N/2 inclusive (``N//2 + 1`` values).

    The upper half of the spectrum is discarded because for real input it
    only mirrors the lower half.
    """
    spectrum = fft(samples)
    half = len(spectrum) // 2
    return [abs(spectrum[k]) for k in range(half + 1)]
