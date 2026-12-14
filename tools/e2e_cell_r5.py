"""Cell E2E, one instruction/seed. Serialize externally with measure->gpu locks."""
import argparse, collections, hashlib, json, os, subprocess, threading, time
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from perception.cell_adapter import CellAdapter
from sim.cell_scene_eval import open_evaluation_scene
from sim.cell_scene import ZONES, catalog
from sim.control import Controller
from tools.bench_w2 import camera_from_scene
from web.cell_db import CellDB
from web.cell_executor import CellExecutor

POLICY_FILES=['perception/cell_adapter.py','perception/grounding.py','perception/localize.py','sim/grasp.py','sim/control.py','tools/e2e_cell_r5.py','web/cell_executor.py','config/objects.yaml','config/vocab_ko_en.yaml']
def policy_hash():
    return hashlib.sha256(b''.join(Path(p).read_bytes() for p in POLICY_FILES)).hexdigest()
def classify(reason,phase):
    if 'NO_DETECTION' in reason or 'AMBIGUOUS' in reason or 'INVALID_INPUT' in reason or 'CALIBRATION' in reason: return 'recognition_rejection'
    return 'place_failure' if phase.startswith('place') or phase.startswith('home') else 'ik_grasp_failure'
def wilson(k,n):
    if not n:return [0.,1.]
    z=1.95996398454; d=1+z*z/n; c=(k/n+z*z/(2*n))/d; h=z*np.sqrt(k/n*(1-k/n)/n+z*z/(4*n*n))/d
    return [c-h,c+h]
class DirectRuntime:
    """Worker transport substitute only; same CellExecutor command sequence."""
    def __init__(self,scene):
        self.scene=scene; w=scene._world
        self.safety={'stop':threading.Event(),'epoch':SimpleNamespace(value=0)}
        self.status={}; self.pending={}; self.phase=''; self.times={}
        self.controller=Controller(w.model,w.data,gt_assist=False)
        self.controller.grasp_options={'neighbor_policy':'physics_only'}
        self.controller.checkpoint_hook=self.checkpoint
    def _g1_requested(self):return False
    def request_stop(self):self.safety['stop'].set(); self.safety['epoch'].value+=1
    def checkpoint(self,boundary):
        if self.safety['stop'].is_set():raise RuntimeError('CANCELLED')
        if min(getattr(self,'deadline',float('inf')),getattr(self,'trial_deadline',float('inf')))<time.monotonic():raise RuntimeError('DEADLINE_EXCEEDED')
    def send(self,op,cid,epoch,deadline,**payload):self.pending[cid]=(op,epoch,deadline,payload)
    def phase_cb(self,p):self.phase=p; self.times.setdefault(p,time.monotonic())
    def wait(self,cid,timeout):
        op,epoch,self.deadline,p=self.pending.pop(cid)
        try:
            self.checkpoint(op)
            if epoch!=self.safety['epoch'].value:raise RuntimeError('STALE_EPOCH')
            if op=='pick':
                self.times['pick_start']=time.monotonic()
                r=self.controller.pick_object(np.asarray(p['T_world_obj']),p['bounds'],phase_cb=self.phase_cb,object_pose_fn=getattr(self,'reference_pose',None))
                if not r['ok']:raise RuntimeError('GRASP_FAILED')
                self.status['held_object']='contact_observed'
            else:
                # No object GT callback: off-mode only final diagnostic return uses this estimate.
                self.controller.place_object(p['xyz'][:2],getattr(self,'reference_pose',lambda:self.controller._estimated_obj_pose),phase_cb=self.phase_cb)
                self.status['held_object']=None
                self.phase_cb('home');self.controller.return_home()
            return {'ok':True,'status':'completed'}
        except Exception as exc:return {'ok':False,'status':'failed','reason':str(exc),'phase':self.phase}

