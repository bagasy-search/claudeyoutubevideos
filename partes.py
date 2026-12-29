# EN EL FARM (entregar.yml / calidad_r.yml). python3 partes.py cortar mix.wav <n s> · partes.py unir <dir de partes separadas> mix.wav
# Parte el audio en trozos con 3 s de margen a cada lado, cada runner separa uno (demucs) y acá se vuelven a unir exactos, con fundido de 20 ms.
import sys, os, json, math, glob, numpy as np, soundfile as sf
M = 3.0
if sys.argv[1] == "cortar":
    x = sf.info(sys.argv[2]); L = float(sys.argv[3]); n = max(1, round(x.duration / L)); L = x.duration / n; os.makedirs("trozos", exist_ok=True)
    for k in range(n):
        a = max(0, int((k * L - M) * x.samplerate)); b = min(x.frames, int(((k + 1) * L + M) * x.samplerate)); d, sr = sf.read(sys.argv[2], start=a, stop=b); sf.write(f"trozos/t{k:02d}.wav", d, sr)
    print(json.dumps([f"t{k:02d}" for k in range(n)]))
else:
    D, mix = sys.argv[2:4]; x = sf.info(mix); sr, N = x.samplerate, x.frames; P = sorted(glob.glob(D + "/**/vocals.wav", recursive=True)); n = len(P); L = x.duration / n; F = int(.02 * sr); os.makedirs("sep/htdemucs/mix", exist_ok=True)
    assert n and [os.path.basename(os.path.dirname(p)) for p in P] == [f"t{k:02d}" for k in range(n)], P
    for s in ("vocals", "no_vocals"):
        o = np.zeros((N, 2), "float32")
        for k, p in enumerate(P):
            d, _ = sf.read(p.replace("vocals.wav", s + ".wav"), dtype="float32", always_2d=True); a0 = max(0, int((k * L - M) * sr)); i = int(k * L * sr) if k else 0; j = N if k == n - 1 else int((k + 1) * L * sr)
            i1, j1 = (i - F // 2 if k else 0), (min(N, j + F // 2)); w = np.ones(j1 - i1, "float32")
            if k: w[:F] = np.linspace(0, 1, F)
            if k < n - 1: w[-F:] = np.linspace(1, 0, F)
            q = d[i1 - a0:j1 - a0]; q = np.pad(q, ((0, len(w) - len(q)), (0, 0))); o[i1:j1] += q * w[:, None]
        sf.write(f"sep/htdemucs/mix/{s}.wav", o, sr, subtype="PCM_24")
    print("unidas", n, "partes", round(N / sr, 2), "s")
