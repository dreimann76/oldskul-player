"""Create ColdSkul v4 from approved final horn and wind assets.

Usage: python make_coldskul_v4.py --wind FILE --horn FILE --output FILE
Requires numpy scipy soundfile. Neither input is modified.
"""
import argparse
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt

FS=48000
DUR=7.65

def load(path):
    y,fs=sf.read(path,dtype='float64',always_2d=True)
    if fs!=FS:
        import math
        d=math.gcd(fs,FS)
        y=resample_poly(y,FS//d,fs//d,axis=0)
    if y.shape[1]==1:y=np.repeat(y,2,axis=1)
    return y[:,:2]

def env(t,points):
    return np.interp(t,*zip(*points),left=points[0][1],right=points[-1][1])

def render(wind,horn):
    n=round(FS*DUR); t=np.arange(n)/FS
    w=load(wind); h=load(horn)
    # Preserve the recording's real evolving blizzard curve. Keep a short wind-only prelude.
    # The environment retains its naturally later peak and the horn takes a more distant seat.
    wbuf=np.zeros((n,2)); m=min(n,len(w));wbuf[:m]=w[:m]
    wg=env(t,[(0,0.8),(.55,.95),(1.2,1.03),(2.5,1.20),(3.65,1.26),(4.55,1.17),(5.5,1.04),(6.6,.95),(7.65,0)])
    windbed=wbuf*wg[:,None]
    # A narrow *recorded-wind* overtone accent, not a generated whistle.
    # It rises during the storm and recedes before the end.
    mid=(wbuf[:,0]+wbuf[:,1])*.5
    airy=sosfilt(butter(3,[680,1750],btype='bandpass',fs=FS,output='sos'),mid)
    airgain=env(t,[(0,0),(.8,.04),(1.8,.12),(2.8,.19),(3.9,.16),(4.7,.08),(5.6,0),(7.65,0)])
    windbed+=np.stack([airy*airgain,airy*airgain],axis=1)
    # Original war horn is preserved, entering AFTER the wind has established itself.
    start=round(1.18*FS)
    hb=np.zeros((n,2));end=min(n,start+len(h)); hb[start:end]=h[:end-start]
    # Light room reflections give distance; the original recording's pitch bend is retained.
    reflections=[(.12,.15),(.27,.09),(.47,.055)]
    room=hb.copy()
    for delay,gain in reflections:
        samples=round(delay*FS);room[samples:]+=hb[:-samples]*gain
    hg=env(t,[(0,0),(1.18,.56),(1.7,.60),(2.8,.56),(4.4,.50),(5.4,.42),(6.3,.28),(7.65,0)])
    mix=windbed+room*hg[:,None]*(10**(4.5/20.0))  # v4: horn +4.5 dB relative to wind
    # Single transparent gain to retain the natural rises and avoid clipping.
    peak=np.max(np.abs(mix))
    if peak>.72: mix*=.72/peak
    # final gentle fade is only insurance beyond the naturally fading source
    fade=env(t,[(0,1),(6.8,1),(7.65,0)])
    mix*=fade[:,None]
    return mix

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wind',required=True);p.add_argument('--horn',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    x=render(a.wind,a.horn);sf.write(a.output,x,FS,subtype='PCM_24')
    print('seconds',len(x)/FS,'peak',max(abs(x.min()),abs(x.max())))
