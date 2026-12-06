# Separa voz / fondo del master (demucs), empareja la voz plano por plano y baja el fondo mientras se habla (>=17 dB debajo). 06-dic lp01
import json, glob, numpy as np, soundfile as sf
E = json.load(open("edl.json")); C = json.load(open("captions.json"))
v, sr = sf.read(glob.glob("sep/htdemucs/mix/vocals.wav")[0]); m, _ = sf.read(glob.glob("sep/htdemucs/mix/no_vocals.wav")[0])
N = min(len(v), len(m)); v, m = v[:N], m[:N]; H = int(sr * .1); n = N // H; k = (N / sr) / E["dur"]
db = lambda x: 10 * np.log10((x[:n * H].mean(1).reshape(n, H) ** 2).mean(1) + 1e-12)
V, M = db(v), db(m); hab = np.zeros(n, bool)
for c in C:
    if c["text"].strip(): hab[int(c["startMs"] / 100):int(c["endMs"] / 100) + 1] = True
voz = hab & (V > -45)
# ganancia de voz por plano hacia la mediana (tope +8/-5 dB)
S = []
for x in E["audio"]:
    if not x[4]: continue
    a, b = int(x[0] * k * 10), min(n, int(x[1] * k * 10)); q = voz[a:b]
    if q.sum() >= 8: S.append((a, b, np.percentile(V[a:b][q], 80)))
T = np.median([s[2] for s in S]); gv = np.zeros(n)
for a, b, p in S: gv[a:b] = np.clip((T - p) * .8, -5, 8)
V2 = V + gv
# fondo: objetivo por ventana de 1,5 s donde se habla
gm = np.zeros(n)
for i in range(n):
    a, b = max(0, i - 7), min(n, i + 8); q = voz[a:b]
    if q.sum() < 3: continue
    gm[i] = np.clip(np.percentile(V2[a:b][q], 70) - 17 - np.percentile(M[a:b], 70), -40, 0)
gm = np.array([gm[max(0, i - 3):i + 4].min() for i in range(n)])
K = np.hanning(9); K /= K.sum(); gm = np.convolve(np.pad(gm, 4, "edge"), K, "valid"); K = np.hanning(5); K /= K.sum(); gv = np.convolve(np.pad(gv, 2, "edge"), K, "valid")
t = np.arange(N) / H - .5; up = lambda g: (10 ** (np.interp(t, np.arange(n), g) / 20))[:, None]
o = v * up(gv) + m * up(gm)
# piso: nunca silencio muerto en las pausas (tono muy bajo filtrado, ~-41 dBFS solo donde el total cae)
D = db(o); rng = np.random.default_rng(1); w = np.cumsum(rng.standard_normal(N)); w -= np.convolve(w, np.ones(400) / 400, "same"); w /= np.sqrt((w ** 2).mean())
piso = np.where(D < -42, -41.0, -80.0); K = np.hanning(7); K /= K.sum(); piso = np.convolve(np.pad(piso, 3, "edge"), K, "valid")
o = o + w[:, None] * up(piso); sf.write("remix.wav", o * min(1, .98 / np.abs(o).max()), sr, subtype="PCM_24")
print("voz mediana", round(T, 1), "planos", len(S), "ganancia voz", round(gv.min(), 1), round(gv.max(), 1), "fondo min", round(gm.min(), 1), "cuadros con piso", int((D < -42).sum()))
