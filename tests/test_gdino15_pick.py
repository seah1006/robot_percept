"""B-2 unit gates. No DDS, GT poses, SAM or FP used."""
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from flask import Flask
from web.gdino15 import create_blueprint

@pytest.fixture
def setup(monkeypatch):
 import web.gdino15 as mod
 monkeypatch.setattr(mod,'availability',lambda *a: {'ready':True})
 t=np.diag([1.,-1.,-1.,1.]);t[:3,3]=[0,0,1.3]
 rt=SimpleNamespace(status=dict(ready=True,state='ready',gdino15_active=True,objects={'mustard':object()},camera_K=[[800,0,320],[0,800,240],[0,0,1]],T_world_cam=t.tolist(),frame_seq=1,scene_generation=0),generation=0,outstanding={},cell=SimpleNamespace(snapshot=lambda:dict(owner=None,stop_latched=False)),frame=Mock(return_value=np.zeros((480,640,3),np.uint8)),send=Mock(return_value='cmd-test'),selected=None)
 detector=Mock();detector.detect.return_value=dict(ok=True,model='mock',objects=[dict(bbox=[300,220,340,260],label='mustard',score=.9)])
 import cv2,time
 _,jpg=cv2.imencode('.jpg',rt.frame())
 app=Flask(__name__);app.register_blueprint(create_blueprint(rt,detector,lambda:dict(jpeg=jpg.tobytes(),at=time.monotonic())))
 return app.test_client(),rt

def detected(c,source='simulation'):
 r=c.post('/gdino15/detect',json=dict(prompt='mustard',source=source));assert r.status_code==200
 return dict(bbox=[300,220,340,260],label='mustard',detection_id=r.json['detection_id'])

def test_pick(setup):
 c,rt=setup;r=c.post('/gdino15/pick',json=detected(c));assert r.status_code==202,r.json
 assert r.json['method']=='bbox_plane' and not r.json['sam_used'] and not r.json['gt_assist']
 assert r.json['assumption']=='yaw 미관측, upright 가정' and rt.selected is None
 assert rt.send.call_args.kwargs['name']=='mustard' and rt.send.call_args.kwargs['gt_assist'] is False
 world=np.asarray(r.json['T_world_obj_est']);assert np.allclose(world[:3,:3],np.eye(3))
 assert np.allclose(np.asarray(rt.status['T_world_cam'])@np.asarray(rt.send.call_args.kwargs['T_cam_obj']),world)
 assert not any(n=='sam2' or n.startswith('sam2.') or 'foundationpose' in n.lower() for n in sys.modules)

@pytest.mark.parametrize('gate',['owner','stop','mode','teleop','g1','busy','webcam','scene','camera','generation','motion','mismatch'])
def test_gates(setup,gate):
 c,rt=setup;data=detected(c,'webcam' if gate=='webcam' else 'simulation')
 if gate=='owner':rt.cell.snapshot=lambda:dict(owner='x',stop_latched=False)
 if gate=='stop':rt.cell.snapshot=lambda:dict(owner=None,stop_latched=True)
 if gate=='mode':rt.status['gdino15_active']=False
 if gate=='teleop':rt.status['teleop_enabled']=True
 if gate=='g1':rt._g1_requested=lambda:True
 if gate=='busy':rt.status['active_command']='x'
 if gate=='scene':rt.status['scene_generation']=1
 if gate=='camera':rt.status['camera']='other'
 if gate=='generation':rt.generation=1
 if gate=='motion':rt.frame.return_value=np.full((480,640,3),255,np.uint8)
 if gate=='mismatch':data['bbox']=[1,2,3,4]
 r=c.post('/gdino15/pick',json=data);assert r.status_code==409,r.json
 if gate=='webcam':assert r.json['error']=='REAL_SOURCE_NO_PICK'
 rt.send.assert_not_called()

def test_ambiguous(setup):
 c,rt=setup;data=detected(c);rt.status['objects']['mustard_2']=object()
 r=c.post('/gdino15/pick',json=data);assert r.status_code==422 and r.json['error']=='AMBIGUOUS'
 rt.send.assert_not_called()
