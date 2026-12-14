"""GT-only MSAA audit; no SAM/FP inference. Run under measure -> gpu locks."""
import json, time, subprocess, os
from pathlib import Path
import numpy as np
import cv2
from eval.run_benchmark import make_env, NAMES
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'bench/msaa'; OUT.mkdir(exist_ok=True)
def stats(m):
    n,l,s,_=cv2.connectedComponentsWithStats(m.astype(np.uint8),8)
    y,x=np.nonzero(m)
    return dict(pixels=int(m.sum()),outside_largest=int(m.sum()-max(s[1:,4],default=0)),components=n-1,bbox=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)] if len(x) else None)
def click(m):
    y,x=np.nonzero(m)
    if not len(x):return None
    i=np.argmin((x-x.mean())**2+(y-y.mean())**2)
    return [int(x[i]),int(y[i])]
def iou(a,b):return float((a&b).sum()/max((a|b).sum(),1))
def legacy(env):
    sr=env._seg_renderer
    env._seg_renderer=env._renderer
    try:return env.render_rgbd()
    finally:env._seg_renderer=sr
rows=[]
context=dict(load=Path('/proc/loadavg').read_text(),gpu=subprocess.getoutput('nvidia-smi'),time=subprocess.getoutput('date -Is'),concurrent='shared host; measure+gpu locks held; no own model inference')
# Every available stored prediction, plus all unique non-replay historical trials.
paths=sorted(ROOT.glob('bench/eval/*/trials.jsonl'))
for tp in paths:
    trials=[json.loads(x) for x in tp.read_text().splitlines() if x.strip()]
    for t in trials:
        rp=tp.parent/f"{t['object']}_{t['seed']}_replay.npz"
        if not rp.exists():continue
        a=t['config']; name=t['object']; seed=t['seed']
        env=make_env(name,seed,a['width'],a['height'])
        try:
            new=env.render_rgbd(); old=legacy(env)
            oid=env.object_ids[NAMES[name]]; nm=new['seg']==oid; om=old['seg']==oid
            saved=np.load(rp); sm=saved['sam_mask'].astype(bool)
            row=dict(dataset=str(tp.parent.relative_to(ROOT)),object=name,seed=seed,old=stats(om),new=stats(nm),false_id_pixels=int((om&~nm).sum()),missing_id_pixels=int((nm&~om).sum()),old_iou=iou(sm,saved['gt_mask']),new_iou=iou(sm,nm),reported_iou=t.get('mask_iou'),old_click=np.asarray(saved['click']).tolist(),new_click=click(nm),rgb_changed_bytes=int(np.count_nonzero(new['rgb']!=old['rgb'])),depth_changed_pixels=int(np.count_nonzero(new['depth']!=old['depth'])),depth_max_abs_m=float(np.max(np.abs(new['depth']-old['depth']))),saved_rgb_changed_bytes=int(np.count_nonzero(saved['rgb']!=new['rgb'])),saved_gt_vs_current_legacy_pixels=int(np.count_nonzero(saved['gt_mask']!=om)),saved_depth_changed_pixels=int(np.count_nonzero(saved['depth']!=new['depth'])))
            # Exact app overlap winner, with single-object historical scene.
            row['overlap_choice_changed']=bool((sm&om).any() != (sm&nm).any())
            if not rows:
                dt=[]
                for k in range(24):
                    t0=time.perf_counter(); legacy(env); t1=time.perf_counter(); env.render_rgbd(); t2=time.perf_counter()
                    dt.append([(t1-t0)*1000,(t2-t1)*1000])
                row['paired_render_ms']=dt
            rows.append(row)
            print(name,seed,row['old_iou'],row['new_iou'],flush=True)
            (OUT/'audit.json').write_text(json.dumps(dict(context=context,rows=rows),indent=2))
        finally:env.close()
print('DONE',len(rows),flush=True)
