# Compuerta de subida (06-dic-2026) — la parte que corre EN EL FARM (compuerta.yml). Nunca en la PC.
#   python3 compuerta_farm.py audio <mp4> <salida.mp3>                       → audio 16 kHz mono para Groq (lo hace la PC con asr_groq.py)
#   python3 compuerta_farm.py medir <mp4> <edl.json|-> <salida.json>         → duraciones, huecos de cuadros (pts), negro, congelado, volumen
#   python3 compuerta_farm.py hojas <mp4> <edl.json> <captions.json> <dir>   → hojas/plano_sNN.jpg: un cuadro por plano con lo que se OYE ahí
import sys, os, json, re, subprocess, math

def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

def audio(mp4, out):
    r = sh(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", out])
    if r.returncode: sys.exit(r.stderr[-800:])

def medir(mp4, edlf, out):
    R = {"fallos": [], "avisos": [], "datos": {}}
    E = json.load(open(edlf, encoding="utf-8")) if edlf != "-" and os.path.exists(edlf) else None
    # ---- streams
    st = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,r_frame_rate,width,height:format=duration", "-of", "json", mp4]).stdout)
    V = next(s for s in st["streams"] if s["codec_type"] == "video"); A = next((s for s in st["streams"] if s["codec_type"] == "audio"), None)
    fdur = float(st["format"]["duration"])
    # ---- pts de cada cuadro (sin decodificar): un hueco = el audio sigue y no hay imagen (Placa Federal 3: 5 s)
    pk = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,duration_time", "-of", "csv=p=0", mp4]).stdout.split()
    pts = sorted(float(l.split(",")[0]) for l in pk if l.split(",")[0] not in ("", "N/A"))
    dfr = (lambda a, b: float(a) / float(b))(*V["r_frame_rate"].split("/")); paso = 1 / dfr if dfr else 1 / 24
    vdur = (pts[-1] + paso - pts[0]) if pts else 0.0
    adur = float(A["duration"]) if A and A.get("duration") else None
    R["datos"].update(cuadros=len(pts), fps=round(dfr, 3), dur_formato=round(fdur, 3), dur_video=round(vdur, 3), dur_audio=adur and round(adur, 3))
    if not A: R["fallos"].append("NO HAY PISTA DE AUDIO")
    elif abs(vdur - adur) > 0.3: R["fallos"].append(f"(a) duración: video {vdur:.2f} s ≠ audio {adur:.2f} s (dif {vdur - adur:+.2f} s, máximo ±0,3)")
    esc = [e for e in (E or {}).get("escenas", [])]
    def escena_de(t):
        return next((e[0] for e in esc if e[1] - 0.05 <= t < e[2] + 0.05), "?")
    if E:
        plan = E["dur"]; R["datos"]["dur_plan"] = plan
        if adur and abs(adur - plan) > 0.6: R["fallos"].append(f"(a) duración: el mp4 dura {adur:.2f} s y el plan de escenas suma {plan:.2f} s (dif {adur - plan:+.2f} s): alguna escena salió más larga/corta en el farm")
    huecos = []
    for a, b in zip(pts, pts[1:]):
        if b - a > 0.2: huecos.append([round(a, 3), round(b, 3), round(b - a - paso, 3)])
    if pts and pts[0] > 0.2: huecos.insert(0, [0.0, round(pts[0], 3), round(pts[0], 3)])
    R["datos"]["huecos"] = huecos
    for a, b, d in huecos:
        msg = f"hueco de imagen {a // 60:.0f}:{a % 60:04.1f}→{b // 60:.0f}:{b % 60:04.1f} ({d:.2f} s sin cuadros, escena {escena_de(a)}) — el audio sigue y no hay video"
        (R["fallos"] if d > 0.5 else R["avisos"]).append("(b) " + msg)
    # ---- por escena: cuánto video hay de verdad en cada tramo de escena del plan
    por = []
    for sid, a, b in esc:
        n = sum(1 for t in pts if a <= t < b); cub = n * paso; falta = (b - a) - cub
        por.append([sid, round(b - a, 2), round(cub, 2), round(falta, 2)])
        if falta > 0.5: R["fallos"].append(f"(a) escena {sid}: el plan dura {b - a:.2f} s y en el mp4 hay {cub:.2f} s de cuadros en ese tramo (faltan {falta:.2f} s)")
    R["datos"]["por_escena"] = por
    # ---- una pasada de decodificación: negro + congelado + volumen por cuarto de segundo
    vol_txt = os.path.join(os.path.dirname(os.path.abspath(out)) or ".", "vol.txt")
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-vf", "blackdetect=d=0.3:pix_th=0.10:pic_th=0.98,freezedetect=n=0.002:d=0.25",
            "-af", f"aresample=48000,asetnsamples=n=12000:p=0,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file={vol_txt}",
            "-f", "null", "-"])
    log = r.stderr
    tit = next(([e[1], e[2]] for e in esc if e[0] == "titulo"), None)
    fund = [[max(0, adur or fdur) - 3.0, (adur or fdur) + 1]]   # fundido final a negro (capitulo.py: imagen 1,8 s, sonido 3 s)
    extra = os.environ.get("FUNDIDOS")   # fundidos marcados a mano: "a-b,a-b"
    if extra:
        for x in extra.split(","):
            a, b = x.split("-"); fund.append([float(a), float(b)])
    def dentro(a, b, vs, tol=0.35):
        return any(a >= v[0] - tol and b <= v[1] + tol for v in vs)
    negros = [[float(a), float(b), float(d)] for a, b, d in re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", log)]
    R["datos"]["negros"] = negros
    for a, b, d in negros:
        if d > 0.5 and not dentro(a, b, fund + ([tit] if tit else [])):
            R["fallos"].append(f"(c) tramo NEGRO {a // 60:.0f}:{a % 60:04.1f}→{b // 60:.0f}:{b % 60:04.1f} ({d:.2f} s, escena {escena_de(a)}) fuera de la placa de título y del fundido final")
    fz, cur = [], None
    for ln in log.splitlines():
        m = re.search(r"freeze_start: ([\d.]+)", ln)
        if m: cur = float(m.group(1)); continue
        m = re.search(r"freeze_end: ([\d.]+)", ln)
        if m and cur is not None: fz.append([cur, float(m.group(1)), round(float(m.group(1)) - cur, 2)]); cur = None
    if cur is not None: fz.append([cur, vdur, round(vdur - cur, 2)])
    R["datos"]["congelados"] = fz
    for a, b, d in fz:
        if tit and dentro(a, b, [tit]): continue
        if a >= (adur or fdur) - 0.6: continue   # último medio segundo (negro del fundido)
        msg = f"cuadro CONGELADO {a // 60:.0f}:{a % 60:04.1f}→{b // 60:.0f}:{b % 60:04.1f} ({d:.2f} s, escena {escena_de(a)})"
        pl = [v for v in (E or {}).get("video", []) if v[0] - 0.1 <= a and b <= v[1] + 0.1]
        if pl and pl[0][5] in ("mudo", "exterior") and d < 1.5:   # inserto/exterior quieto (una pared, un frente): lo mira el revisor
            R["avisos"].append(f"(d) plano quieto en inserto {pl[0][3]} ({pl[0][5]}): {msg} — el revisor mira que no parezca congelado"); continue
        (R["fallos"] if d >= 0.5 else R["avisos"]).append("(d) " + msg)
    # volumen: RMS por cuarto de segundo; silencio (< -45 dB) de ≥ 0,5 s fuera del título y del fundido = falla
    vol = []
    t = None
    for ln in open(vol_txt, encoding="utf-8", errors="replace") if os.path.exists(vol_txt) else []:
        m = re.search(r"pts_time:([\d.]+)", ln)
        if m: t = float(m.group(1)); continue
        m = re.search(r"RMS_level=(-?[\d.]+|-inf)", ln)
        if m and t is not None: vol.append([t, -150.0 if "inf" in m.group(1) else float(m.group(1))])
    bajos = [v for v in vol if v[1] < -45 and v[0] > 0.5 and not dentro(v[0], v[0] + 0.25, fund + ([tit] if tit else []), 0)]
    racha, rachas = [], []
    for v in bajos:
        if racha and v[0] - racha[-1][0] > 0.3: rachas.append(racha); racha = []
        racha.append(v)
    if racha: rachas.append(racha)
    R["datos"]["volumen"] = {"cuartos": len(vol), "bajo_-45": len(bajos), "min_db": min((v[1] for v in vol), default=None)}
    if not vol: R["fallos"].append("(e) no se pudo medir el volumen")
    for rr in rachas:
        a, b = rr[0][0], rr[-1][0] + 0.25
        msg = f"SILENCIO {a // 60:.0f}:{a % 60:04.1f}→{b // 60:.0f}:{b % 60:04.1f} ({b - a:.2f} s bajo -45 dB, mín {min(x[1] for x in rr):.0f} dB, escena {escena_de(a)})"
        (R["fallos"] if b - a >= 2.5 else R["avisos"]).append("(e) " + msg)   # 14-dic: era 0,5 s y por eso se sumó ruido blanco a todo (el creador: «sonido feo de fondo… constante, es molesto»). La pausa callada entre frases es normal; falla solo el silencio largo. ⛔ Nunca rellenar con ruido.
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: R[k] for k in ("fallos", "avisos")}, ensure_ascii=False, indent=1))

