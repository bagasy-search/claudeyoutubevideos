# «Boca contra voz» (6-dic-2026, pedido del creador: «se escucha al villano pero no mueve la boca»).
# Corre EN EL FARM (boca.yml); nunca en la PC (regla del creador: análisis de mp4 = farm).
#   python boca_voz.py medir   <mp4> <captions.json> <edl.json|-> <salida/>   → caras.json.gz (apertura de boca por cuadro, 12 fps)
#   python boca_voz.py juzgar  <salida/>                                     → boca.json + boca.tsv + resumen.md   (liviano: se puede re-correr local)
#   python boca_voz.py hojas   <mp4> <salida/>                               → hojas/<n>_<mm-ss>.jpg de cada sospechosa (para mirar con la vista)
# Por cada frase de captions.json (Groq del mp4 entregado): en el tramo con voz mira la cara MÁS GRANDE; si la boca queda quieta ≥ 1 s
# hay sospecha. Con edl.json (boca_edl.py) dice qué toma se VE y cuál se OYE y diagnostica la causa:
#   ok_escucha  corte en L correcto: en pantalla está OTRO personaje escuchando (boca quieta es lo normal) → no cuenta
#   a_L_propio  corte en L / testigos que dejó en pantalla AL PROPIO hablante callado
#   b_muse      la toma que se ve ES la que habla y Muse no le animó la boca (perfil, barba, lentes, sombrero, plano de dos)
#   c_cola      la voz que dice Groq no está en la toma (Groq estiró la última palabra / el plano usa la cola muda)
#   inserto     voz encima de un plano mudo o testigos (revisar si en el plano está el que habla)
#   sin_cara    primer plano de diálogo y no se detecta cara (de espaldas, perfil, tapado) → veredicto REVISAR, no SOSPECHOSA (tanda 1: 21 de 28 eran perfiles/planos abiertos que sí movían la boca)
import sys, os, json, gzip, math, subprocess, re

QUIETA_S = 1.0          # boca quieta al menos esto, con voz → sospecha
RANGO_Q = 0.018         # rango de apertura (labio sup-inf / alto de la cara) en ±0,25 s por debajo del cual la boca está "quieta"
CARA_MIN = 0.012        # cara más chica que esto (área / cuadro) = plano abierto: no se juzga la boca
FPS = 12

def frases_de(caps):
    W = []
    for c in caps:
        t = c["text"].strip()
        if not t: continue
        s, e = c["startMs"] / 1000, c["endMs"] / 1000
        e_voz = min(e, s + 0.11 * len(t) + 0.3)   # Groq estira palabras (p. ej. «¡Ja,» de 3 s): la voz real dura lo que da el largo de la palabra
        W.append([t, s, e, e_voz])
    F, cur = [], []
    for w in W:
        if cur and (w[1] - cur[-1][2] > 0.5 or (re.search(r"[.?!…]$", cur[-1][0]) and w[1] - cur[-1][2] > 0.15) or len(cur) > 28): F.append(cur); cur = []
        cur.append(w)
    if cur: F.append(cur)
    return F

