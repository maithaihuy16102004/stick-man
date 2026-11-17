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
def disc_for(a,box):
    x0,x1,y0,y1=box
    fac=(np.abs(a.astype(int)-FACE).sum(axis=2)<30)
    ex0,ex1,ey0,ey1=max(0,x0-8),min(a.shape[1],x1+9),max(0,y0-8),min(a.shape[0],y1+9)
    disc=ndimage.binary_fill_holes(fac[ey0:ey1,ex0:ex1])
    disc=ndimage.binary_erosion(disc,iterations=7)
    return disc,(ex0,ey0)
def comps(mask,off,min_n=25):
    lab,n=ndimage.label(mask)
    sizes=np.bincount(lab.ravel()); objs=ndimage.find_objects(lab)
    out=[]
    for i in range(1,n+1):
        if sizes[i]<min_n: continue
        sl=objs[i-1]
        out.append({'x0':sl[1].start+off[0],'x1':sl[1].stop-1+off[0],'y0':sl[0].start+off[1],'y1':sl[0].stop-1+off[1],'n':int(sizes[i]),'sl':sl,'lab':lab,'id':i})
    return out
def fit_angle(c):
    ys,xs=np.where(c['lab'][c['sl']]==c['id'])
    if xs.std()<3: return None
    m_,b_=np.polyfit(xs,ys,1)
    return round(float(np.degrees(np.arctan(m_))),1)
def identify(a,box):
    x0,x1,y0,y1=box
    # hat: orange above head
    hat_zone=a[max(0,y0-90):y0+5,x0:x1+1].astype(int)
    r,g,b=hat_zone[:,:,0],hat_zone[:,:,1],hat_zone[:,:,2]
    hat=int(((r>200)&(g>70)&(g<150)&(b<70)).sum())
    # beard: (201,204,209) below face center
    beard_zone=a[y0+(y1-y0)//2:y1+1,x0:x1+1].astype(int)
    beard=int((np.abs(beard_zone-np.array([201,204,209])).sum(axis=2)<25).sum())
    if hat>300: return 'BeNam'
    if beard>800: return 'OngBa'
    return 'Linh'
res={}
for f in sorted(os.listdir(M)):
    s=int(f[1:3])
    a=np.asarray(Image.open(f'{M}/{f}').convert('RGB'))
    dark=(a[:,:,0].astype(int)+a[:,:,1].astype(int)+a[:,:,2].astype(int)<170)
    hs=heads(a)
    res[s]=[]
    for box in hs:
        x0,x1,y0,y1=box; w,h=x1-x0+1,y1-y0+1
        disc,(ex0,ey0)=disc_for(a,box)
        # eye band: 0.30h..0.72h; find two largest dark comps
        ey0b,ey1b=int(y0+0.30*h),int(y0+0.72*h)
        emask=dark[ey0b:ey1b,x0:x1+1] & disc[ey0b-ey0:ey1b-ey0,x0-ex0:x1+1-ex0]
        ecs=comps(emask,(x0,ey0b))
        ecs.sort(key=lambda c:-c['n'])
        eyes=ecs[:2]
        eye_top=min([e['y0'] for e in eyes]) if eyes else int(y0+0.45*h)
        # brow zone: 0.05h .. eye_top-2
        by0=int(y0+0.05*h); by1=max(eye_top-2,by0+5)
        bmask=dark[by0:by1,x0:x1+1] & disc[by0-ey0:by1-ey0,x0-ex0:x1+1-ex0]
        bcs=comps(bmask,(x0,by0))
        brows=[]
        for c in bcs:
            cw,ch=c['x1']-c['x0']+1,c['y1']-c['y0']+1
            if cw<10 or cw>0.45*w or ch<3 or ch>0.12*h: continue
            ang=fit_angle(c)
            if ang is None: continue
            brows.append({'angle':ang,'w':cw,'h':ch,'n':c['n'],'cx':(c['x0']+c['x1'])/2})
        brows.sort(key=lambda d:d['cx'])
        who=identify(a,box)
        res[s].append({'who':who,'box':box,'brows':brows,'eye_top':eye_top})
        print(f'shot #{s} {who} box={box} eye_top={eye_top} brows={[(b["angle"],b["w"],b["h"]) for b in brows]}')
json.dump(res,open(f'{OUT}/brow_fits2.json','w'))
