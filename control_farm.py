# control_farm.py — BORRADOR 15-dic (sin sellar): corre en el farm los controles que armar_controlar.py hoy corre en la PC después del unir.
# Usa los MISMOS programas de a_mano/ copiados sin tocar (audio_limpio --igual, fondo, golpes, destellos, sincronia, sincronia_todos), mismos umbrales.
# Lo único nuevo: sincronia_todos se reparte por clips entre varios runners y se junta con el MISMO código de resumen del original.
# Si un runner falla, falta un clip o un clip no coincide con el release, el control da FALLA (nunca «bien»).
#   python3 control_farm.py bajar IDS_JSON|todos|parte K N   → baja los clips de params["clips"] a W/prod/clips y verifica tamaño
#   python3 control_farm.py limpio | chicos | destellos | parte K N | junta
import sys, os, json, subprocess, time, io, contextlib
P = json.load(open("params.json", encoding="utf-8")); S = P["slug"]; W = os.path.abspath(f"w/{S}"); RES = os.path.abspath("res")
M = f"{W}/entrega/{S}_entrega.mp4"; J = f"{W}/entrega/{S}_clips_dur.json"; DC = f"{W}/prod/clips"
os.makedirs(RES, exist_ok=True); os.makedirs(DC, exist_ok=True)
V = json.load(open(J, encoding="utf-8"))["clips"]
def guardar(nombre, d): json.dump(d, open(f"{RES}/{nombre}.json", "w", encoding="utf-8"), ensure_ascii=False)
def correr(nombre, args):
    r = subprocess.run([sys.executable, "-X", "utf8", *args], capture_output=True, text=True, encoding="utf-8")
    guardar(nombre, {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr[-4000:], "rama": P["rama"]}); print(nombre, "rc", r.returncode); print(r.stdout[-3000:]); print(r.stderr[-1500:])
def tramo(k, n): L = len(V); return list(range(k * (L + n - 1) // n, min(L, (k + 1) * (L + n - 1) // n)))

modo = sys.argv[1]
if modo == "bajar":
    q = sys.argv[2]
    ids = sorted({x[2] for x in V}) if q == "todos" else sorted({V[i][2] for i in tramo(int(sys.argv[3]), int(sys.argv[4]))})
    A = {a["name"]: a["size"] for a in json.load(open("assets.json", encoding="utf-8"))["assets"]}
    falta = [i for i in ids if f"{i}.mp4" not in A]
    if falta: sys.exit(f"FALLA: clips que no están en el release {P['clips']}: {falta}")
    for i in range(0, len(ids), 30):
        arg = []; [arg.extend(["-p", f"{c}.mp4"]) for c in ids[i:i + 30]]
        for n in range(5):
            if subprocess.run(["gh", "release", "download", P["clips"], "-R", os.environ["GITHUB_REPOSITORY"], *arg, "-D", DC, "--clobber"]).returncode == 0: break
            time.sleep(10 * (n + 1))
    mal = [c for c in ids if not os.path.exists(f"{DC}/{c}.mp4") or os.path.getsize(f"{DC}/{c}.mp4") != A[f"{c}.mp4"]]
    if mal: sys.exit(f"FALLA: clips que no bajaron enteros: {mal}")
    # huella de entrada: para comparar con la PC (mismos archivos)
    print("clips bajados", len(ids), "· tamaños", json.dumps({c: os.path.getsize(f"{DC}/{c}.mp4") for c in ids}))
elif modo == "limpio":
    correr("limpio", ["audio_limpio.py", W, "--igual"]); d = json.load(open(f"{RES}/limpio.json", encoding="utf-8"))
    d["sha256"] = subprocess.run(["sha256sum", M], capture_output=True, text=True).stdout.split()[0] if d["rc"] == 0 else None; guardar("limpio", d)
elif modo == "chicos":   # los tres livianos que miden el mp4 ya limpio, igual que la PC
    correr("fondo", ["fondo.py", W]); correr("golpes", ["golpes.py", W]); correr("sincronia", ["sincronia.py", M, J, DC])
elif modo == "destellos":
    correr("destellos", ["destellos.py", M])
elif modo == "parte":   # sincronia_todos.py tal cual, sobre un tramo de clips; se guarda la medida de cada clip (R) para juntar
    k, n = int(sys.argv[2]), int(sys.argv[3]); I = tramo(k, n)
    jp = f"{W}/entrega/parte_{k}.json"; json.dump({"clips": [V[i] for i in I]}, open(jp, "w", encoding="utf-8"))
    src = open("sincronia_todos.py", encoding="utf-8").read(); ns = {"__name__": "__main__"}; sys.argv = ["sincronia_todos.py", M, jp, DC]; out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out): exec(compile(src, "sincronia_todos.py", "exec"), ns)
        R = [list(x) for x in ns["R"]]
        if len(R) != len(I) or any(R[j][1] != V[i][2] for j, i in enumerate(I)): raise RuntimeError("la parte no midió todos sus clips")
        guardar(f"parte_{k}", {"k": k, "n": n, "idx": I, "R": R, "rama": P["rama"], "stdout_parcial": out.getvalue()})
    except BaseException as e:
        guardar(f"parte_{k}", {"k": k, "n": n, "idx": I, "error": repr(e)[:2000], "rama": P["rama"]}); raise
elif modo == "junta":
    n = int(sys.argv[2]); res = {"rama": P["rama"], "slug": S}
    def leer(x):
        try: d = json.load(open(f"{RES}/{x}.json", encoding="utf-8"))
        except Exception: return None
        return d if d.get("rama") == P["rama"] else None
    falla = lambda q: {"rc": 9, "stdout": f"VEREDICTO FALLA (farm: {q})\n", "stderr": "", "falla": True}
    for x in ("limpio", "fondo", "golpes", "sincronia", "destellos"): res[x] = leer(x) or falla(f"no hay resultado de {x}: el runner falló o no corrió")
    # sincronia_todos: juntar R de todas las partes en el orden del clips_dur.json y correr el MISMO resumen del original
    R = {}; err = []
    for k in range(n):
        d = leer(f"parte_{k}")
        if not d or "R" not in d: err.append(f"parte {k}: {(d or {}).get('error', 'sin resultado')}"); continue
        R.update(dict(zip(d["idx"], d["R"])))
    if err or sorted(R) != list(range(len(V))): res["sincronia_todos"] = falla(f"faltan clips medidos ({len(R)} de {len(V)}): {err}")
    else:
        src = open("sincronia_todos.py", encoding="utf-8").read(); lin = "with ThreadPoolExecutor(3) as ex: R = list(ex.map(uno, V))"
        if src.count(lin) != 1: res["sincronia_todos"] = falla("sincronia_todos.py cambió: no encuentro la línea de medida para juntar")
        else:
            ns = {"__name__": "__main__", "__R__": [R[i] for i in range(len(V))]}; sys.argv = ["sincronia_todos.py", M, J, DC]; out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out): exec(compile(src.replace(lin, "R = __R__"), "sincronia_todos.py", "exec"), ns)
                res["sincronia_todos"] = {"rc": 0, "stdout": out.getvalue(), "stderr": "", "R": ns["__R__"]}   # R: medida de cada clip, para comparar
            except Exception as e: res["sincronia_todos"] = falla(f"juntar: {e!r}"[:500])
    res["mp4_sha256"] = res["limpio"].get("sha256")
    json.dump(res, open("resultado.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: (v.get("rc"), v.get("stdout", "")[-300:]) if isinstance(v, dict) else v for k, v in res.items()}, ensure_ascii=False, indent=1))
