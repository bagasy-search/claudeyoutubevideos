# Controles de CALIDAD de novelas (auditoría 06-dic-2026) — corre EN EL FARM (workflow `calidad`, o como paso de la compuerta).
#   python3 calidad_farm.py <cap.mp4> <edl.json> <captions.json> <out/>
# Errores que el público reclama y que la compuerta de subida no medía:
#  (q1) CARA DEL ELENCO QUE CAMBIA entre planos/escenas (Valeria «parece otra actriz en cada escena», Ángel 6):
#       facenet (vggface2) por plano → similitud con la mediana del personaje; hoja caras_<pj>.jpg (una cara por plano, por escena)
#  (q2) PLANO POSADO A CÁMARA: general/mudo con ≥4 caras de frente mirando al lente («foto de grupo», Ángel 6 9:55)
#  (q3) COLOR/LUZ distinta entre plano y contraplano de la misma escena (Placa 3: cálido↔frío en casi cada corte)
#  (q4) MÚSICA QUE TAPA LA VOZ (demucs voz/música: <8 dB de diferencia ≥2 s mientras se habla) y SALTOS DE VOLUMEN de voz
#       entre planos seguidos (>6 dB) + LUFS del capítulo (fuera de -17..-13 = aviso)
# Escribe <out>/calidad.json y <out>/hojas/{caras_*.jpg, posado_*.jpg}. No toca el mp4.
import sys, os, json, glob, subprocess, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
MP4, EDLF, CAPF, OUT = sys.argv[1:5]
os.makedirs(OUT + "/hojas", exist_ok=True)
E = json.load(open(EDLF, encoding="utf-8")); CAP = json.load(open(CAPF, encoding="utf-8")) if os.path.exists(CAPF) else []
V = E["video"]; A = E["audio"]; PJ = E.get("personajes", {})
W = [(w["startMs"] / 1000, w["endMs"] / 1000) for w in CAP]
def sh(c): print("+", c[:150], flush=True); subprocess.run(c, shell=True, check=True)
def mmss(t): t = round(t, 1); return f"{int(t // 60)}:{t % 60:04.1f}"
try: F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
except Exception: F = ImageFont.load_default()
R = {"q1_caras": [], "q2_posado": [], "q3_color": [], "q4_musica_tapa": [], "q4_saltos_voz": [], "lufs": None, "avisos": []}
# ---- cuadros (4 fps, 640 de ancho para las caras) ----
os.makedirs("cq", exist_ok=True)
sh(f"ffmpeg -v error -i {MP4} -vf fps=4,scale=640:-2 -q:v 3 cq/%05d.jpg")
NF = len(glob.glob("cq/*.jpg"))
def fr(t): i = max(1, min(NF, int(round(t * 4 - 0.5)) + 1)); return Image.open(f"cq/{i:05d}.jpg").convert("RGB")
def esc_de(t):
    for e in E["escenas"]:
        if e[1] <= t < e[2]: return e[0]
    return "?"
