# une las escenas: cuadros contados y sonido del mismo largo exacto, volumen final -16 LUFS
import subprocess as s,json,glob,re
S=open('slug.txt').read().strip();E=sorted(glob.glob('esc_*.mp4'));assert len(E)==int(open('n.txt').read()),E
i=[];f='';va='';D=[];U=[];t=0
for k,e in enumerate(E):
    n=int(s.run(['ffprobe','-v','error','-select_streams','v','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',e],capture_output=True,text=True).stdout.strip().strip(','))
    i+=['-i',e];f+=f'[{k}:v]fps=24,trim=end_frame={n},setpts=N/24/TB,setsar=1,format=yuv420p[v{k}];[{k}:a]aresample=48000,asetpts=N/SR/TB,apad,atrim=end_sample={n*2000},asetpts=N/SR/TB[a{k}];';va+=f'[v{k}][a{k}]';U+=[round(t+c,3) for c in json.load(open(e[:-4]+'.json'))];D.append([e[4:6],round(t,3),round(t+n/24,3)]);t+=n/24
f+=f'{va}concat=n={len(E)}:v=1:a=1[v][a0x]'
s.run(['ffmpeg','-y','-v','error',*i,'-filter_complex',f,'-map','[v]','-map','[a0x]','-c:v','libx264','-preset','medium','-crf','18','-g','48','-c:a','pcm_s16le','j.mov'],check=True)
json.dump([u for u in U if u>0],open('uniones.json','w'))
print(s.run(['python3','puentes.py','j.mov','p.wav','uniones.json'],capture_output=True,text=True,check=True).stdout)
r=s.run(['ffmpeg','-i','p.wav','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-vn','-f','null','-'],capture_output=True,text=True).stderr
m=json.JSONDecoder().raw_decode(r[r.rindex('{'):])[0];af=f"loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']},aresample=48000"
s.run(['ffmpeg','-y','-v','error','-i','j.mov','-i','p.wav','-map','0:v','-map','1:a','-c:v','copy','-af',af,'-c:a','aac','-b:a','192k','-movflags','+faststart',S+'.mp4'],check=True)
json.dump({'dur':t,'escenas':D,'lufs':m['input_i']},open('dur.json','w'));print(t/60,'min')
