# sincronia.py MP4 CLIPS_DUR.json DIR_CLIPS  -> cuánto se adelanta la voz a la imagen a lo largo del mp4 (compara con los clips originales)
import json,subprocess,numpy as np,sys,os
M,J,DC=sys.argv[1:4]; V=json.load(open(J,encoding='utf8'))['clips']
def au(f,ss=0,t=None):
    c=['ffmpeg','-v','error']+(['-ss',f'{ss:.3f}'] if ss else [])+(['-t',str(t)] if t else [])+['-i',f,'-vn','-ac','1','-ar','8000','-f','f32le','-']
    return np.frombuffer(subprocess.run(c,capture_output=True).stdout,np.float32)
def vi(f,ss=0,t=None):
    c=['ffmpeg','-v','error']+(['-ss',f'{ss:.3f}'] if ss else [])+(['-t',str(t)] if t else [])+['-i',f,'-an','-vf','fps=24,scale=64:36,format=gray','-f','rawvideo','-']
    return np.frombuffer(subprocess.run(c,capture_output=True).stdout,np.uint8).reshape(-1,36,64).astype(np.float32)
R=[]
for i in sorted({round(q*(len(V)-1)) for q in np.linspace(0,1,9)}):
    a,b,cid=V[i][0],V[i][1],V[i][2]; f=f'{DC}/{cid}.mp4'
    if not os.path.exists(f): continue
    x=au(f); s=max(0,a-9); y=au(M,s,b-a+18); n=len(x)+len(y)
    c=np.fft.irfft(np.fft.rfft(y,n)*np.conj(np.fft.rfft(x,n)),n); k=int(np.argmax(np.abs(c))); k=k-n if k>n/2 else k
    X=vi(f); Y=vi(M,a+.5,min(2.0,b-a-.6)); m=min((np.abs(X[j:j+len(Y)]-Y).mean(),j) for j in range(len(X)-len(Y)+1))
    R.append((a,round((.5-m[1]/24)-(s+k/8000-a),2)))
if not R: print('sin clips para comparar'); sys.exit(2)
N=len({round(q*(len(V)-1)) for q in np.linspace(0,1,9)}); med=float(np.median([r[1] for r in R[-3:]])); mx=max((r[1] for r in R),key=abs)
print('voz adelantada (s):',R)
# 14-dic: con pocos clips para comparar daba «bien» sin haber mirado el final; y un punto muy corrido quedaba tapado por la mediana
if len(R)<min(7,N) or R[-1][0]<V[-1][0]*.85: print(f'VEREDICTO INCOMPLETO: solo {len(R)} de {N} puntos, faltan clips en {DC}'); sys.exit(2)
print('VEREDICTO','MAL' if abs(med)>.08 or abs(mx)>.12 else 'bien',f'{med:+.2f}s al final, máximo {mx:+.2f}s')
