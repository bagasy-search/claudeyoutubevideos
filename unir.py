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

def flashes(f):   # 13-dic (angel_cero_1): cuadros de la FOTO sobre blanco metidos en el clip (1-2 cuadros)
    # Devuelve (tramos [a,b] de cuadros casi blancos aislados, total de cuadros).
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    fr = [np.frombuffer(raw[i:i + 2304], np.uint8).astype(int) for i in range(0, len(raw) - 2303, 2304)]
    out = []; i = 0
    while i < len(fr):
        if (fr[i] > 200).mean() > 0.55:
            j = i
            while j + 1 < len(fr) and (fr[j + 1] > 200).mean() > 0.55: j += 1
            dp = np.abs(fr[i] - fr[i - 1]).mean() if i > 0 else 99
            dn = np.abs(fr[j] - fr[j + 1]).mean() if j + 1 < len(fr) else 99
            # un tramo que ARRANCA en el cuadro 0 es la foto de referencia de la intro (hasta 2,5 s): se saca siempre
            if i == 0 and (j - i) <= 60: out.append((i, j))
            elif min(dp, dn) > 12 and (j - i) <= 12: out.append((i, j))
            i = j + 1
        else: i += 1
    return out, len(fr)

if sys.argv[1] == "norm":
    k, N = int(sys.argv[2]), int(sys.argv[3]); L = O[k * (len(O) + N - 1) // N:(k + 1) * (len(O) + N - 1) // N]
    os.makedirs("n", exist_ok=True); D = {}
    if not L: json.dump({}, open(f"dur_{k}.json", "w")); print("parte", k, "sin clips"); sys.exit(0)   # 14-dic (angel_cero_1): con pocos clips alguna de las 20 partes queda vacía
    CAP = min(8000, max(1200, int(1700 * 8 * 1000 / (10.05 * len(O))) - 256))   # techo para que el maestro entre en el release (2 GiB)
    def pdur(f, sel=None):
        cmd = ["ffprobe", "-v", "error"] + (["-select_streams", sel] if sel else []) + ["-show_entries", "stream=duration" if sel else "format=duration", "-of", "csv=p=0", f]
        return float(subprocess.check_output(cmd).decode().split()[0])
    def suspenso(f, U):   # 23-dic (creador: «podés poner un sonido de suspenso para aumentar el drama»): U = [[sonido, ini, fin, dB], ...] en segundos del clip, solo en pausas elegidas
        SR = 48000; rd = lambda w: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", w, "-vn", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, 2)
        y = rd(f).copy()
        for q, a, b, db in U:
            z = rd(f"susp_{q}.mp3"); i, j = int(a * SR), min(len(y), int(b * SR)); m = min(j - i, len(z))
            if m < SR // 2: continue
            g = np.ones(m); c = min(int(.25 * SR), m // 3); d = min(int(.9 * SR), m // 3); g[:c] = np.linspace(0, 1, c); g[-d:] = np.linspace(1, 0, d) ** 1.5
            y[i:i + m] += z[:m] * g[:, None] * 10 ** (db / 20)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "s2.wav"], input=np.clip(y, -.98, .98).astype(np.float32).tobytes(), check=True)
        sh("ffmpeg", "-v", "error", "-y", "-i", f, "-i", "s2.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "pcm_s16le", "s.mov"); os.replace("s.mov", f + ".s.mov"); return f + ".s.mov"
    for x in L:
        f = f"clips/{x['id']}.mp4"; s = 1; out = f"n/{x['id']}.mov"
        vd = pdur(f, "v"); fd = dur(f)
        # 12-dic (lost289_1): un asset viejo del release (caché del CDN tras --clobber) trajo piezas enteras de 16-47 s
        # y el maestro salió con el final congelado y en silencio, y audio 0,95 s más corto que el video. Un clip de la
        # fábrica dura ~10 s: si mide otra cosa, se frena acá (nunca se estira ni se rellena).
        if not (3.0 <= vd <= 80.0) or abs(vd - fd) > 0.6: raise SystemExit(f"clip {x['id']}: duración rara (video {vd}s, format {fd}s): asset viejo en el release")
        if x.get("susp"): f = suspenso(f, x["susp"])
        if x.get("vel"):   # novelas-b 28-dic: pausa muerta [a,b] pasada a c segundos: la imagen acelera, del sonido quedan las dos puntas
            fv = []; fa = []; nv = na = 0; p0 = 0.0; q0 = 0.0
            for a_, b_, c_ in x["vel"]:
                fv.append(f"[0:v]trim={p0:.3f}:{a_:.3f},setpts=PTS-STARTPTS[v{nv}]"); nv += 1
                fv.append(f"[0:v]trim={a_:.3f}:{b_:.3f},setpts=(PTS-STARTPTS)*{c_ / (b_ - a_):.5f}[v{nv}]"); nv += 1; p0 = b_
                fa.append(f"[0:a]atrim={q0:.3f}:{a_ + c_ / 2 + .02:.3f},asetpts=PTS-STARTPTS[a{na}]"); na += 1; q0 = b_ - c_ / 2 - .02
            fv.append(f"[0:v]trim=start={p0:.3f},setpts=PTS-STARTPTS[v{nv}]"); nv += 1
            fa.append(f"[0:a]atrim=start={q0:.3f},asetpts=PTS-STARTPTS[a{na}]"); na += 1
            u = "a0"
            for j_ in range(1, na): fa.append(f"[{u}][a{j_}]acrossfade=d=0.04:c1=tri:c2=tri[x{j_}]"); u = f"x{j_}"
            g_ = f"n/{x['id']}_v.mp4"
            sh("ffmpeg", "-v", "error", "-y", "-i", f, "-filter_complex", ";".join(fv + fa) + ";" + "".join(f"[v{j_}]" for j_ in range(nv)) + f"concat=n={nv}:v=1:a=0,fps=24[vo]", "-map", "[vo]", "-map", f"[{u}]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", g_)
            f = g_; vd = pdur(f, "v")
        h = float(x.get("h") or 0); eco = float(x.get("e") or 0)   # 12-dic (lost289_1): recorte de silencio por palabras (orden_clips)
        sf = s + int(round(h * 24))
        # 13-dic (angel_adc15_22m, c127): el detector de cuadro quieto confundió 2 s de toma casi quieta con la
        # foto de referencia y cortó la primera frase. Si orden_clips manda "tope" (inicio de la voz − margen),
        # el recorte NUNCA pasa de ahí: solo puede recortar menos, jamás comerse una palabra.
        cap = x.get("tope")
        if cap is not None: sf = min(sf, max(0, int(round(float(cap) * 24))))
        endf = min(int(round(vd * 24)), int(round(eco * 24)) if eco > 0 else int(round(vd * 24)))
        # 13-dic (angel_cero_1): si el clip trae cuadros de la foto sobre blanco, se sacan por los extremos
        # (el detector de quieto solo veía el arranque): los del principio suben el recorte inicial, los del
        # final bajan el corte final. Nunca se toca el medio (no hay ninguno detectado en el medio).
        fl, ntot = [], 1
        lead = [b for (a, b) in fl if a < 30]
        tail = [a for (a, b) in fl if a > 0.8 * ntot]
        if lead:
            nsf = max(lead) + 1
            if sf < nsf: sf = nsf
        if tail:
            endf = min(endf, min(tail))
        nf = endf - sf   # 12-dic: el largo lo fija el número de cuadros reales del video
        if nf < 24: sf = s; nf = int(round((vd - s / 24) * 24))
        tt = nf / 24
        if x.get("q"):   # novelas-b 28-dic: encuadre fijo en el tramo que se usa (quieta_farm.py)
            import quieta_farm, cv2
            fp = cv2.VideoCapture(f).get(5) or 24
            if quieta_farm.quieta(f, f"n/{x['id']}_q.mp4", int(sf / 24 * fp), int((sf + nf) / 24 * fp) + 1): f = f"n/{x['id']}_q.mp4"
        # 14-dic RÁPIDO: cada clip ya sale con la compresión FINAL (mismos parámetros del maestro) y «fin» solo copia el video.
        #   Antes «fin» recomprimía los 70 min enteros en UNA máquina: 24 de los 31 minutos del armado, y una generación menos de calidad.
        sh("ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"trim=start_frame={sf+int(x.get('hv') or 0)},setpts=PTS-STARTPTS,fps=24,tpad=start_mode=clone:start={int(x.get('hv') or 0)}:stop_mode=clone:stop_duration=1,trim=end_frame={nf},scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1{(','+x['color']) if x.get('color') else ''},format=yuv420p",
           "-af", f"atrim=start={sf / 24:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={float(x.get('g') or 0)}dB,alimiter=limit=.9:level=0,apad,atrim=end_sample={nf * 2000},asetpts=N/SR/TB,afade=t=in:d=0.006,afade=t=out:st={nf / 24 - 0.008:.4f}:d=0.008",   # 14-dic: audio = EXACTO nf cuadros (48000/24 = 2000 muestras)
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", f"{CAP}k", "-bufsize", f"{CAP}k", "-r", "24", "-g", "48", "-keyint_min", "48", "-sc_threshold", "0", "-bf", "0",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "12288", "-c:a", "pcm_s16le", "-ar", "48000", out)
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
    # 24-dic (creador: «que el sonido no se corte»): el fondo de cada toma entra antes y sale después del corte, con su propio sonido
    json.dump([x[0] for x in T[1:]], open("uniones.json", "w")); sh("python3", "puentes.py", "todo.mov", "voz.wav", "uniones.json")
    a = subprocess.run(["ffmpeg", "-hide_banner", "-i", "voz.wav", "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(a[a.rindex("{"):a.rindex("}") + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000")
    # 12-dic (lost289_1): el concat deja el audio ~1 s más corto que el video (check_entrega lo frena). El audio del maestro
    # se rellena con apad y se corta con -t a la duración REAL del video del concat.
    def pdur2(f, sel):
        return float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", sel, "-show_entries", "stream=duration", "-of", "csv=p=0", f]).decode().split()[0])
    vdur, adur = pdur2("todo.mov", "v"), pdur2("todo.mov", "a")
    print(f"todo.mov: video {vdur:.3f} s · audio {adur:.3f} s")
    # 13-dic (angel_desde_adc13): un asset del release tiene tope 2 GiB. El maestro de 91 min salió >2 GiB,
    # gh dio HTTP 422 y el job igual decía "success" (el bucle de subida se comía el error). Ahora el encode
    # lleva un techo de bitrate calculado para que el mp4 entero entre en ~1,75 GB; en novelas cortas
    # (≤40 min) el techo queda en 8 Mbps y NO muerde: manda el crf 18 de siempre.
    cap_v = min(8000, max(1200, int(1750 * 8 * 1000 / vdur) - 256))
    print(f"techo de bitrate del maestro: {cap_v} kbps de video")
    # ⛔⛔ 14-dic (el creador: «hay un sonido feo de fondo… constante, es molesto»): PROHIBIDO sumar ruido, fondo de sala o cualquier
    # sonido que no venga en los clips. Del 13 al 14-dic se sumaba ruido blanco (-48 dB) para que la compuerta no marcara silencios.
    sh("ffmpeg", "-v", "error", "-y", "-i", "todo.mov", "-i", "voz.wav", "-map", "0:v", "-map", "1:a", "-af", f"{ln},apad", "-t", f"{vdur:.3f}",
       "-c:v", "copy", "-video_track_timescale", "12288", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "m.mp4")
    mv, ma = pdur2("m.mp4", "v"), pdur2("m.mp4", "a")
    if abs(mv - ma) > 0.3 or abs(dur("m.mp4") - vdur) > 0.35: raise SystemExit(f"maestro desalineado: video {mv}s audio {ma}s (todo.mov {vdur}s)")
    esc = sorted({c[3] for c in T})
    print("maestro", round(dur("m.mp4"), 2), "s · video", round(mv, 2), "audio", round(ma, 2), "·", len(T), "clips ·", len(esc), "escenas")