def hojas(mp4, edlf, capf, outd):
    from PIL import Image, ImageDraw, ImageFont
    from io import BytesIO
    E = json.load(open(edlf, encoding="utf-8")); C = json.load(open(capf, encoding="utf-8"))
    W = [(c["text"].strip(), c["startMs"] / 1000, c["endMs"] / 1000) for c in C if c["text"].strip()]
    os.makedirs(outd, exist_ok=True)
    try: F = ImageFont.truetype("DejaVuSans.ttf", 15); FB = ImageFont.truetype("DejaVuSans-Bold.ttf", 15)
    except Exception: F = FB = ImageFont.load_default()
    cw, ch, tx = 480, 270, 66
    def cuadro(t):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", mp4, "-frames:v", "1", "-vf", f"scale={cw}:{ch}", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        return Image.open(BytesIO(r)).convert("RGB") if r else Image.new("RGB", (cw, ch), (120, 0, 0))
    def envolver(s, n=58, lineas=3):
        out, cur = [], ""
        for w in s.split():
            if len(cur) + len(w) + 1 > n: out.append(cur); cur = w
            else: cur = (cur + " " + w).strip()
        out.append(cur); return out[:lineas]
    porEsc = {}
    for v in E["video"]: porEsc.setdefault(v[2], []).append(v)
    for sid, a, b in E["escenas"]:
        P = porEsc.get(sid, [])
        if not P: continue
        cols = 4; filas = math.ceil(len(P) / cols)
        H = Image.new("RGB", (cw * cols, 36 + filas * (ch + tx)), (18, 18, 18)); d = ImageDraw.Draw(H)
        d.text((8, 9), f"{E.get('capitulo','')} · escena {sid} · {a // 60:.0f}:{a % 60:04.1f}–{b // 60:.0f}:{b % 60:04.1f} · {len(P)} planos (cuadro del medio de cada plano + lo que se OYE en ese tramo, Groq del mp4)", fill=(255, 255, 255), font=FB)
        for k, v in enumerate(P):
            x, y = (k % cols) * cw, 36 + (k // cols) * (ch + tx)
            H.paste(cuadro((v[0] + v[1]) / 2), (x, y))
            oido = " ".join(w[0] for w in W if w[1] < v[1] - 0.05 and w[2] > v[0] + 0.05)
            d.rectangle([x, y, x + cw, y + 20], fill=(0, 0, 0))
            d.text((x + 4, y + 2), f"{k + 1}. {v[3]} ({v[4] or '-'}, {v[5]}) {v[0] // 60:.0f}:{v[0] % 60:04.1f} · {v[1] - v[0]:.1f} s", fill=(255, 220, 0), font=FB)
            for j, l in enumerate(envolver("«" + oido + "»" if oido else "(sin voz)")):
                d.text((x + 4, y + ch + 3 + j * 20), l, fill=(220, 220, 220), font=F)
        H.save(f"{outd}/plano_{sid}.jpg", quality=80)
        print(f"hoja {sid}: {len(P)} planos")

if __name__ == "__main__":
    c = sys.argv[1]
    if c == "audio": audio(*sys.argv[2:4])
    elif c == "medir": medir(*sys.argv[2:5])
    elif c == "hojas": hojas(*sys.argv[2:6])
