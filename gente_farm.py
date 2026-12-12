# «Gente que aparece / desaparece de golpe» — control de la compuerta de subida, corre EN EL FARM (job caras de compuerta.yml). 06-dic-2026.
#   python3 gente_farm.py <mp4> <edl.json> <mapa.json> <imgs/> <salida/>
# mapa.json (lo arma la PC): {"<índice de plano en edl.video>": "<imagen>.jpg"}  (imagen de primer cuadro de la toma; falta = exterior/sin imagen)
# Por plano: personas de FONDO (MediaPipe EfficientDet; sin contar a los protagonistas: las más altas / >55 % del alto) en la imagen de
# primer cuadro, en el primer cuadro del plano y cada 0,5 s. Veredictos:
#   APARECE   la imagen (y el arranque del plano) no tiene gente de fondo y a lo largo del plano aparecen ≥2 personas ≥1 s  → falla
#   DESAPARECE el plano arranca con ≥2 personas de fondo y quedan 0 ≥1 s                                                     → falla
#   AGREGADA la imagen no tiene gente de fondo y el plano ya arranca con ≥2 (la aparición quedó antes del corte)               → aviso
#   FONDO     el fondo (sin las personas) cambia de golpe en 0,5 s y no vuelve: decorado o ángulo nuevo a mitad de la toma   → falla
#   FONDO_MOV lo mismo en un mudo/exterior/general (cámara o gente que se mueve: casi siempre normal)                     → aviso
#   SALTO     cambia la cantidad de gente de fondo en ≥3 de una muestra a la otra (y se sostiene)                          → aviso
# Salida: gente.json + hojas/gente_<n>.jpg (imagen + 7 cuadros del plano con las cajas) para el revisor.
import sys, os, json, subprocess
import numpy as np

FPS = 2; W, H = 640, 360
GK, GN = map(int, os.environ.get("GENTE_PARTE", "0/1").split("/"))

def detector():
    import mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    d = vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(base_options=BaseOptions(model_asset_path=os.environ.get("DET_MODELO", "efficientdet_lite2.tflite")),
            score_threshold=0.3, category_allowlist=["person"], max_results=40))
    def det(rgb):
        r = d.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        h, w = rgb.shape[:2]; P = []
        for x in r.detections:
            b = x.bounding_box; P.append((b.origin_x / w, b.origin_y / h, (b.origin_x + b.width) / w, (b.origin_y + b.height) / h))
        return sorted(P, key=lambda p: -(p[3] - p[1]))
    return det

FONDO_SALTO = float(os.environ.get("FONDO_SALTO", "14"))   # 0-255, 64x36 gris, 60 % de píxeles que menos cambian, sin las personas
def gris(fr):
    from PIL import Image
    return np.asarray(Image.fromarray(fr).convert("L").resize((64, 36)), dtype=float)
def dif_fondo(a, b, Pa, Pb):
    """Cambio del FONDO entre dos cuadros: se tapan las personas (cajas +5 %) y se promedia el 60 % de píxeles que menos cambió
    (la persona que gesticula o la mano que se mueve no cuentan; un decorado o un ángulo nuevo cambian casi todo el cuadro)."""
    m = np.ones((36, 64), bool)
    for q in list(Pa) + list(Pb):
        x0, y0, x1, y1 = max(0, q[0] - .05), max(0, q[1] - .05), min(1, q[2] + .05), min(1, q[3] + .05)
        m[int(y0 * 36):int(np.ceil(y1 * 36)), int(x0 * 64):int(np.ceil(x1 * 64))] = False
    d = np.abs(a - b)[m] if m.sum() > 64 * 36 * 0.08 else np.abs(a - b).ravel()
    return float(np.sort(d)[: max(1, int(d.size * 0.6))].mean())

def fondo(P, princ):
    """Gente de FONDO: ni los protagonistas (las `princ` más altas), ni figuras diminutas (<10 % del alto: peatones lejanos por una
    ventana, el detector los cuenta a ratos), ni personas DENTRO de la caja de un protagonista (una foto o un celular en la mano)."""
    Pr = P[:princ]
    dentro = lambda p: any(p[0] >= q[0] - .02 and p[1] >= q[1] - .02 and p[2] <= q[2] + .02 and p[3] <= q[3] + .02 for q in Pr)
    return [p for p in P[princ:] if 0.10 <= p[3] - p[1] < 0.55 and not dentro(p)]

