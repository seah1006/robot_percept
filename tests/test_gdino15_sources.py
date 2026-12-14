import time,os
from types import SimpleNamespace
from unittest.mock import Mock
import cv2,numpy as np,pytest
from flask import Flask
from perception.gdino15_api import GroundingDino15,APIError,read_token,availability
from tests.test_gdino15_api import http_ok
from web.gdino15 import create_blueprint

@pytest.fixture(autouse=True)
def isolate(monkeypatch,tmp_path):
 monkeypatch.setenv('DDS_API_TOKEN_FILE',str(tmp_path/'absent'))
 monkeypatch.delenv('RP_GDINO15_ALLOW_REAL',raising=False)
 monkeypatch.delenv('RP_GDINO15_EDGE_MODEL',raising=False)

def test_token_file(monkeypatch,tmp_path,caplog):
 monkeypatch.delenv('DDS_API_TOKEN',raising=False)
 p=tmp_path/'token';p.write_text('file-secret');p.chmod(0o600)
 monkeypatch.setenv('DDS_API_TOKEN_FILE',str(p));assert read_token()=='file-secret'
 monkeypatch.setenv('DDS_API_TOKEN','env-secret');assert read_token()=='env-secret'
 monkeypatch.delenv('DDS_API_TOKEN');p.chmod(0o644)
 with pytest.warns(RuntimeWarning,match='600'):assert read_token()=='file-secret'
 assert 'file-secret' not in caplog.text

def test_edge_and_real(monkeypatch):
 monkeypatch.setenv('DDS_API_TOKEN','secret');monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 h=http_ok()
 with pytest.raises(APIError,match='실물 카메라 프레임 전송 차단'):GroundingDino15(h).detect(b'x','bottle',source='webcam')
 h.post.assert_not_called()
 monkeypatch.setenv('RP_GDINO15_ALLOW_REAL','1')
 out=GroundingDino15(h,poll_interval=0).detect(b'x','bottle',source='webcam',model='edge')
 assert out['model']=='GroundingDino-1.5-Edge' and out['source_badge']=='[실물웹캠]'
 assert h.post.call_args.kwargs['json']['model']==out['model']

def test_reuse_preview_and_history(monkeypatch):
 monkeypatch.setenv('DDS_API_TOKEN','secret');monkeypatch.setenv('RP_GDINO15_ALLOW_REAL','1');monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 rt=Mock(status={'ready':True});rt.frame.return_value=np.zeros((24,32,3),np.uint8)
 ok,jpg=cv2.imencode('.jpg',np.zeros((24,32,3),np.uint8));pre={'jpeg':jpg.tobytes(),'at':time.monotonic()}
 detector=Mock();detector.detect.return_value={'ok':True,'model':'GroundingDino-1.5-Pro','objects':[]}
 app=Flask(__name__);app.register_blueprint(create_blueprint(rt,detector,lambda:pre));c=app.test_client()
 r=c.post('/gdino15/detect',json={'prompt':'bottle','source':'webcam'});assert r.status_code==200
 assert r.json['pick_allowed'] is False and r.json['source_badge']=='[실물웹캠]'
 rt.frame.assert_not_called();rt.send.assert_not_called()
 assert len(c.get('/gdino15/history').json['results']['GroundingDino-1.5-Pro'])==1
 pre['at']=time.monotonic()-4
 assert c.post('/gdino15/detect',json={'prompt':'bottle','source':'webcam'}).status_code==409
 assert detector.detect.call_count==1

def test_edge_status_default_and_override(monkeypatch):
 monkeypatch.setenv('DDS_API_TOKEN','secret');monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 for name in ('GroundingDino-1.5-Edge','GroundingDino-1.5-Edge-Test'):
  if name.endswith('-Test'):monkeypatch.setenv('RP_GDINO15_EDGE_MODEL',name)
  state=availability(model='edge')
  assert state['ready'] and state['model']==name and state['edge_model']==name
  assert availability(model='pro')['edge_model']==name
  h=http_ok()
  out=GroundingDino15(h,poll_interval=0).detect(b'x','bottle',model='edge')
  assert out['model']==name and h.post.call_args.kwargs['json']['model']==name

@pytest.mark.parametrize('name',['','GroundingDino-1.6-Pro','GroundingDino-1.5-Pro','invalid'])
def test_edge_invalid_override_rejected(monkeypatch,name):
 monkeypatch.setenv('DDS_API_TOKEN','secret');monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 monkeypatch.setenv('RP_GDINO15_EDGE_MODEL',name)
 state=availability(model='edge')
 assert not state['ready'] and state['error']=='EDGE_MODEL_NOT_CONFIGURED' and state['edge_model'] is None
 h=Mock()
 with pytest.raises(APIError,match='EDGE_MODEL_NOT_CONFIGURED'):
  GroundingDino15(h).detect(b'x','bottle',model='edge')
 h.post.assert_not_called()