# ---------------- medir (farm) ----------------
def medir(mp4, capf, edlf, out):
    import numpy as np, mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    os.makedirs(out, exist_ok=True)
    caps = json.load(open(capf, encoding="utf-8")); F = frases_de(caps)
    tramos = [(f[0][1] - 0.4, max(w[3] for w in f) + 0.4) for f in F]
    def util(t): return any(a <= t <= z for a, z in tramos)
    opt = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=os.environ.get("FACE_MODEL", "face_landmarker.task")),
                                       running_mode=vision.RunningMode.VIDEO, num_faces=3, min_face_detection_confidence=0.35,
                                       min_face_presence_confidence=0.35, min_tracking_confidence=0.35, output_face_blendshapes=True)
    det = vision.FaceLandmarker.create_from_options(opt)
    W_, H_ = 640, 360
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"fps={FPS},scale={W_}:{H_}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    R, n = [], 0
    bk, bn = map(int, os.environ.get("BOCA_PARTE", "0/1").split("/")); tot = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4], capture_output=True, text=True).stdout)
    t_a = tot * bk / bn; t_z = tot * (bk + 1) / bn if bk + 1 < bn else 1e9
    while True:
        b = p.stdout.read(W_ * H_ * 3)
        if len(b) < W_ * H_ * 3: break
        t = n / FPS; n += 1
        if t < t_a - 5: continue   # 08-dic: en partes (BOCA_PARTE=k/n); 5 s antes para que el seguimiento de la cara llegue igual
        if t >= t_z: p.kill(); break
        if not util(t): continue
        im = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.frombuffer(b, np.uint8).reshape(H_, W_, 3))
        r = det.detect_for_video(im, int(t * 1000))
        caras = []
        for k, L in enumerate(r.face_landmarks):
            xs = [q.x for q in L]; ys = [q.y for q in L]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            alto = math.dist((L[10].x, L[10].y * H_ / W_), (L[152].x, L[152].y * H_ / W_)) + 1e-6
            boca = math.dist((L[13].x, L[13].y * H_ / W_), (L[14].x, L[14].y * H_ / W_)) / alto
            ancho = abs(L[454].x - L[234].x) + 1e-6; yaw = (L[1].x - (L[454].x + L[234].x) / 2) / ancho   # 0 = de frente, ±0,3 = perfil
            bs = {c.category_name: c.score for c in r.face_blendshapes[k]} if r.face_blendshapes else {}
            caras.append([round(area, 4), round((min(xs) + max(xs)) / 2, 3), round(boca, 4), round(bs.get("jawOpen", 0), 3), round(yaw, 3),
                          [round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3)]])
        caras.sort(key=lambda c: -c[0])
        if t >= t_a: R.append([round(t, 3), caras])
        if n % (FPS * 60) == 0: print(f"  {t/60:.0f} min", flush=True)
    p.wait()
    # nivel de voz (banda de la voz) cada 1/12 s, para saber si de verdad hay voz donde Groq dice
    a = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vn", "-ac", "1", "-ar", "12000", "-af", "highpass=f=250,lowpass=f=3400", "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(a, np.int16).astype(np.float32); h = 12000 // FPS
    db = [round(float(20 * np.log10(np.sqrt(np.mean(x[i:i + h] ** 2)) / 32768 + 1e-6)), 1) for i in range(0, len(x) - h, h)]
    json.dump({"fps": FPS, "cuadros": R, "db": db}, gzip.open(f"{out}/caras.json.gz", "wt", encoding="utf-8"))
    for f in (capf, edlf):
        if f != "-" and os.path.exists(f): open(f"{out}/{os.path.basename(f)}", "wb").write(open(f, "rb").read())
    print("medido:", len(R), "cuadros con frase")

# ---------------- juzgar (liviano) ----------------
def alinear(E, caps):
    """Corre cada escena del EDL hasta que las palabras de Groq de sus tomas caigan sobre las del mp4 (los .mkv suman ~0,02 s cada uno)."""
    cs = sorted(c["startMs"] / 1000 for c in caps)
    import bisect
    def cerca(t):
        i = bisect.bisect_left(cs, t - 0.12); return i < len(cs) and cs[i] <= t + 0.12
    D = {}
    for sid, a, z in E["escenas"]:
        pal = []
        for s, e, sid2, toma, pj, en in E["audio"]:
            if sid2 != sid: continue
            for w in (E.get("asr") or {}).get(f"{sid}/{toma}", []):
                if en <= w[1] <= en + (e - s): pal.append(s + w[1] - en)
        if len(pal) < 4: D[sid] = D.get(list(D)[-1], 0.0) if D else 0.0; continue
        prev = D[list(D)[-1]] if D else 0.0
        mejor = max((sum(cerca(p + d / 100) for p in pal), -abs(d / 100 - prev), d / 100) for d in range(int(prev * 100) - 150, int(prev * 100) + 151, 2))
        D[sid] = mejor[2]
    for L in (E["video"], E["audio"]):
        for r in L: r[0] += D.get(r[2], 0.0); r[1] += D.get(r[2], 0.0)
    return D

