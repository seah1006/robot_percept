"""Run only this file under /tmp/rp_measure.lock; timings are informational."""
import importlib.util
import subprocess
import sys
import time

import cv2
import numpy as np
import pytest
from perception.box_tracker import BoxTracker, MultiBoxTracker

TEXTURE = np.random.default_rng(93).integers(20,235,(80,100,3),dtype=np.uint8)


def frame(x=80,y=100,scale=1.):
    image = np.zeros((480,640,3),np.uint8)
    w,h = round(100*scale),round(80*scale)
    patch = cv2.resize(TEXTURE,(w,h))
    a,b,c,d = max(0,x),max(0,y),min(640,x+w),min(480,y+h)
    if c>a and d>b:
        image[b:d,a:c] = patch[b-y:d-y,a-x:c-x]
    return image,[x,y,x+w,y+h]


def iou(a,b):
    a,b = np.array(a),np.array(b)
    wh = np.maximum(0,np.minimum(a[2:],b[2:])-np.maximum(a[:2],b[:2]))
    inter = np.prod(wh)
    return inter/(np.prod(a[2:]-a[:2])+np.prod(b[2:]-b[:2])-inter)


def test_translation_scale():
    image,box = frame()
    tracker = BoxTracker(image,box,'texture',max_age_seconds=None)
    overlaps=[]
    for n in range(1,31):
        image,truth=frame(80+3*n,100+n,1+.004*n)
        result=tracker.update(image)
        assert not result['lost'], result
        overlaps.append(iou(result['bbox'],truth))
    print('synthetic IoU: minimum=%.4f final=%.4f' % (min(overlaps),overlaps[-1]))
    assert min(overlaps) > .85
    assert result['label']=='texture' and result['method']=='lk'
    assert result['age_frames']==30 and 0 <= result['confidence'] <= 1


def test_exit_lost_sticky_and_reinit():
    image,box=frame(530)
    tracker=BoxTracker(image,box,max_age_seconds=None)
    for x in range(538,730,8):
        result=tracker.update(frame(x)[0])
    assert result['lost'] and result['needs_redetect']
    assert tracker.update(image)['lost']
    assert not tracker.init(image,box)['lost']


@pytest.mark.parametrize('bbox',[[],[1,2,1,3],[2,2,1,8],[-1,0,30,30],[0,0,641,10],[0,0,float('nan'),10],None,[1,2,3]])
def test_bad_bbox(bbox):
    with pytest.raises(ValueError):
        BoxTracker(frame()[0],bbox)


def test_bad_frames_and_textureless():
    tracker=BoxTracker()
    with pytest.raises(RuntimeError): tracker.update(frame()[0])
    for image in (None,np.zeros((0,2,3),np.uint8),np.zeros((8,8),np.uint8),np.zeros((8,8,3),float)):
        with pytest.raises(ValueError): tracker.init(image,[0,0,5,5])
    result=tracker.init(np.zeros((30,30,3),np.uint8),[2,2,25,25])
    assert result['lost'] and result['needs_redetect']
    with pytest.raises(ValueError): tracker.update(np.zeros((40,40,3),np.uint8))


def test_redetect_ages(monkeypatch):
    import perception.box_tracker as module
    clock=[100.]
    monkeypatch.setattr(module.time,'monotonic',lambda:clock[0])
    image,box=frame()
    t=BoxTracker(image,box,max_age_frames=2,max_age_seconds=None)
    assert not t.update(image)['needs_redetect']
    assert t.update(image)['needs_redetect']
    t=BoxTracker(image,box,max_age_frames=None,max_age_seconds=2.)
    clock[0]+=2.01
    result=t.update(image)
    assert result['needs_redetect'] and not result['lost']


def test_multi():
    image,box=frame()
    m=MultiBoxTracker(max_age_seconds=None)
    m.init(image,[dict(bbox=box,label='a',id='a'),dict(bbox=box,label='b')])
    results=m.update(frame(83)[0])
    assert len(results)==2 and all(not r['lost'] for r in results)
    assert {r['label'] for r in results}=={'a','b'}
    with pytest.raises(ValueError): m.add(image,box,track_id='a')
    with pytest.raises(ValueError): m.init(image,[dict(bbox=[])])
    assert len(m.trackers)==2
    m.remove('a'); assert len(m.trackers)==1
    m.clear(); assert m.update(image)==[] and not m.needs_redetect


