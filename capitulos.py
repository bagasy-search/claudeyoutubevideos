# en el farm: m.mp4 → cap/<n>.mp4 (720x1280, liviano para el teléfono)
import json,os,subprocess
from concurrent.futures import ThreadPoolExecutor
T=json.load(open("clips_dur.json"))["clips"]; C={}
for a,b,_,esc,*r in T: C.setdefault(esc,[a,b])[1]=b
os.makedirs("cap",exist_ok=True)
def f(x):
    c,(a,b)=x; d=b-a
    subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{a:.3f}","-i","m.mp4","-t",f"{d:.3f}","-c:v","libx264","-preset","slow","-crf","22","-maxrate","2600k","-bufsize","5200k","-g","48","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-af",f"afade=t=out:st={d-.25:.3f}:d=.25","-movflags","+faststart",f"cap/{int(c[1:])}.mp4"],check=True)
with ThreadPoolExecutor(2) as ex: list(ex.map(f,C.items()))
subprocess.run("tar cf capitulos.tar cap && ls -l cap",shell=True,check=True)
