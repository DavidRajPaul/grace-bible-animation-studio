"""Retiming key poses, shot boundaries and dialogue to actual recorded takes."""
import argparse, json
from pathlib import Path
from scipy.io import wavfile
from scene import retime, validate_cues, validate_scene, local_path
R=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--scene',default='episodes/acceptance_v2.json');p.add_argument('--lines',default='episodes/lines.json');p.add_argument('--output',default='episodes/acceptance_v2_recorded.json');q=p.parse_args()
    s=json.loads(local_path(R,q.scene).read_text());lines={d['id']:d for d in json.loads(local_path(R,q.lines).read_text())};validate_scene(s,lines)
    old={};new={}
    for d in s['dialogue']:
        ident=d['id'];wav=R/'assets/audio_final'/f'{ident}.wav';cue=wav.with_suffix('.json');source=R/'assets/audio'/f'{ident}.wav'
        sr,x=wavfile.read(source);old[ident]=len(x)/sr
        sr,x=wavfile.read(wav);new[ident]=len(x)/sr
        validate_cues(json.loads(cue.read_text()),new[ident],release=True,wav=wav,transcript=lines[ident]['text'])
    output=retime(s,old,new);validate_scene(output,lines)
    dest=local_path(R,q.output);dest.write_text(json.dumps(output,indent=2)+'\n');print(dest)

if __name__=='__main__':main()
