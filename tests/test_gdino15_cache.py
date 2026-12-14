import os
import pwd
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from flask import Flask
from perception.gdino15_api import GroundingDino15, MODEL
from perception.gdino15_cache import DetectionCache
from perception.dds_usage import DDSUsage
from perception.object_memory import ObjectMemory
from tests.test_gdino15_api import http_ok, response
from web.gdino15 import create_blueprint


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv('DDS_API_TOKEN', 'mock-secret')
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD', '1')
    monkeypatch.delenv('RP_DDS_DAILY_CAP', raising=False)
    rgb = np.zeros((48,64,3), np.uint8)
    runtime = SimpleNamespace(status={'ready':True}, generation=1, frame=Mock(return_value=rgb))
    http = http_ok()
    http.get.side_effect = None
    http.get.return_value = response({'code':0,'data':{'status':'success','result':{'objects':[{'bbox':[1,2,30,40],'category':'cup','score':.9},{'bbox':[3,4,20,30],'category':'bottle','score':.8}]}}})
    usage = DDSUsage()
    app = Flask(__name__)
    app.register_blueprint(create_blueprint(runtime, GroundingDino15(http,poll_interval=0), usage=usage))
    return app.test_client(), runtime, http, usage


def detect(client, **kw):
    r=client.post('/gdino15/detect',json=dict(prompt='cup',**kw))
    assert r.status_code==200,r.json
    return r.json


def test_same_frame_zero_post_and_ledger(setup):
    c,rt,http,usage=setup
    first=detect(c)
    assert not first['cache_hit']
    http.post.reset_mock()
    second=detect(c)
    assert second['cache_hit'] and second['cached_from'] and second['cache_badge']=='캐시 재사용(0원)'
    http.post.assert_not_called()
    assert usage.summary()['total_calls']==1


def test_changed_frame_calls_again(setup):
    c,rt,http,usage=setup
    detect(c)
    rt.frame.return_value=np.full((48,64,3),255,np.uint8)
    assert not detect(c)['cache_hit']
    assert http.post.call_count==2 and usage.summary()['total_calls']==2


def test_force_calls_again(setup):
    c,rt,http,usage=setup
    detect(c)
    assert not detect(c,force=True)['cache_hit']
    assert http.post.call_count==2


def test_subset_ttl_model_source_and_copy():
    now=[0.]
    cache=DetectionCache(clock=lambda:now[0],wall_clock=lambda:123.)
    rgb=np.zeros((48,64,3),np.uint8)
    result=dict(ok=True,objects=[dict(label='cup',bbox=[1,2,3,4]),dict(label='bottle',bbox=[2,3,4,5])])
    cache.put(rgb,'cup . bottle .',MODEL,'simulation',result)
    hit=cache.get(rgb,'cup .',MODEL,'simulation')
    assert [o['label'] for o in hit['objects']]==['cup'] and hit['cached_from']==123.
    hit['objects'].clear()
    assert len(cache.get(rgb,'cup .',MODEL,'simulation')['objects'])==1
    assert cache.get(rgb,'cup .','other','simulation') is None
    assert cache.get(rgb,'cup .',MODEL,'webcam') is None
    assert cache.get(rgb,'cup .',MODEL,'simulation',force=True) is None
    now[0]=301
    assert cache.get(rgb,'cup .',MODEL,'simulation') is None
    cache.put(rgb,'cup .',MODEL,'webcam',result)
    now[0]+=21
    assert cache.get(rgb,'cup .',MODEL,'webcam') is None


def test_state_isolation_guard(monkeypatch,tmp_path):
    real=Path(pwd.getpwuid(os.getuid()).pw_dir)/'.local/state/robot_percept'
    before={p:(p.stat().st_size,p.stat().st_mtime_ns) for p in (real/'dds_usage.jsonl',real/'object_memory.sqlite3') if p.exists()}
    assert DDSUsage().path.is_relative_to(tmp_path)
    m=ObjectMemory()
    assert m.db_path.is_relative_to(tmp_path)
    with pytest.raises(RuntimeError): DDSUsage(real/'dds_usage.jsonl')
    with pytest.raises(RuntimeError): ObjectMemory(real/'object_memory.sqlite3')
    monkeypatch.setenv('HOME',str(real.parents[2]))
    monkeypatch.delenv('RP_DDS_USAGE_PATH')
    monkeypatch.delenv('RP_OBJECT_MEMORY_DB')
    with pytest.raises(RuntimeError): DDSUsage()
    with pytest.raises(RuntimeError): ObjectMemory()
    for p,stat in before.items(): assert (p.stat().st_size,p.stat().st_mtime_ns)==stat


def test_cost_copy_and_cap_warning(monkeypatch):
    page=Path('web/templates/index.html').read_text()
    assert page.count('이번 탐지 약 0.1위안(캐시면 0원)')==2
    assert 'gd15-force' in page and 'hybrid-force' in page
    usage=DDSUsage()
    monkeypatch.setenv('RP_DDS_DAILY_CAP','5')
    for _ in range(4):usage.reserve()
    assert '80%' in usage.summary()['cap_warning']


def test_subset_endpoint_zero_post(setup):
    c,rt,http,usage=setup
    r=c.post('/gdino15/detect',json={'prompt':'cup . bottle .'})
    assert r.status_code==200,r.json
    http.post.reset_mock()
    result=detect(c)
    assert result['cache_hit'] and [o['label'] for o in result['objects']]==['cup']
    http.post.assert_not_called()
    assert usage.summary()['total_calls']==1


def test_hybrid_cache_and_forced_call(monkeypatch):
    from perception.hybrid_detector import HybridDetector
    from perception.interfaces import Frame,FrameMeta
    monkeypatch.setenv('DDS_API_TOKEN','mock-secret')
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
    local,cloud=Mock(),Mock()
    local.detect.return_value=[]
    cloud.detect.side_effect=lambda *a,**kw:dict(ok=True,objects=[dict(label='cup',bbox=[1,2,3,4],score=.8)],model=MODEL)
    usage=DDSUsage()
    d=HybridDetector(local,cloud,usage,allow_cloud=True)
    frame=Frame(FrameMeta('cache',0,'simulation',None,0.,False,None,64,48,False),bytes(64*48*3))
    first=d.detect(frame,'cup . bottle .')
    assert first['cloud_called'] and not first['cache_hit']
    cloud.detect.reset_mock()
    second=d.detect(frame,'cup .')
    cloud.detect.assert_not_called()
    assert second['cache_hit'] and not second['cloud_called'] and second['decided_by']=='cloud'
    assert usage.summary()['total_calls']==1
    assert d.detect(frame,'cup .',force=True)['cloud_called']
    assert usage.summary()['total_calls']==2


def test_cache_ttl_endpoint(setup,monkeypatch):
    import perception.gdino15_cache as module
    now=[0.]
    monkeypatch.setattr(module.time,'monotonic',lambda:now[0])
    # Cache clock captured at blueprint construction, so replace the module's
    # factory with a controlled cache for a second blueprint.
    cache=DetectionCache(clock=lambda:now[0])
    monkeypatch.setattr('web.gdino15.DetectionCache',lambda:cache)
    c,rt,http,usage=setup
    app=Flask('ttl')
    app.register_blueprint(create_blueprint(rt,GroundingDino15(http,poll_interval=0),usage=usage))
    client=app.test_client()
    detect(client)
    now[0]=301.
    assert not detect(client)['cache_hit']
    assert http.post.call_count==2
