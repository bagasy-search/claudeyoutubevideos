# Corre en el farm. Le pone la musica al master ya armado: la imagen se copia sin recodificar y la voz no se toca.
# Lee params.json {slug}, musica.json [{a,b,f}] (segundos) y temas/ (mp3 propios de Suno). Deja <slug>_musica.mp4, su sha256 y el audio de 16 kHz.
import json,subprocess as sp,re,sys,hashlib
S=json.load(open("params.json"))["slug"]; M=json.load(open("musica.json")); V=S+".mp4"
def run(*a): sp.run(a,check=True)
def dur(f,s="format=duration"): return float(sp.check_output(["ffprobe","-v","error","-show_entries",s,"-of","csv=p=0",f]).split()[0])
D=dur(V); print("master",D)
# 1) cama de musica: cada tema a -24,5 LUFS (la muestra aprobada el 25-dic, corrida al volumen del master), con entrada y salida suaves
def lufs(f):
    e=sp.run(["ffmpeg","-hide_banner","-i",f,"-af","ebur128","-f","null","-"],capture_output=True,text=True).stderr; return float(re.findall(r"I:\s+(-?[\d.]+) LUFS",e)[-1])
# 27-dic: el creador, sobre El Cerrajero: «está re fuerte la musica». De -24,5 a -32 LUFS y las subidas del tema aplastadas.
G={f:-32-lufs(f"temas/{f}.mp3") for f in {m["f"] for m in M}}
inp=[]; fc=[]
for i,m in enumerate(M):
    a=m["a"]; b=D if m["b"]=="fin" else min(D,m["b"]); L=b-a+2.0 if b<D-3 else D-a; inp+=["-stream_loop","-1","-i",f"temas/{m['f']}.mp3"]
    fc.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{L:.3f},volume={G[m['f']]:.2f}dB,acompressor=threshold=0.032:ratio=4:attack=150:release=1200:knee=4,afade=t=in:d=2,afade=t=out:st={L-4:.3f}:d=4,adelay={int(a*1000)}:all=1[m{i}]")
fc.append("".join(f"[m{i}]" for i in range(len(M)))+f"amix=inputs={len(M)}:normalize=0:duration=longest,apad=whole_dur={D:.3f},atrim=0:{D:.3f}[o]")
run("ffmpeg","-v","error","-y",*inp,"-filter_complex",";".join(fc),"-map","[o]","-c:a","pcm_s16le","cama.wav")
# 2) mezcla: la musica baja sola cuando hablan
run("ffmpeg","-v","error","-y","-i",V,"-i","cama.wav","-filter_complex","[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit[s][v];[1:a][s]sidechaincompress=threshold=0.04:ratio=3:attack=60:release=700[md];[v][md]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.89:level=disabled[a]","-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","192k","-movflags","+faststart",f"{S}_musica.mp4")
# 3) control: misma imagen, mismo largo, voz por encima de la musica en cada tramo
O=f"{S}_musica.mp4"; md=lambda f:sp.check_output(["ffmpeg","-v","error","-i",f,"-map","0:v","-c","copy","-f","md5","-"]).decode().strip()
assert md(V)==md(O),"la imagen cambio"; assert abs(dur(O)-D)<.1,(dur(O),D)
def nivel(f,a,b): return float(re.findall(r"mean_volume: (-?[\d.]+)",sp.run(["ffmpeg","-hide_banner","-ss",str(a),"-t",str(b-a),"-i",f,"-vn","-af","volumedetect","-f","null","-"],capture_output=True,text=True).stderr)[-1])
R=[]
for m in M:
    b=D if m["b"]=="fin" else min(D,m["b"]); R.append((m["f"],round(m["a"]),nivel(V,m["a"],b),nivel("cama.wav",m["a"],b)))
for r in R: print(*r,"OJO: musica cerca de la voz" if r[2]-r[3]<4 else "")
print("volumen final",lufs(O),"original",lufs(V))
run("ffmpeg","-v","error","-y","-i",O,"-vn","-ac","1","-ar","16000","-b:a","48k",f"{S}_musica_16k.mp3")
h=hashlib.sha256()
with open(O,"rb") as f:
    for x in iter(lambda:f.read(1<<22),b""): h.update(x)
open(f"{S}_musica.sha256","w").write(f"{h.hexdigest()}  {S}.mp4\n")
