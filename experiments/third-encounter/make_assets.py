#!/usr/bin/env python3
"""Deterministic original-synthesis audio concepts for OldSkul Third Encounter.
Requires numpy, scipy, soundfile, ffmpeg (for optional MP3 output).
Original synthesis; no sound samples or recordings are copied.
"""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt
import subprocess, csv

SR=48000
ROOT=Path(__file__).resolve().parent
rng=np.random.default_rng(31021977)
# Pitch outline used for the five-note input (D, E, C, lower C, G).
# Synthesizer parts are original, not excerpts from any film recording.
PITCHES=np.array([293.665,329.628,261.626,130.813,195.998])

def lowpass(a,hz):
    return sosfilt(butter(2,hz,fs=SR,output='sos'),a,axis=0)

def note(freq, length=.6, strength=.7, kind='answer', octave=0, phase=.0):
    n=int(length*SR); t=np.arange(n)/SR
    f=freq*2**octave
    # Slowly wandering frequency, coherent across harmonics, like a strange voice.
    drift=(1+.0024*np.sin(2*np.pi*3.4*t+phase)+.0015*np.sin(2*np.pi*.43*t+phase))
    theta=2*np.pi*np.cumsum(f*drift)/SR
    if kind=='answer':
        partials=[(1,.78),(2,.41),(3,.32),(4,.13),(5,.07),(6,.045)]
        body=sum(amp*np.sin(h*theta+0.18*h) for h,amp in partials)
        # Low formant-like ghost resonance and slight grit.
        body+=.085*np.sin(2*np.pi*53*t+phase)*np.sin(theta)
        att=.050
    elif kind=='chaos':
        partials=[(1,.64),(2,.32),(3,.28),(4,.22),(5,.12),(7,.06)]
        body=sum(amp*np.sin(h*theta+0.41*h) for h,amp in partials)
        body+=.07*np.sin(theta*1.014)
        att=.025
    else:
        body=np.sin(theta)+.25*np.sin(2*theta); att=.03
    env=(1-np.exp(-t/max(att,1e-3)))
    release=np.clip((length-t)/min(.20,length*.4),0,1)**1.3
    env*=release
    return strength*body*env

def add_mono(stereo, sound, start, pan=0):
    idx=int(start*SR)
    if idx<0: sound=sound[-idx:]; idx=0
    e=min(len(stereo),idx+len(sound))
    if e<=idx:return
    s=sound[:e-idx]
    left=np.sqrt((1-pan)/2);right=np.sqrt((1+pan)/2)
    stereo[idx:e,0]+=s*left
    stereo[idx:e,1]+=s*right

def space(x,wet=.20):
    out=x.copy()
    # Short stereo room, long diffuse echoes. No convolution dependency.
    for delay,gain,side in [(0.071,.12,1),(0.119,.09,0),(0.193,.09,1),(0.307,.07,0),(.487,.055,1),(.719,.038,0)]:
        d=int(delay*SR)
        out[d:,side]+=gain*x[:-d,1-side]
    return (1-wet)*x+wet*out

def smooth_gate(x,start=.0,end=None,fade=.03):
    n=len(x); s=max(0,int(start*SR));e=n if end is None else min(n,int(end*SR))
    y=x.copy(); y[:s]=0; y[e:]=0
    fi=min(int(fade*SR),e-s)
    if fi>0:
        ramp=np.sin(np.linspace(0,np.pi/2,fi))**2
        y[s:s+fi]*=ramp[:,None]; y[e-fi:e]*=ramp[::-1,None]
    return y

def master(x):
    x=space(x,.55)
    # Apply fixed gain to preserve related dynamics, soft peak safeguard.
    x=np.tanh(x*.83)
    p=float(np.max(np.abs(x)))
    if p>.78: x*=.78/p
    return np.asarray(x,dtype=np.float32)

def make_first_contact():
    dur=5.4
    y=np.zeros((int(dur*SR),2),dtype=np.float64)
    onsets=[.23,1.10,1.95,2.80,3.65]
    for k,(f,s) in enumerate(zip(PITCHES,onsets)):
        q=note(f,.93,strength=.48 if k<3 else .57,kind='answer',octave=-1,phase=k)
        add_mono(y,q,s,pan=[-.23,.21,-.14,.17,0][k])
        # airy upper 'alien' harmonic emerges over low pitch
        gl=note(f,.75,strength=.12,kind='answer',octave=0,phase=.3*k)
        add_mono(y,gl,s+.10,pan=[.20,-.17,.25,-.16,0][k])
    return master(y),onsets

