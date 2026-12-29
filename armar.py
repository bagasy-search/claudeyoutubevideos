# En el farm. armado.txt: <archivo> <ini> <fin|-> [recorte=x,y,ancho(0-1)] [luz=1.05] [rojo=0.93] [vol=-2] [amb=desde,a,b] [tapa=ini,fin] [seco]
# ver=ini,fin,x,y,ancho[;ini,fin,x,y,ancho]: en ese tramo (segundos del clip) acerca la imagen a ese recuadro; el sonido sigue igual.
# borra=ini,fin,x,y,ancho,alto[;...]: borra un objeto chico (fracciones 0-1) en ese tramo.
# amb: desde ese segundo (del clip) el sonido pasa a ser su propio ambiente del tramo a-b.  Une con 0,3 s de sonido cruzado, 1920x1080 a 24, -16 LUFS. Sin musica.
import subprocess as sp,json,re,os,numpy as np
SR=48000;X=int(.3*SR);P=json.load(open('params.json'));A=[];V=[];M=[];t=0
def r(*a): sp.run(a,check=True)
import glob
FT=(sorted(glob.glob('/usr/share/fonts/**/*Serif-Bold.ttf',recursive=True))+sorted(glob.glob('/usr/share/fonts/**/*Bold.ttf',recursive=True))+['no_hay_letra.ttf'])[0]
def dur(f): return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]))
L=[l.split('#')[0].split() for l in open('armado.txt',encoding='utf8')];L=[l for l in L if l]
for k,l in enumerate(L):
    f,a,b,*o=l;o=dict((x.split('=')+['1'])[:2] for x in o);s=f'clips/{f}.mp4';D=dur(s);a=max(float(a),1/24+.001);b=D if b=='-' else min(D,float(b));n=round((b-a)*24)
    if 'ver' in o:   # se rehace SOLO la imagen de esos tramos
        fc='';pr='0:v'
        for q,z in enumerate(o['ver'].split(';')):
            i1,i2,x,y,w1=map(float,z.split(','));fc+=f"[0:v]crop=iw*{w1}:ih*{w1}:iw*{x}:ih*{y},scale=1920:1080:flags=lanczos[c{q}];"+(f"[0:v]scale=1920:1080:flags=lanczos[b0];" if q==0 else '')+f"[b{q}][c{q}]overlay=enable='gte(t,{i1})*lt(t,{i2})'[b{q+1}];"
        r('ffmpeg','-v','error','-y','-i',s,'-filter_complex',fc.rstrip(';'),'-map',f'[b{q+1}]','-map','0:a','-c:a','copy','-c:v','libx264','-preset','fast','-crf','14',f'z{k}.mp4');s=f'z{k}.mp4'
    if 'borra' in o:
        VW,VH=map(int,sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=width,height','-of','csv=p=0',s],text=True).strip().split(',')[:2]);q=[]
        for z in o['borra'].split(';'):
            i1,i2,x,y,bw,bh=map(float,z.split(','));q.append(f"delogo=x={int(x*VW)}:y={int(y*VH)}:w={int(bw*VW)}:h={int(bh*VH)}:enable='gte(t,{i1})*lt(t,{i2})'")
        r('ffmpeg','-v','error','-y','-i',s,'-vf',','.join(q),'-map','0:v','-map','0:a','-c:a','copy','-c:v','libx264','-preset','fast','-crf','14',f'y{k}.mp4');s=f'y{k}.mp4'
    vf=['fps=24']
    if 'recorte' in o: x,y,w=map(float,o['recorte'].split(','));vf.append(f'crop=iw*{w}:ih*{w}:iw*{x}:ih*{y}')
    vf+=['scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos','crop=1920:1080','setsar=1']
    if 'letrero' in o:   # letrero=ini,fin,Texto_con_guiones (segundos del tramo ya cortado)
        i1,i2,tx=o['letrero'].split(',');vf.append(f"drawtext=fontfile={FT}:text='{tx.replace('_',' ')}':fontsize=84:fontcolor=white:borderw=3:bordercolor=black@0.6:shadowx=3:shadowy=3:x=(w-tw)/2:y=h*0.78:enable='between(t,{i1},{i2})'")
    if 'luz' in o: vf.append(f"eq=gamma={o['luz']}")
    if 'rojo' in o: vf.append(f"colorchannelmixer=rr={o['rojo']}:bb={2-float(o['rojo'])}")
    vf+=['scale=in_range=tv:out_range=tv','format=yuv420p','tpad=stop_mode=clone:stop_duration=1']
    if 'cta' in o:
        c0=float(o['cta']);vv=','.join(vf[:-3]);ex=['-loop','1','-i','cta1.png','-loop','1','-i','cta2.png'];fg=['-filter_complex',f"[0:v]{vv}[z];[1:v]format=rgba,scale=iw*0.9:-1[b1];[2:v]format=rgba,scale=iw*0.9:-1[b2];[z][b1]overlay=W-w-60:H-h-60:enable='between(t,{c0},{c0+2.6})'[y];[y][b2]overlay=W-w-60:H-h-60:enable='between(t,{c0+2.6},{c0+4})',{','.join(vf[-3:])}[v]",'-map','[v]']
    else: ex=[];fg=['-vf',','.join(vf)]
    r('ffmpeg','-v','error','-y','-ss',str(a),'-i',s,*ex,'-an',*fg,'-frames:v',str(n),'-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-video_track_timescale','24000','-x264-params','keyint=48',f'v{k}.mp4')
    j=sp.run(['ffmpeg','-hide_banner','-ss',str(a),'-t',str(b-a),'-i',s,'-vn','-af','loudnorm=print_format=summary','-f','null','-'],capture_output=True,text=True,errors='ignore').stderr
    I=float(re.search(r'Input Integrated:\s*(-?[\d.]+|-inf)',j)[1].replace('-inf','-70'));g=0 if I<-50 else 10**((min(-17-I,14)+float(o.get('vol',0)))/20)
    w=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',s,'-vn','-ac','2','-ar',str(SR),'-f','f32le','-']),dtype='f4').reshape(-1,2)*g
    def amb(q,m):
        K=[]
        while sum(map(len,K))<m: K.append(q if len(K)%2==0 else q[::-1])
        return np.vstack(K)[:m]
    e=np.linspace(0,1,X)[:,None]
    if 'amb' in o:
        d,p,q=[round(float(z)*SR) for z in o['amb'].split(',')];w=w.copy();z=amb(w[p:q].copy(),len(w)-d+X);w[d-X:d]=w[d-X:d]*np.sqrt(1-e)+z[:X]*np.sqrt(e);w[d:]=z[X:]
    if 'tapa' in o:
        d,h,p,q=[round(float(z)*SR) for z in o['tapa'].split(',')];w=w.copy();z=amb(w[p:q].copy(),h-d+2*X);w[d-X:d]=w[d-X:d]*np.sqrt(1-e)+z[:X]*np.sqrt(e);w[d:h]=z[X:X+h-d];w[h:h+X]=w[h:h+X]*np.sqrt(e)+z[X+h-d:][:len(w[h:h+X])]*np.sqrt(1-e)
    i0=round(a*SR);N=round(n/24*SR);c=w[i0:i0+N];c=np.vstack([c,np.zeros((N-len(c),2),'f4')]) if len(c)<N else c
    A.append(c.copy());V.append(f"file 'v{k}.mp4'");M.append([round(t,3),round(t+n/24,3),f,a,b,'seco' in o]);t+=n/24;print(k,f,round(I,1),round(t,1),flush=True)
def cola(c):
    # cola de ambiente para unir: si el final del tramo tiene voz, al reves se oye una silaba rara (29-dic); va el 0,3 s mas callado de los ultimos 12 s de esa toma
    q=c[-X:][::-1];h=X//6;m=lambda z:max(float(np.sqrt((z[i:i+h]**2).mean())) for i in range(0,len(z)-h+1,h))
    if m(q)<10**(-32/20) or len(c)<2*X: return q
    d=c[-12*SR:];return min((d[i:i+X] for i in range(0,len(d)-X+1,h)),key=m)[::-1]
out=np.vstack(A);p=0;e=np.linspace(0,1,X)[:,None]
for k in range(1,len(A)):
    p+=len(A[k-1])
    if M[k][5]: continue
    q=cola(A[k-1]);out[p:p+X]=out[p:p+X]*np.sqrt(e)+q*np.sqrt(1-e)
z=int(.6*SR);out[-z:]*=np.linspace(1,0,z)[:,None]
open('l.txt','w').write('\n'.join(V));r('ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','l.txt','-c','copy','v.mp4')
sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i','-','a.wav'],input=out.astype('f4').tobytes(),check=True)
j=sp.run(['ffmpeg','-hide_banner','-i','a.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr;j=json.loads(j[j.rindex('{'):j.rindex('}')+1])
af=f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000"
S=P['slug'];r('ffmpeg','-v','error','-y','-i','v.mp4','-i','a.wav','-map','0:v','-map','1:a','-af',af,'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',S+'.mp4')
json.dump(M,open(S+'_clips_dur.json','w'));print('video',dur('v.mp4'),'sonido',len(out)/SR,'final',dur(S+'.mp4'))
