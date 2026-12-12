# Corre EN EL FARM (GitHub Actions). Método Alas 1: los clips de Muse enteros, uno tras otro, + cama de música por escena.
#   python3 unir.py norm <k> <n>   → normaliza su parte de los clips (sin el cuadro de referencia del arranque) → parte_k.mp4 + dur_k.json
#   python3 unir.py fin            → concat de las partes + voz + música → m.mp4 (maestro), clips_dur.json
# orden.json: [{"id","escena","musica"}] en orden. Clips en clips/<id>.mp4, música en musica/*.mp3.
import json, os, subprocess, sys, glob, random
import numpy as np
O = json.load(open("orden.json"))
def sh(*a): subprocess.run(a, check=True)
def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode().strip())

def arranque(f):   # cuadros quietos del arranque = la foto de referencia de Muse (igual que kit_novela/entregar.py)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-t", "2", "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    fr = [np.frombuffer(raw[i:i + 2304], np.uint8).astype(int) for i in range(0, len(raw) - 2303, 2304)]
    n = 0
    while n + 1 < len(fr) and np.abs(fr[n + 1] - fr[n]).mean() < 1.0: n += 1
    return n + 1 if n else 0

if sys.argv[1] == "norm":
    k, N = int(sys.argv[2]), int(sys.argv[3]); L = O[k * (len(O) + N - 1) // N:(k + 1) * (len(O) + N - 1) // N]
    os.makedirs("n", exist_ok=True); D = {}
    for x in L:
        f = f"clips/{x['id']}.mp4"; s = arranque(f); out = f"n/{x['id']}.mp4"
        vd = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", f]).decode().split()[0])
        tt = max(0.5, vd - s / 24)   # 12-dic: -shortest con apad alargaba 18 clips (c106 de 4,7 a 30,5 s, cuadro congelado y silencio): el largo lo fija el video
        sh("ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"trim=start_frame={s},setpts=PTS-STARTPTS,fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p",
           "-af", f"atrim=start={s / 24:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad", "-t", f"{tt:.3f}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "48", "-c:a", "pcm_s16le", "-ar", "48000", f.replace("clips/", "n/").replace(".mp4", ".mov"))
        D[x["id"]] = [round(dur(f"n/{x['id']}.mov"), 3), round(s / 24, 3)]
    open(f"n{k}.txt", "w").write("".join(f"file 'n/{x['id']}.mov'\n" for x in L))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"n{k}.txt", "-c", "copy", f"parte_{k}.mov")
    json.dump(D, open(f"dur_{k}.json", "w"))
    print("parte", k, len(L), "clips", round(sum(v[0] for v in D.values()), 1), "s")

if sys.argv[1] == "fin":
    D = {}
    for f in sorted(glob.glob("dur_*.json")): D.update(json.load(open(f)))
    partes = sorted(glob.glob("parte_*.mov"), key=lambda p: int(p.split("_")[1].split(".")[0]))
    open("p.txt", "w").write("".join(f"file '{p}'\n" for p in partes))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "p.txt", "-c", "copy", "todo.mov")
    # línea de tiempo por clip y por escena
    t = 0; T = []
    for x in O: T.append([round(t, 3), round(t + D[x["id"]][0], 3), x["id"], x["escena"], x.get("musica", "tension"), x.get("quien"), D[x["id"]][1]]); t += D[x["id"]][0]
    json.dump({"clips": T, "dur": round(t, 3)}, open("clips_dur.json", "w"))
    # 11-dic (decisión del creador): montaje IDÉNTICO a Alas 1 — clips enteros en orden con su propio sonido (voz + AMB de Muse),
    # SIN música agregada, golpes ni montaje fino. Solo volumen normalizado a −16 LUFS (dos pasadas) y formato de entrega Bagasy.
    a = subprocess.run(["ffmpeg", "-hide_banner", "-i", "todo.mov", "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(a[a.rindex("{"):a.rindex("}") + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
    sh("ffmpeg", "-v", "error", "-y", "-i", "todo.mov", "-map", "0:v", "-map", "0:a", "-af", ln, "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", "24",
       "-g", "48", "-keyint_min", "48", "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "m.mp4")
    esc = sorted({c[3] for c in T})
    print("maestro", round(dur("m.mp4"), 2), "s ·", len(T), "clips ·", len(esc), "escenas")
