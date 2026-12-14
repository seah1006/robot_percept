"""I-D15h dictionary regression: mocked HTTP, no DDS/device access."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from flask import Flask
from perception.gdino15_api import APIError, GroundingDino15, normalize_prompt
from web.gdino15 import create_blueprint

@pytest.mark.parametrize('text,expected',[
 ('모니터','monitor .'),('모니터 화면','monitor .'),
 ('모니터를 찾아줘','monitor .'),('모니터 어디 있어?','monitor .'),
 ('키보드랑 마우스','keyboard . mouse .'),('키보드랑 마우스 찾아','keyboard . mouse .'),
 ('키보드랑마우스 찾아줘','keyboard . mouse .'),
 ('빨간 컵','red cup .'),('파란 큰 컵을 찾아주세요','blue large cup .'),
 ('핸드폰','cell phone .'),('휴대폰','cell phone .'),('스마트폰','cell phone .'),
 ('노트북 랩탑','laptop .'),('병','bottle .'),('물병','water bottle .'),
 ('monitor','monitor .'),('red bottle . keyboard .','red bottle . keyboard .'),
 ('모니터, keyboard and mouse','monitor . keyboard . mouse .'),
 ('monitor랑 마우스','monitor . mouse .'),
 ('사람 손 얼굴 안경 가방 펜 볼펜 책','person . hand . face . glasses . bag . ballpoint pen . book .')])
def test_webcam_translation(text,expected):
 assert normalize_prompt(text,source='webcam')==expected

@pytest.mark.parametrize('text,expected',[
 ('머스타드','mustard bottle .'),('병','pink bottle .'),('머그컵','red mug .'),
 ('작은 박스','green small box .'),('모니터','monitor .'),
 ('머스타드랑 모니터','mustard bottle . monitor .')])
def test_simulation_priority_and_fallback(text,expected):
 assert normalize_prompt(text,source='simulation')==expected

@pytest.mark.parametrize('text,words',[
 ('우주선',['우주선']),('모니터와 우주선',['우주선']),
 ('모니터 우주선 도깨비',['우주선','도깨비']),('ㅋㅋㅋ',['ㅋㅋㅋ']),('ᄀᄂ',['ᄀᄂ'])])
def test_unsupported_words(text,words):
 with pytest.raises(APIError) as exc:normalize_prompt(text,source='webcam')
 assert exc.value.code=='UNKNOWN_KOREAN_PROMPT'
 assert exc.value.unsupported_words==words
 assert str(exc.value)=='사전에 없는 단어: '+', '.join(words)+'. 영어로 입력하거나 다른 표현을 써 주세요'

def test_dictionary_size_and_no_simulation_colors():
 general=json.loads((Path(__file__).parents[1]/'config/vocab_ko_en_general.yaml').read_text())
 assert len(set(general['aliases'].values()))>=250
 assert general['aliases']['병']=='bottle'
 assert general['aliases']['컵']=='cup'

@pytest.mark.parametrize('source,expected',[('webcam','bottle .'),('simulation','pink bottle .')])
def test_detector_payload_has_source_dictionary(monkeypatch,source,expected):
 monkeypatch.setenv('DDS_API_TOKEN','mock-only-secret')
 monkeypatch.setenv('RP_GDINO15_ALLOW_REAL','1')
 monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 http=Mock()
 http.post.return_value=Mock(status_code=200,json=lambda:{'code':0,'data':{'task_uuid':'mock'}})
 http.get.return_value=Mock(status_code=200,json=lambda:{'code':0,'data':{'status':'success','result':{'objects':[]}}})
 result=GroundingDino15(http).detect(b'not-a-camera','병',source=source)
 assert result['prompt']==expected
 assert http.post.call_args.kwargs['json']['prompt']['text']==expected

@pytest.mark.parametrize('source',['webcam','simulation'])
def test_blueprint_unknown_and_actual_prompt(monkeypatch,source):
 monkeypatch.setenv('DDS_API_TOKEN','mock-only-secret')
 monkeypatch.setenv('RP_GDINO15_ALLOW_REAL','1')
 monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
 import cv2,time
 rgb=np.zeros((8,8,3),dtype=np.uint8)
 ok,encoded=cv2.imencode('.jpg',rgb)
 detector=Mock()
 detector.detect.return_value={'ok':True,'objects':[],'model':'mock','latency_ms':0}
 runtime=SimpleNamespace(status={'ready':True},frame=lambda **kw:rgb)
 app=Flask(__name__)
 app.register_blueprint(create_blueprint(runtime,detector,preview_provider=lambda:{'jpeg':encoded.tobytes(),'at':time.monotonic()}))
 with app.test_client() as client:
  bad=client.post('/gdino15/detect',json={'source':source,'prompt':'모니터 우주선 도깨비'})
  assert bad.status_code==400
  assert bad.json['unsupported_words']==['우주선','도깨비']
  assert bad.json['message']=='사전에 없는 단어: 우주선, 도깨비. 영어로 입력하거나 다른 표현을 써 주세요'
  detector.detect.assert_not_called()
  good=client.post('/gdino15/detect',json={'source':source,'prompt':'모니터를 찾아줘'})
  assert good.status_code==200 and good.json['prompt']=='monitor .'
  assert detector.detect.call_args.args[1]=='monitor .'
  assert detector.detect.call_args.kwargs['source']==source

def test_ui_displays_prompt_and_unknown_words():
 js=(Path(__file__).parents[1]/'web/static/app.js').read_text()
 assert '실제 전송 프롬프트: ${j.prompt}' in js
 assert '사전에 없는 단어: ' in js and 'error.unsupportedWords=j.unsupported_words' in js


@pytest.mark.parametrize('source',['webcam','simulation'])
@pytest.mark.parametrize('text,expected',[
 ('머스타드 병을 찾아줘','mustard bottle .'),
 ('머스타드병을 찾아줘','mustard bottle .'),
 ('병 머스타드','mustard bottle .'),
 ('물병 병','water bottle .'),
 ('향수 병','perfume bottle .'),
 ('ballpoint pen . pen','ballpoint pen .'),
 ('빨간 병','red bottle .'),
 ('분홍 병','pink bottle .'),
 ('빨간 컵','red cup .'),
 ('노란 작은 박스','yellow small box .'),
 ('red 병','red bottle .'),
 ('머스타드와 빨간 병','mustard bottle . red bottle .'),
])
def test_head_absorption_and_explicit_color_priority(source,text,expected):
 assert normalize_prompt(text,source=source)==expected
