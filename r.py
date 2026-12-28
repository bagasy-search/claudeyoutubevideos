import cv2,numpy as np,subprocess as s,os
os.makedirs('sale',exist_ok=True)
def corre(c,fn):
    v=cv2.VideoCapture(f'{c}.mp4');W,H=1280,720;w=s.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1280x720','-r','24','-i','-','-i',f'{c}.mp4','-map','0:v','-map','1:a','-c:v','libx264','-crf','15','-preset','medium','-pix_fmt','yuv420p','-c:a','copy',f'sale/fondo_{c}.mp4'],stdin=s.PIPE);n=0
    while 1:
        ok,f=v.read()
        if not ok: break
        if f.shape[:2]!=(H,W): f=cv2.resize(f,(W,H),interpolation=cv2.INTER_LANCZOS4)
        w.stdin.write(np.clip(fn(f.astype('f4')),0,255).astype('u1').tobytes());n+=1
    w.stdin.close();w.wait();print(c,n)
    v=cv2.VideoCapture(f'sale/fondo_{c}.mp4');v.set(0,1000);a=v.read()[1];v.set(0,5000);b=v.read()[1];cv2.imwrite(f'sale/ver_{c}.jpg',np.hstack([a,b]))
def azul(f):   # apaga solo el azul chillon del sargento
    d=f[...,0]-f[...,2];m=np.clip((d-48)/35,0,1);x=np.zeros(m.shape,'f4');x[130:720,720:1075]=1;m=cv2.GaussianBlur(m*x,(0,0),1.2)[...,None]
    l=f.mean(2,keepdims=True);t=np.concatenate([l*1.36,l*.93,l*.70],2)*.82;return f*(1-m)+t*m
def calle(f):
    l=f.mean(2,keepdims=True);x=l+(f-l)*1.08;return 255*(np.clip(x*np.float32([.95,1,1.05]),0,255)/255)**.64
def gris(f):
    d=f[...,0]-f[...,2];m=cv2.GaussianBlur(np.clip((d-18)/30,0,1),(0,0),1.5)[...,None];l=f.mean(2,keepdims=True);return f*(1-m*.35)+l*m*.35
corre('01_08',gris)
