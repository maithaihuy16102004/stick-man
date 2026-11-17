import json, numpy as np, os
from PIL import Image
from scipy import ndimage
JOB='/home/hatch/workspace/agent/jobs/req_3ee64748a857/frames'
TR='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes/tracks'
FACE=np.array([247,243,232])
def gaze_offset(a,h):
    x0,x1,y0,y1=h['x0'],h['x1'],h['y0'],h['y1']; w,hgt=x1-x0+1,y1-y0+1
    dark=(a[:,:,0].astype(int)+a[:,:,1].astype(int)+a[:,:,2].astype(int)<170)
    fac=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    ex0,ex1,ey0,ey1=max(0,x0-8),min(a.shape[1],x1+9),max(0,y0-8),min(a.shape[0],y1+9)
    disc=ndimage.binary_fill_holes(fac[ey0:ey1,ex0:ex1])
    disc=ndimage.binary_erosion(disc,iterations=7)
    full=np.zeros(a.shape[:2],bool); full[ey0:ey1,ex0:ex1]=disc
    by0,by1=int(y0+0.30*hgt),int(y0+0.72*hgt)
    band=dark[by0:by1,x0:x1+1]&full[by0:by1,x0:x1+1]
    lab,n=ndimage.label(band)
    sizes=np.bincount(lab.ravel())
    if n==0: return None
    idx=np.argsort(-sizes[1:])[:3]+1
    pts=[]
    for i in idx:
        if sizes[i]<30: continue
        ys,xs=np.where(lab==i)
        pts.append((xs.mean()+x0,ys.mean()+by0,sizes[i]))
    if not pts: return None
    pts.sort(key=lambda p:p[1])
    use=pts[:2]
    tot=sum(p[2] for p in use)
    ecx=sum(p[0]*p[2] for p in use)/tot
    return round(ecx-h['cx'],1)
for shot,hi in [(9,0),(9,1),(2,0)]:
    tr=json.load(open(f'{TR}/shot_{shot:03d}.json'))
    fs=sorted(tr)
    vals=[]
    for f in fs:
        hs=tr[f]
        if len(hs)<=hi: vals.append(None); continue
        a=np.asarray(Image.open(f'{JOB}/shot_{shot:03d}/{f}').convert('RGB'))
        vals.append(gaze_offset(a,hs[hi]))
    vv=np.array([v for v in vals if v is not None])
    print(f'shot #{shot} head{hi}: n={len(vv)} mean={vv.mean():.1f} std={vv.std():.1f} min={vv.min()} max={vv.max()} range={vv.max()-vv.min():.1f}')
    print('  series:',[v for v in vals[::6]])
