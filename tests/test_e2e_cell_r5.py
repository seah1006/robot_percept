import json,time,threading
from types import SimpleNamespace
import numpy as np
import pytest
from perception.cell_adapter import CellAdapter
from perception.interfaces import CameraModel,Detection
from tools.e2e_cell_r5 import classify,wilson
from web.cell_executor import CellExecutor
from web.cell_db import CellDB

class Detector:
    def __init__(self,empty=False):self.empty=empty
    def detect(self,frame,queries,**kw):
        assert len(queries)==9 and kw['mapping']=='span_min'
        return [] if self.empty else [Detection('d','mug','mug',.9,(28,28,36,36),frame.meta)]
def adapter(empty=False):
    c=CameraModel('test',((50,0,31.5),(0,50,31.5),(0,0,1)),(),((1,0,0,.55),(0,-1,0,0),(0,0,-1,1),(0,0,0,1)),(0,0,1,-.3),(64,64),(0,0,64,64),(0,50),'sim')
    return CellAdapter(lambda:np.zeros((64,64,3),dtype=np.uint8),c,Detector(empty))
def test_rgb_dto_localization():
    a=adapter();p=a({'instruction':'머그컵 왼쪽 상자에 넣어'})
    assert p['gt_assist'] is False and p['canonical_class']=='mug'
    assert p['localization']['method']=='table_plane_bbox_midheight'
    assert p['destination']=='left_box'
def test_no_detection():
    with pytest.raises(ValueError,match='NO_DETECTION'):adapter(True)({'instruction':'머그 왼쪽 상자에 넣어'})
@pytest.mark.parametrize('text',['알수없음 왼쪽 상자','머그 공 왼쪽 상자','머그 집어'])
def test_invalid_mapping(text):
    with pytest.raises(ValueError):adapter().parse(text)
def test_failure_groups():
    assert classify('NO_DETECTION','')=='recognition_rejection'
    assert classify('IK','pick')=='ik_grasp_failure'
    assert classify('IK','place.transport')=='place_failure'
    assert wilson(50,100)[0]<.5<wilson(50,100)[1]
class Runtime:
    def __init__(self,fail=None):
        self.safety={'stop':threading.Event(),'epoch':SimpleNamespace(value=0)};self.status={};self.calls=[];self.fail=fail
    def _g1_requested(self):return False
    def request_stop(self):self.safety['stop'].set()
    def send(self,op,**kw):self.calls.append(op)
    def wait(self,cid,timeout):return {'ok':self.calls[-1]!=self.fail,'status':'failed' if self.calls[-1]==self.fail else 'completed'}
@pytest.mark.parametrize('fail,state,calls',[(None,'done',['pick','place']),('pick','needs_help',['pick']),('place','needs_help',['pick','place'])])
def test_executor_pick_place(fail,state,calls):
    rt=Runtime(fail);db=CellDB(':memory:');ex=CellExecutor(rt,db,lambda t:{'destination':'left_box','gt_assist':False})
    try:
        ex.submit({'target':'머그'})
        deadline=time.monotonic()+3
        while ex.snapshot()['state'] not in ('done','needs_help') and time.monotonic()<deadline:time.sleep(.005)
        assert ex.snapshot()['state']==state
        assert rt.calls==calls
    finally:ex.close();db.close()

def test_default_grasp_is_bit_identical(monkeypatch):
    import inspect
    import sim.grasp as grasp
    # Compare complete selected-plan results with omitted vs explicit legacy.
    from sim.cell_scene_eval import open_evaluation_scene
    scene=open_evaluation_scene(1003,64,64)
    try:
        gt=scene.ground_truth()[0];T=np.asarray(gt['T_world_obj'])
        from sim.cell_scene import catalog
        bounds=catalog()[gt['class_id']]['bounds_m']
        w=scene._world
        first=grasp.choose_grasp(w.model,w.data,T,bounds)
        second=grasp.choose_grasp(w.model,w.data,T,bounds,neighbor_policy='legacy')
        for key in first:
            if isinstance(first[key],np.ndarray):assert np.array_equal(first[key],second[key])
            else:assert first[key]==second[key]
        def poison(*a,**k):raise AssertionError('GT neighbor lookup')
        monkeypatch.setattr(grasp,'_neighbor_checker',poison)
        assert grasp.choose_grasp(w.model,w.data,T,bounds,neighbor_policy='physics_only')['mode']
    finally:scene.close()

def test_cell_runtime_gt_pose_poison(monkeypatch):
    from tools.e2e_cell_r5 import DirectRuntime
    from sim.cell_scene_eval import open_evaluation_scene
    scene=open_evaluation_scene(1003,64,64)
    def poison(*a,**k):raise AssertionError('GT position function accessed')
    monkeypatch.setattr(scene,'ground_truth',poison)
    monkeypatch.setattr(scene,'diagnostics',poison)
    rt=DirectRuntime(scene)
    class Control:
        _estimated_obj_pose=np.eye(4)
        def pick_object(self,T,bounds,phase_cb,object_pose_fn):
            assert object_pose_fn is None
            return {'ok':True}
        def place_object(self,xy,fn,phase_cb):assert np.array_equal(fn(),self._estimated_obj_pose)
        def return_home(self):pass
    rt.controller=Control()
    try:
        for op,payload in [('pick',{'T_world_obj':np.eye(4).tolist(),'bounds':[[0,0,0],[.04,.04,.04]]}),('place',{'xyz':[.48,-.36,.30]})]:
            rt.send(op,cid=op,epoch=0,deadline=time.monotonic()+20,**payload)
            assert rt.wait(op,20)['ok']
    finally:scene.close()

def test_actual_cell_executor_gt_functions_poison(monkeypatch):
    """Real Panda physics reaches terminal state without any GT pose callable."""
    import sim.grasp as grasp
    from tools.e2e_cell_r5 import DirectRuntime
    from sim.cell_scene_eval import open_evaluation_scene
    scene=open_evaluation_scene(1001,64,64)
    def poison(*a,**k):raise AssertionError('GT lookup forbidden')
    monkeypatch.setattr(scene,'ground_truth',poison)
    monkeypatch.setattr(scene,'diagnostics',poison)
    monkeypatch.setattr(grasp,'_neighbor_checker',poison)
    rt=DirectRuntime(scene);rt.trial_deadline=time.monotonic()+20
    T=np.eye(4);T[:3,3]=[.55,0,.30]
    db=CellDB(':memory:')
    ex=CellExecutor(rt,db,lambda task:{'T_world_obj':T.tolist(),'bounds':[[-.032,-.032,0],[.032,.032,.06]],'destination':'left_box','gt_assist':False})
    try:
        ex.submit({'target':'머그 왼쪽 상자에 넣어'})
        deadline=time.monotonic()+25
        while ex.snapshot()['state'] not in ('done','needs_help') and time.monotonic()<deadline:time.sleep(.01)
        assert ex.snapshot()['state'] in ('done','needs_help')
        assert 'GT lookup' not in str(ex.snapshot().get('reason'))
        assert rt.times.get('pick_start') is not None
    finally:ex.close();db.close();scene.close()
