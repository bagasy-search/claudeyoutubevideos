# audio_limpio.py CARPETA → rehace SOLO el audio de una entrega ya armada, desde prod/clips, sin el ruido blanco que unir.py sumó del 13 al 14-dic. El video se copia sin tocar.
# Mismo recorte que el armado (clips_dur.json), entrada/salida suave en cada corte (saca chasquidos) y -16 LUFS. Cambia el sha: después controlar.py y firma. 14-dic
import sys, os, json, subprocess, numpy as np
from concurrent.futures import ThreadPoolExecutor
d = sys.argv[1].rstrip("/"); n = os.path.basename(d); m = f"{d}/entrega/{n}_entrega.mp4"; t = f"{d}/entrega/{n}_limpio.tmp.mp4"; w = f"{d}/entrega/{n}_limpio.wav"
J = json.load(open(f"{d}/entrega/{n}_clips_dur.json", encoding="utf-8")); C = J["clips"]
viejos = [x[2] for x in C if os.path.getmtime(f"{d}/prod/clips/{x[2]}.mp4") > os.path.getmtime(m) and "--igual" not in sys.argv]
if viejos: sys.exit(f"NO: hay clips más nuevos que el mp4 (hay que rearmar): {viejos}")

def nivelar(A, cortes):   # 14-dic: ganancia FIJA por clip (nivel de voz parejo, ±6 dB) en vez de loudnorm dinámico, que subía el fondo en cada pausa
    L = []
    for a, b in cortes:
        x = A[a:b].astype(np.float32).mean(1) / 32768; m = len(x) // 4800; r = np.sqrt((x[:m * 4800].reshape(m, 4800) ** 2).mean(1)) + 1e-7; L.append(20 * np.log10(np.sqrt((r[r >= np.percentile(r, 60)] ** 2).mean())))
    med = float(np.median(L)); out = A.astype(np.float32)
    for (a, b), l in zip(cortes, L): out[a:b] *= 10 ** (float(np.clip(med - l, -8, 14)) / 20)
    return out, L
def uno(x):
    nf = round((x[1] - x[0]) * 24); k = nf * 2000
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{d}/prod/clips/{x[2]}.mp4", "-vn", "-af", f"atrim=start={x[6]:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad,atrim=end_sample={k},asetpts=N/SR/TB,afade=t=in:d=0.03,afade=t=out:st={nf / 24 - .06:.4f}:d=0.06", "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(r, np.int16).reshape(-1, 2)
    if len(a) != k: raise SystemExit(f"{x[2]}: {len(a)} muestras de {k}")
    return a
with ThreadPoolExecutor(6) as ex: A = np.concatenate(list(ex.map(uno, C)))
D = lambda q, s: float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", s, "-show_entries", "stream=duration", "-of", "csv=p=0", q], capture_output=True, text=True).stdout.strip())
vd = D(m, "v")
if abs(len(A) / 48000 - vd) > .06: sys.exit(f"NO: los clips suman {len(A)/48000:.3f} s y el video dura {vd:.3f}")
import wave
c = np.cumsum([0] + [round((x[1] - x[0]) * 24) * 2000 for x in C]); A, L = nivelar(A, list(zip(c[:-1], c[1:]))); A = np.clip(A * .5, -32767, 32767).astype(np.int16)   # -6 dB de aire; el nivel final lo pone la ganancia de abajo
with wave.open(w, "wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(48000); f.writeframes(A.tobytes())
e = subprocess.run(["ffmpeg", "-hide_banner", "-i", w, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr; q = json.loads(e[e.rindex("{"):e.rindex("}") + 1])
ln = f"volume={-16 - float(q['input_i']):.2f}dB,alimiter=limit=0.82:level=false:attack=3:release=60,aresample=48000,apad"   # ganancia fija + techo -1,7 dB
r = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-i", m, "-i", w, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-video_track_timescale", "12288", "-af", ln, "-t", f"{vd:.3f}", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", t], capture_output=True, text=True, encoding="utf-8", errors="replace"); os.remove(w)
if r.returncode: sys.exit(r.stderr[-600:])
h = lambda q: subprocess.run(["ffmpeg", "-v", "error", "-i", q, "-map", "0:v", "-c", "copy", "-f", "md5", "-"], capture_output=True, text=True).stdout.strip()
if h(m) != h(t): os.remove(t); sys.exit("NO: el video cambió")
if abs(D(t, "a") - D(t, "v")) > .06: sys.exit(f"NO: audio {D(t,'a')} video {D(t,'v')}")
os.replace(t, m)
if os.path.exists(f"{d}/revision/aprobado.json"): os.remove(f"{d}/revision/aprobado.json")
print(n, "audio limpio ·", "voz por clip antes", round(min(L)), "a", round(max(L)), "dB", "entrada", q["input_i"], "LRA", q["input_lra"], "TP", q["input_tp"], "· sha", subprocess.run(["sha256sum", m], capture_output=True, text=True).stdout.split()[0].lstrip("\\"))
