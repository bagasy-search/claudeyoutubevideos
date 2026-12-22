# serie_farm.py (15-dic-2026) — corre EN EL FARM (fab_serie.yml), nunca en la PC.
#   python3 serie_farm.py esc <k>   → escena k de planes.json: charla_lite.py + nov.LOOK → esc_<sNN>.mov (pcm) + esc_<sNN>.json (frases)
#   python3 serie_farm.py fin       → une las escenas en orden, −16 LUFS (LRA 20) → m.mp4 + clips_dur.json
import sys, json, subprocess, os
LOOK = "eq=contrast=1.08:saturation=1.26:gamma=1.06,colorbalance=rh=-0.03:bh=0.03:rm=-0.02:bm=0.02,unsharp=5:5:0.8:5:5:0.0"
PL = json.load(open("planes.json", encoding="utf-8")); FPS = 24; q = lambda t: round(t * FPS) / FPS
def sh(*a): subprocess.run(list(a), check=True)
def dur(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)

if sys.argv[1] == "esc":
    x = PL[int(sys.argv[2])]; e, P = x["esc"], x["plan"]
    A = os.path.abspath   # charla_lite arma la lista del concat dentro de su carpeta _tmp: todo con ruta absoluta
    P["salida"] = A(P["salida"])
    if P.get("apertura"): P["apertura"]["v"] = A(P["apertura"]["v"])
    for l in P["lineas"]:
        l["v"] = A(l["v"])
        if l.get("oye"): l["oye"]["v"] = A(l["oye"]["v"])
    json.dump(P, open(f"plan_{e}.json", "w", encoding="utf-8"), ensure_ascii=False)
    sh("python3", "charla_lite.py", f"plan_{e}.json")
    # 15-dic (Flores 7): si la primera línea es hablada, el audio de charla_lite arranca en 2,65 s (sin silencio delante) y al unir
    # las escenas con -c copy el sonido se adelantaba 2,65 s por escena (31,8 s al final). Se rellena desde 0 y se iguala al largo del video.
    # 15-dic bis: aresample=async + apad sin fin se TRABABA en el ffmpeg 8.0.1 del farm. Ahora: el audio sale a un wav (arranca en su primera
    # muestra), se le pone delante el silencio que falta (inicio del audio − inicio del video) y se rellena/corta al largo exacto del video.
    st = lambda k: float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", f"{k}:0", "-show_entries", "stream=start_time", "-of", "csv=p=0", P["salida"]], capture_output=True, text=True).stdout.strip() or 0)
    dv = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", P["salida"]], capture_output=True, text=True).stdout.strip() or dur(P["salida"]))
    dv = round(dv * FPS) / FPS   # largo justo en cuadros: audio e imagen iguales en cada escena, así no se acumula nada al unir
    ms = max(0, round((st("a") - st("v")) * 1000))
    sh("ffmpeg", "-v", "error", "-y", "-i", P["salida"], "-vn", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", f"a_{e}.wav")
    sh("ffmpeg", "-v", "error", "-y", "-i", P["salida"], "-i", f"a_{e}.wav", "-filter_complex", f"[0:v]{LOOK},fps=24,setsar=1[v];[1:a]adelay={ms}:all=1,apad=whole_dur={dv:.4f}[a]",
       "-map", "[v]", "-map", "[a]", "-t", f"{dv:.4f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
       "-r", "24", "-g", "48", "-keyint_min", "48", "-sc_threshold", "0", "-bf", "0", "-profile:v", "high", "-pix_fmt", "yuv420p",
       "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "12288",
       "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", f"esc_{e}.mov")
    print(e, "audio corrido", ms, "ms → rellenado", flush=True)
    # mismas cuentas de tiempo que charla_lite.py (dónde arranca cada frase dentro de la escena)
    L = P["lineas"]; ap = P.get("apertura"); t = ap["dur"] - .35 if ap else 0.0; F = []
    for i, l in enumerate(L):
        l["d"] = l["b"] - l["a"]; l["t"] = q(t if i == 0 else max(0, L[i - 1]["t"] + L[i - 1]["d"] - l.get("cruce", 0)))
        cid = os.path.splitext(os.path.basename(l["v"]))[0].split("__", 1)[-1]
        F.append([l["t"], l["t"] + l["d"], cid, l.get("quien", cid), l["a"], bool(l.get("mudo"))])
    json.dump({"esc": e, "dur": dur(f"esc_{e}.mov"), "frases": F}, open(f"esc_{e}.json", "w"))
    print(e, "ok", round(dur(f"esc_{e}.mov"), 1), "s")

elif sys.argv[1] == "fin":
    t, T, lista = 0.0, [], ""
    for x in PL:
        e = x["esc"]; J = json.load(open(f"esc_{e}.json")); lista += f"file 'esc_{e}.mov'\n"
        for a, b, cid, quien, s, mudo in J["frases"]:
            T.append([round(t + a, 3), round(t + b, 3), cid, e, 0, "" if mudo else quien, s])
        t += J["dur"]
    open("lista.txt", "w").write(lista)
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "lista.txt", "-c", "copy", "todo.mov")
    json.dump({"clips": T, "dur": round(t, 3)}, open("clips_dur.json", "w"))
    a = subprocess.run(["ffmpeg", "-hide_banner", "-i", "todo.mov", "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=20:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(a[a.rindex("{"):a.rindex("}") + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=20:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    sh("ffmpeg", "-v", "error", "-y", "-i", "todo.mov", "-af", f"{ln},aresample=48000", "-c:v", "copy", "-video_track_timescale", "12288",
       "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "m.mp4")
    print("maestro", round(t, 1), "s,", len(PL), "escenas,", len(T), "frases")
