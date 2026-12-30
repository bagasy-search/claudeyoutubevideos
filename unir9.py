# EN EL FARM. unir9.py norm <k> <n> | fin.  Copia propia de sanan9 basada en montaje/farm/unir.py: trozos de tomas de 10 s, con la voz de una toma sobre la imagen de otra si hace falta.
# orden.json: [{"id","escena","cv":clip de la voz,"h","e","ci":clip de la imagen,"x":segundo de la imagen,"rc":"izq88"|"" ,"muda":bool}]   tars.json: {clip: paquete}
import json,os,sys,glob,subprocess,tarfile
import numpy as np
O=json.load(open('orden.json'));T=json.load(open('tars.json'));P=json.load(open('params.json'));R=os.environ['GITHUB_REPOSITORY']
FX={'TEL':'highpass=f=320,lowpass=f=3300,highpass=f=320,lowpass=f=3300,','RADIO':'highpass=f=220,lowpass=f=4200,lowpass=f=5000,acompressor=threshold=0.1:ratio=3,','CASETE':'highpass=f=180,lowpass=f=4800,lowpass=f=5500,','BOCINA':'highpass=f=250,lowpass=f=5000,aecho=0.8:0.5:60|110:0.25|0.15,'}
usa=lambda x:[x['cv'],x['ci']]+([x['fondo'][0]] if x.get('fondo') and x['fondo'][0]!='SILBIDO' else [])
# silbido de tetera: tono de 2,9 kHz que tiembla y sube, mas aire
SIL="aevalsrc=exprs='0.5*sin(2*PI*(2750*t+18*sin(2*PI*6*t)))*min(1,t+0.35)+0.18*sin(2*PI*(5480*t))*min(1,t+0.35)+0.10*(random(0)*2-1)':s=48000"
sh=lambda *a:subprocess.run(a,check=True)
def dur(f,sel): return float(subprocess.check_output(['ffprobe','-v','error','-select_streams',sel,'-show_entries','stream=duration','-of','csv=p=0',f]).decode().split()[0])
def fin_palabra(p,e):   # no corta una palabra: busca la pausa mas cercana despues del corte, hasta 0,5 s
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','8000','-f','f32le','-'],capture_output=True).stdout,'f4');n=len(x)//160
    v=np.sqrt((x[:n*160].reshape(n,160)**2).mean(1))+1e-6;piso=np.percentile(v,15);u=piso+.12*(np.percentile(v,92)-piso);i=int(e*50)
    for j in range(max(i-2,0),min(i+26,n-3)):
        if (v[j:j+4]<u).all(): return max(e,j/50+.05)
    return e
