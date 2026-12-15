import sys,subprocess,numpy as np
p=subprocess.run(["ffmpeg","-v","error","-threads","2","-i",sys.argv[1],"-vf","scale=64:36","-pix_fmt","gray","-f","rawvideo","-"],capture_output=True).stdout
a=np.frombuffer(p,np.uint8).reshape(-1,36,64).astype(float)
e=np.concatenate([a[:,:14,:10].reshape(len(a),-1),a[:,:14,-10:].reshape(len(a),-1)],1)
print('blancos',[round(i/24,2) for i in np.where((e.mean(1)>222)&(e.std(1)<12))[0].tolist()])
# cuadros sueltos: distintos del anterior y del siguiente
d=np.abs(np.diff(a,axis=0)).mean((1,2)); x=[round((i+1)/24,2) for i in range(len(d)-1) if d[i]>14 and d[i+1]>14]
print('sueltos',x)
