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
# translation 40 frames, 3px/frame diag
tr=[(200+3*i,200+2*i,1.0) for i in range(40)]
i1,r1=run(tr); chk('LK translation minIoU>=.9',min(i1)>=.9 and not any(r['lost'] for r in r1),(round(min(i1),4),round(i1[-1],4)))
# zoom in 1%/frame 30 frames
zm=[(300,240,1.0*1.01**i) for i in range(30)]
i2,r2=run(zm); chk('LK zoom 1%/f minIoU>=.85',min(i2)>=.85,(round(min(i2),4),round(i2[-1],4)))
# rotation 1deg/frame
ro=[(300,240,1.0,i) for i in range(20)]
i3,r3=run(ro); print('INFO rotation 20deg minIoU',round(min(i3),4),'lost',any(r['lost'] for r in r3))
# fast motion 25px/frame
fa=[(150+25*i,240,1.0) for i in range(15)]
i4,r4=run(fa); print('INFO fast 25px/f minIoU',round(min(i4),4),'lost',any(r['lost'] for r in r4))
chk('LK fast 25px/f IoU>=.8',min(i4)>=.8)
# disappearance -> lost
dis=[(300,240,1.0,0,True)]*3+[(300,240,1.0,0,False)]*6
f0,b0=render(300,240,1.0); t=BoxTracker(f0,b0,'o',max_age_frames=None,max_age_seconds=None)
lostat=None
for k,p in enumerate(dis[1:]):
    f,_=render(*p[:3],visible=p[4]); r=t.update(f)
    if r['lost'] and lostat is None: lostat=k+1
print('INFO lost at frame after disappear (disappear idx 3):',lostat)
chk('disappear -> lost + needs_redetect', lostat is not None and r['needs_redetect'] and r['lost'], lostat)
# sticky
f,_=render(300,240,1.0); r=t.update(f); chk('lost sticky until init', r['lost'])
r=t.init(f0,b0); chk('init resets lost', not r['lost'] and r['confidence']==1.0)
# leaving frame
out=[(500+30*i,240,1.0) for i in range(12)]
f0,b0=render(*out[0]); t=BoxTracker(f0,b0,max_age_frames=None,max_age_seconds=None)
for p in out[1:]:
    r=t.update(render(*p)[0])
chk('leaving frame -> lost', r['lost'], [round(x) for x in r['bbox']])
# textureless init
flat=np.full((H,W,3),128,np.uint8); t=BoxTracker(flat,(100,100,200,200)); chk('textureless -> lost at init', t._result()['lost'])
# age
f0,b0=render(300,240,1.0); t=BoxTracker(f0,b0,max_age_frames=3,max_age_seconds=None)
rs=[t.update(f0) for _ in range(4)]; chk('age_frames -> needs_redetect', not rs[1]['needs_redetect'] and rs[2]['needs_redetect'] and not rs[2]['lost'],[x['needs_redetect'] for x in rs])
t=BoxTracker(f0,b0,max_age_frames=None,max_age_seconds=.2); time.sleep(.3); chk('age_seconds -> needs_redetect', t.update(f0)['needs_redetect'])
# MIL
try:
    i5,r5=run(tr[:25],method='mil'); print('INFO MIL translation minIoU',round(min(i5),4),'lost',any(r['lost'] for r in r5)); chk('MIL runs', True)
except Exception as e: chk('MIL runs',False,repr(e))
# multi
f0,_=render(200,200,1.0); m=MultiBoxTracker(max_age_frames=None,max_age_seconds=None)
m.init(f0,[dict(bbox=(100,100,300,300),label='a')]); 
rs=m.update(render(203,202,1.0)[0]); chk('multi ids/labels', rs[0]['id']==0 and rs[0]['label']=='a')
# validation
for bad in [(-5,0,50,50),(10,10,10,10),(0,0,700,50),(float('nan'),0,5,5)]:
    try: BoxTracker(f0,bad); chk('reject bbox %s'%(bad,),False)
    except ValueError: chk('reject bbox %s'%(bad,),True)
try: t.update(np.zeros((100,100,3),np.uint8)); chk('size change rejected',False)
except ValueError: chk('size change rejected',True)
try: BoxTracker().update(f0); chk('update before init',False)
except RuntimeError: chk('update before init',True)
# timing (reference only)
f0,b0=render(300,240,1.0); frames=[render(300+i%3,240,1.0)[0] for i in range(30)]
for n in (1,2,3):
    m=MultiBoxTracker(max_age_frames=None,max_age_seconds=None); m.init(f0,[dict(bbox=(200+20*k,140,400,340)) for k in range(n)])
    for fr in frames[:5]: m.update(fr)
    ts=[]
    for fr in frames[5:25]:
        a=time.perf_counter(); m.update(fr); ts.append((time.perf_counter()-a)*1000)
    print('TIMING boxes=%d mean %.2f ms p95 %.2f ms'%(n,np.mean(ts),np.percentile(ts,95)))
mods=[x for x in sys.modules if any(k in x.lower() for k in ('sam2','foundationpose','torch','grounding'))]
chk('no sam2/FP/torch/grounding loaded', not mods, mods)
print('cv2',cv2.__version__,'threads',cv2.getNumThreads())
print('SUMMARY',sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])