def main(mp4, edlf, mapaf, imgd, out):
    from PIL import Image, ImageDraw
    os.makedirs(f"{out}/hojas", exist_ok=True)
    E = json.load(open(edlf, encoding="utf-8")); MAPA = json.load(open(mapaf, encoding="utf-8")); det = detector()
    # todos los cuadros a 2 fps de una pasada
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    F = []
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        F.append(np.frombuffer(b, np.uint8).reshape(H, W, 3))
    p.wait()
    cuadro = lambda t: F[min(len(F) - 1, max(0, int(round(t * FPS))))] if F else None
    DET = {}
    def dt(i):
        if i not in DET: DET[i] = det(F[i])
        return DET[i]
    res = []
    for n, v in enumerate(E["video"]):
        a, z, sid, toma, pj, tipo = v[:6]
        if tipo in ("titulo",) or z - a < 1.2: continue
        if n * GN // len(E["video"]) != GK: continue   # 08-dic: en partes (GENTE_PARTE=k/n), cada una en su runner; juntar_partes.py las une
        princ = 1 if tipo.startswith("dialogo") or tipo.startswith("giro") else None
        img = MAPA.get(str(n)); Pimg = None
        if img and os.path.exists(f"{imgd}/{img}"):
            Pimg = det(np.asarray(Image.open(f"{imgd}/{img}").convert("RGB").resize((W, H))))
        idx = list(range(int(np.ceil((a + 0.3) * FPS)), int((z - 0.6) * FPS) + 1))   # la línea de tiempo y el corte real difieren unas décimas: sin los bordes
        idx = [i for i in idx if i < len(F) - 3 * FPS]   # sin los últimos 3 s (fundido a negro del final)
        if len(idx) < 3: continue
        P0 = dt(idx[0])
        if princ is None: princ = max(1, sum(1 for q in (Pimg or P0) if q[3] - q[1] >= 0.35))
        nimg = len(fondo(Pimg, princ)) if Pimg is not None else None
        serie = [(i / FPS, len(fondo(dt(i), princ))) for i in idx]
        n0 = serie[0][1]; base = n0 if nimg is None else min(n0, nimg)
        def sostenido(cond):   # ≥1 s (2 muestras seguidas a 2 fps)
            run = 0
            for t, c in serie:
                run = run + 1 if cond(c) else 0
                if run >= 2: return t - (run - 1) / FPS
            return None
        G = {i: gris(F[i]) for i in idx}
        dprev = [dif_fondo(G[idx[k - 1]], G[idx[k]], dt(idx[k - 1]), dt(idx[k])) for k in range(1, len(idx))]
        dini = [dif_fondo(G[idx[0]], G[i], dt(idx[0]), dt(i)) for i in idx[1:]]
        # salto de fondo = cambio brusco entre dos muestras seguidas (0,5 s) que se SOSTIENE (el cuadro siguiente sigue lejos del inicio)
        saltos = [k for k in range(len(dprev)) if dprev[k] > FONDO_SALTO and dini[k] > FONDO_SALTO and (k + 1 >= len(dini) or dini[k + 1] > FONDO_SALTO * 0.8)]
        fila = dict(plano=n + 1, inicio=round(a, 2), fin=round(z, 2), escena=sid, toma=toma, tipo=tipo, img=img, fondo_img=nimg, fondo_inicio=n0,
                    serie=[c for _, c in serie], veredicto="ok", detalle="", fondo_max=round(max(dprev), 1) if dprev else 0)
        t_ap = sostenido(lambda c: c >= 2) if base == 0 and n0 <= 1 else None
        t_des = sostenido(lambda c: c == 0) if n0 >= 2 else None
        if saltos:
            k = saltos[0]; tf = idx[k + 1] / FPS
            fila.update(veredicto="fondo" if tipo.startswith(("dialogo", "giro", "secuencia")) else "fondo_mov", t=round(tf, 1), detalle=f"el FONDO cambia de golpe a {tf // 60:.0f}:{tf % 60:04.1f} (dif {dprev[k]:.0f} en 0,5 s, umbral {FONDO_SALTO:.0f}): decorado/ángulo nuevo a mitad del plano")
        elif t_ap is not None:
            fila.update(veredicto="aparece", t=round(t_ap, 1), detalle=f"la imagen tiene {nimg if nimg is not None else '?'} y el plano arranca con {n0} personas de fondo; desde {t_ap // 60:.0f}:{t_ap % 60:04.1f} hay {max(c for _, c in serie)}")
        elif t_des is not None:
            fila.update(veredicto="desaparece", t=round(t_des, 1), detalle=f"el plano arranca con {n0} personas de fondo y desde {t_des // 60:.0f}:{t_des % 60:04.1f} no queda ninguna")
        elif nimg == 0 and n0 >= 2:
            fila.update(veredicto="agregada", t=round(a, 1), detalle=f"la imagen no tiene gente de fondo y todo el plano tiene {n0} (Meta/Muse la agregó antes del corte): ¿choca con los otros planos de la misma imagen?")
        else:
            sal = [(serie[k][0], serie[k - 1][1], serie[k][1]) for k in range(1, len(serie) - 1)
                   if abs(serie[k][1] - serie[k - 1][1]) >= 3 and abs(serie[k + 1][1] - serie[k - 1][1]) >= 3]
            if sal: fila.update(veredicto="salto", t=round(sal[0][0], 1), detalle=f"la gente de fondo pasa de {sal[0][1]} a {sal[0][2]} de golpe")
        if fila["veredicto"] != "ok":
            ts = [a + 0.3 + k * (z - a - 0.9) / 6 for k in range(7)]
            Hh = Image.new("RGB", (320 * 4, 180 * 2 + 40), (20, 20, 20)); d = ImageDraw.Draw(Hh)
            tiles = [("imagen 1er cuadro", np.asarray(Image.open(f"{imgd}/{img}").convert("RGB").resize((W, H))) if img and os.path.exists(f"{imgd}/{img}") else np.zeros((H, W, 3), np.uint8), Pimg or [])]
            for t in ts:
                i = min(len(F) - 1, int(round(t * FPS))); tiles.append((f"{t // 60:.0f}:{t % 60:04.1f}", F[i], dt(i)))
            for k, (lab, arr, P) in enumerate(tiles):
                im = Image.fromarray(arr).resize((320, 180)); dd = ImageDraw.Draw(im)
                for j, q in enumerate(P):
                    col = (0, 200, 255) if j < princ else (255, 60, 60)
                    dd.rectangle([q[0] * 320, q[1] * 180, q[2] * 320, q[3] * 180], outline=col, width=2)
                dd.rectangle([0, 0, 320, 14], fill=(0, 0, 0)); dd.text((3, 1), f"{lab} · fondo {len(fondo(P, princ))}", fill=(255, 255, 255))
                Hh.paste(im, ((k % 4) * 320, 40 + (k // 4) * 180))
            d.text((6, 4), f"plano {n + 1} · {sid}/{toma} ({tipo}) {a // 60:.0f}:{a % 60:04.1f}-{z // 60:.0f}:{z % 60:04.1f} · {fila['veredicto'].upper()}", fill=(255, 220, 0))
            d.text((6, 20), fila["detalle"][:150] + "  (rojo = gente de fondo, celeste = protagonistas)", fill=(220, 220, 220))
            nom = f"gente_{n + 1:03d}_{int(a // 60):02d}-{int(a % 60):02d}.jpg"; Hh.save(f"{out}/hojas/{nom}", quality=82); fila["hoja"] = nom
        res.append(fila)
    json.dump(res, open(f"{out}/gente.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    malos = [r for r in res if r["veredicto"] != "ok"]
    print(f"{len(res)} planos medidos · fondo {sum(r['veredicto'] == 'fondo' for r in res)} · aparece {sum(r['veredicto'] == 'aparece' for r in res)} · desaparece {sum(r['veredicto'] == 'desaparece' for r in res)} · salto {sum(r['veredicto'] == 'salto' for r in res)} · agregada {sum(r['veredicto'] == 'agregada' for r in res)}")
    for r in malos: print(f"  {r['veredicto']:10s} plano {r['plano']} {r['escena']}/{r['toma']} {r['inicio']:.1f}s: {r['detalle']}")

if __name__ == "__main__":
    main(*sys.argv[1:6])
