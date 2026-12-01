"""Research-PC F5 pipeline. No installs, commits, or sealed-test seeds."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from .lab_integrity import source_state, absolute_manifest, check_spool, gate_state, complete, sha

HOME = Path.home()
REPO = Path(__file__).resolve().parents[2]
ROOT = HOME / 'm2a_data/f5'
SIM = HOME / 'miniforge3/envs/robot_percept/bin/python'
TRAIN = HOME / 'miniforge3/envs/m2a_lerobot/bin/python'
GPU = HOME / 'miniforge3/envs/robot_percept_rocm/bin/python'
PARTS = ('P03', 'P04', 'P05', 'P06')
CONFIG = dict(parts=PARTS, count=100, train_seeds=[0,4999], dev_seeds=[10000,10199],
              arm='right', hz=10, grasp_mode='P-gate', action='ee_target_table_rotvec_v1',
              gate_count=10, gate_minimum=.8, smolvla=[1,50,1200], act=[4,20,3500], dtype='fp32')


def provenance(stage):
    return dict(stage=stage, commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
                driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),config=CONFIG,
                observed_unix=time.time(), **source_state(REPO))


def mark(stage, extra=None):
    data=provenance(stage)
    data.update(extra or {})
    (ROOT/f'{stage}.json').write_text(json.dumps(data,indent=2)+'\n')
    print('### STAGE DONE',stage,flush=True)


def run(name, py, module, *args, gpu=False, training=False, cpu_stream=False):
    cmd=[str(py),'-m',module,*map(str,args)]
    locks=['flock','-w','900','/tmp/rp_gpu.lock'] if training else ['flock','-w','900','/tmp/rp_measure.lock']
    if gpu and not training: locks+=['flock','-w','900','/tmp/rp_gpu.lock']
    if cpu_stream: locks=[]
    elif not training: cmd=['timeout','285',*cmd]
    stamp=str(time.time_ns())
    with (ROOT/'logs'/f'{name}_{stamp}.log').open('w') as log:
        log.write(json.dumps(dict(provenance(name),command=cmd))+'\n');log.flush()
        subprocess.run([*locks,'/usr/bin/time','-v',*cmd],cwd=REPO,stdout=log,stderr=subprocess.STDOUT,check=True)


def installed():
    log=HOME/'m2a_install_gpu_lerobot.log'
    if not log.exists() or '### DONE' not in log.read_text():
        raise RuntimeError('GPU/LeRobot install pending: no ### DONE; rerun after main completes installation')


def count(path):
    return len(list(path.glob('*.npz')))


def require_gate():
    return gate_state(ROOT,PARTS,CONFIG['count'])


def validate_existing():
    import numpy as np
    import zipfile
    from .recorder import STATE, WRIST, MASK
    checked=0; quarantined=[]
    for folder in ('raw','absolute'):
        for path in sorted((ROOT/folder).glob('P*/*.npz')):
            try:
                with np.load(path,allow_pickle=False) as z:
                    meta=json.loads(z['metadata'].item())
                    from .round3 import case_for
                    expected='ee_delta_table_v1' if folder=='raw' else CONFIG['action']
                    case=case_for(meta['scene_seed'],'train',meta['arm'])
                    if meta.get('action_encoding')!=expected or meta.get('target_part')!=int(path.parent.name[1:]) or not case or case[4]!=path.parent.name or meta.get('scene_digest')!=case[3]:
                        raise ValueError(f'encoding/part/scene digest mismatch: {path}')
                    state=z[STATE]; action=z['action']
                    # Read only image .npy headers, not all RGB/mask pixels.
                    headers={}
                    for key in (WRIST,MASK):
                        with z.zip.open(key+'.npy') as stream:
                            version=np.lib.format.read_magic(stream)
                            reader=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
                            headers[key]=reader(stream)[0]
                    n=len(state)
                    if not (n and state.shape==(n,15) and action.shape==(n,7) and headers[WRIST]==(n,256,256,3) and headers[MASK]==(n,256,256,1)):
                        raise ValueError(f'invalid saved arrays: {path}')
                    if not (np.isfinite(state).all() and np.isfinite(action).all()):raise ValueError(f'nonfinite: {path}')
                    if meta['arm']!='right' or not 0<=meta['scene_seed']<=4999 or meta['grasp_mode']!='P-gate':raise ValueError(f'invalid saved metadata: {path}')
                    if folder=='absolute' and meta['action_encoding']!=CONFIG['action']:raise ValueError(f'not absolute: {path}')
                checked+=1
            except (ValueError, KeyError, zipfile.BadZipFile, EOFError) as exc:
                dest=ROOT/'quarantine'/folder/path.parent.name/path.name
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists(): dest=dest.with_name(dest.name+'.'+str(time.time_ns()))
                path.rename(dest)
                quarantined.append(dict(source=str(path),retained=str(dest),error=str(exc)))
    mark('resume_integrity',dict(episodes_checked=checked,quarantined=quarantined))

def collect():
    validate_existing()    # R3 definition: scripted delta collection, recover absolute for P04/05/06;
    # P03 exact 10Hz absolute servo recollection with the pre-fixed variants.
    for p in PARTS:
        raw=ROOT/'raw'/p; raw.mkdir(parents=True,exist_ok=True)
        while count(raw)<100:
            before=count(raw)
            run('collect_'+p,SIM,'m2a.data.round3',raw,'--part',p,'--grasp-mode','P-gate','--count',100,'--resume','--budget',230)
            if count(raw)==before: raise RuntimeError(f'No progress collecting {p}; inspect attempts')
        dest=ROOT/'absolute'/p
        if p=='P03':
            dest.mkdir(parents=True,exist_ok=True)
            while count(dest)<100:
                before=count(dest)
                run('targets_P03',SIM,'m2a.data.collect_targets',raw,dest,'--part',p,'--grasp-mode','P-gate','--count',100,'--resume','--budget',230,'--commit',provenance('collect')['commit'])
                if count(dest)==before: raise RuntimeError('No P03 recollection progress')
        else: run('migrate_'+p,SIM,'m2a.data.replay_f3','migrate',raw,dest)
        mark('collect_'+p,dict(episodes=count(dest)))
    mark('collect')


def gate():
    if (ROOT/'gate.json').exists():
        require_gate();return
    manifest=absolute_manifest(ROOT,PARTS,CONFIG['count'])
    spool=ROOT/'spool';spool.mkdir(exist_ok=True)
    if any(p.is_symlink() and not p.exists() for p in spool.glob('*.npz')):raise RuntimeError('broken spool symlink')
    for p in PARTS:
        out=ROOT/f'gate_{p}.jsonl'
        bound=out.with_suffix('.binding.json')
        if out.with_suffix('.summary.json').exists() and (not bound.exists() or json.loads(bound.read_text()).get('absolute_sha256')!=manifest['sha256']):
            raise RuntimeError('stale gate summary: archive and rerun gate')
        if not out.with_suffix('.summary.json').exists():
            if out.exists(): out.rename(out.with_name(out.name+'.interrupted.'+str(time.time_ns())))
            run('gate_'+p,SIM,'m2a.data.replay_f3','gate',ROOT/'absolute'/p,out,'--part',p,'--count',10,'--grasp-mode','P-gate')
            bound.write_text(json.dumps(dict(absolute_sha256=manifest['sha256'])))
        for src in (ROOT/'absolute'/p).glob('*.npz'):
            link=spool/src.name
            if not link.exists(): link.symlink_to(src)
    check_spool(ROOT,manifest)
    if absolute_manifest(ROOT,PARTS,CONFIG['count'])!=manifest:raise RuntimeError('data changed while gating')
    mark('gate',dict(absolute_sha256=manifest['sha256'],summary_sha256={p:sha(ROOT/f'gate_{p}.summary.json') for p in PARTS}))
    require_gate()


def convert():
    gate_info=require_gate(); installed()
    target=ROOT/'lerobot'; staging=ROOT/'lerobot.building'
    if target.exists() and (not (ROOT/'convert.json').exists() or json.loads((ROOT/'convert.json').read_text()).get('gate_sha256')!=gate_info['marker_sha256']):
        raise RuntimeError('Existing LeRobot dataset is not bound to current gate; archive before reconverting')
    if not (target/'meta/m2a_arms.json').exists():
        if staging.exists(): raise RuntimeError('Interrupted conversion retained at lerobot.building; inspect before removing/retrying')
        run('convert',TRAIN,'m2a.data.recorder',ROOT/'spool',staging,'--measure-lock-per-episode',cpu_stream=True)
        staging.rename(target)
    mark('convert',dict(json.loads((target/'meta/info.json').read_text()),gate_sha256=gate_info['marker_sha256']))


def cache():
    require_gate();installed()
    while True:
        try:
            run('cache',TRAIN,'m2a.data.frame_cache',ROOT/'lerobot',ROOT/'frame_cache','--min-available-gib',2,'--budget',220)
            break
        except subprocess.CalledProcessError as exc:
            if exc.returncode!=75:raise
    mark('cache')


def gallery_data():
    root=HOME/'m2a_data/percept_v2'
    for offset in range(0,200,10):
        run('gallery_data',SIM,'m2a.percept.dataset','--root',root,'--split','train','--offset',offset,'--count',10)
    mark('gallery_data')


def gallery():
    installed()
    run('gallery',GPU,'m2a.percept.eval','--mode','gallery','--root',HOME/'m2a_data/percept_v2','--crop-size',112,'--out',ROOT/'logs/gallery_unused.jsonl',gpu=True)
    mark('gallery')


def train(policy):
    require_gate();installed()
    if not os.environ.get('M2A_F5_UNIT'):raise RuntimeError('M2A_F5_UNIT required for MemoryMax=7G transition')
    if os.environ.get('M2A_F5_UNIT'):
        subprocess.run(['systemctl','--user','set-property','--runtime',os.environ['M2A_F5_UNIT'],'MemoryMax=7G'],check=True)
    batch,chunk,steps=CONFIG[policy]; out=ROOT/policy
    while True:
        if complete(ROOT,policy,CONFIG,require_gate()): break
        args=[ROOT/'lerobot',out,'--policy',policy,'--batch',batch,'--chunk',chunk,'--steps',steps,'--budget',240,'--require-absolute','--cache',ROOT/'frame_cache','--min-available-gib',2,'--gate-marker',ROOT/'gate.json']
        if (out/'training_state.pt').exists():args+=['--resume']
        run('train_'+policy,TRAIN,'m2a.data.train_act',*args,training=True)
    mark('train_'+policy)


def evaluate_scene(part,index,dev):
    out=dev/f'{part}_{index:02}.jsonl'
    if out.with_suffix('.summary.json').exists():return None
    attempts=[]
    for attempt in range(2):
        if out.exists():out.rename(out.with_name(out.name+'.interrupted.'+str(time.time_ns())))
        try:
            run('dev_'+part,SIM,'m2a.data.eval_f3',out,'--python',TRAIN,'--act',ROOT/'act/policy','--smol',ROOT/'smolvla/policy','--grasp-mode','P-gate','--part',part,'--skip',index,'--count',1,'--probes',1 if index<4 and attempt==0 else 0,gpu=True)
            if not out.with_suffix('.summary.json').exists():raise RuntimeError('missing dev completion marker')
            return dict(part=part,index=index,recovered=True,attempts=attempts) if attempts else None
        except (subprocess.CalledProcessError,RuntimeError) as exc:
            attempts.append(dict(attempt=attempt+1,returncode=getattr(exc,'returncode',None),error=str(exc),probes=bool(index<4 and attempt==0)))
    if out.exists():out.rename(out.with_name(out.name+'.failed.'+str(time.time_ns())))
    return dict(part=part,index=index,failed=True,attempts=attempts)


def evaluate():
    require_gate();installed();dev=ROOT/'dev';dev.mkdir(exist_ok=True)
    failures=[]
    for part in PARTS:
        for index in range(20):
            result=evaluate_scene(part,index,dev)
            if result:
                failures.append(result)
                with (dev/'scene_failures.jsonl').open('a') as log:log.write(json.dumps(result)+'\n')
    from .eval_f3 import summarize
    rows=[json.loads(line) for file in sorted(dev.glob('P*.jsonl')) for line in file.read_text().splitlines()]
    result=summarize(rows)
    result['scene_failures']=failures
    result['expected_paired_scenes']=80
    result['missing_paired_scenes']=80-result['overall']['n']
    result['probe_retry_policy']='2 attempts; retry without probes after timeout/error; failed scenes excluded and explicitly listed'
    (dev/'dev.summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    mark('eval',dict(failed_scenes=sum(bool(r.get('failed')) for r in failures)))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    stages=dict(collect=collect,gate=gate,convert=convert,cache=cache,
                train_smolvla=lambda:train('smolvla'),train_act=lambda:train('act'),gallery_data=gallery_data,gallery=gallery,eval=evaluate)
    p.add_argument('stage',choices=[*stages,'cpu','all'])
    a=p.parse_args();os.chdir(REPO);ROOT.mkdir(parents=True,exist_ok=True);(ROOT/'logs').mkdir(exist_ok=True)
    if subprocess.check_output(['git','diff','dcfbc07','--','m2a/sim'],cwd=REPO):raise RuntimeError('F5 requires dcfbc07 fixed skills')
    (ROOT/'reload_after_collect.json').unlink(missing_ok=True)
    (ROOT/'config.json').write_text(json.dumps(provenance('start'),indent=2))
    for name in (['collect','gate','gallery_data'] if a.stage=='cpu' else list(stages) if a.stage=='all' else [a.stage]):
        stages[name]()

if __name__=='__main__':main()