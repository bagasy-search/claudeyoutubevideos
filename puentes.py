# 24-dic (creador: «que el sonido no se corte, en cada cambio de toma se corta en seco»): en cada corte, el fondo de la toma
# siguiente entra antes y el de la anterior sale después, en rampa. Usa SOLO el fondo propio de esas dos tomas (nada agregado de afuera).
#   python3 puentes.py <video o audio> <salida.wav> [uniones.json = segundos donde empieza cada clip]
import json, subprocess, sys, re
import numpy as np
SR = 48000; F = SR // 50      # cuadros de 20 ms
def cortes(f):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", f, "-an", "-vf", "scale=320:-2,select='gt(scene,0.18)',showinfo", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    return [float(x) for x in re.findall(r"pts_time:([0-9.]+)", e)]
def puentes(y, C, U):
    m = y.mean(1); n = len(m) // F
    db = 20 * np.log10(np.sqrt((m[:n * F].reshape(n, F) ** 2).mean(1)) + 1e-6)
    T = sorted([(t, 1) for t in U] + [(t, 0) for t in C if all(abs(t - u) > .12 for u in U)]); T = [x for x in T if .3 < x[0] < len(m) / SR - .3]
    out = y.copy(); hechos = 0; inf = []
    def fondo(a, b, desde_fin):      # el tramo quieto (>=0,24 s) más cercano al corte, dentro de [a,b] en cuadros
        w = 12
        if b - a < w: return None
        d = db[a:b]; piso = np.percentile(d, 10); K = [i for i in range(len(d) - w + 1) if d[i:i + w].max() < piso + 7]
        if not K: return None
        i = K[-1] if desde_fin else K[0]; j = i + w      # se estira mientras siga quieto
        while (i > 0 if desde_fin else j < len(d)) and j - i < 60 and (d[i - 1] if desde_fin else d[j]) < piso + 7:
            if desde_fin: i -= 1
            else: j += 1
        nv = 10 * np.log10((10 ** (d[i:j] / 10)).mean())
        return None if nv > -30 else (nv, y[(a + i) * F:(a + j) * F])
    def tela(z, L, N):               # estira el fondo sin costura: tramos con fundido cruzado
        c = min(len(z) // 3, int(.08 * SR)); g = np.linspace(0, 1, c)[:, None]; r = z.copy()
        while len(r) < N:
            r = np.concatenate([r[:-c], r[-c:] * np.sqrt(1 - g) + z[:c] * np.sqrt(g), z[c:]])
        return r[:N]
    for k, (t, union) in enumerate(T):
        q = int(round(t * SR)); fq = q // F
        a0 = max(0, int((T[k - 1][0] if k else 0) * 50) + 2, fq - 125); b1 = min(n, int((T[k + 1][0] if k + 1 < len(T) else 1e9) * 50) - 2, fq + 125)
        A = fondo(a0, fq - 1, True); B = fondo(fq + 2, b1, False)
        if not A or not B: continue
        dif = B[0] - A[0]
        if not union and abs(dif) < 3: continue
        N = int((1.1 if abs(dif) > 8 else .7) * SR); hechos += 1; inf.append((round(t, 2), union, round(A[0]), round(B[0])))
        p = np.sin(np.linspace(0, np.pi / 2, N))[:, None] ** 2
        i = max(0, q - N); out[i:q] += (tela(B[1], 0, N) * p)[N - (q - i):]      # el de la toma siguiente entra antes
        j = min(len(out), q + N); out[q:j] += (tela(A[1], 0, N) * p[::-1])[:j - q]   # el de la anterior sale después
    return out, hechos, inf
if __name__ == "__main__":
    f, w = sys.argv[1], sys.argv[2]; U = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else []
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vn", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)
    o, h, inf = puentes(y, [] if len(sys.argv) > 3 else cortes(f), U); print("puentes de sonido:", h, inf[:12])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", w], input=np.clip(o, -.98, .98).astype(np.float32).tobytes(), check=True)