def franja(p,t):   # algunas tomas traen una franja blanca o negra pegada a un borde: devuelve el recorte que la saca
    r=subprocess.run(['ffmpeg','-v','error','-ss',f'{t:.2f}','-i',p,'-frames:v','1','-vf','scale=1280:720,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    if len(r)<1280*720: return ''
    g=np.frombuffer(r[:1280*720],'u1').reshape(720,1280).astype('f4');M=[]
    for q in (g,g[::-1],g.T,g.T[::-1]):
        n=0
        while n<24 and q[n].std()<9 and (q[n].mean()>225 or q[n].mean()<12): n+=1
        M.append(n+4 if 1<=n<24 and np.abs(q[n+3]-q[0]).mean()>20 else 0)
    if not any(M): return ''
    m=max((M[0]+M[1])/720,(M[2]+M[3])/1280);print('franja',p,M);w,h=int(1280*(1-m))//2*2,int(720*(1-m))//2*2
    x=M[2] if M[2] and not M[3] else (1280-w-M[3] if M[3] else (1280-w)//2);y=M[0] if M[0] and not M[1] else (720-h-M[1] if M[1] else (720-h)//2)
    return f'scale=1280:720,crop={w}:{h}:{max(x,0)}:{max(y,0)},'
if sys.argv[1]=='norm':
    k,N=int(sys.argv[2]),int(sys.argv[3]);L=[x for i,x in enumerate(O) if i*N//len(O)==k];D={};os.makedirs('n',exist_ok=True);os.makedirs('clips',exist_ok=True)
    if not L: json.dump({},open(f'dur_{k}.json','w'));sys.exit()
    for t in sorted({T[c] for x in L for c in usa(x)}):
        for n in range(8):
            if subprocess.run(['gh','release','download',P['respaldo'],'-R',R,'-p',t,'--clobber']).returncode==0: break
            subprocess.run(['sleep',str(10*(n+1))])
        with tarfile.open(t) as F:
            for c in {c for x in L for c in usa(x) if T[c]==t}:
                if c[:2]!='F_': open(f'clips/{c}.mp4','wb').write(F.extractfile(c+'.mp4').read());continue
                open(f'clips/{c}.jpg','wb').write(F.extractfile(c+'.jpg').read())     # foto: 10 s acercandose despacio
                sh('ffmpeg','-v','error','-y','-i',f'clips/{c}.jpg','-vf',"scale=5120:2880:force_original_aspect_ratio=increase,crop=5120:2880,zoompan=z='1+0.0009*on':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=240:s=1280x720:fps=24,format=yuv420p",'-c:v','libx264','-crf','14','-preset','fast',f'clips/{c}.mp4')
        os.remove(t)
    CAP=min(8000,int(1700*8*1000/(P['seg']+60))-256)
    for x in L:
        pa=f"clips/{x['cv']}.mp4";pv=f"clips/{x['ci']}.mp4";h,e=x['h'],x['e'];tope=dur(pa,'v')-.04
        if not x.get('muda') and not x.get('fijo'): e=fin_palabra(pa,e)
        e=min(e,tope);nf=max(round((e-h)*24),8);d=nf/24;xi=min(max(x['x'],0),max(dur(pv,'v')-d,0))
        g=0.
        if not x.get('muda'):
            a=subprocess.run(['ffmpeg','-hide_banner','-ss',f'{h:.3f}','-t',f'{d:.3f}','-i',pa,'-vn','-af',FX.get(x.get('fx') or '','')+'loudnorm=print_format=json','-f','null','-'],capture_output=True,text=True).stderr
            try: g=max(-10,min(12,-18-float(json.loads(a[a.rindex('{'):a.rindex('}')+1])['input_i'])))
            except Exception: g=0.
        rc=x.get('rc') or '';z=int(rc[3:])/100 if rc else 1;lado='iw-ow' if rc[:3]=='der' else '0';o=f"n/{x['id']}.mov"
        sh('ffmpeg','-v','error','-y','-ss',f'{xi:.3f}','-t',f'{d+.3:.3f}','-i',pv,'-ss',f'{h:.3f}','-t',f'{d+.2:.3f}','-i',pa,'-map','0:v','-map','1:a',
           '-vf',franja(pv,xi+d/2)+f'crop=iw*{z}:ih*{z}:{lado}:(ih-oh)*0.3,scale=1280:720,fps=24,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=12,trim=end_frame={nf},setpts=PTS-STARTPTS',
           '-af',FX.get(x.get('fx') or '','')+f'aresample=48000,aformat=channel_layouts=stereo,volume={g:.2f}dB,alimiter=limit=.9:level=0,apad,atrim=end_sample={nf*2000},asetpts=N/SR/TB,afade=t=in:d=0.02,afade=t=out:st={d-.04:.3f}:d=0.04',
           '-c:v','libx264','-preset','medium','-crf','18','-maxrate',f'{CAP}k','-bufsize',f'{CAP}k','-r','24','-g','48','-keyint_min','48','-sc_threshold','0','-bf','0','-profile:v','high','-pix_fmt','yuv420p',
           '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-video_track_timescale','12288','-c:a','pcm_s16le','-ar','48000',o)
        if x.get('fondo'):     # segundo sonido por debajo: [clip o SILBIDO, segundo, dB]
            c,s0,db=x['fondo'];src=['-f','lavfi','-t',f'{d:.3f}','-i',SIL] if c=='SILBIDO' else ['-ss',f'{s0:.3f}','-t',f'{d:.3f}','-i',f'clips/{c}.mp4'];o2=o[:-4]+'_f.mov'
            niv=f'volume={db}dB' if c!='SILBIDO' else f'volume={db+3}dB'
            sh('ffmpeg','-v','error','-y','-i',o,*src,'-filter_complex',f"[1:a]{FX.get(x.get('fx') or '','')}aresample=48000,aformat=channel_layouts=stereo,{niv},afade=t=in:d=0.05,afade=t=out:st={max(d-.08,0):.3f}:d=0.08,apad[b];[0:a][b]amix=2:duration=first:normalize=0,alimiter=limit=.9:level=0[a]",'-map','0:v','-map','[a]','-c:v','copy','-video_track_timescale','12288','-c:a','pcm_s16le','-ar','48000',o2);os.replace(o2,o)
        D[x['id']]=[round(nf/24,4),round(h,3)]
    open(f'n{k}.txt','w').write(''.join(f"file 'n/{x['id']}.mov'\n" for x in L))
    sh('ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'n{k}.txt','-c','copy',f'parte_{k}.mov');json.dump(D,open(f'dur_{k}.json','w'));print('parte',k,len(L),'trozos')
else:
    D={}
    for f in glob.glob('dur_*.json'): D.update(json.load(open(f)))
    F=sorted(glob.glob('parte_*.mov'),key=lambda p:int(p.split('_')[1][:-4]));open('p.txt','w').write(''.join(f"file '{p}'\n" for p in F))
    sh('ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','p.txt','-c','copy','todo.mov');t=0;C=[]
    for x in O: C.append([round(t,3),round(t+D[x['id']][0],3),x['id'],x['escena'],'',None,D[x['id']][1]]);t+=D[x['id']][0]
    vd=dur('todo.mov','v')
    if abs(vd-t)>.3: raise SystemExit(f'la suma no da: {vd} contra {t}')
    json.dump({'clips':C,'dur':round(t,3)},open('clips_dur.json','w'));json.dump([c[0] for c in C[1:]],open('uniones.json','w'));sh('python3','puentes.py','todo.mov','voz.wav','uniones.json')
    a=subprocess.run(['ffmpeg','-hide_banner','-i','voz.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr;m=json.loads(a[a.rindex('{'):a.rindex('}')+1])
    ln=f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000,apad"
    sh('ffmpeg','-v','error','-y','-i','todo.mov','-i','voz.wav','-map','0:v','-map','1:a','-af',ln,'-t',f'{vd:.3f}','-c:v','copy','-video_track_timescale','12288','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','m.mp4')
    if abs(dur('m.mp4','v')-dur('m.mp4','a'))>.3: raise SystemExit('imagen y sonido no miden igual')
    print('maestro',round(vd/60,2),'min',len(C),'trozos')
