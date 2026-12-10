"""A/B musical exchange from OldSkul v2 horn-derived note masters. Original stems unchanged."""
import argparse, subprocess
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
SR=32000
NAMES=['1_D3_horn_synth.wav','2_E3_horn_synth.wav','3_C3_horn_synth.wav','4_C2_horn_synth.wav','5_G2_horn_synth.wav']

def bp(a,lo,hi):
    return sosfilt(butter(2,[lo,hi],btype='band',fs=SR,output='sos'),a,axis=0)

def alien(note):
    # Increase pitch by a perfect fifth via waveform resampling, then retain length with a shaped tail.
    n=len(note); shifted=resample_poly(note,2,3,axis=0)
    shifted=np.pad(shifted,((0,max(0,n-len(shifted))),(0,0)))[:n]
    t=np.arange(n)/SR
    vowel=np.clip((t-.05)/.65,0,1)[:,None]
    f1=bp(shifted,300,760); f2=bp(shifted,760,1800);f3=bp(shifted,1700,3900)
    voice=.58*shifted+(.38*(1-vowel))*f1+(.35+.48*vowel)*f2+(.18+.26*np.sin(np.pi*vowel)**2)*f3
    # Short cross-ear reflection, restrained stereo width; each note remains self-contained.
    shift=int(.078*SR)
    echo=np.zeros_like(voice);echo[shift:,0]=voice[:-shift,1];echo[shift:,1]=voice[:-shift,0]
    voice+=.13*echo
    envelope=np.ones(n); a=int(.055*SR);r=int(.25*SR)
    envelope[:a]=np.sin(np.linspace(0,np.pi/2,a))**2
    envelope[-r:]=np.cos(np.linspace(0,np.pi/2,r))**2
    return voice*envelope[:,None]

def seq(stems,starts,length):
    out=np.zeros((int(length*SR),2),float)
    for note,s in zip(stems,starts):
        start=round(s*SR); end=min(start+len(note),len(out))
        if end>start:out[start:end]+=note[:end-start]
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source_notes',type=Path); args=ap.parse_args()
    root=Path(__file__).resolve().parent
    notes=[]
    for name in NAMES:
        a,sr=sf.read(args.source_notes/name,always_2d=True)
        assert sr==SR,(name,sr)
        notes.append(a)
    # Deep call is EXACT original v2 master sound and timing (just embedded in the exchange).
    initial=seq(notes,[.38,1.45,2.52,3.59,4.66],7.1)
    higher=seq([alien(a) for a in notes],[.18,1.10,2.02,2.94,3.86],5.35)
    # Equal perceived energy for the two phrases, avoiding the naturally lower low-note perceived volume.
    def rms(a):return float(np.sqrt(np.mean(a*a)))
    higher *= min(1.28,rms(initial)/max(rms(higher),1e-8))
    silence=np.zeros((round(.58*SR),2))
    full=np.concatenate([initial,silence,higher,np.zeros((round(.5*SR),2))])
    peak=np.max(np.abs(full))
    if peak>.87:full*=.87/peak
    out=root/'third_encounter_call_and_reply_v1.wav'
    sf.write(out,full,SR,subtype='PCM_24')
    subprocess.run(['ffmpeg','-y','-v','error','-i',str(out),'-codec:a','libmp3lame','-b:a','224k',str(out.with_suffix('.mp3'))],check=True)
    # Provide stems for easier CC audition/integration, not use as runtime assets yet.
    sf.write(root/'higher_alien_reply_only.wav',higher,SR,subtype='PCM_24')
    subprocess.run(['ffmpeg','-y','-v','error','-i',str(root/'higher_alien_reply_only.wav'),'-codec:a','libmp3lame','-b:a','224k',str(root/'higher_alien_reply_only.mp3')],check=True)
    print(f'duration {len(full)/SR:.2f}s peak {np.max(np.abs(full)):.3f} deep RMS {rms(initial):.4f} reply RMS {rms(higher):.4f}')

if __name__=='__main__':main()
