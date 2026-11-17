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
        out.append((x0,x1,y0,y1))
    return sorted(out)
def brows(a,box):
    x0,x1,y0,y1=box
    w,h=x1-x0+1,y1-y0+1
    dark=(a[:,:,0].astype(int)+a[:,:,1].astype(int)+a[:,:,2].astype(int)<170)
    fac=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    # filled head disc for THIS head: restrict to expanded bbox, fill holes, erode to drop outline ring
    ex0,ex1,ey0,ey1=max(0,x0-8),min(a.shape[1],x1+9),max(0,y0-8),min(a.shape[0],y1+9)
    disc=ndimage.binary_fill_holes(fac[ey0:ey1,ex0:ex1])
    disc=ndimage.binary_erosion(disc,iterations=7)
    zy0=int(y0+0.06*h); zy1=int(y0+0.45*h)
    zx0=int(x0+0.10*w); zx1=int(x1-0.10*w)
    sub=dark[zy0:zy1,zx0:zx1] & disc[zy0-ey0:zy1-ey0,zx0-ex0:zx1-ex0]
    lab,n=ndimage.label(sub)
    sizes=np.bincount(lab.ravel()); objs=ndimage.find_objects(lab)
    cands=[]
    for i in range(1,n+1):
        if sizes[i]<25: continue
        sl=objs[i-1]
        yy0,yy1=sl[0].start,sl[0].stop-1; xx0,xx1=sl[1].start,sl[1].stop-1
        cw,ch=xx1-xx0+1,yy1-yy0+1
        if cw<12 or cw>0.45*w or ch<3 or ch>0.18*h: continue
        ys,xs=np.where(lab[sl]==i)
        if xs.std()<3: continue
        m_,b_=np.polyfit(xs,ys,1)
        ang=float(np.degrees(np.arctan(m_)))
        cands.append({'cx':float(xs.mean()+xx0+zx0),'cy':float(ys.mean()+yy0+zy0),'angle':round(ang,1),'w':cw,'h':ch,'n':int(sizes[i])})
    cands.sort(key=lambda d:d['cx'])
    return cands
res={}
for f in sorted(os.listdir(M)):
    s=int(f[1:3])
    a=np.asarray(Image.open(f'{M}/{f}').convert('RGB'))
    hs=heads(a)
    res[s]=[]
    for bi,box in enumerate(hs):
        br=brows(a,box)
        res[s].append({'box':box,'brows':br})
        print(f'shot #{s} head{bi} box={box} brows={[(b["angle"],b["w"],b["h"],b["n"]) for b in br]}')
json.dump(res,open(f'{OUT}/brow_fits.json','w'))
