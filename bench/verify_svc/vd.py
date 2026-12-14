import sys, time, numpy as np, cv2
from perception.box_tracker import BoxTracker, MultiBoxTracker
R=[]
def chk(n,ok,i=''): R.append((n,bool(ok))); print(('PASS ' if ok else 'FAIL ')+n,i)
rng=np.random.default_rng(7)
H,W=480,640
bg=cv2.GaussianBlur(rng.integers(0,255,(H,W,3),dtype=np.uint8),(0,0),1.5)
tex=cv2.GaussianBlur(rng.integers(0,255,(200,200,3),dtype=np.uint8),(0,0),1.2)
def render(cx,cy,s,ang=0,visible=True):
    f=bg.copy()
    if not visible: return f,None
    M=cv2.getRotationMatrix2D((100,100),ang,s); M[0,2]+=cx-100; M[1,2]+=cy-100
    warped=cv2.warpAffine(tex,M,(W,H),flags=cv2.INTER_LINEAR,borderValue=(0,0,0))
    mask=cv2.warpAffine(np.full((200,200),255,np.uint8),M,(W,H))
    f[mask>0]=warped[mask>0]
    half=100*s
    return f,(cx-half,cy-half,cx+half,cy+half)
def iou(a,b):
    iw=max(0,min(a[2],b[2])-max(a[0],b[0])); ih=max(0,min(a[3],b[3])-max(a[1],b[1])); i=iw*ih
    return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i)
def run(path,method='lk',**kw):
    f0,b0=render(*path[0]); t=BoxTracker(f0,b0,'obj',method=method,max_age_frames=None,max_age_seconds=None,**kw)
    ious=[];res=[]
    for p in path[1:]:
        f,b=render(*p); r=t.update(f); res.append(r)
        if b: ious.append(iou(r['bbox'],b))
    return ious,res
for v in (6,10,15,25):
    pa=[(150+v*i,240,1.0) for i in range(12)]
    ii,rr=run(pa); print('speed',v,[round(x,2) for x in ii][:8],'lost',any(r['lost'] for r in rr),'conf',[round(r['confidence'],2) for r in rr][:4])
f0,b0=render(300,240,1.0); t=BoxTracker(f0,b0,max_age_frames=None,max_age_seconds=None)
for k in range(6):
    r=t.update(render(300,240,1.0,visible=False)[0]); print('vanish',k,round(r['confidence'],2),r['lost'],[round(x) for x in r['bbox']])
# vanish with flat black bg replacement (object-only texture)
bg2=np.zeros_like(bg); 