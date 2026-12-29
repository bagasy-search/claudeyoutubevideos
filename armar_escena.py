# Arma UNA escena corta de muestra con cortes escritos a mano (la novela entera va al farm: montaje.md).
# Uso: python -X utf8 armar_escena.py <novela> <cortes.txt> <salida.mp4>
# Cada renglón, una toma:   voz 02_11 0.1 6.2 | 02_11            (la imagen es la misma toma)
#                           voz 02_12 6.3 9.9 | 02_11 3.0        (la voz sigue sobre la cara de otro, desde el segundo 3.0)
#                           voz 02_12 6.3 9.9 | 02_12 +0.30      (la imagen se corre lo que marcó labios.py)
#                           voz 06_03 0.6 4.9 | 06_03 izq88      (deja el 88 % izquierdo del cuadro: saca a alguien que se asoma por el borde; der88 = el derecho; nunca menos de 85)
# Cuida solo: no corta una palabra (busca la pausa más cercana después del corte, hasta 0,5 s) y cuenta en cuadros enteros, así el sonido no se corre.
#   `| 01_05 bajo` = toma muda: su ambiente va bajito (-32), no inflado a volumen de voz
#   fondo 01_05 5.5 9.5 -36  = ese pedazo sin voz, repetido suave por debajo de TODA la escena (que el lugar no se apague entre tomas)
import sys,subprocess as s,numpy as np,json
FO=None;CT=[];D,LST,OUT=sys.argv[1].rstrip('/\\'),sys.argv[2],sys.argv[3];A=[];f='';vs=as_='';k=0;tot=0;nv=na=0
def LAR(p): return float(s.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
def pausa(p,h,e):
    x=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4');n=len(x)//160
    v=np.sqrt((x[:n*160].reshape(n,160)**2).mean(1))+1e-6;piso=np.percentile(v,15);alto=np.percentile(v,92);u=piso+.12*(alto-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,n-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    print(f'  ⚠ {p[-9:]} {e:.2f}: no hay pausa cerca, escuchar ese final');return e
for r in open(LST,encoding='utf8'):
    r=r.split('#')[0].strip()
    if not r: continue
    if r.startswith('fondo'): FO=r.split()[1:];continue
    a,b=r.split('|');_,cv,h,e=a.split();b=b.split();LU=-32 if 'bajo' in b else -18;lg=next((q.split(':') for q in b if q.startswith('luego:')),None);b=[q for q in b if not q.startswith('luego:')];fj='fijo' in b;b=[t for t in b if t not in('bajo','fijo')];zz=next((t for t in b if t.startswith('rec:')),'');b=[t for t in b if t!=zz];rc=next((t for t in b if t[:3] in('izq','der')),'');b=[t for t in b if t!=rc];z=int(rc[3:])/100 if rc else 1;lado='iw-ow' if rc[:3]=='der' else '0';h,e=float(h),float(e);pa=f'{D}/clips/{cv}.mp4';e=min(e if fj else pausa(pa,h,e),LAR(pa)-.04)   # fijo = corta justo ahí, sin buscar pausa (cuando la misma toma sigue en el renglón de abajo)
    N=max(round((e-h)*24),1);d=N/24;ci=b[0];x=h if len(b)==1 else h+float(b[1]) if b[1][0] in '+-' else float(b[1]);x=min(max(x,0),LAR(f'{D}/clips/{ci}.mp4')-d)
    cr=f'crop=iw*{z}:ih*{z}:{lado}:(ih-oh)*0.3'
    if zz: q=zz[4:].split(',');cr=f'crop=iw*{q[2]}:ih*{q[2]}:iw*{q[0]}:ih*{q[1]}'   # rec:x,y,tamaño = acercar a un pedazo del cuadro
    A+=['-ss',f'{h:.3f}','-t',f'{d+.1:.3f}','-i',pa]
    f+=f'[{k}:a]loudnorm=I={LU}:TP=-2,aresample=48000,asetpts=N/SR/TB,apad,atrim=end_sample={N*2000},asetpts=N/SR/TB,afade=t=in:d=0.02,afade=t=out:st={d-.04:.3f}:d=0.04[a{k}];'
    PZ=[(ci,x,N,cr)];k0=k;k+=1   # luego:SEG:TOMA:INI[:x,y,t] = desde ese segundo la imagen pasa a otra toma y la voz sigue de corrido
    if lg:
        n1=round(float(lg[1])*24);c2=cr
        if len(lg)>4: q=lg[4].split(',');c2=f'crop=iw*{q[2]}:ih*{q[2]}:iw*{q[0]}:ih*{q[1]}'
        else: c2='null'
        PZ=[(ci,x,n1,cr),(lg[2],float(lg[3]),N-n1,c2)]
    for cj,xj,nj,rj in PZ:
        A+=['-ss',f'{xj:.3f}','-t',f'{nj/24+.2:.3f}','-i',f'{D}/clips/{cj}.mp4']
        f+=f'[{k}:v]{rj},scale=1280:720:flags=lanczos,fps=24,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=6,trim=end_frame={nj},setpts=PTS-STARTPTS[v{k}];'
        vs+=f'[v{k}]';nv+=1;k+=1
    as_+=f'[a{k0}]';na+=1;print(f'{tot:6.2f}  {cv} {h:.2f}-{h+d:.2f}  imagen {ci} {x:.2f}');CT.append(round(tot,3));tot+=d
f+=f'{vs}concat=n={nv}:v=1[v];{as_}concat=n={na}:v=0:a=1,afade=t=out:st={tot-.7:.3f}:d=0.7[a0]'
if FO:
    c,h,e,db=FO;x=np.frombuffer(s.run(['ffmpeg','-v','error','-ss',h,'-t',str(float(e)-float(h)),'-i',f'{D}/clips/{c}.mp4','-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout,'f4').copy()
    q=24000;w=np.sin(np.linspace(0,np.pi/2,q));B=x[:-q].copy();B[:q]=x[:q]*w+x[-q:]*w[::-1];T=int(tot*48000)+9600;y=np.tile(B,T//len(B)+1)[:T];y*=10**(float(db)/20)/(np.sqrt((y**2).mean())+1e-9);y[:4800]*=np.linspace(0,1,4800)
    y.astype('f4').tofile('fondo.raw');A+=['-f','f32le','-ar','48000','-ac','1','-i','fondo.raw'];f+=f';[a0]aformat=channel_layouts=stereo[a1];[{k}:a]aformat=channel_layouts=stereo[fo];[a1][fo]amix=inputs=2:duration=first:normalize=0,afade=t=out:st={tot-.7:.3f}:d=0.7[a]'
else: f+=';[a0]anull[a]'
s.run(['ffmpeg','-y','-v','error',*A,'-filter_complex',f,'-map','[v]','-map','[a]','-threads','6','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-b:a','160k','-movflags','+faststart',OUT],check=True)
L=[float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',OUT],capture_output=True,text=True).stdout) for t in 'va']
json.dump(CT,open(OUT[:-4]+'.json','w'))
print(f'{tot:.2f} s · {OUT} · imagen {L[0]:.2f} sonido {L[1]:.2f}',"⛔ NO COINCIDEN: la voz se corre" if abs(L[0]-L[1])>.06 else 'bien')
