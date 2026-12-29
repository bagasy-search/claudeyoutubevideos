# Arma UNA escena corta de muestra con cortes escritos a mano (la novela entera va al farm: montaje.md).
# Uso: python -X utf8 armar_escena.py <novela> <cortes.txt> <salida.mp4>
# Cada renglón, una toma:   voz 02_11 0.1 6.2 | 02_11            (la imagen es la misma toma)
#                           voz 02_12 6.3 9.9 | 02_11 3.0        (la voz sigue sobre la cara de otro, desde el segundo 3.0)
#                           voz 02_12 6.3 9.9 | 02_12 +0.30      (la imagen se corre lo que marcó labios.py)
#                           voz 06_03 0.6 4.9 | 06_03 izq88      (deja el 88 % izquierdo del cuadro: saca a alguien que se asoma por el borde; der88 = el derecho; nunca menos de 85)
#                           mudo 12_05 0.5 2.5 | =x12_mesa    (foto quieta con acercamiento lento, foto_x12_mesa.jpg; el sonido sale del clip)
# «techo» = el recorte izq/der toma desde arriba de todo
# «arriba» al final del renglón: en tomas casi cuadradas deja el borde de arriba (cascos)
# Cuida solo: no corta una palabra (busca la pausa más cercana después del corte, hasta 0,5 s) y cuenta en cuadros enteros, así el sonido no se corre.
import sys,subprocess as s,numpy as np
D,LST,OUT=sys.argv[1].rstrip('/\\'),sys.argv[2],sys.argv[3];A=[];f='';vs=as_='';k=0;tot=0
_d={}
def DU(c):
    if c not in _d: _d[c]=min(float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',f'{D}/clips/{c}.mp4'],capture_output=True,text=True).stdout.split()[0]) for t in 'va')
    return _d[c]
def pausa(p,h,e):
    x=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4');n=len(x)//160
    v=np.sqrt((x[:n*160].reshape(n,160)**2).mean(1))+1e-6;piso=np.percentile(v,15);alto=np.percentile(v,92);u=piso+.12*(alto-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,n-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    print(f'  ⚠ {p[-9:]} {e:.2f}: no hay pausa cerca, escuchar ese final');return e
_f=[x.split('#')[0].split() for x in open(LST,encoding='utf8')];_f=[x for x in _f if len(x)>4 and x[0]=='voz']
SIG={(x[1],float(x[3])) for x,y in zip(_f,_f[1:]) if x[1]==y[1] and float(x[3])==float(y[2])}   # la misma voz sigue en el renglón de abajo: ni pausa ni fundido en esa unión
for r in open(LST,encoding='utf8'):
    r=r.split('#')[0].strip()
    if not r: continue
    a,b=r.split('|');T,cv,h,e=a.split();L_='loudnorm=I=-18:TP=-2,aresample=48000' if T=='voz' else 'loudnorm=I=-33:TP=-8,aresample=48000';b=b.split();rc=next((t for t in b if t[:3] in('izq','der')),'');b=[t for t in b if t!=rc];ya='0' if 'arriba' in b else '0.12';b=[t for t in b if t!='arriba'];z=int(rc[3:])/100 if rc else 1;luz=next((t for t in b if t[:3]=='luz'),'');b=[t for t in b if t!=luz];LZ=',eq=gamma=%.2f:saturation=1.04'%(int(luz[3:])/100) if luz else '';lado='iw-ow' if rc[:3]=='der' else '0';h,e=float(h),float(e);pa=f'{D}/clips/{cv}.mp4';s0,s1=(cv,h) in SIG,(cv,e) in SIG;e=min(pausa(pa,h,e) if T=='voz' and not s1 else e,DU(cv)-.04)
    te='0' if 'techo' in b else '0.3';b=[t for t in b if t!='techo'];N=max(round((e-h)*24),1);d=N/24;ci=b[0];Q=ci[0]=='=';x=h if len(b)==1 else h+float(b[1]) if b[1][0] in '+-' else float(b[1]);x=min(max(x,0),(DU(ci) if ci[0]!='=' else 99)-d)
    ZO=f",scale=5120:-2:in_range=full:out_range=limited,format=yuv420p,zoompan=z='1+0.05*on/{N}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.4':d=1:s=1280x720:fps=24" if Q else ''
    A+=['-ss',f'{h:.3f}','-t',f'{d+.1:.3f}','-i',pa,*(['-loop','1','-framerate','24','-t',f'{d+.2:.3f}','-i',f'{D}/foto_{ci[1:]}.jpg'] if Q else ['-ss',f'{x:.3f}','-t',f'{d+.2:.3f}','-i',f'{D}/clips/{ci}.mp4'])]
    f+=f'[{k}:a]{L_},asetpts=N/SR/TB,apad,atrim=end_sample={N*2000},asetpts=N/SR/TB,afade=t=in:d={.001 if s0 else .03 if T=="voz" else .18},afade=t=out:st={d-(.001 if s1 else .06 if T=="voz" else .18):.3f}:d={.001 if s1 else .06 if T=="voz" else .18}[a{k}];'
    f+=f'[{k+1}:v]crop=iw*{z}:ih*{z}:{lado}:(ih-oh)*{te},scale=1280:720:force_original_aspect_ratio=increase:flags=lanczos:out_color_matrix=bt709,crop=1280:720:(iw-ow)/2:(ih-oh)*{ya}{LZ}{ZO},fps=24,setsar=1,format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709,tpad=stop_mode=clone:stop=6,trim=end_frame={N},setpts=PTS-STARTPTS[v{k}];'
    as_+=f'[a{k}]';vs+=f'[v{k}]';print(f'{tot:6.2f}  {cv} {h:.2f}-{h+d:.2f}  imagen {ci} {x:.2f}');tot+=d;k+=2
m=k//2;import os,re as _r
n=_r.search(r'(\d\d)\.txt',LST)[1];cama=f'{D}/cama_{n}.wav';hay=os.path.exists(cama)
f+=f'{vs}concat=n={m}:v=1[v];{as_}concat=n={m}:v=0:a=1[mz]'+(f';[{k}:a]aresample=48000,loudnorm=I=-37:TP=-9,aresample=48000,atrim=0:{tot:.4f},asetpts=N/SR/TB[cama];[mz][cama]amix=inputs=2:duration=first:normalize=0[a]' if hay else ';[mz]anull[a]')
s.run(['ffmpeg','-y','-v','error',*A,*(['-stream_loop','-1','-i',cama] if hay else []),'-filter_complex',f,'-map','[v]','-map','[a]','-c:v','libx264','-preset','medium','-crf','18','-g','48','-keyint_min','24','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart',OUT],check=True)
L=[float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',OUT],capture_output=True,text=True).stdout) for t in 'va']
print(f'{tot:.2f} s · {OUT} · imagen {L[0]:.2f} sonido {L[1]:.2f}',"⛔ NO COINCIDEN: la voz se corre" if abs(L[0]-L[1])>.06 else 'bien')