def juzgar(out, rango_q=RANGO_Q, quieta_s=QUIETA_S):
    C = json.load(gzip.open(f"{out}/caras.json.gz", "rt", encoding="utf-8")); caps = json.load(open(f"{out}/captions.json", encoding="utf-8"))
    E = json.load(open(f"{out}/edl.json", encoding="utf-8")) if os.path.exists(f"{out}/edl.json") else None
    desv = alinear(E, caps) if E else {}
    fps = C["fps"]; Q = {round(t * fps): caras for t, caras in C["cuadros"]}; db = C["db"]
    def cara(i):
        cs = Q.get(i); return cs[0] if cs and cs[0][0] >= CARA_MIN else None
    def en_toma(L, t):   # tramos (de video o de audio) que cubren t
        return [r for r in L if r[0] <= t < r[1]]
    def habla(seg, t):   # ¿la toma de este tramo tiene una palabra (Groq de la toma) en ese instante?
        w = (E.get("asr") or {}).get(f"{seg[2]}/{seg[3]}", []); lt = seg[-1] + (t - seg[0])
        return any(x[1] - 0.15 <= lt <= min(x[2], x[1] + 0.11 * len(x[0]) + 0.3) + 0.15 for x in w)
    filas = []
    for n, f in enumerate(frases_de(caps), 1):
        a, z = f[0][1], max(w[3] for w in f); txt = " ".join(w[0] for w in f)
        voz = sorted({i for w in f for i in range(math.ceil(w[1] * fps), math.floor(w[3] * fps) + 1)})
        # nivel de la voz: la frase misma da la referencia (la música va por debajo y se agacha con la voz)
        niv = [db[i] for i in voz if i < len(db)]; ref = sorted(niv)[int(len(niv) * 0.8)] if niv else -90
        voz = [i for i in voz if i < len(db) and db[i] > ref - 18]
        caras_n = [len(Q.get(i, [])) for i in voz]; bocas = [cara(i)[2] for i in voz if cara(i)]
        # boca quieta: rango de apertura en ±0,25 s menor que rango_q, con voz y con cara grande
        quietos = []
        for i in voz:
            c = cara(i)
            if not c: continue
            vec = [cara(j)[2] for j in range(i - fps // 4, i + fps // 4 + 1) if cara(j)]
            if len(vec) >= fps // 3 and max(vec) - min(vec) < rango_q: quietos.append(i)
        sin = [i for i in voz if not Q.get(i)]
        def corrida(ix):   # la racha más larga (huecos ≤ 0,3 s entre palabras se unen)
            best, cur = [], []
            for i in ix:
                if cur and i - cur[-1] > round(0.3 * fps): best = max(best, cur, key=len); cur = []
                cur.append(i)
            return max(best, cur, key=len)
        rq, rs = corrida(quietos), corrida(sin)
        fila = dict(frase=n, inicio=round(a, 2), fin=round(z, 2), texto=txt, caras=max(set(caras_n), key=caras_n.count) if caras_n else 0,
                    var_boca=round(float(sum((b - sum(bocas) / len(bocas)) ** 2 for b in bocas) / len(bocas)) ** 0.5, 4) if bocas else None,
                    quieta_s=round((rq[-1] - rq[0] + 1) / fps, 2) if rq else 0.0, veredicto="ok", causa="", detalle="")
        tramo = None
        if rq and fila["quieta_s"] >= quieta_s: tramo = (rq[0] / fps, (rq[-1] + 1) / fps); fila["veredicto"] = "sospechosa"
        elif rs and (rs[-1] - rs[0] + 1) / fps >= quieta_s and E:
            tm = (rs[0] + rs[-1]) / 2 / fps; vv = en_toma(E["video"], tm)
            if vv and vv[0][5] in ("dialogo", "giro", "secuencia"): tramo = (rs[0] / fps, (rs[-1] + 1) / fps); fila["veredicto"] = "revisar"; fila["causa"] = "sin_cara"
        if tramo:
            fila["tramo"] = [round(tramo[0], 2), round(tramo[1], 2)]
            if E:
                tm = (tramo[0] + tramo[1]) / 2; vv = en_toma(E["video"], tm); aa = [s for s in en_toma(E["audio"], tm) if habla(s, tm)]
                v = vv[0] if vv else None; quien = next((s for s in aa if v and s[3] == v[3] and s[2] == v[2]), aa[0] if aa else None)
                fila["se_ve"] = f"{v[2]}/{v[3]} ({v[4] or '-'}, {v[5]})" if v else "?"
                fila["se_oye"] = ", ".join(f"{s[2]}/{s[3]} ({s[4] or '-'})" for s in aa) or "ninguna toma (según su Groq)"
                fila["escena"] = v[2] if v else ""
                c = cara(round(tm * fps)) or [0, 0, 0, 0, 0]
                if fila["causa"] == "sin_cara": fila["detalle"] = "primer plano de diálogo sin cara detectable (perfil, de espaldas, tapado)"
                elif not v or v[5] in ("titulo", "exterior"): fila["causa"] = "inserto"
                elif "tapa" in v[5] or v[5] == "mudo": fila["causa"] = "inserto"; fila["detalle"] = "voz encima de un plano mudo/testigos: ¿está ahí el que habla?"
                elif not quien: fila["causa"] = "c_cola"; fila["detalle"] = "ninguna toma tiene voz ahí según su Groq: Groq del mp4 estiró la frase o el plano usa la cola muda"
                elif v[3] != quien[3] and v[2] == quien[2]:
                    if v[4] and quien[4] and v[4] != quien[4]: fila["causa"] = "ok_escucha"; fila["veredicto"] = "ok_escucha"; fila["detalle"] = f"en pantalla {v[4]} escucha a {quien[4]}"
                    else: fila["causa"] = "a_L_propio"; fila["detalle"] = f"se ve otra toma de {v[4]} (callado) mientras se oye su propia voz"
                else:
                    lt = v[-1] + (tm - v[0])
                    otros = [cc for cc in Q.get(round(tm * fps), [])[1:] if cc[0] >= CARA_MIN / 2]
                    fila["causa"] = "b_muse"
                    sub = []
                    if abs(c[4]) > 0.28: sub.append(f"de perfil (giro {c[4]:+.2f})")
                    if otros: sub.append(f"plano de {1 + len(otros)} caras: quizá Muse animó a otro")
                    if c[3] < 0.03 and not sub: sub.append("boca casi cerrada todo el tramo (barba, lentes, sombra o Muse no la animó)")
                    fila["detalle"] = f"en la toma {v[3]} seg {lt:.1f}: " + "; ".join(sub or ["mirar hoja"])
        filas.append(fila)
    sos = [f for f in filas if f["veredicto"] == "sospechosa"]; rev = [f for f in filas if f["veredicto"] == "revisar"]
    json.dump({"desvio_escenas": desv, "frases": filas}, open(f"{out}/boca.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    with open(f"{out}/boca.tsv", "w", encoding="utf-8") as g:
        g.write("frase\tinicio\tfin\ttexto\tcaras\tvar_boca\tquieta_s\tveredicto\tcausa\tse_ve\tse_oye\tdetalle\n")
        for f in filas: g.write("\t".join(str(f.get(k, "")) for k in ("frase", "inicio", "fin", "texto", "caras", "var_boca", "quieta_s", "veredicto", "causa", "se_ve", "se_oye", "detalle")) + "\n")
    mm = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"
    with open(f"{out}/resumen.md", "w", encoding="utf-8") as g:
        g.write(f"# Boca contra voz — {len(filas)} frases, {len(sos)} sospechosas, {len(rev)} a revisar (sin cara: perfil/plano abierto), {sum(f['veredicto'] == 'ok_escucha' for f in filas)} cortes en L correctos\n\n")
        g.write("SOSPECHOSA = mirar la hoja y arreglar las reales. REVISAR = MediaPipe no ve la cara (perfil, plano abierto): mirar la hoja; en la tanda 1 casi todas eran falsas.\n\n")
        for f in sos + rev: g.write(f"- {f['veredicto'].upper()} [{f['frase']}] {mm(f['tramo'][0])}–{mm(f['tramo'][1])} **{f['causa']}** «{f['texto'][:70]}» · ve {f.get('se_ve','?')} · oye {f.get('se_oye','?')} · {f['detalle']}\n")
    print(open(f"{out}/resumen.md", encoding="utf-8").read())
    return filas

# ---------------- hojas (farm) ----------------
def hojas(mp4, out):
    from PIL import Image, ImageDraw
    B = json.load(open(f"{out}/boca.json", encoding="utf-8")); os.makedirs(f"{out}/hojas", exist_ok=True)
    C = json.load(gzip.open(f"{out}/caras.json.gz", "rt", encoding="utf-8")); Q = {round(t * C["fps"]): c for t, c in C["cuadros"]}
    for f in B["frases"]:
        if f["veredicto"] not in ("sospechosa", "revisar"): continue
        a, z = f["tramo"]; ts = [a - 0.3 + k * (z - a + 0.6) / 7 for k in range(8)]; ims = []
        for t in ts:
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", mp4, "-frames:v", "1", "-vf", "scale=480:270", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
            from io import BytesIO
            im = Image.open(BytesIO(r)).convert("RGB") if r else Image.new("RGB", (480, 270)); d = ImageDraw.Draw(im)
            c = Q.get(round(t * C["fps"]))
            if c:
                x0, y0, x1, y1 = c[0][5]; d.rectangle([x0 * 480, y0 * 270, x1 * 480, y1 * 270], outline=(255, 220, 0), width=2)
                d.text((x0 * 480 + 3, y1 * 270 - 14), f"boca {c[0][2]:.3f}", fill=(255, 220, 0))
            d.rectangle([0, 0, 480, 16], fill=(0, 0, 0)); d.text((4, 2), f"{int(t // 60)}:{t % 60:04.1f}", fill=(255, 255, 255)); ims.append(im)
        H = Image.new("RGB", (480 * 4, 270 * 2 + 40), (20, 20, 20))
        for k, im in enumerate(ims): H.paste(im, ((k % 4) * 480, 40 + (k // 4) * 270))
        dd = ImageDraw.Draw(H); dd.text((8, 6), f"[{f['frase']}] {f['causa']} · ve {f.get('se_ve','?')} · oye {f.get('se_oye','?')}", fill=(255, 255, 255))
        dd.text((8, 22), f"«{f['texto'][:150]}»", fill=(200, 200, 200))
        H.save(f"{out}/hojas/{f['frase']:03d}_{int(a // 60):02d}-{int(a % 60):02d}.jpg", quality=82)

if __name__ == "__main__":
    c = sys.argv[1]
    if c == "medir": medir(*sys.argv[2:6])
    elif c == "juzgar": juzgar(sys.argv[2], *(float(x) for x in sys.argv[3:5]))
    elif c == "hojas": hojas(sys.argv[2], sys.argv[3])
