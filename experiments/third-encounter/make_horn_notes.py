"""Create original 5-note cinematic horn/synth instrument demo.
Each note: retuned short slice of the same approved dark cinematic horn, with
its own synth fundamental and upper shimmer; no continuous horn underneath.
Requires numpy, scipy, soundfile, librosa, ffmpeg for source decode/MP3.
"""
import os, sys, subprocess
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt
from scipy.ndimage import gaussian_filter1d

ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCE = sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(ROOT),'714562__anderson91santos__war-horn-dark-cinematic-sound-effect.m4a')
SR=32000
# D3 E3 C3 C2 G2 maintains familiar intervals, an octave lower than the prior audition.
NOTES=[('D3',146.8324),('E3',164.8138),('C3',130.8128),('C2',65.4064),('G2',97.9989)]
root=78.0

if SOURCE.lower().endswith(('.m4a','.mp3')):
    decoded = os.path.join(ROOT,'_decoded_source.wav')
    subprocess.run(['ffmpeg','-y','-v','error','-i',SOURCE,'-ac','1','-ar',str(SR),decoded],check=True)
    raw,_=sf.read(decoded)
else:
    raw,insr=sf.read(SOURCE)
    if raw.ndim>1:raw=raw.mean(axis=1)
    from fractions import Fraction
    f=Fraction(SR,insr).limit_denominator()
    raw=resample_poly(raw,f.numerator,f.denominator)

# 1.15s of the sound's rich body, with a defined (non-looped) timbral change.
seg=raw[int(1.32*SR):int(2.67*SR)]
# Smooth source boundaries before retuning.
sourcefade=int(.045*SR)
seg=seg.copy()
seg[:sourcefade]*=np.sin(np.linspace(0,np.pi/2,sourcefade))**2
seg[-sourcefade:]*=np.cos(np.linspace(0,np.pi/2,sourcefade))**2

# Resample to transpose every harmonic of the horn. Re-envelope to a common duration.
# The distinct notes are instances of the horn, not a continuous ambient backdrop.
length=1.28
N=int(length*SR)
t=np.arange(N)/SR
song=np.zeros((int(7.1*SR),2),float)
notes_dir=os.path.join(ROOT,'notes')
os.makedirs(notes_dir,exist_ok=True)

for ix,(name,freq) in enumerate(NOTES):
    # Real-instrument time-stretch/pitch-shift by resampling the source. The note
    # envelope makes each retuned instrument hit independently articulate.
    ratio=freq/root
    from fractions import Fraction
    frac=Fraction(1/ratio).limit_denominator(2000)
    shifted=resample_poly(seg,frac.numerator,frac.denominator)
    # For very low notes source ends early; never loop audibly. For high notes,
    # the 1.35 sec source contains more than sufficient material.
    if len(shifted)<N:
        # tail continues with a repeated 0.20s slow-crossfade segment from midbody
        extra=N-len(shifted)
        patch=shifted[max(0,len(shifted)-int(.27*SR)):max(1,len(shifted)-int(.07*SR))]
        if len(patch)<50: patch=shifted
        patch=np.tile(patch,(extra//len(patch)+2))[:extra]
        shifted=np.r_[shifted,patch]
    else: shifted=shifted[:N]
    shifted=sosfilt(butter(2,3800,fs=SR,output='sos'),shifted)
    # Soft but definite start; 300ms sustain, curved release.
    atk=np.minimum(1,t/.055)**1.2
    release=np.where(t<.43,1,np.exp(-(np.maximum(t-.43,0)/.52)**1.6))
    env=atk*release
    horn=shifted*env
    horn=horn/(np.sqrt(np.mean(horn**2))+1e-8)*.105
    # Smooth analog-like synthesized tone moves with precisely the SAME note.
    # Subharmonic, slight organic vibrato, 2nd/3rd harmonics and luminous upper layer.
    phase=2*np.pi*freq*t+0.045*np.sin(2*np.pi*3.4*t)+0.020*np.sin(2*np.pi*6.7*t)
    syn=(.65*np.sin(phase)+.25*np.sin(2*phase+.32)+.11*np.sin(3*phase+1.1)
         +.075*np.sin(4*phase+1.7))
    upper=(np.sin(2*np.pi*2*freq*t+.05*np.sin(2*np.pi*2*t))
           +.3*np.sin(2*np.pi*3*freq*t+.5))* .045
    syn=(syn*.055+upper)*env
    core=horn*.81+syn
    # Stereo facets of this ONE note: 14/31ms pre-filtered echoes and a light
    # harmonically related opposite-channel ghost, rather than a separate horn bed.
    left=core.copy(); right=core.copy()
    d1=int(.017*SR);d2=int(.039*SR)
    left[d2:]+=.13*core[:-d2]; right[d1:]+=.16*core[:-d1]
    pan=[-.32,.20,-.15,.32,0][ix]
    left*=np.sqrt((1-pan)/2)*1.45;right*=np.sqrt((1+pan)/2)*1.45
    note=np.stack([left,right],axis=-1)
    sf.write(os.path.join(notes_dir,f'{ix+1}_{name}_horn_synth.wav'),note,SR,subtype='PCM_24')
    begin=int((.38+ix*1.07)*SR)
    song[begin:begin+N]+=note

# Gentle reverb tail as delayed echoes of each note (not an independent horn).
base=song.copy()
for seconds,g in [(0.17,.17),(.33,.13),(.53,.10),(.78,.07)]:
    shift=int(seconds*SR)
    song[shift:]+=g*base[:-shift,::-1]
# Fade to silence at the end and ensure plenty of headroom.
tail=int(.42*SR)
song[-tail:]*=np.linspace(1,0,tail)[:,None]**2
peak=np.max(np.abs(song))
if peak>.81:song*=.81/peak
sf.write(os.path.join(ROOT,'first_contact_horn_notes_v2.wav'),song,SR,subtype='PCM_24')
subprocess.run(['ffmpeg','-y','-v','error','-i',os.path.join(ROOT,'first_contact_horn_notes_v2.wav'),'-codec:a','libmp3lame','-b:a','224k',os.path.join(ROOT,'first_contact_horn_notes_v2.mp3')],check=True)
print('success',song.shape, 'peak',np.max(abs(song)), 'source',SOURCE)