def test_mil_optional():
    if not hasattr(cv2,'TrackerMIL_create'):
        pytest.skip('OpenCV MIL unavailable')
    image,box=frame()
    t=BoxTracker(image,box,method='mil')
    result=t.update(image)
    assert result['method']=='mil' and not result['lost']
    assert iou(result['bbox'],box)>.5


def test_no_forbidden_imports():
    # Isolated process avoids contamination from unrelated collected tests.
    code="import sys; from perception.box_tracker import BoxTracker, MultiBoxTracker; assert not any(k.lower().startswith(('sam2','foundationpose')) for k in sys.modules)"
    subprocess.run([sys.executable,'-c',code],check=True)


@pytest.mark.parametrize('count',[1,2,3])
def test_update_cpu_reference(count):
    images=[frame(80+n,100,1+.001*n)[0] for n in range(26)]
    m=MultiBoxTracker(max_age_seconds=None,max_age_frames=None)
    for _ in range(count): m.add(images[0],[80,100,180,180])
    for image in images[1:6]: m.update(image)
    start=time.perf_counter()
    for image in images[6:]:
        assert all(not r['lost'] for r in m.update(image))
    elapsed=(time.perf_counter()-start)/20*1000
    print('CPU 640x480 boxes=%d mean_update_ms=%.3f opencv_threads=%d' % (count,elapsed,cv2.getNumThreads()))
    # No performance pass/fail threshold: shared machine and CPU configuration vary.


def test_sim_static_two_frames():
    if importlib.util.find_spec('mujoco') is None:
        pytest.skip('MuJoCo unavailable')
    from sim import SimEnv
    with SimEnv() as env:
        env.reset(seed=0)
        first=env.render_rgbd()
        mask=first['seg']==env.object_ids['mustard']
        ys,xs=np.nonzero(mask)
        assert len(xs)>0
        box=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]
        t=BoxTracker(cv2.cvtColor(first['rgb'],cv2.COLOR_RGB2BGR),box)
        second=env.render_rgbd()
        result=t.update(cv2.cvtColor(second['rgb'],cv2.COLOR_RGB2BGR))
        assert not result['lost'],result
        overlap=iou(result['bbox'],box)
        print('sim static two-frame IoU=%.6f' % overlap)
        assert overlap>.95


@pytest.fixture
def clutter_scene():
    rng = np.random.default_rng(7)
    bg = cv2.GaussianBlur(rng.integers(0, 255, (480, 640, 3), dtype=np.uint8), (0, 0), 1.5)
    texture = cv2.GaussianBlur(rng.integers(0, 255, (200, 200, 3), dtype=np.uint8), (0, 0), 1.2)

    def render(cx=300, visible=True):
        image = bg.copy()
        x, y = cx-100, 140
        a, c = max(0, x), min(640, x+200)
        if visible and c > a:
            image[y:y+200, a:c] = texture[:, a-x:c-x]
        return image, [x, y, x+200, y+200]
    return render


def test_disappearance_on_textured_background(clutter_scene):
    image, box = clutter_scene()
    t = BoxTracker(image, box, max_age_seconds=None, max_age_frames=None)
    assert not t.update(image)['lost']
    result = t.update(clutter_scene(visible=False)[0])
    assert result['lost'] and result['needs_redetect']
    assert result['confidence'] < t.min_confidence
    assert t.update(image)['lost']
    assert not t.init(image, box)['lost']


def test_exit_on_textured_background(clutter_scene):
    image, box = clutter_scene(500)
    t = BoxTracker(image, box, max_age_seconds=None, max_age_frames=None)
    for cx in range(530, 831, 30):
        result = t.update(clutter_scene(cx)[0])
        if cx >= 680:
            assert result['lost'] and result['needs_redetect']
    assert result['lost']


@pytest.mark.parametrize('speed', [15, 25])
def test_fast_motion_reliable_or_redetect(clutter_scene, speed):
    image, box = clutter_scene(150)
    t = BoxTracker(image, box, max_age_seconds=None, max_age_frames=None)
    for n in range(1, 12):
        image, truth = clutter_scene(150+speed*n)
        result = t.update(image)
        assert not result['lost'], result
        assert iou(result['bbox'], truth) >= .8, result


def test_abrupt_unrecoverable_motion_redetect(clutter_scene):
    image, box = clutter_scene(150)
    t = BoxTracker(image, box, max_age_seconds=None, max_age_frames=None)
    result = t.update(clutter_scene(500)[0])
    assert result['lost'] and result['needs_redetect']
