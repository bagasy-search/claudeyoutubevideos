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
# 07-dic: el fondo baja PAREJO y despacio (antes bombeaba hasta -40 dB por frase: 122 saltos en Boots) y SIN ruido de relleno en las pausas.
gm = np.zeros(n)
for i in range(n):
    a, b = max(0, i - 15), min(n, i + 16); q = voz[a:b]
    if q.sum() < 3: continue
    mm = np.percentile(M[a:b], 70); gm[i] = np.clip(max(np.percentile(V2[a:b][q], 70) - 18 - mm, min(0, -41 - mm)), -14, 0)
gm = np.array([gm[max(0, i - 8):i + 9].min() for i in range(n)])
K = np.hanning(23); K /= K.sum(); gm = np.convolve(np.pad(gm, 11, "edge"), K, "valid"); K = np.hanning(5); K /= K.sum(); gv = np.convolve(np.pad(gv, 2, "edge"), K, "valid")
t = np.arange(N) / H - .5; up = lambda g: (10 ** (np.interp(t, np.arange(n), g) / 20))[:, None]
# 07-dic (Grandma v4: 8 silencios bajo -45 dB): en las pausas que caen bajo -42 dB se SUBE la misma música (hasta +10 dB) en ~0,25 s; donde suena la voz no cambia.
vv = np.convolve(voz.astype(float), np.ones(3), "same") > 0          # voz ±0,1 s (Grandma: pausas de 0,5 s no se levantaban)
Dt = 10 * np.log10(10 ** ((V2) / 10) * vv + 10 ** ((M + gm) / 10) + 1e-12)
alza = (~vv) & (Dt < -42)
gm2 = np.where(alza, np.minimum(10, gm + (-40 - Dt)), gm); gm2 = np.minimum(gm2, np.where(vv, gm, 10))   # hasta +10 dB: se sube la MISMA música, nunca ruido
K = np.hanning(5); K /= K.sum(); gm = np.minimum(np.convolve(np.pad(gm2, 2, "edge"), K, "valid"), np.where(vv, gm, 10))
o = v * up(gv) + m * up(gm)
D = db(o); sf.write("remix.wav", o * min(1, .98 / np.abs(o).max()), sr, subtype="PCM_24")
print("voz mediana", round(T, 1), "planos", len(S), "ganancia voz", round(gv.min(), 1), round(gv.max(), 1), "fondo min", round(gm.min(), 1), "cuadros bajo -45 (sin relleno)", int((D < -45).sum()), "pausas levantadas", int(alza.sum()))