# ---- q1 / q2: caras ----
try:
    R["caras_ok"] = False   # 22-dic: queda True solo si el control llegó al final (antes fallaba en silencio)
    import torch
    from facenet_pytorch import MTCNN, InceptionResnetV1
    mt = MTCNN(keep_all=True, min_face_size=40, post_process=True, device="cpu"); net = InceptionResnetV1(pretrained="vggface2").eval()
    caras = []   # [pj, esc, t, emb, crop]
    for k, v in enumerate(V):
        a, b, esc, toma, pj, tipo = v[0], v[1], v[2], v[3], v[4], v[5]
        if b - a < 0.8 or tipo == "titulo": continue
        ts = [a + (b - a) * f for f in (0.3, 0.6)] if pj else [a + (b - a) * 0.5]
        for t in ts:
            im = fr(t); boxes, probs, lm = mt.detect(im, landmarks=True)
            if boxes is None: continue
            ok = [i for i, p in enumerate(probs) if p > 0.95]
            if not pj:   # q2: ¿cuántas caras de frente?
                fr_ = 0
                for i in ok:
                    (x1, y1, x2, y2), L = boxes[i], lm[i]
                    ed = np.linalg.norm(L[1] - L[0]); mid = (L[0] + L[1]) / 2
                    if ed > 8 and abs(L[2][0] - mid[0]) / ed < 0.12: fr_ += 1
                if fr_ >= 4:
                    R["q2_posado"].append({"t": round(t, 2), "esc": esc, "toma": toma, "caras_de_frente": fr_, "hoja": f"posado_{len(R['q2_posado']) + 1:02d}.jpg"})
                    im.save(f"{OUT}/hojas/{R['q2_posado'][-1]['hoja']}", quality=80)
                continue
            if not ok: continue
            i = max(ok, key=lambda j: (boxes[j][2] - boxes[j][0]) * (boxes[j][3] - boxes[j][1]))
            x1, y1, x2, y2 = [int(z) for z in boxes[i]]
            if x2 - x1 < 50: continue
            faces = mt.extract(im, boxes[i:i + 1], None)
            with torch.no_grad(): e_ = net(faces.unsqueeze(0) if faces.dim() == 3 else faces)[0].numpy()
            e_ /= np.linalg.norm(e_)
            m = int((x2 - x1) * 0.25); crop = im.crop((max(0, x1 - m), max(0, y1 - m), x2 + m, y2 + m)).resize((128, 150))
            caras.append([pj, esc, t, e_, crop, toma])
    by = {}
    for c in caras: by.setdefault(c[0], []).append(c)
    for pj, cs in by.items():
        if len(cs) < 3: continue
        M = np.median(np.stack([c[3] for c in cs]), 0); M /= np.linalg.norm(M)
        for c in cs: c.append(float(c[3] @ M))
        sims = [c[6] for c in cs]
        # hoja: una fila por escena
        escs = []
        for c in cs:
            if c[1] not in escs: escs.append(c[1])
        ncol = min(12, max(len([c for c in cs if c[1] == e]) for e in escs)); TW, TH = 128, 170
        sheet = Image.new("RGB", (60 + ncol * TW, len(escs) * TH), (25, 25, 25)); d = ImageDraw.Draw(sheet)
        for r, e in enumerate(escs):
            d.text((4, r * TH + 70), e, font=F, fill="white")
            for j, c in enumerate([c for c in cs if c[1] == e][:ncol]):
                x, y = 60 + j * TW, r * TH; sheet.paste(c[4], (x, y))
                col = (60, 200, 90) if c[6] >= 0.75 else (250, 190, 40) if c[6] >= 0.6 else (230, 60, 60)
                d.rectangle([x, y, x + TW - 1, y + 150], outline=col, width=3)
                d.text((x + 3, y + 152), f"{mmss(c[2])} {c[5]} {c[6]:.2f}", font=F, fill=col)
        hoja = f"caras_{pj}.jpg"; sheet.save(f"{OUT}/hojas/{hoja}", quality=82)
        # por escena: media de similitud; fuera = escena con media < 0.72 o plano < 0.55 (calibrado 06-dic: personajes estables 0,85-0,93; Valeria de Ángel 6, «otra actriz» a la vista, 0,74 con escenas a 0,5-0,6)
        for e in escs:
            s_ = [c[6] for c in cs if c[1] == e]
            if np.mean(s_) < 0.72:
                R["q1_caras"].append({"pj": pj, "quien": PJ.get(pj, ""), "esc": e, "sim_media": round(float(np.mean(s_)), 2), "planos": [mmss(c[2]) for c in cs if c[1] == e], "hoja": hoja, "nivel": "escena"})
        for c in cs:
            if c[6] < 0.55 and not any(q["esc"] == c[1] and q["pj"] == pj for q in R["q1_caras"]):
                R["q1_caras"].append({"pj": pj, "quien": PJ.get(pj, ""), "esc": c[1], "t": round(c[2], 2), "toma": c[5], "sim": round(c[6], 2), "hoja": hoja, "nivel": "plano"})
        R.setdefault("q1_resumen", {})[pj] = {"planos": len(cs), "sim_mediana": round(float(np.median(sims)), 2), "sim_min": round(float(min(sims)), 2)}
    R["caras_ok"] = True
except Exception as ex:
    R["avisos"].append(f"(q1/q2) caras no corrió: {ex!r}")
# ---- q3: color/luz entre planos seguidos de la misma escena ----
def lab_b(im):
    a = np.asarray(im.resize((160, 90)), dtype=np.float32); Y = a @ np.array([0.299, 0.587, 0.114])
    return float(Y.mean()), float((a[..., 0] - a[..., 2]).mean())
PL = []
for v in V:
    a, b = v[0], v[1]
    if b - a < 0.8: continue
    st = [lab_b(fr(t)) for t in (a + 0.3, (a + b) / 2, b - 0.3)]
    PL.append((v, np.mean([s[0] for s in st]), np.mean([s[1] for s in st])))
