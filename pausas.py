# En el farm: acorta las pausas largas de los clips de Muse 2 SOLO donde hay cambio de plano. Los renglones con #fijo no se tocan.  python3 pausas.py <NN>
import sys,re,subprocess as s
M=.6;T=0;f=f'cortes_{sys.argv[1]}.txt';o=[]
def ff(p,*a): return s.run(['ffmpeg','-hide_banner','-i',p,*a,'-f','null','-'],capture_output=True,text=True,errors='replace').stderr
def medir(p):
    c=[float(x) for x in re.findall(r'pts_time:([\d.]+)',ff(p,'-vf',"select='gt(scene,0.12)',showinfo",'-an'))]
    v=float(re.search(r'mean_volume: ([-\d.]+)',ff(p,'-vn','-af','volumedetect'))[1])
    e=ff(p,'-vn','-af',f'highpass=f=150,lowpass=f=5000,silencedetect=n={v-9:.1f}dB:d=0.9')
    a=[float(x) for x in re.findall(r'silence_start: ([-\d.]+)',e)];b=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',e)]+[30.0]
    return c,list(zip(a,b))
for r in open(f,encoding='utf8'):
    m=re.match(r'voz (\S+) ([\d.]+) ([\d.]+) \| (\S+)\s*$',r)
    if not m or m[1]!=m[4]: o.append(r.rstrip());continue
    i,h,e=m[1],float(m[2]),float(m[3]);c,S=medir(f'clips/{i}.mp4');D=float(s.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'clips/{i}.mp4'],capture_output=True,text=True).stdout);e=min(e,D)
    for a,b in S:   # silencio de punta: quedan 1,0 s antes de la primera voz y 1,8 s despues de la ultima
        if a<=.1 and b>1.2 and h==0: h=b-1.0;print(f'{i} empieza en {h:.2f}')
        if b>=D-.15 and a+2.2<e and a>3: e=a+1.8;print(f'{i} termina en {e:.2f} de {D:.2f}')
    tr=[];x=h
    for a,b in S:
        k=[z for z in c if a+.2<z<b-.1 and x<z<e]
        if len(k)!=1: continue
        z=k[0];f1=min(z-.05,a+M);f2=max(z+.03,b-M*.8)
        if (z-f1)+(f2-z)<.5 or f1<x+.8 or f2>e-.8: continue
        tr.append((x,f1));x=f2;T+=f2-f1;print(f'{i} saco {f1:.2f}-{f2:.2f}')
    tr.append((x,e));o+=[f'voz {i} {p:.2f} {q:.2f} | {i}' for p,q in tr]
open(f,'w',encoding='utf8').write('\n'.join(o)+'\n');print(f'saqué {T:.1f} s')
