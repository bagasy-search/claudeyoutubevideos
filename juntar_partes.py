# 08-dic-2026: une las partes de boca y gente. Si falta UNA parte no escribe ese resultado: el juez lo da por fallado (nunca aprueba a medias).
#   python3 juntar_partes.py <partes/> <n> <res/>
import sys, os, json, gzip, shutil, glob
P, n, R = sys.argv[1], int(sys.argv[2]), sys.argv[3]
B = [f"{P}/boca-{k}/caras.json.gz" for k in range(n)]; G = [f"{P}/gente-{k}/gente.json" for k in range(n)]
if all(map(os.path.exists, B)):
    os.makedirs(f"{R}/boca", exist_ok=True); L = [json.load(gzip.open(f, "rt", encoding="utf-8")) for f in B]
    json.dump({"fps": L[0]["fps"], "cuadros": sorted((c for x in L for c in x["cuadros"]), key=lambda c: c[0]), "db": L[0]["db"]}, gzip.open(f"{R}/boca/caras.json.gz", "wt", encoding="utf-8"))
    for f in glob.glob(f"{P}/boca-0/*.json"): shutil.copy(f, f"{R}/boca/")
    print("boca: partes", n, "cuadros", sum(len(x["cuadros"]) for x in L))
else: print("FALTAN partes de boca", [f for f in B if not os.path.exists(f)])
if all(map(os.path.exists, G)):
    os.makedirs(f"{R}/gente/hojas", exist_ok=True); L = sorted((r for f in G for r in json.load(open(f, encoding="utf-8"))), key=lambda r: r["plano"])
    json.dump(L, open(f"{R}/gente/gente.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    for f in glob.glob(f"{P}/gente-*/hojas/*.jpg"): shutil.copy(f, f"{R}/gente/hojas/")
    print("gente: planos", len(L))
else: print("FALTAN partes de gente", [f for f in G if not os.path.exists(f)])
