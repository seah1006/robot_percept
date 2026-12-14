import sys
from unittest.mock import Mock
import pytest,requests
from flask import Flask
from perception.gdino15_api import GroundingDino15,APIError,MODEL
from web.gdino15 import create_blueprint
@pytest.fixture
def configured(monkeypatch):
 monkeypatch.setenv('DDS_API_TOKEN','test-secret-credential');monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
def response(data,status=200):return Mock(status_code=status,json=Mock(return_value=data))
def http_ok():
 h=Mock();h.post.return_value=response({'code':0,'data':{'task_uuid':'abc-123'}})
 h.get.side_effect=[response({'code':0,'data':{'status':'running'}}),response({'code':0,'data':{'status':'success','result':{'objects':[{'bbox':[1,2,30,40],'category':'bottle','score':.9}]}}})];return h
def test_contract(configured):
 h=http_ok();out=GroundingDino15(h,poll_interval=0).detect(b'jpeg','병 찾아줘')
 assert out['objects'][0]['label']=='bottle' and out['sam_used'] is False
 args=h.post.call_args;assert args.args[0].endswith('/v2/task/grounding_dino/detection')
 assert args.kwargs['headers']['Token']=='test-secret-credential'
 assert args.kwargs['json']['model']==MODEL and args.kwargs['json']['targets']==['bbox']
 assert args.kwargs['json']['image'].startswith('data:image/jpeg;base64,')
 assert args.kwargs['json']['prompt']=={'type':'text','text':'pink bottle .'}
 assert h.get.call_count==2 and h.get.call_args.args[0].endswith('/v2/task_status/abc-123')
 assert 'test-secret-credential' not in str(out)
@pytest.mark.parametrize('source,token,upload,code',[('simulation','','1','TOKEN_NOT_CONFIGURED'),('simulation','x','','UPLOAD_NOT_APPROVED'),('real','x','1','REAL_FRAME_BLOCKED')])
def test_guards(monkeypatch,source,token,upload,code):
 monkeypatch.setenv('DDS_API_TOKEN',token);monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD',upload);h=Mock()
 with pytest.raises(APIError) as e:GroundingDino15(h).detect(b'x','bottle',source)
 assert e.value.code==code;h.post.assert_not_called();h.get.assert_not_called()
@pytest.mark.parametrize('status,code',[(401,'API_AUTH_FAILED'),(429,'API_RATE_LIMITED'),(500,'API_HTTP_ERROR')])
def test_http_errors(configured,status,code,caplog):
 h=Mock();h.post.return_value=response({'msg':'test-secret-credential'},status)
 with pytest.raises(APIError) as e:GroundingDino15(h).detect(b'x','bottle')
 assert e.value.code==code and 'test-secret-credential' not in str(e.value)+caplog.text
@pytest.mark.parametrize('payload',[None,[],{'code':0,'data':{}},{'code':1,'data':{}}])
def test_invalid(configured,payload):
 h=Mock();h.post.return_value=response(payload)
 with pytest.raises(APIError,match='API_INVALID_RESPONSE'):GroundingDino15(h).detect(b'x','bottle')
def test_timeout(configured):
 h=Mock();h.post.side_effect=requests.Timeout('test-secret-credential')
 with pytest.raises(APIError,match='API_TIMEOUT'):GroundingDino15(h).detect(b'x','bottle')
def test_blueprint_no_heavy_import(configured):
 import numpy as np
 rt=Mock(status={'ready':True});rt.frame.return_value=np.zeros((48,64,3),dtype=np.uint8)
 app=Flask(__name__);app.register_blueprint(create_blueprint(rt,GroundingDino15(http_ok(),poll_interval=0)))
 with app.test_client() as c:
  out=c.post('/gdino15/detect',json={'prompt':'bottle'});assert out.status_code==200 and out.json['width']==64
  assert c.post('/gdino15/detect',json={'prompt':'bottle','source':'real'}).status_code==400
 assert not any(k=='sam2' or k.startswith('sam2.') or 'foundationpose' in k.lower() for k in sys.modules)
 assert 'test-secret-credential' not in out.get_data(as_text=True)
def test_no_token_web(monkeypatch):
 monkeypatch.delenv('DDS_API_TOKEN',raising=False);rt=Mock();client=Mock();app=Flask(__name__);app.register_blueprint(create_blueprint(rt,client))
 with app.test_client() as c:
  assert c.get('/gdino15/status').json['message']=='1.5 API 토큰 미설정'
  assert c.post('/gdino15/detect',json={'prompt':'bottle'}).status_code==503
 client.detect.assert_not_called();rt.frame.assert_not_called()

@pytest.mark.parametrize('prompt', ['ㅋㅋㅋ', 'ㅎㅎ', 'ㄱㄴㄷ', 'ᄀᄂ'])
def test_jamo_rejected_without_network(configured, prompt):
 h=Mock()
 with pytest.raises(APIError) as exc:
  GroundingDino15(h).detect(b'jpeg',prompt)
 assert exc.value.code=='UNKNOWN_KOREAN_PROMPT'
 assert exc.value.unsupported_words==[prompt]
 h.post.assert_not_called()
 h.get.assert_not_called()

def test_mode_rejects_teleop_and_owner():
 from types import SimpleNamespace
 rt=SimpleNamespace(status={'teleop_enabled':True},drop=Mock(),cell=SimpleNamespace(snapshot=lambda:{'owner':None,'stop_latched':False}))
 app=Flask(__name__);app.register_blueprint(create_blueprint(rt,Mock()))
 c=app.test_client()
 assert c.post('/gdino15/mode',json={'enabled':True}).status_code==409
 rt.drop.assert_not_called()
 rt.status['teleop_enabled']=False
 assert c.post('/gdino15/mode',json={'enabled':True}).status_code==200
 assert rt.status['gdino15_active'] is True
 rt.drop.assert_called_once()
 assert c.post('/gdino15/mode',json={'enabled':False}).status_code==200
 assert rt.status['gdino15_active'] is False
 rt.cell.snapshot=lambda:{'owner':'task','stop_latched':False}
 assert c.post('/gdino15/mode',json={'enabled':True}).status_code==409

def test_default_timeout_and_override():
 assert GroundingDino15(Mock()).timeout==90
 assert GroundingDino15(Mock(),timeout=12).timeout==12

def test_default_timeout_allows_result_after_40s(configured,monkeypatch):
 import perception.gdino15_api as api
 h=http_ok()
 monkeypatch.setattr(api.time,'monotonic',Mock(side_effect=[0,1,45,46,47,48]))
 monkeypatch.setattr(api.time,'sleep',Mock())
 out=GroundingDino15(h,poll_interval=0).detect(b'jpeg','bottle')
 assert out['ok'] and out['latency_ms']==48000
 assert h.get.call_count==2
