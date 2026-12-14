import sys,json,time,glob,importlib.util,numpy as np
from pathlib import Path
import sim, sim.env as newmod
spec=importlib.util.spec_from_file_location('sim.env_old','/home/user/work/robot_percept/bench/verify_msaa/env_b80d817.py')
oldmod=importlib.util.module_from_spec(spec); sys.modules['sim.env_old']=oldmod; spec.loader.exec_module(oldmod)
assert not hasattr(oldmod.SimEnv,'_seg_renderer_marker')
from eval.run_benchmark import NAMES,ROOT
def mk(cls,name,seed,w,h):
    env=cls(objects=('mustard',) if name=='mustard' else (),seed=seed,width=w,height=h)
    if name!='mustard':
        full=NAMES[name]; d=ROOT/'cad_uploads/converted'/full
        env.add_object_from_mesh(full,d/(full+'.obj'),sorted(d.glob('*_collision_coacd_*.obj')))
    env.reset(seed=seed,randomize=True); return env
def click(m):
    y,x=np.nonzero(m); i=np.argmin((x-x.mean())**2+(y-y.mean())**2); return [int(x[i]),int(y[i])]
def iou(a,b): return float((a&b).sum()/max((a|b).sum(),1))
rows=[]
for f in sorted(glob.glob('bench/eval/fp_n30_r3/*_replay.npz')+glob.glob('bench/eval/fp_smoke_v1/*_replay.npz')):
    p=Path(f); name,seed=p.stem.replace('_replay','').rsplit('_',1); seed=int(seed); z=np.load(f)
    h,w=z['rgb'].shape[:2]
    eo=mk(oldmod.SimEnv,name,seed,w,h); en=mk(newmod.SimEnv,name,seed,w,h)
    fo=eo.render_rgbd(); fn=en.render_rgbd()
    oid=eo.object_ids[NAMES[name]]; om=fo['seg']==oid; nm=fn['seg']==oid; sm=z['sam_mask'].astype(bool)
    dd=np.abs(fo['depth']-fn['depth'])
    rows.append(dict(ds=p.parent.name,obj=name,seed=seed,rgb_old_new=int(np.count_nonzero(fo['rgb']!=fn['rgb'])),rgb_saved_new=int(np.count_nonzero(z['rgb']!=fn['rgb'])),
      gt_saved_vs_old=int(np.count_nonzero(z['gt_mask']!=om)),depth_px=int(np.count_nonzero(fo['depth']!=fn['depth'])),depth_saved_new_px=int(np.count_nonzero(z['depth']!=fn['depth'])),depth_max=float(dd.max()),
      seg_px=int(np.count_nonzero(fo['seg']!=fn['seg'])),iou_old=iou(sm,om),iou_saved=iou(sm,z['gt_mask'].astype(bool)),iou_new=iou(sm,nm),
      click_saved=z['click'].tolist(),click_old=click(om),click_new=click(nm),
      far_old=int(om.sum()-0),new_extra=int((nm&~om).sum()),old_extra=int((om&~nm).sum()),
      ov_old=bool((sm&om).any()),ov_new=bool((sm&nm).any()),
      ovcount_old=int((sm&om).sum()),ovcount_new=int((sm&nm).sum()),
      other_ids_diff=int(np.count_nonzero((fo['seg']!=fn['seg'])&(fo['seg']!=oid)&(fn['seg']!=oid)))))
    eo.close(); en.close()
json.dump(rows,open('bench/verify_msaa/v_replay.json','w'))
def agg(sel,tag):
    r=[x for x in rows if sel(x)]
    if not r: return
    print(tag,len(r),'iou_saved %.6f old %.6f new %.6f'%tuple(np.mean([x[k] for x in r]) for k in('iou_saved','iou_old','iou_new')))
agg(lambda x:x['ds']=='fp_n30_r3','mustard28')
for o in('mustard','box','cup'): agg(lambda x,o=o:x['ds']=='fp_smoke_v1' and x['obj']==o,'smoke '+o)
print('N',len(rows),'rgb_old_new',sum(x['rgb_old_new'] for x in rows),'rgb_files_changed',sum(x['rgb_old_new']>0 for x in rows),'rgb_saved_new',sum(x['rgb_saved_new'] for x in rows))
print('gt_saved_vs_old',sum(x['gt_saved_vs_old'] for x in rows),'depth sum',sum(x['depth_px'] for x in rows),'max',max(x['depth_px'] for x in rows),'depth_saved_new',sum(x['depth_saved_new_px'] for x in rows),'depthmax_m',max(x['depth_max'] for x in rows))
print('seg px diff sum',sum(x['seg_px'] for x in rows),'other_ids_diff',sum(x['other_ids_diff'] for x in rows),'new_extra',sum(x['new_extra'] for x in rows),'old_extra',sum(x['old_extra'] for x in rows))
print('click changed old vs new',sum(x['click_old']!=x['click_new'] for x in rows),'saved vs old mismatch',sum(x['click_saved']!=x['click_old'] for x in rows))
for ds in('fp_n30_r3','fp_smoke_v1'):
  for o in('mustard','box','cup'):
    r=[x for x in rows if x['ds']==ds and x['obj']==o]
    if r: print(ds,o,len(r),'click chg',sum(x['click_old']!=x['click_new'] for x in r))
print('overlap choice changed',sum(x['ov_old']!=x['ov_new'] for x in rows),'overlap zero old/new',sum(not x['ov_old'] for x in rows),sum(not x['ov_new'] for x in rows))
# timing
eo=mk(oldmod.SimEnv,'mustard',0,640,480); en=mk(newmod.SimEnv,'mustard',0,640,480)
for _ in range(5): eo.render_rgbd(); en.render_rgbd()
d=[]
for k in range(30):
    a,b=(eo,en) if k%2==0 else (en,eo)
    t=time.perf_counter(); a.render_rgbd(); t1=time.perf_counter(); b.render_rgbd(); t2=time.perf_counter()
    o,n=((t1-t)*1e3,(t2-t1)*1e3) if k%2==0 else ((t2-t1)*1e3,(t1-t)*1e3)
    d.append((o,n))
d=np.array(d); diff=d[:,1]-d[:,0]
rng=np.random.default_rng(0); bs=[rng.choice(diff,len(diff)).mean() for _ in range(5000)]
print('timing old %.3f new %.3f diff %.3f CI[%.3f,%.3f]'%(d[:,0].mean(),d[:,1].mean(),diff.mean(),*np.percentile(bs,[2.5,97.5])))
eo.close(); en.close()