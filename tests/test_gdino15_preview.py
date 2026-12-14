"""Mock-only webcam preview tests. Never contacts DDS, tracker, or hardware."""
import base64
import copy
import json
from pathlib import Path
import shutil
import subprocess
import time
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
import pytest
from flask import Flask
from web.teleop import create_blueprint as teleop_blueprint
from web.gdino15 import create_blueprint as gdino_blueprint

@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv('DDS_API_TOKEN', 'mock-token')
    monkeypatch.setenv('RP_GDINO15_ALLOW_REAL', '1')
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD', '1')
    rt = Mock(status={'ready': True, 'teleop_enabled': False, 'gdino15_active': True})
    rt.frame.return_value = np.zeros((24, 32, 3), np.uint8)
    detector = Mock()
    detector.detect.return_value = {'ok': True, 'model': 'GroundingDino-1.5-Pro', 'objects': []}
    app = Flask(__name__)
    bp = teleop_blueprint(rt)
    app.register_blueprint(bp)
    app.register_blueprint(gdino_blueprint(rt, detector, bp.preview_snapshot))
    return app.test_client(), rt, detector, bp

def jpeg():
    image = np.zeros((24, 32, 3), np.uint8)
    image[:, :16] = (0, 0, 255)
    return cv2.imencode('.jpg', image)[1].tobytes()

def test_disabled_preview_stream_does_not_enable_control(setup):
    c, rt, detector, bp = setup
    before = copy.deepcopy(rt.status)
    raw = jpeg()
    assert c.post('/teleop/preview', data=raw).status_code == 200
    response = c.get('/teleop/preview.mjpg', buffered=False)
    try:
        assert response.status_code == 200
        assert raw in next(response.response)
        assert 'multipart/x-mixed-replace' in response.content_type
        assert c.get('/teleop/preview.jpg').data == raw
        assert c.get('/teleop/status').json['preview_age_ms'] <= 3000
        assert rt.status == before
        rt.send.assert_not_called()
        detector.detect.assert_not_called()
    finally:
        response.close()

def test_missing_and_stale_preview_status(setup, monkeypatch):
    c, rt, detector, bp = setup
    assert c.get('/teleop/status').json['preview_age_ms'] is None
    bp.accept_preview(jpeg())
    now = time.monotonic()
    monkeypatch.setattr('web.teleop.time.monotonic', lambda: now + 4)
    assert c.get('/teleop/status').json['preview_age_ms'] >= 4000
    assert c.post('/gdino15/detect', json={'source': 'webcam', 'prompt': 'bottle'}).status_code == 409
    assert rt.status['teleop_enabled'] is False
    detector.detect.assert_not_called()

def test_source_switch_uses_same_orientation_and_no_control(setup):
    c, rt, detector, bp = setup
    bp.accept_preview(jpeg())
    start = time.time()
    real = c.post('/gdino15/detect', json={'source': 'webcam', 'prompt': 'bottle'}).json
    assert real['source_kind'] == 'webcam' and real['pick_allowed'] is False
    assert start - 3 <= real['detected_at'] <= time.time()
    encoded = base64.b64decode(real['image'].split(',')[1])
    frame = cv2.imdecode(np.frombuffer(encoded, np.uint8), cv2.IMREAD_COLOR)
    assert frame[:, :12, 2].mean() > frame[:, 20:, 2].mean() + 100
    rt.frame.assert_not_called()
    sim = c.post('/gdino15/detect', json={'source': 'simulation', 'prompt': 'bottle'}).json
    assert sim['source_kind'] == 'simulation' and sim['pick_allowed'] is True
    assert c.post('/teleop/mode', json={'enabled': True}).status_code == 409
    assert rt.status['teleop_enabled'] is False
    assert detector.detect.call_count == 2
    rt.send.assert_not_called()

def test_frontend_source_lifecycle_and_overlay():
    node = shutil.which('node')
    if not node:
        pytest.skip('node unavailable')
    script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const elements=new Map(),calls=[],timers=new Map(),draws=[];let next=0;
function el(id){if(elements.has(id))return elements.get(id);let e={hidden:false,value:'',disabled:false,style:{},width:640,height:480,attrs:{},textContent:'',classList:{toggle(){},add(){},remove(){},contains(){return false;}},setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this[k];delete this.attrs[k];},replaceChildren(){},appendChild(){},getContext(){return {clearRect(){},drawImage(){draws.push('image');},fillText(s){draws.push(s);},strokeRect(){}};}};elements.set(id,e);return e;}
const $=s=>el(s);el('#gd15-panel').hidden=true;el('#gd15-source').value='simulation';
const document={body:el('body'),querySelectorAll(){return [];},createElement(){return el('button'+ ++next);}};
const fetch=async(url)=>{calls.push(url);return {ok:true,json:async()=>url==='/teleop/status'?{preview_age_ms:0}:url==='/gdino15/detect'?{ok:true,source_kind:'webcam',detected_at:Date.now()/1000-11,width:320,height:240,objects:[],source_badge:'webcam',model:'mock'}:{ready:true,message:'ok'}};};
const ctx={$,document,fetch,post:async()=>({}),toast(){},Image:class{},URLSearchParams,Date,Number,String,Error,console,setInterval(fn){const id=++next;timers.set(id,fn);return id;},clearInterval(id){timers.delete(id);}};
const source=fs.readFileSync('web/static/app.js','utf8');vm.runInNewContext(source.slice(source.indexOf('// Independent bbox tab:')),ctx);
(async()=>{
 await el('#mode-gd15').onclick();assert(!el('#gd15-preview').src);
 el('#gd15-source').value='webcam';el('#gd15-source').onchange();
 assert.equal(el('#gd15-preview').src,'/teleop/preview.mjpg');assert.equal(timers.size,1);
 await el('#gd15-detect').onclick();assert.equal(el('#gd15-canvas').width,320);assert.equal(el('#gd15-canvas').height,240);
 assert.equal(el('#gd15-canvas').style.opacity,'.35');assert(draws.some(x=>x.includes('탐지 시점')));assert(!draws.includes('image'));assert(el('#gd15-pick').disabled);
 for(const fn of timers.values())await fn();assert.equal(calls.filter(x=>x==='/gdino15/detect').length,1);
 el('#gd15-source').value='simulation';el('#gd15-source').onchange();assert(!el('#gd15-preview').src);assert.equal(timers.size,0);
 el('#gd15-source').value='webcam';el('#gd15-source').onchange();await el('#mode-legacy').onclick();assert(!el('#gd15-preview').src);assert.equal(timers.size,0);
 assert(!calls.some(x=>x==='/click'||x==='/teleop/mode'));console.log('frontend lifecycle/overlay OK');
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
    result = subprocess.run([node, '-e', script], cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr
