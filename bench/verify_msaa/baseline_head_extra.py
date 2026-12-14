import sys,time,json,numpy as np,cv2
sys.path.insert(0,'/tmp/headsrc')
import sim.env
print('SRC',sim.env.__file__)
from eval.run_benchmark import make_env
from bench_helpers import bbox,lcc
env=make_env('mustard',0,640,480); env.render_rgbd()
ts=[]
for _ in range(30):
    t=time.perf_counter(); env.render_rgbd(); ts.append((time.perf_counter()-t)*1e3)
print('render_rgbd 640x480 ms p50/p95',np.percentile(ts,50),np.percentile(ts,95))
env.close()
from sim.cell_scene_eval import open_evaluation_scene
import mujoco
scene=open_evaluation_scene(1000,640,480);w=scene._world;out={}
for s in (4,0):
    if w.renderer is not None:w.renderer.close();w.renderer=None
    w.model.vis.quality.offsamples=s
    scene.rgb();w.renderer.enable_segmentation_rendering();opt=mujoco.MjvOption();opt.geomgroup[3]=0
    w.renderer.update_scene(w.data,camera='front',scene_option=opt);seg=w.renderer.render().copy();w.renderer.disable_segmentation_rendering()
    for item in scene.ground_truth():
        ids=np.where(w.model.geom_bodyid==w.model.body(item['instance_id']).id)[0]
        m=np.isin(seg[:,:,0],ids)&(seg[:,:,1]==int(mujoco.mjtObj.mjOBJ_GEOM)); c,n=lcc(m)
        out[f'{s}/{item["instance_id"]}']=dict(px=int(m.sum()),bbox=bbox(m),outside_lcc=int(m.sum()-c.sum()),ncomp=n)
for k,v in out.items(): print('cell',k,v)
json.dump(out,open('/home/user/work/robot_percept/bench/verify_msaa/baseline_head_cell.json','w'))
