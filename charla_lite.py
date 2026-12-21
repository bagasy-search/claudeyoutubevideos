# Copiado de p705 (10-dic): igual a charla_real.py (con "mudo": true y tomas sin audio), pero corta cada plano antes con -ss y después une. Poca memoria.
# COPIA de ah09 (10-dic): igual al kit, pero una línea con "mudo": true va con su sonido bajo, sin loudnorm.
# Montaje de CHARLA REAL (10-dic-2026, el creador: «que no sea todo perfectamente ordenado, sino como una actuación real, que a veces se cruzan al hablar»).
#   python charla_real.py <plan.json>      (escena corta: local, 2 hilos. Novela entera: este mismo plan, en el farm)
# plan = {"salida": mp4, "apertura": {"v": mp4, "desde": s, "dur": s} | null,
#   "lineas": [{"v": mp4 hablado, "a": s inicio, "b": s fin, "cruce": s que pisa a la anterior (negativo = silencio), 
#               "oye": {"v": mp4 de quien escucha, "desde": s}, "cortes": [[0.45, 0.75]] (tramos de la frase en que se ve al que escucha, 0 a 1), "antes": s que se ve al que habla ANTES de que arranque}]}
import sys, json, subprocess
P = json.load(open(sys.argv[1], encoding="utf-8")); L = P["lineas"]; FPS = 24; q = lambda t: round(t * FPS) / FPS
t = 0.0; ap = P.get("apertura")
if ap: t = ap["dur"] - .35
for i, l in enumerate(L):
    l["d"] = l["b"] - l["a"]; l["t"] = q(t if i == 0 else max(0, L[i - 1]["t"] + L[i - 1]["d"] - l.get("cruce", 0)))
fin = q(L[-1]["t"] + L[-1]["d"] + .5); V = []       # (desde, archivo, función que da el segundo de la fuente)
if ap: V.append((0.0, ap["v"], ap["desde"]))
for i, l in enumerate(L):
    ini = l["t"] - (0 if (ap and i == 0) else 0); ent = q(ap["dur"]) if ap and i == 0 else l["t"]
    V.append((ent, l["v"], l["a"] + ent - l["t"]))
    o = l.get("oye"); us = 0
    for x, y in l.get("cortes", []):
        a, b = q(l["t"] + l["d"] * x), q(l["t"] + l["d"] * y)
        if a <= ent + .6: continue
        V.append((a, o["v"], o["desde"] + us)); us += b - a + .4
        if y < 1: V.append((b, l["v"], l["a"] + b - l["t"]))
V.sort(key=lambda z: z[0]); W = [z for j, z in enumerate(V) if j == len(V) - 1 or V[j + 1][0] - z[0] > .25]
# LIVIANO (p705, 10-dic): cada plano y cada audio se corta antes con -ss (rápido, poca memoria) y después se une.
import os, tempfile
TMP = os.path.splitext(P["salida"])[0] + "_tmp"; os.makedirs(TMP, exist_ok=True)
def run(a): subprocess.run(["ffmpeg", "-v", "error", "-y"] + a, check=True)
# 15-dic (Flores 7 y 8): (1) cada plano se corta por CANTIDAD DE CUADROS contada desde la posición en cuadros de cada corte (antes -t + trim
# perdía 1 cuadro por plano cuando el -ss no caía justo en un cuadro: la imagen se adelantaba hasta 0,54 s al final de la escena).
# (2) el audio se mezcla en Python por MUESTRA exacta (antes adelay+amix: en el ffmpeg 8.0.1 del farm metía silencios de 2,64 s y el
# audio arrancaba en 2,65 s). Así video y audio arrancan en 0 y duran justo «fin».
import array, wave
SR = 48000; NF = round(fin * FPS); fin = NF / FPS
cu = [round(z[0] * FPS) for z in W] + [NF]
vs = []
for j, (d, v, s) in enumerate(W):
    n = cu[j + 1] - cu[j]
    if n <= 0: continue
    o = f"{TMP}/v{j:03d}.mp4"
    run(["-ss", f"{max(0, s):.3f}", "-i", v, "-an", "-vf", f"fps={FPS},setpts=N/{FPS}/TB,scale=1280:720,setsar=1,tpad=stop_mode=clone:stop_duration=12", "-frames:v", str(n), "-threads", "2", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), o]); vs.append(o)
open(f"{TMP}/lista.txt", "w").write("".join(f"file '{x}'\n" for x in vs))
run(["-f", "concat", "-safe", "0", "-i", f"{TMP}/lista.txt", "-c", "copy", f"{TMP}/video.mp4"])
NS = round(fin * SR); acc = array.array("i", bytes(4 * NS * 2))
# 15-dic (compuerta de Flores 7): la apertura y el cierre llevan el sonido de SU toma y las líneas mudas su ambiente a 0 dB (antes −14 dB y la
# apertura/cierre en cero: 3,75-11 s de silencio digital en cada unión de escenas). Es el sonido de cada clip, no ruido agregado.
tramos = []   # (desde en la escena, toma, segundo de la toma, duración, filtro de nivel)
if ap: tramos.append((0.0, ap["v"], ap["desde"], L[0]["t"], ""))
for l in L: tramos.append((l["t"], l["v"], l["a"], l["d"], "" if l.get("mudo") else "loudnorm=I=-18:TP=-2:LRA=9,"))
u = L[-1]; tramos.append((u["t"] + u["d"], u["v"], u["b"], fin - (u["t"] + u["d"]), ""))
for t0, v, ss, dd, niv in tramos:
    if dd < .05: continue
    tiene = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", v], capture_output=True, text=True).stdout.strip()
    if not tiene: continue
    af = f"{niv}aresample={SR},afade=t=in:d=0.03,afade=t=out:st={max(0, dd - .06):.3f}:d=0.06"
    x = array.array("h", subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{dd:.3f}", "-i", v, "-vn", "-af", af, "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout)
    o0 = 2 * round(t0 * SR); m = min(len(x), 2 * round(dd * SR), len(acc) - o0)
    for k in range(max(0, m)): acc[o0 + k] += x[k]
mix = array.array("h", (32767 if y > 32767 else -32768 if y < -32768 else y for y in acc))
with wave.open(f"{TMP}/mezcla.wav", "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mix.tobytes())
run(["-i", f"{TMP}/video.mp4", "-i", f"{TMP}/mezcla.wav", "-filter_complex", "[1:a]alimiter=limit=0.9,apad=whole_dur=" + f"{fin:.4f}[a]", "-map", "0:v", "-map", "[a]", "-t", f"{fin:.4f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", P["salida"]])
print(f"{P['salida']}: {fin:.1f} s, {len(W)} planos, {sum(l.get('cruce', 0) > 0 for l in L)} cruces")
