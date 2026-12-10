"""Third Encounter v3: rapidly multiplying horn-derived voices, exact silence,
then the retained v2 climactic statement. Original musical arrangement / no film audio.
"""
from pathlib import Path
from fractions import Fraction
import subprocess
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt

SR=32000
BASE=Path(__file__).resolve().parent
NAMES=['1_D3_horn_synth.wav','2_E3_horn_synth.wav','3_C3_horn_synth.wav','4_C2_horn_synth.wav','5_G2_horn_synth.wav']
NOTES=[]
for name in NAMES:
    y,r=sf.read(BASE/'source_notes'/name,always_2d=True)
    if r!=SR or y.shape[1]!=2: raise ValueError(name)
    NOTES.append(y)
DEEP,r=sf.read(BASE/'v2_final_deep_five_reference.wav',always_2d=True)
assert r==SR
BUILD=10.0
SILENCE=1.75
FINAL=len(DEEP)/SR
out=np.zeros((round((BUILD+SILENCE)*SR)+len(DEEP),2),np.float64)
# Cache altered note samples; resampling each in every event would be wasteful.
cache={}
filter_sos=butter(2,[340,2900],btype='band',fs=SR,output='sos')

def voice(idx,duration,shift,pan,brite=.10):
    n=round(duration*SR)
    key=(idx,shift)
    if key not in cache:
        ratio=2**(-shift/12)
        f=Fraction(ratio).limit_denominator(450)
        cache[key]=resample_poly(NOTES[idx],f.numerator,f.denominator,axis=0)
    source=cache[key]
    y=source[:n].copy()
    if len(y)<n:y=np.pad(y,((0,n-len(y)),(0,0)))
    if brite:
        y+=brite*sosfilt(filter_sos,y,axis=0)
    a=min(round(.035*SR),n//4)
    r=min(round(.22*SR),n//2)
    env=np.ones(n)
    if a: env[:a]=np.sin(np.linspace(0,np.pi/2,a))**2
    if r: env[-r:]=np.cos(np.linspace(0,np.pi/2,r))**2
    # Basic stereo pan, retaining sonic width; no independent continuous backing.
    y[:,0]*=np.sqrt(1-pan)
    y[:,1]*=np.sqrt(1+pan)
    return y*env[:,None]

def put(idx,at,dur,shift,pan,amp,brite=.10):
    if at>=BUILD:return
    dur=min(dur,BUILD-at-.025)
    if dur<.1:return
    y=voice(idx,dur,shift,pan,brite)
    s=round(at*SR)
    out[s:s+len(y)]+=amp*y

# Starts as a SOLO, recognizable five-note motif. First additional voice enters just
# after 1 second; new voices accumulate at increasingly compressed intervals.
# Seven distinct, staggered voices, each playing repeating five-note fragments
# at varying pitch and tempo. Each note is an individually gated horn-derived sound.
voices=[
# start, note gap, semitone transposition, pan, nominal amp, phase, max duration
 (0.06,.77, 0,-.10,.43,0,.92),
 (1.14,.64, 7, .57,.20,0,.78),
 (1.83,.53,-5,-.62,.19,3,.66),
 (2.54,.45,12, .69,.16,1,.55),
 (3.24,.39,-12,-.75,.17,4,.50),
 (3.87,.34, 5, .28,.14,2,.44),
 (4.45,.29,17,-.34,.13,0,.38),
 (5.00,.26,-7, .83,.13,3,.35),
 (5.48,.225,9,-.87,.12,1,.30),
 (6.02,.20, -2,.52,.12,4,.28),
 (6.50,.18,14,-.52,.11,2,.25),
 (7.08,.155,-14,.92,.095,0,.22),
]
events=0
for vi,(start,gap,shift,pan,amp,phase,maxdur) in enumerate(voices):
    j=0
    # A few notes per voice up to the cutoff; voices enter continuously.
    while True:
        st=start+j*gap
        if st>=BUILD-.12:break
        idx=(j+phase)%5
        # Voice-specific slight dynamics / stereo displacement.
        localpan=np.clip(pan+.08*np.sin(j*.8+vi),-.94,.94)
        d=min(maxdur,gap*1.23)
        put(idx,st,d,shift,localpan,amp*(.88+.12*np.sin(j*.9+vi)),.10+min(.12,vi*.012))
        j+=1;events+=1
# Make the early solo especially clear, then accelerate perceived pressure.
t=np.arange(round(BUILD*SR))/SR
# Gentle gain ramp: evolving intensity but preserves single voice at the start.
contour=.88+.18*np.clip(t/4,0,1)+.20*np.clip((t-4)/6,0,1)**1.25
out[:len(t)]*=.76*contour[:,None]
# Fade the chaos sharply but cleanly into exactly 1.75 seconds of digital silence.
fade=round(.07*SR)
out[len(t)-fade:len(t)]*=np.cos(np.linspace(0,np.pi/2,fade))[:,None]**2
# Retain the v2 powerful five-note finale unchanged in duration/shape. The gain
# matching is global to avoid clipping; the relative finale strength is preserved.
finalstart=round((BUILD+SILENCE)*SR)
out[finalstart:finalstart+len(DEEP)]+=1.16*DEEP
peak=float(np.max(np.abs(out)))
if peak>.95:out*=.95/peak
sf.write(BASE/'third_encounter_final_v3.wav',out,SR,subtype='PCM_24')
sf.write(BASE/'v3_cacophony_only.wav',out[:round(BUILD*SR)],SR,subtype='PCM_24')
subprocess.run(['ffmpeg','-y','-v','error','-i',str(BASE/'third_encounter_final_v3.wav'),'-codec:a','libmp3lame','-b:a','224k',str(BASE/'third_encounter_final_v3.mp3')],check=True)
print('Events',events,'duration',len(out)/SR,'peak',peak,'final start',BUILD+SILENCE)
for a,b in [(0,1),(1,3),(3,5),(5,7),(7,10),(10,11.75),(11.75,14),(14,len(out)/SR)]:
    part=out[round(a*SR):round(b*SR)]
    print(a,b,'rms',round(float(np.sqrt(np.mean(part**2))),5),'peak',round(float(np.max(np.abs(part))),5))
