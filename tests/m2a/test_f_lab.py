"""F5 stage safety: preserve the data gate and exact R3 configuration."""
import json
import pytest
from m2a.data import pipeline_lab as p


def test_lab_config():
    assert p.CONFIG['train_seeds']==[0,4999]
    assert p.CONFIG['dev_seeds']==[10000,10199]
    assert p.CONFIG['act']==[4,20,3500]
    assert p.CONFIG['smolvla']==[1,50,1200]
    assert p.CONFIG['dtype']=='fp32'
    assert p.CONFIG['arm']=='right'


def test_lab_install_marker(tmp_path,monkeypatch):
    monkeypatch.setattr(p,'HOME',tmp_path)
    with pytest.raises(RuntimeError): p.installed()
    log=tmp_path/'m2a_install_gpu_lerobot.log'
    log.write_text('installing')
    with pytest.raises(RuntimeError): p.installed()
    log.write_text('### DONE\n')
    p.installed()

def test_lab_integrity_quarantines_damage(tmp_path,monkeypatch):
    import numpy as np
    from m2a.data.recorder import STATE, WRIST, MASK
    monkeypatch.setattr(p,'ROOT',tmp_path)
    monkeypatch.setattr(p,'provenance',lambda stage:dict(stage=stage))
    raw=tmp_path/'raw/P03';raw.mkdir(parents=True)
    from m2a.data import round3
    monkeypatch.setattr(round3,'case_for',lambda *args: (None,None,None,'digest','P03'))
    meta=dict(arm='right',scene_seed=15,grasp_mode='P-gate',action_encoding='ee_delta_table_v1',target_part=3,scene_digest='digest')
    np.savez(raw/'00015.npz',metadata=json.dumps(meta),**{STATE:np.zeros((1,15),np.float32),
             'action':np.zeros((1,7),np.float32),WRIST:np.zeros((1,256,256,3),np.uint8),MASK:np.zeros((1,256,256,1),np.uint8)})
    (raw/'00123.npz').write_bytes(b'corrupted by disk-full')
    p.validate_existing()
    result=json.loads((tmp_path/'resume_integrity.json').read_text())
    assert result['episodes_checked']==1
    assert len(result['quarantined'])==1
    assert (raw/'00015.npz').exists()
    assert not (raw/'00123.npz').exists()
    assert (tmp_path/'quarantine/raw/P03/00123.npz').read_bytes()==b'corrupted by disk-full'

def make_gate(tmp_path):
    from m2a.data import lab_integrity as h
    absolute=tmp_path/'absolute/P03';absolute.mkdir(parents=True)
    f=absolute/'00015.npz';f.write_bytes(b'absolute fixture')
    spool=tmp_path/'spool';spool.mkdir();(spool/f.name).symlink_to(f)
    summary=tmp_path/'gate_P03.summary.json'
    summary.write_text(json.dumps(dict(passed=True,parts={'P03':dict(total=10,success=8)})))
    (tmp_path/'gate.json').write_text(json.dumps(dict(absolute_sha256=h.absolute_manifest(tmp_path,('P03',),1)['sha256'],summary_sha256={'P03':h.sha(summary)})))
    return h


def test_gate_detects_changed_data(tmp_path):
    h=make_gate(tmp_path);h.gate_state(tmp_path,('P03',),1)
    (tmp_path/'absolute/P03/00015.npz').write_bytes(b'changed')
    with pytest.raises(RuntimeError,match='changed'):h.gate_state(tmp_path,('P03',),1)


def test_gate_rejects_broken_symlink(tmp_path):
    h=make_gate(tmp_path);link=tmp_path/'spool/00015.npz';link.unlink();link.symlink_to(tmp_path/'missing')
    with pytest.raises(RuntimeError,match='symlink'):h.gate_state(tmp_path,('P03',),1)


def test_complete_is_config_and_gate_bound(tmp_path):
    from m2a.data.lab_integrity import complete
    import os
    path=tmp_path/'act/policy/m2a_run.json';path.parent.mkdir(parents=True)
    gate=dict(marker_sha256='gate',mtime_ns=1)
    data=dict(steps=3500,batch=4,chunk=20,completed=True,gate_sha256='gate')
    path.write_text(json.dumps(data));assert complete(tmp_path,'act',p.CONFIG,gate)
    for key,value in [('steps',3499),('batch',1),('chunk',50),('gate_sha256','old')]:
        path.write_text(json.dumps(dict(data,**{key:value})));assert not complete(tmp_path,'act',p.CONFIG,gate)
    path.write_text(json.dumps(data));os.utime(path,ns=(1,1));assert not complete(tmp_path,'act',p.CONFIG,gate)


