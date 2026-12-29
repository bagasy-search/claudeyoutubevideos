# En el farm: une las escenas, puentes de sonido, volumen propio de cada toma muda (bajar.json) y −16 LUFS en dos pasadas
import glob,json,re,subprocess as s
def r(*a): s.run(a,check=True)
def ff(*a): r('ffmpeg','-y','-v','error',*a)
E=sorted(glob.glob('esc_*.mp4')); dur=lambda f,t='v':float(s.check_output(['ffprobe','-v','error','-select_streams',t,'-show_entries','stream=duration','-of','csv=p=0',f]).split()[0])
_c={x[7:9] for x in glob.glob('cortes_??.txt')}; _e={e[4:6] for e in E}; assert _c==_e,('⛔ faltan escenas al unir',sorted(_c-_e))  # 29-dic: la hamaca salió con 15 de 17
C=[];U=[];t=0;W=[]
for e in E:
    n=e[4:6]; q=len(s.run(['ffmpeg','-v','error','-i',e,'-vn','-ac','1','-ar','8000','-f','s16le','-'],capture_output=True).stdout)/16000; assert abs(q-dur(e))<.15,('⛔ sonido real distinto de la imagen',e,q,dur(e))
    ff('-i',e,'-vn','-af','apad,atrim=end=%.6f'%dur(e),'-ar','48000','-ac','2','-c:a','pcm_s16le',f'a_{n}.wav')
    L=[re.match(r'\s*([\d.]+)\s+(\S+) ([\d.]+)-([\d.]+)\s+imagen (\S+)',x) for x in open(f'esc_{n}.log',encoding='utf8')]
    for x in filter(None,L):
        a=t+float(x[1]); C.append([a,a+float(x[4])-float(x[3]),x[2],x[5],float(x[3]),float(x[4])])
    U.append(t); t+=dur(e)
for e in E:
    x=float(s.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'a_{e[4:6]}.wav'])); assert abs(x-dur(e))<.06,('sonido corto',e,x,dur(e))
open('v.txt','w').write(''.join(f"file '{e}'\n" for e in E)); open('a.txt','w').write(''.join(f"file 'a_{e[4:6]}.wav'\n" for e in E))
ff('-f','concat','-safe','0','-i','v.txt','-an','-c','copy','v.mp4'); ff('-f','concat','-safe','0','-i','a.txt','-c','copy','a.wav')
try: M=set(json.load(open('mudas.json')))
except FileNotFoundError: M=set()
b='+'.join(f'between(t,{c[0]:.2f},{c[1]-.02:.2f})' for c in C if c[2] in M)
ff('-i','a.wav','-af',f"volume=-5dB:enable='{b}'" if b else 'anull','a2.wav')
ff('-i','v.mp4','-i','a2.wav','-c:v','copy','-c:a','pcm_s16le','p.mov')
json.dump([round(c[0],3) for c in C[1:]],open('u.json','w')); r('python3','puentes.py','p.mov','b.wav','u.json')
j=s.run(['ffmpeg','-hide_banner','-i','b.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr
j=json.loads(j[j.rindex('{'):j.rindex('}')+1]); ln=f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000"
# silencios de la propia toma un poco mas altos y ultimo medio segundo bajando
ln="compand=attacks=0.08:decays=0.5:delay=0.08:points=-95/-95|-78/-54|-66/-48|-56/-44|-46/-40|-35/-33.5|-25/-25|0/0,afade=t=out:st=%.2f:d=0.5"%(t-.5)
ff('-i','b.wav','-af',ln,'-ar','48000','c.wav')
j=s.run(['ffmpeg','-hide_banner','-i','c.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr
j=json.loads(j[j.rindex('{'):j.rindex('}')+1]); ln=f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000"
ff('-i','v.mp4','-i','c.wav','-map','0:v','-map','1:a','-af',ln,'-c:v','copy','-c:a','aac','-b:a','192k','-color_range','tv','-movflags','+faststart','m.mp4')
json.dump({'dur':t,'escenas':U,'clips':C},open('clips_dur.json','w')); print('listo',round(t/60,2),'min',len(C),'tomas')

x=[dur('m.mp4',k) for k in 'va']; print('imagen y sonido',x); assert abs(x[0]-x[1])<.3,('⛔ LA VOZ SE CORRE',x)
