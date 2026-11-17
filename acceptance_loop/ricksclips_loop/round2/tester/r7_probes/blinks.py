import os, json, numpy as np
from PIL import Image
from scipy import ndimage
JOB='/home/hatch/workspace/agent/jobs/req_3ee64748a857/frames'
TR='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes/tracks'
OUT='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes'
FACE=np.array([247,243,232])
def eye_frac(a,box):
    x0,x1,y0,y1=box; w,h=x1-x0+1,y1-y0+1
    dark=(a[:,:,0].astype(int)+a[:,:,1].astype(int)+a[:,:,2].astype(int)<170)
    fac=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    ex0,ex1,ey0,ey1=max(0,x0-8),min(a.shape[1],x1+9),max(0,y0-8),min(a.shape[0],y1+9)
    disc=ndimage.binary_fill_holes(fac[ey0:ey1,ex0:ex1])
    disc=ndimage.binary_erosion(disc,iterations=7)
    full=np.zeros(a.shape[:2],bool); full[ey0:ey1,ex0:ex1]=disc
    by0,by1=int(y0+0.35*h),int(y0+0.65*h)
    bx0,bx1=int(x0+0.15*w),int(x1-0.15*w)
    band=full[by0:by1,bx0:bx1]
    if band.sum()<50: return None
    return float((dark[by0:by1,bx0:bx1]&band).sum()/band.sum())
results={}
for s in range(17):
    tr=json.load(open(f'{TR}/shot_{s:03d}.json'))
    fs=sorted(tr)
    if not fs or all(len(tr[f])==0 for f in fs):
        print(f'#{s}: no heads'); results[s]=[]; continue
    # build tracks by nearest centroid
    ntrk=max(len(tr[f]) for f in fs)
    tracks=[[] for _ in range(ntrk)]
    prev=None
    for f in fs:
        hs=tr[f]
        if prev is None:
            for i,h in enumerate(hs): tracks[i].append((f,h))
            prev=hs; continue
        used=set()
        order=sorted(range(len(hs)),key=lambda i: hs[i]['cx'])
        for i in order:
            best=None;bd=1e9
            for j,p in enumerate(prev):
                if j in used: continue
                d=abs(hs[i]['cx']-p['cx'])+abs(hs[i]['cy']-p['cy'])
                if d<bd: bd=d;best=j
            if best is not None and bd<400:
                tracks[best].append((f,hs[i])); used.add(best)
            else:
                # new track
                tracks.append([(f,hs[i])])
        prev=hs
    shot_res=[]
    for ti,track in enumerate(tracks):
        if len(track)<8: continue
        series=[]
        for f,h in track:
            a=np.asarray(Image.open(f'{JOB}/shot_{s:03d}/{f}').convert('RGB'))
            series.append(eye_frac(a,(h['x0'],h['x1'],h['y0'],h['y1'])))
        vals=np.array([v for v in series if v is not None])
        if len(vals)<8: continue
        med=float(np.median(vals))
        # dips
        dips=[]; i=0
        thr=0.40*med
        while i<len(series):
            if series[i] is not None and series[i]<thr:
                j=i
                while j<len(series) and series[j] is not None and series[j]<thr: j+=1
                if 1<=(j-i)<=4: dips.append((track[i][0],track[j-1][0],j-i,round(series[i],3)))
                i=j
            else: i+=1
        unmeas = med<0.05
        shot_res.append({'track':ti,'nframes':len(track),'median':round(med,3),'dips':dips,'unmeasurable':unmeas})
        print(f'#{s} track{ti}: frames={len(track)} median={med:.3f} dips={len(dips)} {dips if dips else ""} {"UNMEASURABLE" if unmeas else ""}')
    results[s]=shot_res
json.dump(results,open(f'{OUT}/blink_results.json','w'))
tot=sum(len([d for t in v for d in t['dips']]) for v in results.values())
print('TOTAL dips:',tot)
