# escena.py <carpeta con clips/> <cortes.txt> <salida.mp4>: arma UNA escena (sirve en la PC para una muestra y en el farm para la novela).
#  voz  02_11 0.1 6.2 | 02_11 [seg o +corr] [izq88|der80|rec=x,y,z] [frio] [luz110] [vol-4]   toma con frase: nivel parejo de voz, no corta palabras
#  mudo 02_03 1.0 4.0 | 02_03 ...      toma sin frase: su sonido queda bajo (-34 dB) salvo vol+N
#  cama 01_10 1.0 7.0 | 36.7 46 -20    sonido de fondo seguido (sin costura) debajo de todo entre dos segundos de la escena, nivel en dB
#  negro 1.8 Nueve días antes          pantalla negra, con letra si hace falta
import sys,json,subprocess as s,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from puentes import puentes
D,LST,OUT=sys.argv[1].rstrip('/\\'),sys.argv[2],sys.argv[3];SR=48000;C={}
def au(p):
    if p not in C: C[p]=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-vn','-f','f32le','-ar','48000','-ac','2','-'],capture_output=True,check=True).stdout,np.float32).reshape(-1,2)
    return C[p]
db=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-6)
def marcos(x,n=960): m=x.mean(1);k=len(m)//n;return np.sqrt((m[:k*n].reshape(k,n)**2).mean(1))+1e-6
def pausa(p,e):
    v=marcos(au(p));piso=np.percentile(v,15);alto=np.percentile(v,92);u=piso+.12*(alto-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,len(v)-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    print(f'  ⚠ {p[-9:]} {e:.2f}: no hay pausa cerca, escuchar ese final');return e
def letra(r):
    x=' '.join(r.split()[2:]);F='C\\:/Windows/Fonts/georgia.ttf' if os.name=='nt' else '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'
    return f",drawtext=fontfile='{F}':text='{x}':fontcolor=white:fontsize=54:x=(w-tw)/2:y=(h-th)/2:alpha='min(1,t*2.5)'" if x else ''
TR=[];A=[];f='';vs='';k=0;tot=0;S=[];camas=[];U=[]
for r in open(LST,encoding='utf8'):
    r=r.split('#')[0].strip()
    if not r: continue
    if r.startswith('negro'):
        N=round(float(r.split()[1])*24);f+=f'color=black:s=1280x720:r=24,format=yuv420p,setsar=1,trim=end_frame={N},setpts=PTS-STARTPTS{letra(r)}[v{k}];';vs+=f'[v{k}]';A+=['-f','lavfi','-t','0.1','-i','anullsrc'];S.append(np.zeros((N*2000,2),np.float32));tot+=N/24;k+=1;U.append(tot);continue
    a,b=r.split('|')
    if a.startswith('cama'): _,c,h,e=a.split();camas.append((c,float(h),float(e),*[float(t) for t in b.split()]));continue
    q,cv,h,e=a.split();h,e=float(h),float(e);b=b.split();ci=b[0];x=h;fl='';vol=0;crop='null'
    for t in b[1:]:
        if t[:3] in('izq','der'): z=int(t[3:])/100;crop=f"crop=iw*{z}:ih*{z}:{'iw-ow' if t[:3]=='der' else '0'}:(ih-oh)*0.3"
        elif t[:4]=='rec=': X,Y,Z=t[4:].split(',');crop=f'crop=iw*{Z}:ih*{Z}:iw*{X}:ih*{Y}'
        elif t=='frio': fl+=',colorbalance=rm=-.05:bm=.05:rh=-.03:bh=.03,eq=saturation=.93'
        elif t=='clara': fl+=",curves=all='0/0.04 0.12/0.24 0.35/0.52 0.65/0.78 1/1',eq=saturation=1.04"
        elif t[:3]=='sat': fl+=f',eq=saturation={int(t[3:])/100}'
        elif t[:3]=='luz': fl+=f',eq=gamma={int(t[3:])/100}'
        elif t[:3]=='vol': vol=float(t[3:])
        else: x=h+float(t) if t[0] in '+-' else float(t)
    pa=f'{D}/clips/{cv}.mp4';la=len(au(pa))/SR;li=la if ci==cv else (len(au(f'{D}/clips/{ci}.mp4'))/SR);e=min(pausa(pa,e) if q=='voz' else e,la-.04);N=max(round((e-h)*24),1);d=N/24;x=min(max(x,0),max(li-d,0))
    y=au(pa)[int(h*SR):int(h*SR)+N*2000].copy();y=np.pad(y,((0,N*2000-len(y)),(0,0)))
    v=marcos(y)
    g=(-19-20*np.log10(np.sqrt((v[v>=np.percentile(v,60)]**2).mean()))) if q=='voz' else (-34-db(y))
    y*=10**((np.clip(g,-24,18)+vol)/20);n=960;r_=np.linspace(0,1,n)[:,None];y[:n]*=r_;y[-n:]*=r_[::-1];S.append(y)
    TR.append((x,d,N,ci,crop,fl))
    f+=f'[{k}:v]{crop},scale=1280:720:flags=lanczos,fps=24,setsar=1,format=yuv420p{fl},format=yuv420p,tpad=stop_mode=clone:stop=6,trim=end_frame={N},setpts=PTS-STARTPTS[v{k}];';vs+=f'[v{k}]'
    print(f'{tot:6.2f}  {q} {cv} {h:.2f}-{h+d:.2f}  imagen {ci} {x:.2f}  {g+vol:+.0f} dB');tot+=d;k+=1;U.append(tot)
Y=np.concatenate(S);Y,hc,_=puentes(Y,[],U[:-1]);Y=Y.copy()
for c,h,e,t0,t1,nv in camas:
    z=au(f'{D}/clips/{c}.mp4')[int(h*SR):int(e*SR)].copy();z*=10**((nv-db(z))/20);w=int(min(1.2*SR,len(z)//3));g=np.sqrt(np.linspace(0,1,w))[:,None];o=z.copy();t1=min(t1,tot);L=int((t1-t0)*SR)
    while len(o)<L: o=np.concatenate([o[:-w],o[-w:]*g[::-1]+z[:w]*g,z[w:]])
    o=o[:L];w=int(min(1.5*SR,L//3));g=np.linspace(0,1,w)[:,None];o[:w]*=g;o[-w:]*=g[::-1];i=int(t0*SR);Y[i:i+L]+=o[:len(Y)-i]
Y=np.clip(Y,-.97,.97).astype(np.float32);tmp=OUT+'.wav'
s.run(['ffmpeg','-v','error','-y','-f','f32le','-ar','48000','-ac','2','-i','-','-c:a','pcm_f32le',tmp],input=Y.tobytes(),check=True)
m=s.run(['ffmpeg','-hide_banner','-i',tmp,'-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr;m=json.loads(m[m.rindex('{'):m.rindex('}')+1]);gan=-16-float(m['input_i'])
import time,glob
def firme(c):
    for q in range(12):
        try: return s.run(c,check=True)
        except (s.CalledProcessError,OSError,MemoryError): print('  sin memoria, espero',flush=True);time.sleep(15)
    raise SystemExit('no hay memoria')
T=os.path.dirname(os.path.abspath(__file__))+'/seg';os.makedirs(T,exist_ok=True);lst=''
for q in glob.glob(T+'/*'): os.remove(q)
for n,(x,d,N,ci,crop,fl) in enumerate(TR):
    firme(['ffmpeg','-y','-v','error','-threads','1','-ss',f'{x:.3f}','-t',f'{d+.2:.3f}','-i',f'{D}/clips/{ci}.mp4','-an','-vf',f'{crop},scale=1280:720:flags=lanczos,fps=24,setsar=1,format=yuv420p{fl},format=yuv420p,tpad=stop_mode=clone:stop=6,trim=end_frame={N},setpts=PTS-STARTPTS','-threads','1','-c:v','libx264','-preset','veryfast','-crf','18','-g','48','-keyint_min','24','-video_track_timescale','12288',f'{T}/{n:03d}.mp4']);lst+=f"file '{T}/{n:03d}.mp4'\n"
open(T+'/l.txt','w').write(lst)
firme(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',T+'/l.txt','-i',tmp,'-map','0:v','-map','1:a','-c:v','copy','-af',f'volume={gan:.2f}dB,alimiter=limit=0.84:level=false,aresample=48000','-c:a','aac','-b:a','192k','-movflags','+faststart',OUT]);os.remove(tmp)
L=[float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',OUT],capture_output=True,text=True).stdout.split()[0]) for t in 'va']
print(f'{tot:.2f} s · puentes {hc} · imagen {L[0]:.2f} sonido {L[1]:.2f}','⛔ NO COINCIDEN' if abs(L[0]-L[1])>.06 else 'bien')
