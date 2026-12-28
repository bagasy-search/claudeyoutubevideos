# cambia la iglesia de 01_02 por la capilla blanca de la plaza (solo a la derecha de Simón)
import sys,subprocess as s,numpy as np
from PIL import Image,ImageFilter
from rembg import new_session,remove
i,o,j,solo=sys.argv[1],sys.argv[2],sys.argv[3],[float(x) for x in sys.argv[4].split(',')] if len(sys.argv)>4 else None
W,H=1280,720;import onnxruntime as ort
so=ort.SessionOptions();so.intra_op_num_threads=3
S=new_session('u2net_human_seg',sess_options=so) if 0 else new_session('u2net_human_seg')
B=Image.open('1_ultima_agua/fotos/f01_S2.png').convert('RGB').resize((W,H))
# el lado derecho de la foto, corrido para que la capilla quede donde estaba la iglesia
B=np.asarray(B,'f4');x0=int(.475*W);D=B[:,x0:];ext=np.concatenate([D[:,::-1],D],1);ext=ext[:, ext.shape[1]-W:] if ext.shape[1]>=W else np.pad(ext,((0,0),(W-ext.shape[1],0),(0,0)),'edge')
B=np.asarray(Image.fromarray(ext.astype('u1')).filter(ImageFilter.GaussianBlur(5)),'f4')
SKY=B[:,int(.86*W):int(.9*W)].mean(1);h0=int(.18*H);SKY[h0:]=SKY[h0];SKY=np.stack([np.convolve(np.pad(SKY[:,c],20,'edge'),np.ones(41)/41,'valid') for c in range(3)],1).astype('f4')
r=s.Popen(['ffmpeg','-v','error','-threads','1','-i',i,'-vf','fps=24,scale=1280:720','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=s.PIPE)
w=None if solo else s.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-i',i,'-map','0:v','-map','1:a','-c:v','libx264','-threads','2','-crf','15','-preset','fast','-pix_fmt','yuv420p','-c:a','copy',o],stdin=s.PIPE)
n=0;ant=None;ho=[];lado=np.clip((np.linspace(0,1,W)-.42)/.12,0,1)[None,:].astype('f4')
while len(b:=r.stdout.read(W*H*3))==W*H*3:
    t=n/24;n+=1;x=np.frombuffer(b,'u1').reshape(H,W,3)
    usa=(.4<=t<=3.35) or (4.85<=t<=9.3)
    if solo and not any(abs(t-q)<.021 for q in solo): continue
    if not usa:
        if w: w.stdin.write(b)
        continue
    m=np.asarray(remove(Image.fromarray(x),session=S,only_mask=True).convert('L'),'f4')/255
    if ant is not None and not solo: m=.7*m+.3*ant
    ant=m
    m2=np.asarray(Image.fromarray((np.clip((m-.25)/.5,0,1)*255).astype('u1')).filter(ImageFilter.GaussianBlur(2)),'f4')/255
    f=x.astype('f4');q=np.clip((f.min(2)-196)/34,0,1);yy=(np.arange(H)[:,None]/H).astype('f4');q=q*np.maximum(1-m2,(yy<.3).astype('f4'))*np.clip((.62-yy)/.06,0,1)
    x=f*(1-q[...,None])+SKY[:,None,:]*q[...,None]
    k=(1-m2)*lado;y=x*(1-k[...,None])+B*k[...,None];y=np.clip(y,0,255).astype('u1')
    if solo: ho.append(Image.fromarray(y).resize((640,360)))
    else: w.stdin.write(y.tobytes())
if w: w.stdin.close();w.wait()
else:
    I=Image.new('RGB',(1280,360*((len(ho)+1)//2)));[I.paste(h,(k%2*640,k//2*360)) for k,h in enumerate(ho)];I.save(j)
print(n)
