import cv2,numpy as np,subprocess as s,os
os.makedirs('sale',exist_ok=True)
def corre(c,fn):
    v=cv2.VideoCapture(f'{c}.mp4');W,H=1280,720;w=s.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1280x720','-r','24','-i','-','-i',f'{c}.mp4','-map','0:v','-map','1:a','-c:v','libx264','-crf','15','-preset','medium','-pix_fmt','yuv420p','-c:a','copy',f'sale/fondo_{c}.mp4'],stdin=s.PIPE);n=0
    while 1:
        ok,f=v.read()
        if not ok: break
        if f.shape[:2]!=(H,W): f=cv2.resize(f,(W,H))
        w.stdin.write(np.clip(fn(f.astype('f4'),n),0,255).astype('u1').tobytes());n+=1
    w.stdin.close();w.wait();print(c,n)
def g(f,n):
    l=f.mean(2,keepdims=True);x=l+(f-l)*1.05;return 255*(np.clip(x*np.float32([.97,1,1.03]),0,255)/255)**.74
corre('01_06',g)
v=cv2.VideoCapture('sale/fondo_01_06.mp4');v.set(0,2000);a=v.read()[1];v.set(0,7000);b=v.read()[1];cv2.imwrite('sale/ver_01_06.jpg',np.hstack([a,b]))
