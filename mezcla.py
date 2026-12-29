# mezcla.py <novela> <cortes.txt> <video.mp4 ya unido> <salida.mp4> : rehace el SONIDO desde los clips. Voz pareja por toma; la cola de cada toma sigue bajo la que viene (y la entrada de la que viene asoma antes), sin pisar palabras. Imagen intacta.
import sys,json,re,os,subprocess as s,numpy as np,wave
N,C,V,O=sys.argv[1:5];SR=48000;COLA=.9;ENT=.35
r=lambda p:np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,'f4').reshape(-1,2)
db=lambda a:10*np.log10((a**2).mean()+1e-10)
T=[]
for l in open(C,encoding='utf8'):
    if not l.startswith('voz'): continue
    i,a,b=l.split('|')[0].split()[1:4];y=r(f'{N}/clips/{i}.mp4');W=json.load(open(f'{N}/clips/{i}.json',encoding='utf8')) if os.path.exists(f'{N}/clips/{i}.json') else []
    if not W:   # todavía sin transcripción: los tramos con voz salen del volumen (0,1 s por tramo)
        h=SR//10;q=[db(y[k:k+h]) for k in range(0,len(y)-h,h)];u=max(np.percentile(q,90)-18,-42);W=[['~',k/10,k/10+.1] for k,x in enumerate(q) if x>u]
    a,b=float(a),float(b);W=[w for w in W if w[2]-w[1]>.02]
    T.append([i,round(a*24)/24,b,y,W])
# duraciones reales tomadas del armado (arm_NN.log)
L=[re.findall(r'(\d+\.\d+)  (\d\d_\d+\w*) ([\d.]+)-([\d.]+)',x) for x in open(sys.argv[5],encoding='utf8')];L=[x[0] for x in L if x]
assert [x[1] for x in L]==[t[0] for t in T]
G=[]
for x,t in zip(L,T):
    a,b=float(x[2]),float(x[3]);v=[t[3][int(w[1]*SR):int(w[2]*SR)] for w in t[4] if w[1]>=a-.1 and w[2]<=b+.3]
    G.append(-19-db(np.concatenate(v)) if v else None)
m=np.median([g for g in G if g is not None]);G=[np.clip(g,-9,9) if g is not None else min(m,-22-db(t[3][int(float(x[2])*SR):int(float(x[3])*SR)])) for g,x,t in zip(G,L,T)]
for i in {t[0] for t in T}:
    j=[k for k,t in enumerate(T) if t[0]==i];g=float(np.mean([G[k] for k in j]))
    for k in j: G[k]=g
D=float(L[-1][0])+float(L[-1][3])-float(L[-1][2]);out=np.zeros((int((D+1)*SR),2),'f4')
for k,(x,t) in enumerate(zip(L,T)):
    p,a,b=float(x[0]),float(x[2]),float(x[3]);W=t[4]
    c=max(0,min([COLA]+[w[1]-.06-b for w in W if w[2]>b+.05]+[len(t[3])/SR-b])) if k<len(T)-1 else 0
    e=0 if k and T[k-1][0]==t[0] and abs(float(L[k-1][3])-a)<.12 else max(0,min([ENT,a,p]+[a-w[2]-.06 for w in W if w[1]<a-.05])) if k else 0
    if k<len(T)-1 and T[k+1][0]==t[0] and abs(float(L[k+1][2])-b)<.12: c=0   # la misma toma sigue: el sonido va de corrido
    y=t[3][int((a-e)*SR):int((b+c)*SR)]*10**(G[k]/20);y=y.copy()
    n=int(max(e,.012)*SR);y[:n]*=np.sin(np.linspace(0,np.pi/2,n))[:,None]
    n=int(max(c,.012)*SR);y[-n:]*=np.cos(np.linspace(0,np.pi/2,n))[:,None]**1.5
    q=int((p-e)*SR);out[q:q+len(y)]+=y;print(t[0],'gan %.1f cola %.2f entra %.2f'%(G[k],c,e))
z=out[:int(D*SR)]
# fondo de sala: el tramo más parejo y callado (1.6 s) de las propias tomas, muy bajo, de punta a punta
B=None
for x in T:
    y=x[3];n=int(1.6*SR)
    for q in range(int(.3*SR),len(y)-n,int(.2*SR)):
        v=y[q:q+n];d=[db(v[j:j+4800]) for j in range(0,n,4800)];s_=max(d)-min(d)
        if -75<np.mean(d)<-38 and (B is None or s_<B[0]): B=(s_,x[0],q,v)
if os.environ.get('FONDO'):
    c_,q_=os.environ['FONDO'].split(':');v=np.frombuffer(s.run(['ffmpeg','-v','error','-ss',q_,'-t','1.6','-i',f'{N}/clips/{c_}.mp4','-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,'f4').reshape(-1,2);B=(0,c_,int(float(q_)*SR),v)
if B:
    f=B[3]*10**((-50-db(B[3]))/20);n=len(f);c=n//2;g=np.sin(np.linspace(0,np.pi/2,c))[:,None];w_=np.concatenate([g,g[::-1]])[:n]
    f=f[:len(w_)];h=np.zeros_like(z)
    for j,q in enumerate(range(-c,len(z),c)):
        k=(f if j%2 else f[::-1])*w_;u=max(0,-q);e=min(len(k),len(z)-q)
        if e>u: h[q+u:q+e]+=k[u:e]
    z=z+h;print('fondo de',B[1],'%.1f s, variación %.1f dB'%(B[2]/SR,B[0]))
w=wave.open(O+'.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.tanh(z*.9)/.9*.9*32767).clip(-32767,32767).astype('<i2').tobytes());w.close()
s.run(['ffmpeg','-y','-v','error','-i',V,'-i',O+'.wav','-map','0:v','-map','1:a','-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=11','-ar','48000','-c:a','aac','-b:a','192k','-shortest',O],check=True);os.remove(O+'.wav')
