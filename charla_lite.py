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
vs = []
for j, (d, v, s) in enumerate(W):
    h = (W[j + 1][0] if j + 1 < len(W) else fin) - d; o = f"{TMP}/v{j:03d}.mp4"
    run(["-ss", f"{max(0, s):.3f}", "-i", v, "-t", f"{h:.4f}", "-an", "-vf", f"fps={FPS},scale=1280:720,setsar=1,tpad=stop_mode=clone:stop_duration=0.2,trim=duration={h:.4f}", "-threads", "2", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", o]); vs.append(o)
open(f"{TMP}/lista.txt", "w").write("".join(f"file '{x}'\n" for x in vs))
run(["-f", "concat", "-safe", "0", "-i", f"{TMP}/lista.txt", "-c", "copy", f"{TMP}/video.mp4"])
ins, f = [], ""
for j, l in enumerate(L):
    o = f"{TMP}/a{j:03d}.wav"
    tiene = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", l["v"]], capture_output=True, text=True).stdout.strip()
    run((["-ss", f"{l['a']:.3f}", "-i", l["v"]] if tiene else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]) + ["-t", f"{l['d']:.3f}", "-vn", "-ac", "2", "-ar", "48000", o]); ins += ["-i", o]
    f += f"[{j+1}:a]{'volume=-14dB,' if l.get('mudo') else 'loudnorm=I=-18:TP=-2:LRA=9,aresample=48000,'}afade=t=in:d=0.03,afade=t=out:st={l['d'] - .06:.3f}:d=0.06,adelay={int(l['t'] * 1000)}:all=1[a{j}];"
f += "".join(f"[a{j}]" for j in range(len(L))) + f"amix=inputs={len(L)}:normalize=0:duration=longest,apad,atrim=0:{fin:.3f},alimiter=limit=0.9[a]"
run(["-i", f"{TMP}/video.mp4"] + ins + ["-filter_complex", f, "-map", "0:v", "-map", "[a]", "-t", f"{fin:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", P["salida"]])
print(f"{P['salida']}: {fin:.1f} s, {len(W)} planos, {sum(l.get('cruce', 0) > 0 for l in L)} cruces")
