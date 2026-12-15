# golpes.py CARPETA → golpes cortos pegados al corte: sonido a volumen de voz en los últimos 0,06 s de un clip, después de silencio y que se apaga al empezar el siguiente. Mide el mp4 armado. 14-dic (Alas 9, 0:07,75)
import sys, os, json, subprocess, numpy as np
d = sys.argv[1].rstrip("/"); n = os.path.basename(d)
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{d}/entrega/{n}_entrega.mp4", "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout, np.int16).astype(np.float32) / 32768
m = len(x) // 80; r = 20 * np.log10(np.sqrt((x[:m * 80].reshape(m, 80) ** 2).mean(1)) + 1e-6)   # 5 ms
C = json.load(open(f"{d}/entrega/{n}_clips_dur.json", encoding="utf-8"))["clips"]; R = []
for k, (a, b, cid, *_) in enumerate(C[:-1]):
    j = round(b * 200); v = np.percentile(r[round(a * 200):j], 85)
    fin = r[j - 12:j + 1]; antes = np.median(r[j - 28:j - 12]); desp = np.median(r[j + 3:j + 12])
    if fin.max() > v - 12 and fin.max() - antes > 14 and fin.max() - desp > 14: R.append((cid, f"{int(b // 60)}:{b % 60:05.2f}", f"pico {fin.max():.0f}", f"antes {antes:.0f}", f"después {desp:.0f}", f"voz {v:.0f}"))
print(n, "golpes en el corte:", len(R))
for t in R: print("  ", *t)
