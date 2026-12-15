# sincronia_todos.py MP4 CLIPS_DUR.json CARPETA_CLIPS → mide voz contra labios en CADA clip (sincronia.py mira solo 9 puntos). 14-dic
# Fuera de ±0,10 s = MAL. Los planos casi quietos no permiten medir la imagen: van como «quieto» y no cuentan.
import json, subprocess, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
M, J, DC = sys.argv[1:4]; V = json.load(open(J, encoding="utf8"))["clips"]
def ff(f, ss, t, *o):
    return subprocess.run(["ffmpeg", "-v", "error", "-threads", "2"] + (["-ss", f"{ss:.3f}"] if ss else []) + (["-t", f"{t:.3f}"] if t else []) + ["-i", f, *o, "-"], capture_output=True).stdout
def au(f, ss=0, t=None): return np.frombuffer(ff(f, ss, t, "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le"), np.float32)
def vi(f, ss=0, t=None): return np.frombuffer(ff(f, ss, t, "-an", "-vf", "fps=24,scale=96:54,format=gray", "-f", "rawvideo"), np.uint8).reshape(-1, 54, 96).astype(np.float32)
def uno(v):
    a, b, cid = v[0], v[1], v[2]; f = f"{DC}/{cid}.mp4"; k0 = round(a * 24); a0 = k0 / 24
    x = au(f); s = max(0, a - 3); y = au(M, s, b - a + 6); n = len(x) + len(y)
    c = np.fft.irfft(np.fft.rfft(y, n) * np.conj(np.fft.rfft(x, n)), n); k = int(np.argmax(np.abs(c))); k = k - n if k > n / 2 else k
    au0 = a0 - (s + k / 8000)                       # segundo del clip original que suena al empezar
    X = vi(f); Y = vi(M, a0 + .5, min(4.0, b - a - .8)); P = []
    for j in range(len(X) - len(Y) + 1): P.append(np.abs(X[j:j + len(Y)] - Y).mean())
    P = np.array(P); j = int(P.argmin()); lejos = P[[q for q in range(len(P)) if abs(q - j) >= 3]] if len(P) > 6 else np.array([0])
    claro = lejos.min() > P[j] * 1.25 + .05 if len(lejos) else False
    return a, cid, round((j / 24 - .5) - au0, 2), bool(claro)
with ThreadPoolExecutor(3) as ex: R = list(ex.map(uno, V))
mal = [(f"{int(a // 60)}:{a % 60:04.1f}", c, d) for a, c, d, q in R if q and abs(d) > .10]; qu = [c for a, c, d, q in R if not q]
med = [d for a, c, d, q in R if q]
print(f"clips {len(R)} · medidos {len(med)} · quietos {len(qu)} · máximo {max(med, key=abs) if med else None} s · promedio final {np.mean(med[-10:]):+.3f}")
print("quietos:", [(c, d) for a, c, d, q in R if not q and abs(d) > .10])
print("TODOS", "MAL" if mal else "bien", mal)
