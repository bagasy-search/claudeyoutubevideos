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
    # 13-dic (angel_cero_1, revisor API): algunos clips (Muse y Meta) arrancan con 1-2 cuadros de la FOTO sobre
    # blanco que NO son quietos (el clip ya se mueve al segundo cuadro): el detector de quieto no los veía y
    # quedaba un flash blanco en el corte. Se recortan los cuadros iniciales casi blancos (luma alta y pareja),
    # solo al arranque y con tope de 0,25 s para no comerse una escena clara.
    nw = 0
    while nw < min(len(fr), 6) and fr[nw].mean() > 190 and fr[nw].std() < 30: nw += 1
    if nw and nw < len(fr) and not (fr[nw].mean() > 190 and fr[nw].std() < 30): n = max(n, nw)
    return n + 1 if n else 0

def flashes(f, sf):   # 13-dic (angel_cero_1): cuadros de la FOTO sobre blanco metidos en medio del clip
    # (el detector de quieto solo mira el arranque). Devuelve tramos [a,b] de cuadros casi blancos aislados.
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    fr = [np.frombuffer(raw[i:i + 2304], np.uint8).astype(int) for i in range(0, len(raw) - 2303, 2304)]
    out = []; i = 0
    while i < len(fr):
        if (fr[i] > 200).mean() > 0.55:
            j = i
            while j + 1 < len(fr) and (fr[j + 1] > 200).mean() > 0.55: j += 1
            dp = np.abs(fr[i] - fr[i - 1]).mean() if i > 0 else 99
            dn = np.abs(fr[j] - fr[j + 1]).mean() if j + 1 < len(fr) else 99
            if min(dp, dn) > 12 and (j - i) <= 12 and i >= sf: out.append((i, j))
            i = j + 1
        else: i += 1
    return out

if sys.argv[1] == "norm":
    k, N = int(sys.argv[2]), int(sys.argv[3]); L = O[k * (len(O) + N - 1) // N:(k + 1) * (len(O) + N - 1) // N]
    os.makedirs("n", exist_ok=True); D = {}
    def pdur(f, sel=None):
        cmd = ["ffprobe", "-v", "error"] + (["-select_streams", sel] if sel else []) + ["-show_entries", "stream=duration" if sel else "format=duration", "-of", "csv=p=0", f]
        return float(subprocess.check_output(cmd).decode().split()[0])
    for x in L:
        f = f"clips/{x['id']}.mp4"; s = arranque(f); out = f"n/{x['id']}.mov"
        vd = pdur(f, "v"); fd = dur(f)
        # 12-dic (lost289_1): un asset viejo del release (caché del CDN tras --clobber) trajo piezas enteras de 16-47 s
        # y el maestro salió con el final congelado y en silencio, y audio 0,95 s más corto que el video. Un clip de la
        # fábrica dura ~10 s: si mide otra cosa, se frena acá (nunca se estira ni se rellena).
        if not (3.0 <= vd <= 15.0) or abs(vd - fd) > 0.6: raise SystemExit(f"clip {x['id']}: duración rara (video {vd}s, format {fd}s): asset viejo en el release")
        h = float(x.get("h") or 0); eco = float(x.get("e") or 0)   # 12-dic (lost289_1): recorte de silencio por palabras (orden_clips)
        sf = s + int(round(h * 24))
        # 13-dic (angel_adc15_22m, c127): el detector de cuadro quieto confundió 2 s de toma casi quieta con la
        # foto de referencia y cortó la primera frase. Si orden_clips manda "tope" (inicio de la voz − margen),
        # el recorte NUNCA pasa de ahí: solo puede recortar menos, jamás comerse una palabra.
        cap = x.get("tope")
        if cap is not None: sf = min(sf, max(0, int(round(float(cap) * 24))))
        endf = min(int(round(vd * 24)), int(round(eco * 24)) if eco > 0 else int(round(vd * 24)))
        nf = endf - sf   # 12-dic: el largo lo fija el número de cuadros reales del video
        if nf < 24: sf = s; nf = int(round((vd - s / 24) * 24))
        tt = nf / 24
        fl = flashes(f, sf)
        VF = f"trim=start_frame={sf},setpts=PTS-STARTPTS,fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
        AF = f"atrim=start={sf / 24:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,apad"
        if fl:
            fc = "[0:v]split[a][b];"; prev = "a"
            for q, (a, b) in enumerate(fl):
                rep = a - 1 if a > 0 else b + 1   # un flash en el primer cuadro se reemplaza por el siguiente (ya es el lugar)
                fc += f"[{prev}][b]freezeframes=first={a}:last={b}:replace={rep}[x{q}];"; prev = f"x{q}"
            fc += f"[{prev}]{VF}[v];[0:a]{AF}[a]"
            sh("ffmpeg", "-v", "error", "-y", "-i", f, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-frames:v", str(nf), "-t", f"{tt:.3f}",
               "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "48", "-c:a", "pcm_s16le", "-ar", "48000", out)
        else:
            sh("ffmpeg", "-v", "error", "-y", "-i", f, "-vf", VF, "-af", AF, "-frames:v", str(nf), "-t", f"{tt:.3f}",
               "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", "48", "-c:a", "pcm_s16le", "-ar", "48000", out)
        d = dur(out)
        if not (tt - 0.35 <= d <= tt + 0.35): raise SystemExit(f"clip {x['id']}: salió {d}s de {tt}s esperados")
        D[x["id"]] = [round(d, 3), round(sf / 24, 3)]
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
    # 12-dic (lost289_1): el concat deja el audio ~1 s más corto que el video (check_entrega lo frena). El audio del maestro
    # se rellena con apad y se corta con -t a la duración REAL del video del concat.
    def pdur2(f, sel):
        return float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", sel, "-show_entries", "stream=duration", "-of", "csv=p=0", f]).decode().split()[0])
    vdur, adur = pdur2("todo.mov", "v"), pdur2("todo.mov", "a")
    print(f"todo.mov: video {vdur:.3f} s · audio {adur:.3f} s")
    sh("ffmpeg", "-v", "error", "-y", "-i", "todo.mov", "-map", "0:v", "-map", "0:a", "-af", ln + ",apad", "-t", f"{vdur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", "24",
       "-g", "48", "-keyint_min", "48", "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "m.mp4")
    mv, ma = pdur2("m.mp4", "v"), pdur2("m.mp4", "a")
    if abs(mv - ma) > 0.3 or abs(dur("m.mp4") - vdur) > 0.35: raise SystemExit(f"maestro desalineado: video {mv}s audio {ma}s (todo.mov {vdur}s)")
    esc = sorted({c[3] for c in T})
    print("maestro", round(dur("m.mp4"), 2), "s · video", round(mv, 2), "audio", round(ma, 2), "·", len(T), "clips ·", len(esc), "escenas")
