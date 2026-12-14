import sys,json,time,numpy as np,cv2
sys.path.insert(0,'/tmp/headsrc')
from eval.run_benchmark import make_env,NAMES
def bbox(m):
    y,x=np.nonzero(m)
    return None if not len(x) else [int(x.min()),int(y.min()),int(x.max()),int(y.max())]
def area(b): return 0 if b is None else (b[2]-b[0]+1)*(b[3]-b[1]+1)
def lcc(m):
    n,l,st,_=cv2.connectedComponentsWithStats(m.astype(np.uint8),connectivity=8)
    if n<=1: return m.copy(),0
    k=1+np.argmax(st[1:,4]); return l==k,n-1
rows=[]
for name in ('mustard',):
  for seed in range(10):
    env=make_env(name,seed,640,480); full=NAMES[name]; oid=env.object_ids[full]
    env.render_rgbd()
    res={}
    for off in (4,0):
        env.model.vis.quality.offsamples=off; env.close()
        res[off]=env.render_rgbd()
    m4=res[4]['seg']==oid; m0=res[0]['seg']==oid
    c4,n4=lcc(m4); c0,n0=lcc(m0)
    b4,b0=bbox(m4),bbox(m0)
    rows.append(dict(obj=name,seed=seed,px4=int(m4.sum()),px0=int(m0.sum()),outside_lcc4=int(m4.sum()-c4.sum()),outside_lcc0=int(m0.sum()-c0.sum()),ncomp4=n4,ncomp0=n0,extra_vs0=int((m4&~m0).sum()),missing_vs0=int((~m4&m0).sum()),bb4=b4,bb0=b0,bbarea_ratio=(area(b4)/area(b0) if area(b0) else None),iou=float((m4&m0).sum()/max(1,(m4|m0).sum())),seg_all_diff=int((res[4]['seg']!=res[0]['seg']).sum()),rgb_eq=bool(np.array_equal(res[4]['rgb'],res[0]['rgb'])),depth_diff=int((res[4]['depth']!=res[0]['depth']).sum())))
    env.close()
json.dump(rows,open('/home/user/work/robot_percept/bench/verify_msaa/baseline_head.json','w'))
for r in rows: print(r['obj'],r['seed'],'px',r['px4'],r['px0'],'outLCC',r['outside_lcc4'],r['outside_lcc0'],'ncomp',r['ncomp4'],r['ncomp0'],'bb',r['bb4'],r['bb0'],'ratio',None if r['bbarea_ratio'] is None else round(r['bbarea_ratio'],2),'rgbeq',r['rgb_eq'])
