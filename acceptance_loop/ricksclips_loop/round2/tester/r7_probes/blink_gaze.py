import os, json, numpy as np
from PIL import Image
from scipy import ndimage
JOB='/home/hatch/workspace/agent/jobs/req_3ee64748a857/frames'
TR='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes/tracks'
FACE=np.array([247,243,232])
def load(s,f):
    return np.asarray(Image.open(f'{JOB}/shot_{s:03d}/{f}').convert('RGB'))
def darkmask(a):
    return (a[:,:,0].astype(int)+a[:,:,1].astype(int)+a[:,:,2].astype(int)<170)
def discmask(a,box):
    x0,x1,y0,y1=box
    fac=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    ex0,ex1,ey0,ey1=max(0,x0-8),min(a.shape[1],x1+9),max(0,y0-8),min(a.shape[0],y1+9)
    d=ndimage.binary_fill_holes(fac[ey0:ey1,ex0:ex1])
    d=ndimage.binary_erosion(d,iterations=7)
    full=np.zeros(a.shape[:2],bool); full[ey0:ey1,ex0:ex1]=d
    return full
# ---- framing + cuts + walk from tracks ----
print('=== FRAMING (median head height per shot, cuts) ===')
for s in range(17):
    tr=json.load(open(f'{TR}/shot_{s:03d}.json'))
    hs=[]; cuts=[]
    for f,heads in tr.items():
        for h in heads:
            hs.append(h['y1']-h['y0']+1)
            if h['y0']<=2 or h['y1']>=1078 or h['x0']<=2 or h['x1']>=1918:
                cuts.append((f,h['x0'],h['x1'],h['y0'],h['y1']))
    if hs:
        print(f'#{s}: median head h={int(np.median(hs))}px range {min(hs)}-{max(hs)} cuts={len(cuts)} {cuts[:3]}')
    else:
        print(f'#{s}: no heads')
print('=== WALK shot #1 head travel ===')
tr=json.load(open(f'{TR}/shot_001.json'))
fs=sorted(tr)
for hi in range(2):
    cxs=[tr[f][hi]['cx'] for f in fs if len(tr[f])>hi]
    cys=[tr[f][hi]['cy'] for f in fs if len(tr[f])>hi]
    print(f'head{hi}: cx {cxs[0]:.0f}->{cxs[-1]:.0f} travel {cxs[-1]-cxs[0]:+.0f}px, cy range {min(cys):.0f}-{max(cys):.0f}')
json.dump({'walk':True},open('/tmp/x.json','w'))
