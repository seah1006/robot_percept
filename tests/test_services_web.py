import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from flask import Flask
from perception.object_memory import ObjectMemory
from web.services import create_blueprint, TINY

@pytest.fixture
def setup(tmp_path):
    memory=ObjectMemory(tmp_path/'memory.sqlite', thumbnails=False)
    rt=SimpleNamespace(status={'ready': True}, frame=lambda **kw:np.zeros((24,32,3),np.uint8), generation=0)
    local=Mock(model_name=TINY, is_cloud=False, cloud=False, state='ready', error=None)
    local.detect.return_value=[]
    hybrid=Mock()
    app=Flask(__name__)
    app.register_blueprint(create_blueprint(rt, hybrid=hybrid, local=local, memory=memory))
    return app.test_client(), hybrid, local, memory, rt

@pytest.mark.parametrize('decision,model,badge',[('local',TINY,'결정: 로컬 grounding-dino-tiny'),('cloud','GroundingDino-1.5-Pro','결정: 클라우드 GroundingDino-1.5-Pro')])
def test_hybrid_decision_and_memory(setup,decision,model,badge):
    c,h,l,m,rt=setup
    h.detect.return_value=dict(ok=True,decided_by=decision,model=model,objects=[dict(label='glasses',bbox=[1,2,5,6],score=.9,decided_by=decision)],local_scores=[.9],cloud_called=decision=='cloud',latency_ms=dict(local=1,encoding=0,cloud=2,total=3))
    res=c.post('/services/hybrid/detect',json={'prompt':'안경','source':'simulation'})
    assert res.status_code==200
    assert res.json['objects'][0]['decision_badge']==badge
    assert m.last_seen('안경')['last_seen']['model']==model
    assert res.json['memory_recorded'] is True
    assert h.detect.call_args.kwargs['source']=='simulation'


def test_query_forget(setup):
    c,h,l,m,rt=setup
    m.record([dict(label='glasses',bbox=[1,2,5,6],score=.8)],'webcam',(24,32),TINY)
    j=c.post('/services/memory/query',json={'query':'안경 어디 있어?'}).json
    assert j['ok'] and j['history'] and '마지막으로 봤어요' in j['answer']
    assert c.post('/services/memory/forget',json={'label':'안경'}).json['deleted']==1
    assert c.post('/services/memory/query',json={'query':'안경'}).json['last_seen'] is None


def test_local_scanner_cloud_zero(setup):
    c,h,l,m,rt=setup
    assert c.post('/services/memory/start',json={'watchlist':'안경, bottle','interval_s':10,'source':'simulation'}).status_code==200
    for _ in range(100):
        if l.detect.called:break
        time.sleep(.005)
    assert c.post('/services/memory/start',json={'watchlist':'안경'}).status_code==409
    stopped=c.post('/services/memory/stop',json={})
    assert stopped.status_code==200 and stopped.json['cloud_calls']==0 and not stopped.json['running']
    assert l.detect.called
    h.detect.assert_not_called()
    assert c.get('/services/status').json['last_scan_at']


def test_invalid_and_no_webcam(setup):
    c,h,l,m,rt=setup
    assert c.post('/services/hybrid/detect',json={'source':'bad','prompt':'bottle'}).status_code==400
    assert c.post('/services/hybrid/detect',json={'source':'webcam','prompt':'bottle'}).json['error']=='NO_FRESH_WEBCAM_PREVIEW'
    assert c.post('/services/memory/start',json={'watchlist':'','interval_s':0}).status_code==400
    h.detect.assert_not_called()


def test_gd15_records_and_isolation(setup,monkeypatch):
    from web.gdino15 import create_blueprint as gd
    c,h,l,m,rt=setup
    rt.cell=SimpleNamespace(snapshot=lambda:{})
    rt.drop=Mock()
    monkeypatch.setenv('DDS_API_TOKEN','test')
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
    detector=Mock()
    detector.detect.return_value=dict(ok=True,model='GroundingDino-1.5-Pro',objects=[dict(label='glasses',bbox=[1,2,5,6],score=.9)])
    usage=SimpleNamespace(execute=lambda model,fn:fn())
    app=Flask(__name__);app.register_blueprint(gd(rt,detector,usage=usage,memory=m));client=app.test_client()
    assert client.post('/gdino15/detect',json={'prompt':'안경'}).status_code==200
    assert m.last_seen('안경')['last_seen']['model']=='GroundingDino-1.5-Pro'
    assert client.post('/gdino15/mode',json={'enabled':True,'service':'hybrid'}).status_code==200
    assert rt.status['gdino15_active'] and rt.status['services_active']=='hybrid'
    assert client.post('/gdino15/pick',json={'bbox':[1,2,5,6],'label':'glasses'}).json['error']=='SERVICE_MODE_NO_PICK'
    rt.status['teleop_enabled']=True
    assert client.post('/gdino15/mode',json={'enabled':True,'service':'memory'}).status_code==409
    l.detect.assert_not_called()


def test_no_heavy_imports_and_ui_contract():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    assert not any(k.startswith(('sam2','foundationpose')) for k in sys.modules)
    app=(root/'web/app.py').read_text();assert 'if rt.status.get("gdino15_active")' in app
    teleop=(root/'web/teleop.py').read_text();assert "st.get('gdino15_active')" in teleop
    js=(root/'web/static/app.js').read_text();assert 'clearResult();syncPreview()' in js and "video.removeAttribute('src')" in js
    service=(root/'web/static/services.js').read_text();assert "window.addEventListener('rp-mode'" in service and 'abort.abort()' in service and 'clearTimeout(timer)' in service
