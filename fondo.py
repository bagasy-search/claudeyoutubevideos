# fondo.py <NN>: puentes de sonido entre tomas + un fondo continuo hecho con el sonido propio de una toma (fondo.txt: "NN toma desde hasta")
import sys,re,json,subprocess as s,numpy as np,wave
n=sys.argv[1];V=f'esc_{n}.mp4'
t=[float(m[1]) for m in re.finditer(r'(?m)^ *([\d.]+)  \d\d(?:_|[a-z] )',open(f'esc_{n}.log').read())][1:]
json.dump(t,open('u.json','w'));s.run([sys.executable,'puentes.py',V,'e.wav','u.json'],check=True)
l=[r.split() for r in open('fondo.txt') if r.split()[:1]==[n]][0];_,i,a,b=l;a,b=float(a),float(b)
r=lambda p,e=[]:np.frombuffer(s.run(['ffmpeg','-v','error',*e,'-i',p,'-ac','2','-ar','48000','-f','f32le','-'],capture_output=True).stdout,'f4').reshape(-1,2)
y=r('e.wav').copy();z=r(f'clips/{i}.mp4',['-ss',str(a),'-t',str(b-a)]).copy();c=24000;g=np.linspace(0,1,c)[:,None]
z*=10**(-41/20)/np.sqrt((z**2).mean());o=z.copy()
while len(o)<len(y): o=np.concatenate([o[:-c],o[-c:]*np.sqrt(1-g)+z[:c]*np.sqrt(g),z[c:]])
y=(y+o[:len(y)]).clip(-1,1);w=wave.open('e2.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes((y*32767).astype('<i2').tobytes());w.close()
s.run(['ffmpeg','-y','-v','error','-i',V,'-i','e2.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','t.mp4'],check=True);import os;os.replace('t.mp4',V)
