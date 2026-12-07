"""Generate real Kokoro takes, then align the exact exported WAV with Rhubarb.
No fallback to robotic voices. Run in an isolated machine with the models available.
"""
import argparse, hashlib, json, os, subprocess, shutil, tempfile
from pathlib import Path
from scene import safe_id, local_path, require, validate_cues
from scipy.io import wavfile
import numpy as np
R=Path(__file__).resolve().parents[1]; P=R/'assets/audio_final'
def main():
 a=argparse.ArgumentParser();a.add_argument('--model',required=True);a.add_argument('--voices',required=True);a.add_argument('--rhubarb',default='rhubarb');a.add_argument('--all',action='store_true');a.add_argument('--scene',default='episodes/acceptance_v2.json');a.add_argument('--lines',default='episodes/lines.json');a.add_argument('--profiles',default='episodes/voice_profiles.json');q=a.parse_args()
 if not Path(q.model).is_file() or not Path(q.voices).is_file():raise SystemExit('Kokoro model/voice files required; no fallback permitted.')
 if not shutil.which(q.rhubarb):raise SystemExit('Rhubarb lip-sync executable required.')
 from kokoro_onnx import Kokoro
 k=Kokoro(q.model,q.voices);P.mkdir(exist_ok=True)
 lines=json.loads(local_path(R,q.lines).read_text()); scene=json.loads(local_path(R,q.scene).read_text()); ids={d['id'] for d in scene['dialogue']}; profiles=json.loads(local_path(R,q.profiles).read_text())
 for line in lines:
  ident=line['id'];who=line['speaker'];text=line['text']
  if not q.all and ident not in ids:continue
  require(safe_id(ident) and isinstance(text,str) and text.strip(),'Invalid dialogue ID or text');profile=profiles[who];voice,speed=profile['voice'],profile['speed']
  x,sr=k.create(text,voice=voice,speed=speed,lang=profile['lang']);x=np.asarray(x);peak=np.max(np.abs(x));
  if not np.isfinite(peak) or peak<.001:raise SystemExit(f'Invalid or silent voice: {ident}')
  # Transactional: WAV and cues are validated in a temp dir, then renamed together,
  # so an interrupted or failed alignment never leaves a WAV with stale cues.
  wav=P/(ident+'.wav')
  with tempfile.TemporaryDirectory(dir=P) as temp:
   tw=Path(temp)/'take.wav';wavfile.write(tw,sr,(np.clip(x,-1,1)*32767).astype(np.int16))
   if who!='narrator':
    transcript=Path(temp)/'line.txt';transcript.write_text(text);dest=Path(temp)/'cues.json';subprocess.run([q.rhubarb,'-f','json','-d',str(transcript),'-o',str(dest),str(tw)],check=True);data=json.loads(dest.read_text())
    data['metadata'].update(engine='rhubarb',audio_sha256=hashlib.sha256(tw.read_bytes()).hexdigest(),voice_engine='kokoro',voice=voice,transcript=text);validate_cues(data,len(x)/sr,release=True,wav=tw,transcript=text);(Path(temp)/'cues.out').write_text(json.dumps(data,indent=2))
   os.replace(tw,wav)
   if who!='narrator':os.replace(Path(temp)/'cues.out',P/(ident+'.json'))
  print(ident,voice,round(len(x)/sr,3))
 # Retiming is performed separately after the audio passes an actual listening review.
if __name__=='__main__':main()
