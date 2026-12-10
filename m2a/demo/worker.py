"""격리된 에피소드 워커와 렌더/계획/스킬 진행 훅."""
from __future__ import annotations
from collections import Counter
import json, math, os, time, traceback
from pathlib import Path
import cv2

from .presentation import DEFAULT_SKILL

DEV_MIN, DEV_MAX = 10000, 10199
R9_VARIANT = 'hold_on_attach_d10_noP05'

def _emit(q, kind, **data): q.put({'type': kind, 'at': time.time(), **data})
def _jsonable(v):
    if isinstance(v, dict): return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [_jsonable(x) for x in v]
    return v.item() if hasattr(v, 'item') else v

def record_event(job_dir, event):
    with (Path(job_dir) / 'events.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(_jsonable(event), ensure_ascii=False, allow_nan=False) + '\n')


class RecordingQueue:
    def __init__(self, event_q, job_dir):
        self.event_q, self.job_dir = event_q, Path(job_dir)

    def put(self, event):
        record_event(self.job_dir, event)
        self.event_q.put(event)


class FrameRecorder:
    def __init__(self, job_dir, size=None):
        self.frames = Path(job_dir) / 'frames'
        self.sequence = self.frames / 'seq'
        self.sequence.mkdir(parents=True, exist_ok=True)
        self.seq = 0
        self.size = size  # 녹화 전용 (width, height). None이면 기존 env.render 경로
        self._renderers = {}

    def _rgb(self, env, camera):
        """녹화 전용: 같은 카메라를 더 큰 해상도로 RGB만 렌더한다(깊이 생략)."""
        import mujoco as mj
        if camera not in self._renderers:
            width, height = self.size
            vis = env.model.vis.global_
            vis.offwidth, vis.offheight = max(vis.offwidth, width), max(vis.offheight, height)
            self._renderers[camera] = mj.Renderer(env.model, height=height, width=width)
        r = self._renderers[camera]
        opt = mj.MjvOption(); opt.geomgroup[3:] = 0; opt.sitegroup[5] = 0
        r.update_scene(env.data, camera=camera, scene_option=opt)
        return r.render()

    def write(self, render, env=None):
        seq = self.seq + 1
        written = []
        for camera in ('front', 'head'):
            rgb = self._rgb(env, camera) if (self.size and env is not None) else render(camera)[0]
            ok, buf = cv2.imencode('.jpg', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
                                  [int(cv2.IMWRITE_JPEG_QUALITY), 82 if not self.size else 90])  # JPEG 품질 (임의 지정)
            if not ok:
                continue
            data = buf.tobytes()
            (self.sequence / f'{camera}_{seq:05d}.jpg').write_bytes(data)
            # Keep the latest-frame HTTP endpoint atomic, without encoding twice.
            tmp = self.frames / f'{camera}.tmp'
            tmp.write_bytes(data)
            os.replace(tmp, self.frames / f'{camera}.jpg')
            written.append(camera)
        if written:
            self.seq = seq
        return written

    def close(self):
        for r in self._renderers.values():
            try: r.close()
            except Exception: pass
        self._renderers.clear()


def recording_options(payload):
    """녹화 전용 opt-in. 기본값은 기존 웹 데모와 같다(0.2초 간격, 카메라 기본 해상도)."""
    interval = float(payload.get('frame_interval_s', .2))  # 기존 시뮬레이션 프레임 간격 (임의 지정)
    if not (1 / 60 - 1e-9 <= interval <= 1.0): raise ValueError('frame_interval_s는 1/60~1초만 허용합니다')
    size = payload.get('record_size')
    if size is not None:
        width, height = (int(v) for v in size)
        if not (160 <= width <= 1920 and 120 <= height <= 1440): raise ValueError('record_size 범위 밖')
        size = (width, height)
    return interval, size


def _perception(mode):
    if mode == 'O0': return None
    if mode != 'O3-knn': raise ValueError('지원하지 않는 인식 모드')
    from m2a.common import load_layout, load_parts, load_steps
    from m2a.percept.o3 import O3
    from m2a.run.embed_server import SubprocessEmbedder
    from m2a.run.o3_config import load_gallery
    from m2a.run.o3_perception import O3Perception
    capacity = Counter()
    for step in load_steps()['steps']: capacity.update(step['parts'])
    o3 = O3(layout=load_layout(), parts=load_parts(), embedder=SubprocessEmbedder(), gallery=load_gallery())
    return O3Perception(o3=o3, board_capacity=capacity, reobserve_missing=True)

def worker_entry(payload, event_q, job_dir):
    started = time.perf_counter()
    job_dir = Path(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    event_q = RecordingQueue(event_q, job_dir)
    try:
        seed = int(payload['seed'])
        if not DEV_MIN <= seed <= DEV_MAX: raise ValueError('데모는 dev seed 10000~10199만 허용합니다')
        if payload.get('split', 'dev') != 'dev' or payload.get('final_test'): raise ValueError('test/final_test 실행은 금지되어 있습니다')
        if payload.get('skill_version', DEFAULT_SKILL) == 'R9': os.environ['M2A_SKILL_VARIANT'] = R9_VARIANT
        else: os.environ.pop('M2A_SKILL_VARIANT', None)
        _run(payload, event_q, Path(job_dir), started)
    except BaseException as exc:
        _emit(event_q, 'error', code='WORKER_CRASH', message=str(exc) or type(exc).__name__, traceback=traceback.format_exc(limit=12))

def _run(payload, q, job_dir, started):
    from m2a.common import load_layout, load_parts
    from m2a.run import episode as episode_mod
    from m2a.run.episode import run_episode
    from m2a.scene.generator import generate
    from m2a.sim.skills import SkillRunner
    from m2a.viz.captions import action_text, trigger_text
    seed, level, situation = int(payload['seed']), payload['level'], payload['situation']
    layout = load_layout(); spec = generate(seed, level, situation, 'dev', final_test=False, layout=layout)
    parts = load_parts(spec['product']); parts_of = {o['oid']: o['part_id'] for o in spec['objects']}
    names = {pid: p['name_ko'] for pid, p in parts['parts'].items()}
    interval, record_size = recording_options(payload)
    recorder = FrameRecorder(job_dir, size=record_size)
    capture = {'next_t': 0.0}
    from m2a.sim.g1_manip_env import G1ManipEnv
    class DemoEnv(G1ManipEnv):
        def _capture(self, force=False):
            now = float(self.data.time)
            if not force and now + 1e-9 < capture['next_t']: return
            wrote = recorder.write(self.render, env=self)
            if wrote:
                capture['next_t'] = now + interval
                _emit(q, 'frame', seq=recorder.seq, cameras=wrote, sim_time=round(now,3))
        def reset(self, scene_spec): super().reset(scene_spec); self._capture(True)
        def step(self, n=1):
            dt = self.model.opt.timestep
            while n > 0:
                need = max(1, math.ceil((capture['next_t']-float(self.data.time))/dt-1e-9)); chunk=min(n,need)
                super().step(chunk); n-=chunk; self._capture(False)
    env = DemoEnv(layout)
    runner_cls = SkillRunner
    if payload.get('skill_version', DEFAULT_SKILL) == 'R9':
        from m2a.sim.skills import _HoldOnAttachD10NoP05Runner
        runner_cls = _HoldOnAttachD10NoP05Runner
    class RunnerProxy:
        def __init__(self, runner): self._runner, self._skill_no = runner, 0
        def run(self, skill, arm, oid=None, target=None, **kw):
            self._skill_no += 1; no=self._skill_no
            _emit(q,'skill_start',skill_no=no,skill=skill,arm=arm,oid=oid,target=target)
            try: result=self._runner.run(skill,arm,oid,target,**kw)
            except BaseException as exc:
                _emit(q,'skill_result',skill_no=no,skill=skill,ok=False,reason_code='WORKER_CRASH',message=str(exc)); raise
            _emit(q,'skill_result',skill_no=no,skill=skill,ok=bool(result.get('ok')),reason_code=result.get('reason_code'),skill_ms=result.get('t_ms'))
            if not result.get('ok'): progress['last_failure']=result.get('reason_code') or '스킬 결과 불일치'
            return result
        def __getattr__(self,name): return getattr(self._runner,name)
    original_plan=episode_mod.planner.plan; plan_no={'value':0}; progress={'last_failure':None}; emitted_replans=set()
    def plan_hook(*args,**kwargs):
        planned=original_plan(*args,**kwargs); plan_no['value']+=1; actions=planned.get('actions') or []
        _emit(q,'plan',plan_no=plan_no['value'],ok=bool(planned.get('ok')),reason=planned.get('reason'),actions=[action_text(tuple(a),parts_of,names) for a in actions],raw_actions=_jsonable(actions))
        if plan_no['value'] > 1:
            trigger=progress['last_failure'] or '관측 결과 변화'
            _emit(q,'replan',plan_no=plan_no['value'],trigger=trigger,raw_trigger={'live_inference':True,'reason':trigger}); emitted_replans.add(plan_no['value'])
        return planned
    episode_mod.planner.plan=plan_hook
    _emit(q,'started',seed=seed,level=level,situation=situation,config=payload['config'],perception=payload['perception'],skill_version=payload.get('skill_version', DEFAULT_SKILL))
    try:
        result=run_episode(seed,'dev',level,situation,payload['config'],instr=payload.get('instruction') or None,grasp_mode='P-gate',perception=_perception(payload['perception']),perturb=payload.get('perturb') or None,env=env,layout=layout,final_test=False,runner_factory=lambda e,grasp_mode:RunnerProxy(runner_cls(e,grasp_mode=grasp_mode)))
        env._capture(True)
    finally:
        episode_mod.planner.plan=original_plan; recorder.close(); env.close()
    if not plan_no['value']:
        for p in result['logs']['plan']:
            actions=(p.get('plan') or {}).get('actions') or []
            _emit(q,'plan',plan_no=p['plan_no'],ok=bool((p.get('plan') or {}).get('ok')),reason=(p.get('plan') or {}).get('reason'),actions=[action_text(tuple(a),parts_of,names) for a in actions],raw_actions=_jsonable(actions))
    for p in result['logs']['plan']:
        if p.get('is_replan') and p['plan_no'] not in emitted_replans: _emit(q,'replan',plan_no=p['plan_no'],trigger=trigger_text(p.get('trigger')),raw_trigger=_jsonable(p.get('trigger')))
    full_path=job_dir/'result.json'; full_path.write_text(json.dumps(_jsonable(result),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    j=result['judge']; summary={'frame_seq':recorder.seq,'raw_reason_code':result.get('raw_reason_code'),'success':j['success'],'strict':j['strict_success'],'avg_progress':j['avg_progress'],'per_tray':j['per_tray'],'fail_code':result['fail_code'],'termination':result['termination'],'elapsed_s':round(time.perf_counter()-started,3),'episode_ms':result['episode_ms'],'replans':result['replans'],'num_skills':result['num_skills'],'perturbation':result.get('perturbation'),'result_path':str(full_path)}
    _emit(q,'complete',result=_jsonable(summary))
