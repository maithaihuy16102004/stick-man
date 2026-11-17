import os, json, numpy as np
from PIL import Image
from scipy import ndimage
JOB='/home/hatch/workspace/agent/jobs/req_3ee64748a857/frames'
OUT='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes/tracks'
FACE=np.array([247,243,232])
def heads_in_frame(path):
    a=np.asarray(Image.open(path).convert('RGB')).astype(int)
    mask=(np.abs(a-FACE).sum(axis=2)<30)
    lab,n=ndimage.label(mask)
    if n==0: return []
    sizes=np.bincount(lab.ravel())
    objs=ndimage.find_objects(lab)
    out=[]
    for i in range(1,n+1):
        if sizes[i]<800: continue
        sl=objs[i-1]
        y0,y1=sl[0].start,sl[0].stop-1; x0,x1=sl[1].start,sl[1].stop-1
        w,h=x1-x0+1,y1-y0+1
        if w<40 or h<40 or abs(w-h)/max(w,h)>0.45: continue
        sub=(lab[sl]==i)
        ys,xs=np.where(sub)
        out.append({'cx':float(xs.mean()+x0),'cy':float(ys.mean()+y0),'x0':int(x0),'x1':int(x1),'y0':int(y0),'y1':int(y1),'area':int(sizes[i])})
    out.sort(key=lambda d:d['cx'])
    return out
for s in range(17):
    d=f'{JOB}/shot_{s:03d}'
    fs=sorted(os.listdir(d))
    tr={}
    for f in fs:
        tr[f]=heads_in_frame(f'{d}/{f}')
    json.dump(tr,open(f'{OUT}/shot_{s:03d}.json','w'))
    nheads=[len(v) for v in tr.values()]
    print(s,'frames',len(fs),'heads/frame min/med/max',min(nheads),int(np.median(nheads)),max(nheads),flush=True)
print('DONE')
