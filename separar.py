# EN EL FARM: python3 separar.py trozos/tNN.wav → sep/htdemucs/tNN/{vocals,no_vocals}.wav   Lo mismo que «demucs --two-stems=vocals -n htdemucs --segment 7», sin ffmpeg.
import sys, os, torch, soundfile as sf
from demucs.pretrained import get_model
from demucs.apply import apply_model
f = sys.argv[1]; x, sr = sf.read(f, dtype="float32", always_2d=True); assert sr == 44100; w = torch.from_numpy(x.T.copy()); torch.set_num_threads(os.cpu_count() or 4)
m = get_model("htdemucs"); m.eval(); r = w.mean(0); n = (w - r.mean()) / r.std().clamp_min(1e-8)
with torch.no_grad(): s = apply_model(m, n[None], device="cpu", shifts=1, split=True, overlap=.25, segment=7, progress=False, num_workers=0)[0] * r.std() + r.mean()
i = m.sources.index("vocals"); v = s[i]; o = s.sum(0) - v; d = "sep/htdemucs/" + os.path.basename(f)[:-4]; os.makedirs(d, exist_ok=True)
for k, y in (("vocals", v), ("no_vocals", o)): sf.write(f"{d}/{k}.wav", y.T.numpy(), sr, subtype="FLOAT")
print("ok", d, w.shape[1] / sr)
