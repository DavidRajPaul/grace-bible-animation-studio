"""CPU raster proof of the same indexed textured commands used by Godot."""
import argparse,json,subprocess
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont

def draw_mesh(canvas,cmd,texture):
    verts=np.asarray(cmd['vertices'],np.float32);uv=np.asarray(cmd['uv'],np.float32)*np.array([texture.shape[1]-1,texture.shape[0]-1],np.float32);tri=np.asarray(cmd['indices']).reshape(-1,3)
    h,w=canvas.shape[:2];lo=np.maximum(0,np.floor(verts.min(0)).astype(int));hi=np.minimum([w,h],np.ceil(verts.max(0)).astype(int)+1)
    W,H=hi-lo
    if min(W,H)<=0:return
    dst=verts-lo;mx=np.full((H,W),-10,np.float32);my=mx.copy()
    for idx in tri:
        a=dst[idx].astype(np.float32);b=uv[idx];mn=np.maximum(0,np.floor(a.min(0)).astype(int));up=np.minimum([W,H],np.ceil(a.max(0)).astype(int)+1);x,y=mn;X,Y=up
        if X<=x or Y<=y:continue
        # Exact triangle affine and fixed-point coverage; source alpha remains intact.
        m=cv2.getAffineTransform(a,b);mask=np.zeros((Y-y,X-x),np.uint8);cv2.fillConvexPoly(mask,np.round((a-mn)*256).astype(np.int32),255,shift=8)
        yy,xx=np.mgrid[y:Y,x:X];valid=mask>0;mx[y:Y,x:X][valid]=(m[0,0]*xx+m[0,1]*yy+m[0,2])[valid];my[y:Y,x:X][valid]=(m[1,0]*xx+m[1,1]*yy+m[1,2])[valid]
    src=cv2.remap(texture,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT);src[:,:,:3]*=cmd['tint'];region=canvas[lo[1]:hi[1],lo[0]:hi[0]];region[:]=src[:,:,:3]+region*(1-src[:,:,3:])

def frame(data,fr,textures):
    im=Image.new('RGB',(data['width'],data['height']),'#f2ebda');dr=ImageDraw.Draw(im);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
    for j,l in enumerate(fr['labels']):
        x=j%3*400;y=j//3*540;dr.rounded_rectangle((x+6,y+6,x+394,y+534),12,fill='#f9f3e6',outline='#cbbda4');dr.line((x+18,y+494,x+382,y+494),fill='#bba98e',width=2);dr.text((x+20,y+17),l['name']+' / '+l['mode'],font=font,fill='#4e382d');dr.text((x+20,y+511),'Painted-head hybrid rig • review',font=font,fill='#705e51')
    canvas=np.asarray(im,dtype=np.float32)/255
    for cmd in fr['commands']:draw_mesh(canvas,cmd,textures[cmd['texture']])
    return Image.fromarray(np.uint8(np.clip(canvas*255+.5,0,255)))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--project',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--still',action='store_true');args=ap.parse_args();args.out.mkdir(exist_ok=True,parents=True);data=json.loads((args.project/'mesh_frames.json').read_text());textures={}
    for f in (args.project/'textures').glob('*/*.png'):
        a=np.asarray(Image.open(f).convert('RGBA'),np.float32)/255;a[:,:,:3]*=a[:,:,3:];textures[str(f.relative_to(args.project/'textures').with_suffix(''))]=a
    for mode,frames in data['modes'].items():
        if args.still:frame(data,frames[8],textures).save(args.out/(mode+'_08.png'));continue
        proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f"{data['width']}x{data['height']}",'-r',str(data['fps']),'-i','-','-an','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/(mode+'_mesh_review.mp4'))],stdin=subprocess.PIPE)
        for i,fr in enumerate(frames):
            im=frame(data,fr,textures);proc.stdin.write(im.tobytes())
            if i in (0,8,16):im.save(args.out/f'{mode}_{i:02d}.png')
        proc.stdin.close();assert proc.wait()==0
if __name__=='__main__':main()
