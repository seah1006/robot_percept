import sys,time,numpy as np,mujoco
label=sys.argv[1]
from eval.run_benchmark import make_env,NAMES
import sim.env
print(label,'SRC',sim.env.__file__)
out={}
for name in ('mustard','box','cup'):
    for seed in range(6):
        env=make_env(name,seed,640,480); f=env.render_rgbd()
        for k in ('rgb','depth','seg'): out[f'{name}_{seed}_{k}']=f[k]
        if label=='new':
            # independent reference: plain Renderer with offsamples=0 model, decode IDs myself
            env.model.vis.quality.offsamples=0
            r=mujoco.Renderer(env.model,height=480,width=640)
            opt=mujoco.MjvOption(); opt.geomgroup[3]=0
            r.enable_segmentation_rendering(); r.update_scene(env.data,camera=env.cam,scene_option=opt); raw=r.render().copy(); r.close()
            seg=np.full((480,640),-1,np.int32)
            v=(raw[...,1]==int(mujoco.mjtObj.mjOBJ_GEOM))&(raw[...,0]>=0)
            seg[v]=env._geom_objects[raw[...,0][v]]
            out[f'{name}_{seed}_ref0']=seg
        env.close()
np.savez_compressed(f'/tmp/msaa_{label}.npz',**out)
env=make_env('mustard',0,640,480); env.render_rgbd()
ts=[]
for _ in range(60):
    t=time.perf_counter(); env.render_rgbd(); ts.append((time.perf_counter()-t)*1e3)
ts2=[]
for _ in range(60):
    t=time.perf_counter(); env.render_rgbd(segmentation=False); ts2.append((time.perf_counter()-t)*1e3)
print(label,'full ms mean %.2f p50 %.2f p95 %.2f | noseg mean %.2f p50 %.2f'%(np.mean(ts),np.percentile(ts,50),np.percentile(ts,95),np.mean(ts2),np.percentile(ts2,50)))
env.close()
