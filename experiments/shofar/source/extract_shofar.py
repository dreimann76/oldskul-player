"""Extract approved shofar audition material from Sauron974 original WAV.
Requires numpy and soundfile. Does not change or pitch-shift the original.
"""
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / '223368__sauron974__small-shofar.wav'
if not SOURCE.exists():
    SOURCE = ROOT.parent / SOURCE.name

audio, sr = sf.read(str(SOURCE), always_2d=True)

def export(name, start, end, fade_in_ms=12, fade_out_ms=75, peak_dbfs=-9.0):
    data = audio[round(start * sr):round(end * sr)].copy()
    n_in = min(len(data), round(fade_in_ms/1000*sr))
    n_out = min(len(data), round(fade_out_ms/1000*sr))
    if n_in: data[:n_in] *= np.linspace(0, 1, n_in, endpoint=True)[:,None]
    if n_out: data[-n_out:] *= np.linspace(1, 0, n_out, endpoint=True)[:,None]
    peak = np.max(np.abs(data))
    if peak: data *= (10**(peak_dbfs/20))/peak
    sf.write(ROOT/name, data, sr, subtype='PCM_24')
    print(name, 'duration', round(len(data)/sr,3), 'peak', round(np.max(np.abs(data)),4))

# 2nd natural blow: from original ~13.45–15.40 s
export('shofar_master_second_call.wav', 13.405, 15.50, 15, 120)
export('shofar_short_rune_preview.wav', 13.405, 14.065, 15, 125)
# 1st natural blow: longer stable call useful for ceremony and future long tones
export('shofar_alt_long_first_call.wav', 0.04, 5.66, 20, 150)
