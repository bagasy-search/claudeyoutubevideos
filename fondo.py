# fondo.py CARPETA → ¿el montaje agregó ruido? Compara el agudo (2-8 kHz) de las pausas del mp4 armado contra las mismas pausas del clip original, descontando la ganancia. 14-dic
# MAL si la mediana pasa 2 dB (el ruido blanco del 13-14 dic daba ~15-30).
import sys, os, json, subprocess, numpy as np
d = sys.argv[1].rstrip("/"); n = os.path.basename(d); C = json.load(open(f"{d}/entrega/{n}_clips_dur.json", encoding="utf-8"))["clips"]; R = []
def aud(f, s, t): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{s:.3f}", "-t", f"{t:.3f}", "-i", f, "-vn", "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
def esp(x): N = 2048; w = np.hanning(N); return np.array([np.abs(np.fft.rfft(x[i:i + N] * w)) ** 2 for i in range(0, len(x) - N, 1024)])
fr = np.fft.rfftfreq(2048, 1 / 24000); hi = (fr > 2000) & (fr < 8000); lo = (fr > 150) & (fr < 8000)
for x in C[::max(1, len(C) // 24)]:
    A = esp(aud(f"{d}/entrega/{n}_entrega.mp4", x[0], x[1] - x[0])); B = esp(aud(f"{d}/prod/clips/{x[2]}.mp4", x[6], x[1] - x[0])); k = min(len(A), len(B)); A, B = A[:k], B[:k]; e = B[:, lo].sum(1)
    v, q = e >= np.percentile(e, 70), e <= np.percentile(e, 20); g = 10 * np.log10(A[v][:, lo].sum() / B[v][:, lo].sum())
    R.append((round(10 * np.log10((A[q][:, hi].sum() + 1e-12) / (B[q][:, hi].sum() + 1e-12)) - g, 1), x[2]))
m = float(np.median([r[0] for r in R])); print(n, "ruido agregado en las pausas (dB, mediana):", round(m, 1), "· peor", sorted(R)[-3:], "· VEREDICTO", "MAL" if m > 2 else "bien")
