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
# 01_01: la cantimplora abollada (cuadro 0) sobre la lisa
v=cv2.VideoCapture('01_01.mp4');F=[]
while 1:
    ok,f=v.read()
    if not ok: break
    F.append(f if f.shape[1]==1280 else cv2.resize(f,(1280,720)))
R=62;cx0,cy0=1031,368;sp=F[0][cy0-R:cy0+R,cx0-R:cx0+R].astype('f4')
T=F[40][310:434,968:1092];Tc=(1030-968,370-310)   # la lisa, de plantilla
P=[]
for i,f in enumerate(F):
    z=f[270:480,900:1160];m=cv2.matchTemplate(z,T,cv2.TM_CCOEFF_NORMED);_,q,_,l=cv2.minMaxLoc(m);P.append((900+l[0]+Tc[0],270+l[1]+Tc[1],q))
ok=[i for i,p in enumerate(P) if p[2]>.75];print('seguidos',len(ok),'de',len(P),P[::24])
X=np.interp(range(len(P)),ok,[P[i][0] for i in ok]);Y=np.interp(range(len(P)),ok,[P[i][1] for i in ok]);k=np.ones(5)/5
X=np.convolve(np.pad(X,2,'edge'),k,'valid');Y=np.convolve(np.pad(Y,2,'edge'),k,'valid')
yy,xx=np.mgrid[-R:R,-R:R];M=np.clip((57.5-np.sqrt(xx**2+yy**2))/2.5,0,1)[...,None].astype('f4');M*=np.clip((yy+52)/4,0,1)[...,None]
g=sp-cv2.GaussianBlur(sp,(0,0),25)
TZ=np.zeros((720,1280),'f4');TZ[248:350,876:936]=1;TZ=cv2.GaussianBlur(TZ,(0,0),5)
def f1(f,n):
    l=f.mean(2);a=np.clip((f[...,2]-f[...,0]-30)/14,0,1)*np.clip((150-l)/30,0,1)*TZ;a=cv2.GaussianBlur(cv2.dilate(a.astype('f4'),np.ones((5,5))),(0,0),1.5)[...,None];lb=cv2.GaussianBlur(l,(0,0),4)[...,None];f=f*(1-a)+np.clip(lb*np.float32([.62,.68,.78]),0,75)*a
    if n<2 or n>205: return f
    x,y=X[n],Y[n];p=cv2.getRectSubPix(f,(2*R,2*R),(float(x),float(y)));base=cv2.GaussianBlur(p,(0,0),25);nu=base*1.05+g*1.05;fu=min(1,(n-1)/3)
    big=np.zeros_like(f);mb=np.zeros(f.shape[:2],'f4');A=np.float32([[1,0,x-R],[0,1,y-R]]);big=cv2.warpAffine(nu,A,(1280,720));mb=cv2.warpAffine(M[...,0]*fu,A,(1280,720))[...,None];return f*(1-mb)+big*mb
corre('01_01',f1)
# 01_16: el adorno rosa y celeste de la trenza, gris como el pelo
yy,xx=np.mgrid[0:720,0:1280];Z=(np.clip(1-np.abs(xx/1280-.70)/.10,0,1)*np.clip(1.4-np.abs(yy/720-.34)/.17,0,1)>0).astype('f4');Z=cv2.GaussianBlur(Z,(0,0),9);Z2=cv2.GaussianBlur(((np.abs(xx/1280-.55)<.055)&(np.abs(yy/720-.27)<.10)).astype('f4'),(0,0),7)
def f16(f,n):
    b,gg,r=f[...,0],f[...,1],f[...,2];l=f.mean(2)
    a=np.maximum(np.clip((b-r-4)/14,0,1),np.clip((r-gg-52)/22,0,1)*np.clip((b-gg+4)/12,0,1));a=cv2.GaussianBlur(cv2.dilate(a.astype('f4'),np.ones((5,5))),(0,0),2)*(Z if n>=138 else Z2)
    t=np.stack([l*.80,l*.84,l*.88],2);return f*(1-a[...,None])+t*a[...,None]
corre('01_16',f16)
corre('01_10',lambda f,n:f*np.float32([.97,.93,.94]))
for c,t in(('01_01',(.1,.5,2,4,6,8)),('01_16',(3.5,5,6.5,7.5,8.5,9.5)),('01_10',(.5,1.5,3))):
    v=cv2.VideoCapture(f'sale/fondo_{c}.mp4');L=[]
    for q in t:
        v.set(0,q*1000);ok,f=v.read();L.append(cv2.resize(f[150:510,860:1280] if c=='01_01' else f,(630,540) if c=='01_01' else (640,360)))
    cv2.imwrite(f'sale/ver_{c}.jpg',np.vstack([np.hstack(L[k:k+3]) for k in range(0,len(L),3)]))
