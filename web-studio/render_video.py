from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import cairosvg,subprocess
p=Path(__file__).parent

def convert(f):cairosvg.svg2png(url=str(f),write_to=str(f.with_suffix('.png')))
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=4) as ex:list(ex.map(convert,sorted((p/'frames').glob('*.svg'))))
 subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i',str(p/'frames/%04d.png'),'-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(p/'motion-preview.mp4')],check=True)
 subprocess.run(['ffmpeg','-v','error','-i',str(p/'motion-preview.mp4'),'-f','null','-'],check=True)
