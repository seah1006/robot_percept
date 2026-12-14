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
rows=[]; T0=time.time()
for f in sorted(glob.glob('bench/eval/fp_n30_r3/*_replay.npz')+glob.glob('bench/eval/fp_smoke_v1/*_replay.npz'))[int(sys.argv[1]):int(sys.argv[2])]:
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
    eo.close(); en.close(); print(p.name,time.time()-T0,flush=True)
json.dump(rows,open('bench/verify_msaa/v_part_%s.json'%sys.argv[1],'w'))