def make_lost():
    dur=2.65
    y=np.zeros((int(dur*SR),2))
    # Descending disconnection: organic pitch fall and filtered noise bursts.
    for i,(f,s) in enumerate(zip([196,139,91,59],[.05,.43,.82,1.21])):
        add_mono(y,note(f,.64,strength=.39,kind='chaos',phase=i),s,pan=[-.45,.37,-.26,.13][i])
    n=int(1.75*SR);t=np.arange(n)/SR
    noise=lowpass(rng.standard_normal(n),1100)
    noise=noise/(np.max(np.abs(noise))+1e-9)
    env=np.sin(np.pi*np.clip(t/1.75,0,1))**1.5
    add_mono(y,.13*noise*env,.10,pan=.40)
    out=master(y)
    # Starts fairly promptly; ends in genuinely quiet silence.
    return out,[.05,.43,.82,1.21]

def make_final():
    dur=14.95
    y=np.zeros((int(dur*SR),2),dtype=np.float64)
    # Accelerating original instrumental revoicings; motifs retain the known interval contour.
    rounds=[(0.00,.65,0,.28),(2.90,.48,-1,.25),(5.10,.32,0,.24),(6.70,.215,1,.22)]
    for r,(base,step,octave,vol) in enumerate(rounds):
        for i,f in enumerate(PITCHES):
            s=base+i*step
            dur_note=max(.24, step*1.22)
            add_mono(y,note(f,dur_note,strength=vol,kind='chaos',octave=octave,phase=.4*i),s,pan=np.sin((r*5+i)*2.2)*.64)
            if r>=2:
                add_mono(y,note(f,dur_note*.92,strength=.12,kind='chaos',octave=-1,phase=i),s+.09,pan=-np.sin((r*5+i)*2.2)*.64)
        if r==3:
            # Swirling upper/lower layers, increasingly urgent, but distinct from final statement.
            for j in range(10):
                s=7.7+j*.115
                f=PITCHES[j%5]*2**([-1,0,1][j%3])
                add_mono(y,note(f,.34,strength=.16,kind='chaos',phase=j),s,pan=np.sin(j*2.4)*.75)
    # Completely cut the chaos at t=9.05, leave a perceptible 240ms silence.
    cut=9.05; silence_end=9.30
    y=smooth_gate(y,0,cut,.015)
    # Five-note final answer as one towering low-register declaration.
    finals=[9.30,10.25,11.15,12.05,12.95]
    for i,(f,s) in enumerate(zip(PITCHES,finals)):
        add_mono(y,note(f,1.02,strength=.67,kind='answer',octave=-1,phase=.4*i),s,pan=[-.21,.22,-.14,.16,0][i])
        add_mono(y,note(f,.91,strength=.18,kind='answer',octave=0,phase=.5*i),s+.045,pan=[.18,-.17,.1,-.13,0][i])
        # bass underpinning of an alien harmonic choir
        add_mono(y,note(f,1.10,strength=.18,kind='answer',octave=-2,phase=.4*i),s+.10,pan=0)
    # Ensure the silence is real by applying the final reverberation in two separate parts.
    a=master(y[:int(cut*SR)])
    b=master(y[int(silence_end*SR):])
    whole=np.zeros_like(y,dtype=np.float32)
    whole[:len(a)]=a
    whole[int(silence_end*SR):]=b
    # fades to silence at completion
    k=int(.37*SR); whole[-k:]*=(np.linspace(1,0,k)**1.1)[:,None]
    return whole, [cut,silence_end,*finals]

def write(name,data):
    path=ROOT/(name+'.wav')
    sf.write(path,data,SR,subtype='PCM_24')
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(path),'-codec:a','libmp3lame','-q:a','3',str(ROOT/(name+'.mp3'))],check=True)
    peak=np.max(np.abs(data)); rms=np.sqrt(np.mean(data**2))
    print(f'{name}: {len(data)/SR:.2f}s peak={peak:.3f}, rms={rms:.3f}')

if __name__=='__main__':
    first,pfirst=make_first_contact(); lost,plost=make_lost();final,pfinal=make_final()
    for n,a in [('01_first_contact_deep_reply',first),('02_lost_contact',lost),('03_final_transmission',final)]:write(n,a)
    with open(ROOT/'TIMING.csv','w',newline='',encoding='utf8') as fh:
        w=csv.writer(fh);w.writerow(['cue','time_seconds','event'])
        for i,t in enumerate(pfirst):w.writerow(['first_contact',f'{t:.3f}',f'note_{i+1}'])
        for i,t in enumerate(plost):w.writerow(['lost_contact',f'{t:.3f}',f'descending_fragment_{i+1}'])
        for name,t in [('chaos_end',pfinal[0]),('silence_ends_and_final_phrase_starts',pfinal[1])]:w.writerow(['final',f'{t:.3f}',name])
        for i,t in enumerate(pfinal[2:]):w.writerow(['final',f'{t:.3f}',f'last_five_note_{i+1}'])