for (p, ly, lc), (q, my, mc) in zip(PL, PL[1:]):
    if p[2] != q[2] or "titulo" in (p[2], q[2]) or p[5] in ("exterior",) or q[5] in ("exterior",): continue
    if not (p[4] and q[4]): continue   # solo diálogo ↔ diálogo (plano/contraplano)
    if abs(mc - lc) > 25 or abs(my - ly) > 35:
        R["q3_color"].append({"t": round(q[0], 2), "esc": q[2], "de": f"{p[3]}({p[4]})", "a": f"{q[3]}({q[4]})", "dcalidez": round(mc - lc, 1), "dluz": round(my - ly, 1)})
# ---- q4: música vs voz (demucs) ----
try:
    sh(f"ffmpeg -v error -i {MP4} -vn -ac 2 -ar 44100 mix.wav")
    sh("ffmpeg -nostats -i mix.wav -af ebur128 -f null - 2> ebur.txt || true")
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", open("ebur.txt").read()); R["lufs"] = float(m[-1]) if m else None
    if os.environ.get("ESPERAR_SEP"):   # 07-dic: la separación la hacen otros runners en paralelo (rapida/calidad.yml)
        import time
        sh("ffmpeg -v error -y -i %s -vn -ac 2 -ar 44100 mix.wav" % MP4)
        for _ in range(80):
            subprocess.run("rm -rf psep; gh run download $GITHUB_RUN_ID -R $GITHUB_REPOSITORY -p 'sep-*' -D psep >/dev/null 2>&1", shell=True)
            if len(glob.glob("psep/*/*/vocals.wav")) >= int(os.environ["ESPERAR_SEP"]): break
            time.sleep(10)
        sh("python3 partes.py unir psep mix.wav")
    else: sh("python3 -m demucs --two-stems=vocals -n htdemucs -d cpu -j 4 --segment 7 -o sep mix.wav")
    import soundfile as sf
    voc, sr = sf.read(glob.glob("sep/htdemucs/mix/vocals.wav")[0]); mus, _ = sf.read(glob.glob("sep/htdemucs/mix/no_vocals.wav")[0])
    voc, mus = voc.mean(1), mus.mean(1); H = int(sr * 0.1)
    def dbf(x): n = len(x) // H; x = x[:n * H].reshape(n, H); return 10 * np.log10((x ** 2).mean(1) + 1e-12)
    VD, MD = dbf(voc), dbf(mus); NT = len(VD); hab = np.zeros(NT, bool)
    for a, b in W: hab[int(a * 10):int(b * 10)] = True
    voz = hab & (VD > -45); g = []
    for s0 in range(0, NT - 10, 10):
        sl = slice(s0, s0 + 10)
        if voz[sl].sum() < 4: continue
        d_ = np.percentile(VD[sl][voz[sl]], 80) - np.median(MD[sl][voz[sl]])
        if d_ < 8:
            t = s0 / 10
            if g and t - g[-1][1] <= 1.01: g[-1][1] = t + 1; g[-1][2] = min(g[-1][2], d_)
            else: g.append([t, t + 1, d_])
    R["q4_musica_tapa"] = [{"ini": round(a, 1), "fin": round(b, 1), "esc": esc_de(a), "dif_db": round(float(d_), 1)} for a, b, d_ in g if b - a >= 2]
    segs = []
    for x in A:
        a0, a1, e_, tk, pj = x[:5]
        if not pj: continue
        sl = slice(int(a0 * 10), int(a1 * 10)); mm = voz[sl]
        if mm.sum() >= 8: segs.append((a0, a1, e_, tk, pj, float(np.percentile(VD[sl][mm], 80))))
    for p, q in zip(segs, segs[1:]):
        if p[2] == q[2] and q[0] - p[1] < 1.5 and abs(q[5] - p[5]) > 6:
            R["q4_saltos_voz"].append({"t": round(q[0], 2), "esc": q[2], "de": f"{p[3]}({p[4]})", "a": f"{q[3]}({q[4]})", "dif_db": round(q[5] - p[5], 1)})
except Exception as ex:
    R["avisos"].append(f"(q4) música/voz no corrió: {ex!r}")
json.dump(R, open(f"{OUT}/calidad.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in R.items() if k != "q1_resumen"}, ensure_ascii=False), R.get("q1_resumen"))
