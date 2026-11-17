import os, json, numpy as np
from PIL import Image
from scipy import ndimage
M='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes/mids'
OUT='/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r7_probes'
FACE=np.array([247,243,232])
def heads(a):
    mask=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    lab,n=ndimage.label(mask)
    sizes=np.bincount(lab.ravel()); objs=ndimage.find_objects(lab)
    out=[]
    for i in range(1,n+1):
        if sizes[i]<800: continue
        sl=objs[i-1]
        y0,y1=sl[0].start,sl[0].stop-1; x0,x1=sl[1].start,sl[1].stop-1
        w,h=x1-x0+1,y1-y0+1
        if w<40 or h<40 or abs(w-h)/max(w,h)>0.45: continue
        sub=(lab[sl]==i); ys,xs=np.where(sub)
        out.append({'cx':float(xs.mean()+x0),'cy':float(ys.mean()+y0),'x0':x0,'x1':x1,'y0':y0,'y1':y1})
    return sorted(out,key=lambda d:d['cx'])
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
    if n==0: return None,0
    # two largest comps = eyes (exclude mouth: mouth is lower; restrict to top 2 by size in upper 2/3 of band?)
    idx=np.argsort(-sizes[1:])[:3]+1
    pts=[]
    for i in idx:
        if sizes[i]<30: continue
        ys,xs=np.where(lab==i)
        pts.append((xs.mean()+x0,ys.mean()+by0,sizes[i]))
    if not pts: return None,0
    # eyes = the two comps with smallest y (highest); if only one big comp, use it
    pts.sort(key=lambda p:p[1])
    use=pts[:2]
    tot=sum(p[2] for p in use)
    ecx=sum(p[0]*p[2] for p in use)/tot
    return round(ecx-h['cx'],1),len(use)
print('=== mid-frame gaze offsets (px from head cx; + = looking right) ===')
for f in sorted(os.listdir(M)):
    s=int(f[1:3])
    a=np.asarray(Image.open(f'{M}/{f}').convert('RGB'))
    hs=heads(a)
    offs=[]
    for h in hs:
        o,nc=gaze_offset(a,h)
        offs.append(o)
    print(f'#{s}: {offs}')