def trial(seed,detector,out,gt_assist=False):
    started_at=time.time();start=time.monotonic();scene=open_evaluation_scene(seed,640,480)
    db=CellDB(':memory:');rt=DirectRuntime(scene)
    # Task generator reads evaluation manifest only to issue a class-level command.
    # The target identity/pose never enters CellAdapter or control payload.
    initial=scene.ground_truth();cls=initial[0]['class_id']
    vocab=json.loads(Path('config/vocab_ko_en.yaml').read_text())
    alias=next(a for a,c in vocab['aliases'].items() if c==cls)
    instruction=f'{alias} 왼쪽 상자에 넣어'
    adapter=CellAdapter(scene.rgb,camera_from_scene(scene,640,480),detector)
    wrong_lift=[False]
    target_names={g['instance_id'] for g in initial if g['class_id']==cls}
    initial_z={g['instance_id']:np.asarray(g['T_world_obj'])[2,3] for g in initial}
    # Evaluation-only observer has no return channel to motion/selection.
    def observe(controller):
        if not rt.phase.startswith(('pick.grasp','pick.lift','place')):return
        for name,z0 in initial_z.items():
            if name not in target_names and scene._world.data.xpos[scene._world.model.body(name).id,2]-z0>.04:wrong_lift[0]=True
    # Poll every 100 physics steps to limit evaluation overhead.
    ticks=[0]
    def audit(controller):
        ticks[0]+=1
        if ticks[0]%100==0:observe(controller)
    rt.controller.step_hook=audit
    perceive=adapter
    if gt_assist:
        name=initial[0]['instance_id']
        def pose():return np.asarray(next(g['T_world_obj'] for g in scene.ground_truth() if g['instance_id']==name))
        rt.reference_pose=pose;rt.controller.gt_assist=True
        def perceive(task):return {'T_world_obj':pose().tolist(),'bounds':catalog()[cls]['bounds_m'],'destination':'left_box','gt_assist':True}
    executor=CellExecutor(rt,db,perceive); row={'seed':seed,'instruction':instruction,'gt_assist':gt_assist,'source':'[시뮬GT]' if gt_assist else '[시뮬인식]'}
    try:
        t0=time.monotonic();rt.trial_deadline=t0+40;executor.submit_api({'schema_version':1,'instruction':instruction,'source':'sim_perception'},str(seed))
        while time.monotonic()-t0<185:
            snap=executor.snapshot()
            if snap['state'] in ('done','needs_help','failed','aborted','cancelled'):break
            time.sleep(.005)
        final=scene.ground_truth(); target=[g for g in final if g['class_id']==cls]
        slot=np.asarray(ZONES['left_box']['slots'][0]);success=False
        for g in target:
            lo,hi=np.asarray(g['aabb_m']);inside=np.all(lo[:2]>=slot-.06) and np.all(hi[:2]<=slot+.06)
            if inside and abs(lo[2]-.30)<.015:success=True
        reason=snap.get('reason') or ''
        results=[json.loads(a.result) for a in executor.current.results.values()]
        failure=next((r for r in results if not r.get('ok')), {})
        reason=reason or failure.get('reason','')
        row.update(started_at=started_at,completed_at=time.time(),success=success,state=snap['state'],reason=reason,phase=rt.phase,failure=None if success else classify(reason,rt.phase),times_ms={'instruction_to_complete':(time.monotonic()-t0)*1000})
        for key,value in [('instruction_to_select',adapter.last.get('selected')),('instruction_to_pick_start',rt.times.get('pick_start'))]:
            row['times_ms'][key]=None if value is None else (value-t0)*1000
        if adapter.last.get('localization'):
            xy=np.asarray(adapter.last['localization'].xyz_m)[:2]
            centers=[np.asarray(g['aabb_m']).mean(0)[:2] for g in initial if g['class_id']==cls]
            row['localization_error_mm']=min(float(np.linalg.norm(xy-c)*1000) for c in centers)
            if not success and row['failure']=='ik_grasp_failure' and row['localization_error_mm']>30:row['failure']='localization_error'
        # Wrong-object lift evidence is evaluated after execution, never sent to control.
        lifted=[g for g in final if g['aabb_m'][0][2]>.34 or np.linalg.norm(np.asarray(g['aabb_m']).mean(0)[:2]-slot)<.10]
        row['wrong_without_confirmation']=wrong_lift[0]
        if not success and adapter.last.get('frame') and len(list(out.glob('failure_*.png')))<5:
            from PIL import Image,ImageDraw
            f=adapter.last['frame'];im=Image.frombytes('RGB',(640,480),f.rgb);draw=ImageDraw.Draw(im)
            d=adapter.last.get('detection')
            if d:draw.rectangle(d.box_xyxy,outline='red',width=2)
            im.save(out/f'failure_{seed}.png')
        return row
    finally:executor.close();db.close();scene.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--start',type=int,default=1000);p.add_argument('--count',type=int,default=2);p.add_argument('--out',default='bench/e2e_r5');p.add_argument('--freeze',action='store_true');p.add_argument('--eval',action='store_true');p.add_argument('--gt-assist',action='store_true');p.add_argument('--summary',action='store_true');a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);freeze=out/'freeze.json'
    if a.summary:summarize(out);return
    if a.freeze:freeze.write_text(json.dumps({'hash':policy_hash(),'time':time.time(),'files':POLICY_FILES},indent=2));return
    if a.eval:
        if not freeze.exists() or json.loads(freeze.read_text())['hash']!=policy_hash():raise ValueError('POLICY_NOT_FROZEN')
        if a.start<100000 or a.start+a.count>100100:raise ValueError('EVAL_SEED_SPLIT')
    elif a.start<1000 or a.start+a.count>1020:raise ValueError('TUNE_SEED_SPLIT')
    from perception.grounding import Detector
    detector=Detector();meta={'load':os.getloadavg(),'nvidia_smi':subprocess.run(['nvidia-smi'],capture_output=True,text=True).stdout,'concurrency':'rp_measure -> rp_gpu external locks required','policy_hash':policy_hash()}
    (out/f'meta_{a.start}.json').write_text(json.dumps(meta,indent=2))
    for seed in range(a.start,a.start+a.count):
        row=trial(seed,detector,out,a.gt_assist);(out/f'trial_{seed}{chr(95)+chr(103)+chr(116) if a.gt_assist else chr(0)*0}.json').write_text(json.dumps(row,indent=2));print(json.dumps(row),flush=True)
