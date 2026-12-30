# armar_escena.py, pero toma por toma: usa poca memoria
# Arma UNA escena corta de muestra con cortes escritos a mano (la novela entera va al farm: montaje.md).
# Uso: python -X utf8 armar_escena.py <novela> <cortes.txt> <salida.mp4>
# Cada renglón, una toma:   voz 02_11 0.1 6.2 | 02_11            (la imagen es la misma toma)
#                           voz 02_12 6.3 9.9 | 02_11 3.0        (la voz sigue sobre la cara de otro, desde el segundo 3.0)
#                           voz 02_12 6.3 9.9 | 02_12 +0.30      (la imagen se corre lo que marcó labios.py)
#                           voz 06_03 0.6 4.9 | 06_03 izq88      (deja el 88 % izquierdo del cuadro: saca a alguien que se asoma por el borde; der88 = el derecho; nunca menos de 85)
# Cuida solo: no corta una palabra (busca la pausa más cercana después del corte, hasta 0,5 s) y cuenta en cuadros enteros, así el sonido no se corre.
import sys,subprocess as s,numpy as np
D,LST,OUT=sys.argv[1].rstrip('/\\'),sys.argv[2],sys.argv[3];A=[];f='';vs=as_='';k=0;tot=0
def pausa(p,h,e):
    x=np.frombuffer(s.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4');n=len(x)//160
    v=np.sqrt((x[:n*160].reshape(n,160)**2).mean(1))+1e-6;piso=np.percentile(v,15);alto=np.percentile(v,92);u=piso+.12*(alto-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,n-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    print(f'  ⚠ {p[-9:]} {e:.2f}: no hay pausa cerca, escuchar ese final');return e
_g={}
# «manos»: apaga el brillo raro entre las manos (centro 850,470). § = ; para no romper el corte por ;
MANOS=",split[ma][mb]§[mb]curves=r='0/0 0.45/0.45 0.75/0.6 1/0.66':g='0/0 0.35/0.34 0.6/0.42 1/0.5':b='0/0 0.3/0.28 1/0.42',format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*clip(1.6-hypot((X-850)/200,(Y-470)/115)*1.15,0,1)'[mc]§[ma][mc]overlay=format=auto,format=yuv420p"
def gan(p,h,d,largo):
    # volumen parejo y fijo (sin loudnorm: en tomas cortas dejaba el sonido más corto que la imagen). Clips de 30 s: una sola ganancia para todo el clip
    import re
    k=(p,0 if largo else h,0 if largo else d)
    if k not in _g:
        o=s.run(['ffmpeg','-hide_banner','-nostats','-ss',str(k[1]),*(['-t',str(k[2])] if k[2] else []),'-i',p,'-vn','-af','ebur128','-f','null','-'],capture_output=True,text=True,errors='replace').stderr
        m=re.findall(r'I:\s+(-?[\d.]+) LUFS',o);i=float(m[-1]) if m else -70
        _g[k]=max(-12,min(-18-i,12)) if i>-45 else 0
    return _g[k]
def dur(p): return float(s.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
for r in open(LST,encoding='utf8'):
    r=r.split('#')[0].strip()
    if not r: continue
    a,b=r.split('|');_,cv,h,e=a.split();b=b.split();man='manos' in b;b=[t for t in b if t!='manos'];rc=next((t for t in b if t[:3] in('izq','der')),'');b=[t for t in b if t!=rc];z=int(rc[3:])/100 if rc else 1;lado='iw-ow' if rc[:3]=='der' else '0';h,e=float(h),float(e);pa=f'{D}/clips/{cv}.mp4';e=min(e if cv[3]=='9' else pausa(pa,h,e),dur(pa)-.04)
    N=max(round((e-h)*24),1);d=N/24;ci=b[0];x=h if len(b)==1 else h+float(b[1]) if b[1][0] in '+-' else float(b[1]);x=min(max(x,0),max(dur(f'{D}/clips/{ci}.mp4')-d,0))
    A+=['-ss',f'{h:.3f}','-t',f'{d+.1:.3f}','-i',pa,'-ss',f'{x:.3f}','-t',f'{d+.2:.3f}','-i',f'{D}/clips/{ci}.mp4']
    f+=f'[{k}:a]volume={gan(pa,h,d,cv[3]=="9"):.2f}dB,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,alimiter=limit=0.8:level=false,asetpts=N/SR/TB,apad,atrim=end_sample={N*2000},asetpts=N/SR/TB,afade=t=in:d=0.02,afade=t=out:st={d-.04:.3f}:d=0.04[a{k}];'
    f+=f'[{k+1}:v]crop=iw*{z}:ih*{z}:{lado}:(ih-oh)*0.3,scale=1280:720,fps=24,setsar=1,format=yuv420p{MANOS*man},tpad=stop_mode=clone:stop=6,trim=end_frame={N},setpts=PTS-STARTPTS[v{k}];'
    as_+=f'[a{k}]';vs+=f'[v{k}]';print(f'{tot:6.2f}  {cv} {h:.2f}-{h+d:.2f}  imagen {ci} {x:.2f}');tot+=d;k+=2
import os,tempfile,time
tmp=tempfile.mkdtemp();LL=[]
for i,x in enumerate(f.strip(';').split(';')): LL.append(x)
for j in range(0,k,2):
    i=A[j//2*12:(j//2+1)*12];p=f'{tmp}/{j:03d}.mkv'
    g=LL[j]+';'+LL[j+1].replace('§',';');g=g.replace(f'[{j}:a]','[0:a]').replace(f'[{j+1}:v]','[1:v]').replace(f'[a{j}]','[a]').replace(f'[v{j}]','[v]')
    for v in range(6):
        try: s.run(['ffmpeg','-y','-v','error','-threads','1',*i,'-filter_complex',g,'-map','[v]','-map','[a]','-threads','2','-c:v','libx264','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g','48','-x264-params','rc-lookahead=10','-preset','veryfast','-crf','19','-c:a','pcm_s16le',p],check=True); break
        except s.CalledProcessError:
            if v==5: raise
            time.sleep(20)
open(tmp+'/l.txt','w').write(''.join(f"file '{tmp}/{j:03d}.mkv'\n".replace('\\','/') for j in range(0,k,2)))
s.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',tmp+'/l.txt','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',OUT],check=True)
L=[float(s.run(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',OUT],capture_output=True,text=True).stdout) for t in 'va']
print(f'{tot:.2f} s · {OUT} · imagen {L[0]:.2f} sonido {L[1]:.2f}',"⛔ NO COINCIDEN: la voz se corre" if abs(L[0]-L[1])>.06 else 'bien')
