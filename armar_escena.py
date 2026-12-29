# Arma UNA escena corta de muestra con cortes escritos a mano (la novela entera va al farm: montaje.md).
# Uso: python -X utf8 armar_escena.py <novela> <cortes.txt> <salida.mp4>
# Cada renglón, una toma:   voz 02_11 0.1 6.2 | 02_11            (la imagen es la misma toma)
#                           voz 02_12 6.3 9.9 | 02_11 3.0        (la voz sigue sobre la cara de otro, desde el segundo 3.0)
#                           voz 02_12 6.3 9.9 | 02_12 +0.30      (la imagen se corre lo que marcó labios.py)
#                           voz 06_03 0.6 4.9 | 06_03 izq88      (deja el 88 % izquierdo del cuadro: saca a alguien que se asoma por el borde; der88 = el derecho; nunca menos de 85)
# Cuida solo: no corta una palabra (busca la pausa más cercana después del corte, hasta 0,5 s) y cuenta en cuadros enteros, así el sonido no se corre.
import sys,subprocess as s,numpy as np
D,LST,OUT=sys.argv[1].rstrip('/\\'),sys.argv[2],sys.argv[3];A=[];f='';vs=as_='';k=0;tot=0
_du={}
def DU(c):   # largo real del clip (10 s de Meta, 30 s de Muse 2)
    if c not in _du: _du[c]=float(s.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'{D}/clips/{c}.mp4'],capture_output=True,text=True).stdout)
    return _du[c]
def pausa(p,h,e):
    x=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4');n=len(x)//160
    v=np.sqrt((x[:n*160].reshape(n,160)**2).mean(1))+1e-6;piso=np.percentile(v,15);alto=np.percentile(v,92);u=piso+.12*(alto-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,n-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    print(f'  ⚠ {p[-9:]} {e:.2f}: no hay pausa cerca, escuchar ese final');return e
def nivel(p,h,d):   # un tramo sin voz no se nivela como voz: se sube solo lo mismo que el clip entero
    x=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4')
    def q(y): n=len(y)//800; return 20*np.log10(np.percentile(np.sqrt((y[:n*800].reshape(n,800)**2).mean(1)),92)+1e-6) if n else -99
    T,c=q(x),q(x[int(h*8000):int((h+d)*8000)])
    return 'loudnorm=I=-18:TP=-2' if c>T-14 else f'volume={min(max(-16-T,-12),12):.1f}dB'
for r in open(LST,encoding='utf8'):
    r=r.split('#')[0].strip()
    if not r: continue
    a,b=r.split('|');_,cv,h,e=a.split();b=b.split();rc=next((t for t in b if t[:3] in('izq','der','sup')),'');b=[t for t in b if t!=rc];z=int(rc[3:])/100 if rc else 1;alto='0' if rc[:3]=='sup' else '(ih-oh)*0.3';lado='iw-ow' if rc[:3]=='der' else '0';h,e=float(h),float(e);pa=f'{D}/clips/{cv}.mp4';e=min(pausa(pa,h,e),DU(cv)-.04)
    N=max(round((e-h)*24),1);d=N/24;ci=b[0];x=h if len(b)==1 else h+float(b[1]) if b[1][0] in '+-' else float(b[1]);x=min(max(x,0),DU(ci)-d)
    A+=['-ss',f'{h:.3f}','-t',f'{d+.1:.3f}','-i',pa,'-ss',f'{x:.3f}','-t',f'{d+.2:.3f}','-i',f'{D}/clips/{ci}.mp4']
    f+=f'[{k}:a]{nivel(pa,h,d)},aresample=48000,asetpts=N/SR/TB,apad,atrim=end_sample={N*2000},asetpts=N/SR/TB,afade=t=in:d=0.02,afade=t=out:st={d-.04:.3f}:d=0.04[a{k}];'
    f+=f'[{k+1}:v]crop=iw*{z}:ih*{z}:{lado}:{alto},scale=1280:720,fps=24,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=6,trim=end_frame={N},setpts=PTS-STARTPTS[v{k}];'
    as_+=f'[a{k}]';vs+=f'[v{k}]';print(f'{tot:6.2f}  {cv} {h:.2f}-{h+d:.2f}  imagen {ci} {x:.2f}');tot+=d;k+=2
m=k//2;f+=f'{vs}concat=n={m}:v=1[v];{as_}concat=n={m}:v=0:a=1[a]'
s.run(['ffmpeg','-y','-v','error',*A,'-filter_complex',f,'-map','[v]','-map','[a]','-threads','6','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-b:a','160k','-movflags','+faststart',OUT],check=True)
L=[float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',OUT],capture_output=True,text=True).stdout) for t in 'va']
print(f'{tot:.2f} s · {OUT} · imagen {L[0]:.2f} sonido {L[1]:.2f}',"⛔ NO COINCIDEN: la voz se corre" if abs(L[0]-L[1])>.06 else 'bien')
