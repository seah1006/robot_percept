import time,sys,subprocess
from types import SimpleNamespace
from unittest.mock import Mock
import cv2,numpy as np,pytest
from flask import Flask
from perception.dds_usage import DDSUsage
from perception.gdino15_api import APIError
from web.gdino15 import create_blueprint
@pytest.fixture
def setup(monkeypatch,tmp_path):
 monkeypatch.setattr('web.gdino15.availability',lambda *a:dict(ready=True))
 monkeypatch.delenv('RP_DDS_DAILY_CAP',raising=False)
 frame=np.random.default_rng(12).integers(0,256,(90,120,3),dtype=np.uint8)
 rt=SimpleNamespace(status=dict(ready=True),generation=1,frame=Mock(return_value=frame),cell=SimpleNamespace(snapshot=lambda:dict(owner=None)),drop=Mock())
 det=Mock();det.detect.side_effect=lambda *a,**k:dict(ok=True,model='GroundingDino-1.5-Pro',objects=[dict(bbox=[10,10,100,80],label='cup',score=.9)])
 u=DDSUsage(tmp_path/'usage.jsonl');p=dict(jpeg=cv2.imencode('.jpg',frame)[1].tobytes(),at=time.monotonic())
 app=Flask(__name__);app.register_blueprint(create_blueprint(rt,det,lambda:p,u))
 return app.test_client(),rt,det,u,p
def detect(c,source='simulation'):
 r=c.post('/gdino15/detect',json=dict(prompt='cup',source=source));assert r.status_code==200,r.json
 return r.json
def test_init_update_reset(setup):
 c,rt,det,u,p=setup;j=detect(c);assert j['tracking']['active']
 t=c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id'])).json
 assert t['age_frames']==1 and not t['lost'] and t['image'].startswith('data:image/jpeg')
 assert det.detect.call_count==1
 assert c.get('/gdino15/tracking?detection_id=old').status_code==409
 assert c.post('/gdino15/tracking/reset').json['ok']
 assert not c.get('/gdino15/tracking').json['active']
def test_lost_no_auto_detect(setup):
 c,rt,det,u,p=setup;j=detect(c);rt.frame.return_value=np.zeros((90,120,3),np.uint8)
 t=c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id'])).json
 assert t['needs_redetect'] and t['lost'] and t['message']=='추적 끊김 · 다시 탐지하세요'
 c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id']))
 assert det.detect.call_count==1
def test_webcam_latest_preview(setup):
 c,rt,det,u,p=setup;j=detect(c,'webcam');rt.frame.assert_not_called();p['at']+=.01
 assert c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id'])).json['age_frames']==1
 p['at']-=10
 assert c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id'])).json['needs_redetect']
 rt.frame.assert_not_called()
def test_usage_and_cap(setup,monkeypatch):
 c,rt,det,u,p=setup;detect(c);assert u.summary()['successful_calls']==1
 det.detect.side_effect=APIError('API_TIMEOUT',504)
 assert c.post('/gdino15/detect',json=dict(prompt='cup',force=True)).status_code==504
 assert u.summary()['failed_calls']==1 and u.summary()['total_calls']==2
 monkeypatch.setenv('RP_DDS_DAILY_CAP','2')
 r=c.post('/gdino15/detect',json=dict(prompt='cup',force=True));assert r.status_code==409 and r.json['error']=='DAILY_CAP_REACHED'
 assert det.detect.call_count==2
 s=c.get('/gdino15/usage').json;assert s['today_calls']==2 and s['total_calls']==2 and s['ok']
def test_mode_and_new_detection_reset(setup):
 c,rt,det,u,p=setup;j=detect(c);new=detect(c);assert new['detection_id']!=j['detection_id']
 assert c.get('/gdino15/tracking',query_string=dict(detection_id=j['detection_id'])).status_code==409
 assert c.post('/gdino15/mode',json=dict(enabled=False)).status_code==200
 assert not c.get('/gdino15/tracking').json['active']
def test_import_no_heavy_models():
 code="import sys; import web.gdino15; assert not any(n=='perception.grounding' or n=='sam2' or n.startswith('sam2.') or 'foundationpose' in n.lower() for n in sys.modules)"
 subprocess.run([sys.executable,'-c',code],check=True,timeout=20)
