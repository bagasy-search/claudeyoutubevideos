# En el farm. armado.txt: <archivo> <ini> <fin|-> [recorte=x,y,ancho(0-1)] [luz=1.05] [rojo=0.93] [vol=-2] [amb=desde,a,b] [tapa=ini,fin] [seco]
# amb: desde ese segundo (del clip) el sonido pasa a ser su propio ambiente del tramo a-b.  Une con 0,3 s de sonido cruzado, 1920x1080 a 24, -16 LUFS. Sin musica.
import subprocess as sp,json,re,os,numpy as np
SR=48000;X=int(.3*SR);P=json.load(open('params.json'));A=[];V=[];M=[];t=0
def r(*a): sp.run(a,check=True)
def dur(f): return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]))
# COPIA de la fábrica 3 (29-dic): voz=<seg> o voz=<clip>:<seg> pone el sonido desde ese segundo debajo de la imagen a-b;
# el volumen se mide UNA vez por toma entera (no hace falta compensar con vol= al partir); los cortes 'seco' llevan 15 ms de rampa si el sonido salta.
G={}
def ganancia(s):
    if s not in G:
        j=sp.run(['ffmpeg','-hide_banner','-i',s,'-vn','-af','loudnorm=print_format=summary','-f','null','-'],capture_output=True,text=True,errors='ignore').stderr
        I=float(re.search(r'Input Integrated:\s*(-?[\d.]+|-inf)',j)[1].replace('-inf','-70'));G[s]=(I,0 if I<-50 else min(-17-I,14))
    return G[s]
L=[l.split('#')[0].split() for l in open('armado.txt',encoding='utf8')];L=[l for l in L if l]
for k,l in enumerate(L):
    f,a,b,*o=l;o=dict((x.split('=')+['1'])[:2] for x in o);s=f'clips/{f}.mp4';D=dur(s);a=max(float(a),1/24+.001);b=D if b=='-' else min(D,float(b));n=round((b-a)*24)
    vf=['fps=24']
    if 'recorte' in o: x,y,w=map(float,o['recorte'].split(','));vf.append(f'crop=iw*{w}:ih*{w}:iw*{x}:ih*{y}')
    vf+=['scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos','crop=1920:1080','setsar=1']
    if 'luz' in o: vf.append(f"eq=gamma={o['luz']}")
    if 'rojo' in o: vf.append(f"colorchannelmixer=rr={o['rojo']}:bb={2-float(o['rojo'])}")
    vf+=['scale=in_range=tv:out_range=tv','format=yuv420p','tpad=stop_mode=clone:stop_duration=1']
    r('ffmpeg','-v','error','-y','-ss',str(a),'-i',s,'-an','-vf',','.join(vf),'-frames:v',str(n),'-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-video_track_timescale','24000','-x264-params','keyint=48',f'v{k}.mp4')
    sv,av=s,a
    if 'voz' in o:
        q=o['voz'].split(':');av=float(q[-1]);sv=f'clips/{q[0]}.mp4' if len(q)>1 else s
    I,gd=ganancia(sv);g=10**((gd+float(o.get('vol',0)))/20)
    w=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',sv,'-vn','-ac','2','-ar',str(SR),'-f','f32le','-']),dtype='f4').reshape(-1,2)*g
    def amb(q,m):
        K=[]
        while sum(map(len,K))<m: K.append(q if len(K)%2==0 else q[::-1])
        return np.vstack(K)[:m]
    e=np.linspace(0,1,X)[:,None]
    if 'amb' in o:
        d,p,q=[round(float(z)*SR) for z in o['amb'].split(',')];w=w.copy();z=amb(w[p:q].copy(),len(w)-d+X);w[d-X:d]=w[d-X:d]*np.sqrt(1-e)+z[:X]*np.sqrt(e);w[d:]=z[X:]
    if 'tapa' in o:
        d,h,p,q=[round(float(z)*SR) for z in o['tapa'].split(',')];w=w.copy();z=amb(w[p:q].copy(),h-d+2*X);w[d-X:d]=w[d-X:d]*np.sqrt(1-e)+z[:X]*np.sqrt(e);h=min(h,len(w));w[d:h]=z[X:X+h-d];m=len(w[h:h+X]);w[h:h+m]=w[h:h+m]*np.sqrt(e[:m])+z[X+h-d:][:m]*np.sqrt(1-e[:m])
    i0=round(av*SR);N=round(n/24*SR);c=w[i0:i0+N];c=np.vstack([c,np.zeros((N-len(c),2),'f4')]) if len(c)<N else c
    A.append(c.copy());V.append(f"file 'v{k}.mp4'");M.append([round(t,3),round(t+n/24,3),f,a,b,'seco' in o,sv,av]);t+=n/24;print(k,f,round(I,1),round(t,1),flush=True)
out=np.vstack(A);p=0;e=np.linspace(0,1,X)[:,None]
for k in range(1,len(A)):
    p+=len(A[k-1])
    if M[k][5]:
        if M[k][6]!=M[k-1][6] or abs(M[k-1][7]+(M[k-1][1]-M[k-1][0])-M[k][7])>.06:
            y=int(.015*SR);h=np.linspace(0,1,y)[:,None];out[p-y:p]*=h[::-1];out[p:p+y]*=h
        continue
    q=A[k-1][-X:][::-1];out[p:p+X]=out[p:p+X]*np.sqrt(e)+q*np.sqrt(1-e)
z=int(.6*SR);out[-z:]*=np.linspace(1,0,z)[:,None]
open('l.txt','w').write('\n'.join(V));r('ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','l.txt','-c','copy','v.mp4')
sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i','-','a.wav'],input=out.astype('f4').tobytes(),check=True)
j=sp.run(['ffmpeg','-hide_banner','-i','a.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr;j=json.loads(j[j.rindex('{'):j.rindex('}')+1])
af=f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000"
S=P['slug'];r('ffmpeg','-v','error','-y','-i','v.mp4','-i','a.wav','-map','0:v','-map','1:a','-af',af,'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',S+'.mp4')
json.dump(M,open(S+'_clips_dur.json','w'));print('video',dur('v.mp4'),'sonido',len(out)/SR,'final',dur(S+'.mp4'))
