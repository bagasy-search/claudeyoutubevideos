# Rosa «El café de la abuela» (22-dic): tramos de tomas (Kling, Seedance y Muse) → partes → maestro. Corre EN EL FARM.
#   norm <k> <n>  |  fin       orden.json: id, src, h, e, vf, gan, parches[{src,ini,fin,desde}], audio_de[[a,b,desde]]
import json, os, subprocess, sys, glob
O = json.load(open("orden.json"))
def sh(*a): subprocess.run(a, check=True)
def dur(f, sel=None):
    c = ["ffprobe", "-v", "error"] + (["-select_streams", sel] if sel else []) + ["-show_entries", "stream=duration" if sel else "format=duration", "-of", "csv=p=0", f]
    return float(subprocess.check_output(c).decode().split()[0])
TOT = sum(x["e"] - x["h"] for x in O)
CAP = min(8000, int(1700 * 8 * 1000 / TOT) - 256)
ESC = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1"
if sys.argv[1] == "norm":
    k, N = int(sys.argv[2]), int(sys.argv[3]); L = [x for i, x in enumerate(O) if i * N // len(O) == k]
    os.makedirs("n", exist_ok=True); D = {}
    for x in L:
        f = f"clips/{x['src']}.mp4"; vd = dur(f, "v")
        a = round(x["h"] * 24); b = min(round(x["e"] * 24), int(vd * 24)); nf = b - a
        if nf < 8: raise SystemExit(f"{x['id']}: tramo de {nf} cuadros")
        ent = ["-i", f]; g = [f"[0:v]fps=24,{ESC}[v0]"]; ul = "v0"
        for i, p in enumerate(x.get("parches") or []):
            ent += ["-i", f"clips/{p['src']}.mp4"]; z = p["fin"] - p["ini"]
            g += [f"[{i+1}:v]fps=24,trim=start={p['desde']}:duration={z:.3f},setpts=PTS-STARTPTS+{p['ini']}/TB,{ESC}[q{i}]",
                  f"[{ul}][q{i}]overlay=enable='gte(t,{p['ini'] - .01:.3f})*lt(t,{p['fin'] - .01:.3f})':eof_action=repeat[w{i}]"]; ul = f"w{i}"
        vf = (x.get("vf") + "," + ESC + ",") if x.get("vf") else ""
        g += [f"[{ul}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,{vf}tpad=stop_mode=clone:stop_duration=1,trim=end_frame={nf},format=yuv420p[v]"]
        au = "[0:a]aresample=48000,aformat=channel_layouts=stereo"
        AD = x.get("audio_de") or []
        if AD:
            g += [f"{au},asplit={len(AD)+1}[a0]" + "".join(f"[s{i}]" for i in range(len(AD)))]
            mu = "+".join(f"between(t,{p},{q})" for p, q, d in AD); g += [f"[a0]volume=0:enable='{mu}'[m]"]
            for i, (p, q, d) in enumerate(AD): g += [f"[s{i}]atrim=start={d}:duration={q-p:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.05,afade=t=out:st={q-p-.05:.3f}:d=0.05,adelay={int(p*1000)}:all=1[r{i}]"]
            g += ["[m]" + "".join(f"[r{i}]" for i in range(len(AD))) + f"amix=inputs={len(AD)+1}:normalize=0:duration=first[a1]"]; au = "[a1]anull"
        g += [f"{au},atrim=start={a/24:.4f},asetpts=PTS-STARTPTS,volume={x.get('gan',0)}dB,alimiter=limit=0.63:attack=3:release=80:level=0,apad,atrim=end_sample={nf*2000},asetpts=N/SR/TB,afade=t=in:d=0.03,afade=t=out:st={nf/24-.08:.4f}:d=0.08[a]"]
        out = f"n/{x['id']}.mov"
        sh("ffmpeg", "-v", "error", "-y", *ent, "-filter_complex", ";".join(g), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", f"{CAP}k", "-bufsize", f"{CAP}k", "-r", "24", "-g", "48", "-keyint_min", "48", "-sc_threshold", "0", "-bf", "0",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "12288", "-c:a", "pcm_s16le", "-ar", "48000", out)
        d = dur(out)
        if abs(d - nf / 24) > 0.06: raise SystemExit(f"{x['id']}: {d}s de {nf/24}s")
        D[x["id"]] = [round(d, 3), round(a / 24, 3)]
    open(f"n{k}.txt", "w").write("".join(f"file 'n/{x['id']}.mov'\n" for x in L))
    if L: sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"n{k}.txt", "-c", "copy", f"parte_{k}.mov")
    json.dump(D, open(f"dur_{k}.json", "w")); print("parte", k, len(L), "tramos", round(sum(v[0] for v in D.values()), 1), "s")
if sys.argv[1] == "fin":
    D = {}
    for f in glob.glob("dur_*.json"): D.update(json.load(open(f)))
    P = sorted(glob.glob("parte_*.mov"), key=lambda p: int(p.split("_")[1].split(".")[0]))
    open("p.txt", "w").write("".join(f"file '{p}'\n" for p in P))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "p.txt", "-c", "copy", "todo.mov")
    t = 0; T = []
    for x in O: d = D[x["id"]][0]; T.append([round(t, 3), round(t + d, 3), x["id"], x["escena"], "-", None, D[x["id"]][1]]); t += d
    json.dump({"clips": T, "dur": round(t, 3)}, open("clips_dur.json", "w"))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", "todo.mov", "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1]); print(m); v = dur("todo.mov", "v")
    ln = f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000"
    sh("ffmpeg", "-v", "error", "-y", "-i", "todo.mov", "-map", "0:v", "-map", "0:a", "-af", f"{ln},apad", "-t", f"{v:.3f}", "-c:v", "copy", "-video_track_timescale", "12288", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "m.mp4")
    if abs(dur("m.mp4", "v") - dur("m.mp4", "a")) > 0.3 or abs(v - t) > 0.5: raise SystemExit(f"desalineado {v} {t}")
    print("maestro", dur("m.mp4"), len(T))
