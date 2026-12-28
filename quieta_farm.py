# quieta_farm.py: deja fijo el encuadre del tramo [f0,f1) de un clip (mide el fondo). Recorte máximo MAXZ: si hace falta más, corrige solo una parte.
import cv2,numpy as np,subprocess
MAXZ=1.32
def quieta(p,o,f0,f1):
    cv2.setNumThreads(2); c=cv2.VideoCapture(p); fps=c.get(5); T=[]
    while 1:
        ok,f=c.read()
        if not ok: break
        T.append(f)
    f1=min(f1,len(T)); F=T[f0:f1]; h,w=F[0].shape[:2]
    if len(F)<8: return False
    G=[cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in F]; M=[np.eye(3)]
    for x,y in zip(G,G[1:]):
        N=np.eye(3); q=cv2.goodFeaturesToTrack(x,900,0.004,9)
        if q is not None and len(q)>12:
            r,s,_=cv2.calcOpticalFlowPyrLK(x,y,q,None,winSize=(21,21)); s=s.ravel()==1
            A=cv2.estimateAffinePartial2D(q[s],r[s],method=cv2.RANSAC,ransacReprojThreshold=0.35,maxIters=4000)[0] if s.sum()>12 else None
            if A is not None:
                k=np.hypot(A[0,0],A[1,0]); N[:2]=[[k,0,A[0,2]],[0,k,A[1,2]]]; N[0,2]+=A[0,1]*h/2; N[1,2]+=A[1,0]*w/2
        M.append(N@M[-1])
    P=np.array([[x[0,0],x[0,2],x[1,2]] for x in M]); n=len(P); t=np.linspace(-1,1,n); I=np.array([1,0,0])
    S0=np.stack([np.polyval(np.polyfit(t,P[:,j],min(5,max(1,n//12))),t) for j in range(3)],1)
    def rect(S):
        x0=max(-s[1]/s[0] for s in S); y0=max(-s[2]/s[0] for s in S); x1=min((w-s[1])/s[0] for s in S); y1=min((h-s[2])/s[0] for s in S)
        W=min(x1-x0,(y1-y0)*w/h); return (w/W if W>w*.2 else 9),(x0+x1)/2,(y0+y1)/2,W
    for g in np.arange(.72,-.01,-.06):
        S=I+max(g,0)*(S0-I); z,cx,cy,W=rect(S)
        if z<=MAXZ: break
    print(p,'acercamiento',round(P[-1,0],3),'corrige',round(float(g),2),'recorte',round(z,3),flush=True)
    if z>MAXZ or g<=0.01: return False
    V=np.array([[z,0,-(cx-W/2)*z],[0,z,-(cy-W*h/w/2)*z],[0,0,1]]); K=[np.array([[s[0],0,s[1]],[0,s[0],s[2]],[0,0,1.]]) for s in S]
    e=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-i',p,'-map','0:v','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','12','-pix_fmt','yuv420p','-c:a','copy',o],stdin=subprocess.PIPE)
    for i,f in enumerate(T):
        s=K[min(max(i-f0,0),n-1)]; e.stdin.write(cv2.warpPerspective(f,V@np.linalg.inv(s),(w,h),flags=cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_REPLICATE).tobytes())
    e.stdin.close(); return e.wait()==0
if __name__=='__main__':
    import sys; print(quieta(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])))