def test_train_requires_unit(monkeypatch):
    monkeypatch.setattr(p,'require_gate',lambda:None);monkeypatch.setattr(p,'installed',lambda:None)
    monkeypatch.delenv('M2A_F5_UNIT',raising=False)
    with pytest.raises(RuntimeError,match='M2A_F5_UNIT'):p.train('act')


def test_dev_timeout_is_bounded_and_recorded(tmp_path,monkeypatch):
    import subprocess
    calls=[]
    def fail(*args,**kwargs):
        calls.append(args);raise subprocess.CalledProcessError(124,['timeout'])
    monkeypatch.setattr(p,'run',fail)
    result=p.evaluate_scene('P03',0,tmp_path)
    assert result['failed'] and len(calls)==2
    assert result['attempts'][0]['probes'] and not result['attempts'][1]['probes']
    result2=p.evaluate_scene('P03',1,tmp_path)
    assert result2['failed'] and len(calls)==4


def test_dirty_and_source_hashes(tmp_path):
    # Real repo: hashes for data modules regardless of tree state (dirty depends on the checkout, so not asserted).
    import subprocess
    from m2a.data.lab_integrity import source_state
    s=source_state(p.REPO)
    assert isinstance(s['dirty'],bool)
    for name in ('round3.py','recorder.py','collect_targets.py'):
        assert len(s['source_sha256']['m2a/data/'+name])==64
    # Throwaway repo: clean -> not dirty, tracked edit -> dirty and diff hash changes.
    run=lambda *a: subprocess.run(['git',*a],cwd=tmp_path,check=True,capture_output=True)
    (tmp_path/'m2a/data').mkdir(parents=True); mod=tmp_path/'m2a/data/x.py'; mod.write_text('a=1\n')
    run('init','-q'); run('add','.'); run('-c','user.email=t@t','-c','user.name=t','commit','-qm','init')
    clean=source_state(tmp_path); assert not clean['dirty']
    mod.write_text('a=2\n'); dirty=source_state(tmp_path)
    assert dirty['dirty'] and dirty['tracked_diff_sha256']!=clean['tracked_diff_sha256']

@pytest.mark.parametrize('field,value',[('action_encoding','wrong'),('target_part',4),('scene_digest','wrong')])
def test_meta_mismatch_is_quarantined(tmp_path,monkeypatch,field,value):
    import numpy as np
    from m2a.data import round3
    from m2a.data.recorder import STATE, WRIST, MASK
    monkeypatch.setattr(p,'ROOT',tmp_path);monkeypatch.setattr(p,'provenance',lambda stage:dict(stage=stage))
    monkeypatch.setattr(round3,'case_for',lambda *args:(None,None,None,'digest','P03'))
    folder=tmp_path/'raw/P03';folder.mkdir(parents=True)
    m=dict(arm='right',scene_seed=15,grasp_mode='P-gate',action_encoding='ee_delta_table_v1',target_part=3,scene_digest='digest');m[field]=value
    np.savez(folder/'00015.npz',metadata=json.dumps(m),**{STATE:np.zeros((1,15),np.float32),'action':np.zeros((1,7),np.float32),WRIST:np.zeros((1,256,256,3),np.uint8),MASK:np.zeros((1,256,256,1),np.uint8)})
    p.validate_existing()
    assert (tmp_path/'quarantine/raw/P03/00015.npz').exists()


def test_old_controller_stops_at_gate_boundary(tmp_path):
    import subprocess,sys
    (tmp_path/'reload_after_collect.json').write_text('{}')
    run=subprocess.run([sys.executable,'-m','m2a.data.replay_f3','gate',str(tmp_path/'absolute/P03'),str(tmp_path/'gate.jsonl'),'--part','P03','--count','10','--grasp-mode','P-gate'],cwd=p.REPO,text=True,capture_output=True)
    assert run.returncode!=0 and 'F5_RELOAD_REQUIRED' in run.stderr
    assert not (tmp_path/'gate.jsonl').exists()