def summarize(out):
    rows=[json.loads(p.read_text()) for p in sorted(out.glob('trial_*.json')) if '_gt' not in p.name and 100000<=int(p.stem.split('_')[1])<100100]
    groups={}
    for label,group in [('include_preseen_10',rows),('exclude_preseen_10',[r for r in rows if r['seed']>=100010])]:
        n=len(group);k=sum(r['success'] for r in group)
        timings={}
        for key in ['instruction_to_select','instruction_to_pick_start','instruction_to_complete']:
            vals=[r['times_ms'][key] for r in group if r['times_ms'].get(key) is not None]
            timings[key]={'n':len(vals),'p50':float(np.percentile(vals,50)) if vals else None,'p95':float(np.percentile(vals,95)) if vals else None}
        groups[label]={'n':n,'success':k,'rate':k/n if n else None,'wilson95':wilson(k,n),'failures':dict(collections.Counter(r['failure'] for r in group if not r['success'])),'wrong_without_confirmation':sum(r['wrong_without_confirmation'] for r in group),'wrong_without_confirmation_rate':sum(r['wrong_without_confirmation'] for r in group)/n if n else None,'times_ms':timings}
    ref=[json.loads(p.read_text()) for p in out.glob('trial_*_gt.json')]
    report={'source':'[시뮬인식]','gt_assist':False,'policy_hash':policy_hash(),'groups':groups,'gt_on_reference':{'n':len(ref),'success':sum(r['success'] for r in ref)}}
    (out/'summary.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
