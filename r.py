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
def cara(f):   # saca el violaceo de la piel que llora
    b,g,r=f[...,0],f[...,1],f[...,2];m=np.clip((r-g-38)/30,0,1)*np.clip((b-g+14)/16,0,1)*np.clip((r-90)/40,0,1);m=cv2.GaussianBlur(m,(0,0),5)[...,None]
    l=f.mean(2,keepdims=True);d=np.concatenate([l*.80,l*.93,l*1.27],2);return f*(1-m*.72)+d*m*.72
def gris(f):
    d=f[...,0]-f[...,2];m=cv2.GaussianBlur(np.clip((d-14)/26,0,1),(0,0),1.5);x=np.zeros(m.shape,'f4');x[:,:860]=1;x=cv2.GaussianBlur(x,(0,0),20);m=(m*(.25+.25*x))[...,None];l=f.mean(2,keepdims=True);return f*(1-m)+l*m
corre('01_10',cara);corre('01_15',cara);corre('01_14',gris)
