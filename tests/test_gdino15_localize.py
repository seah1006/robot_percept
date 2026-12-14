"""Mock bbox tests only. GT projection is INPUT generation, never inference."""
import itertools
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from flask import Flask
from perception.gdino15_api import APIError
from perception.interfaces import CameraModel, Detection, FrameMeta
from perception.localize import Localizer
from web.gdino15 import create_blueprint
from web.gdino15_localize import localize_from_bbox

def camera_fixture():
    t = np.diag([1., -1., -1., 1.]); t[:3, 3] = [0, 0, 1.3]
    return [[800, 0, 320], [0, 800, 240], [0, 0, 1]], t.tolist()

def app_fixture(ready=True):
    k, t = camera_fixture()
    rt = SimpleNamespace(status=dict(ready=ready, camera_K=k, T_world_cam=t),
                         frame=Mock(return_value=np.zeros((480, 640, 3), np.uint8)))
    client = Mock()
    app = Flask(__name__); app.register_blueprint(create_blueprint(rt, client))
    return app.test_client(), rt, client

def test_endpoint_no_token_or_models(monkeypatch):
    monkeypatch.delenv('DDS_API_TOKEN', raising=False)
    c, rt, detector = app_fixture()
    result = c.post('/gdino15/localize', json={'bbox': [300, 220, 340, 260], 'label': '머스타드'})
    assert result.status_code == 200
    out = result.json
    assert out['method'] == 'bbox_plane' and out['source_badge'] == '[시뮬인식]'
    assert out['message'] == 'SAM 미사용' and out['sam_used'] is False
    assert out['gt_assist'] is False and out['position_reference'] == 'table_contact'
    assert out['xyz'][2] == pytest.approx(.30)
    detector.detect.assert_not_called()
    assert not any(n == 'sam2' or n.startswith('sam2.') or 'foundationpose' in n.lower()
                   for n in sys.modules)

@pytest.mark.parametrize('bbox', [None, [], [1, 2, 3], [10, 20, 5, 30],
                                  [-1, 0, 20, 30], [0, 0, 641, 20],
                                  [0, 0, True, 20], [0, 0, float('nan'), 30], 'box'])
def test_invalid_bbox(bbox):
    k, t = camera_fixture()
    with pytest.raises(APIError, match='INVALID_BBOX'):
        localize_from_bbox(bbox, 'mustard', k, t, 640, 480)

@pytest.mark.parametrize('label', ['unknown', 'bottle and cup', 'red mug extra'])
def test_unknown_height(label):
    c, _, _ = app_fixture()
    r = c.post('/gdino15/localize', json={'bbox': [1, 2, 30, 40], 'label': label})
    assert r.status_code == 422 and r.json['error'] == 'UNKNOWN_HEIGHT_PRIOR'

def test_not_ready_and_request_contract():
    c, rt, _ = app_fixture(False)
    assert c.post('/gdino15/localize', json={'bbox': [1, 2, 30, 40], 'label': 'mug'}).status_code == 409
    rt.frame.assert_not_called()
    c, _, _ = app_fixture()
    for payload in (None, [], {}, {'bbox': [1, 2, 30, 40], 'label': 'mug', 'xyz': [0, 0, 0]}):
        assert c.post('/gdino15/localize', json=payload).status_code == 400

@pytest.mark.parametrize('k,t', [(None, None), (np.eye(3).tolist(), np.zeros((4,4)).tolist())])
def test_invalid_calibration(k, t):
    with pytest.raises(APIError, match='CALIBRATION_MISMATCH'):
        localize_from_bbox([1, 2, 30, 40], 'mug', k, t, 640, 480)

@pytest.mark.parametrize('name', ['mug', 'small_box', 'mustard'])
def test_render_mock_bbox_w2_accuracy(name):
    from sim.env import SimEnv
    # Test-only registration: default registry has no mug/small_box.
    from sim.objects import default_registry, mesh_spec, ROOT
    import sim.env as env_module
    import json
    registry = default_registry()
    cfg = json.loads((ROOT/'config/objects.yaml').read_text())['objects'][name]
    if name not in registry:
        registry[name] = mesh_spec(name, ROOT/cfg['visual'], [ROOT/p for p in cfg['collision']], mass=cfg['mass_kg'])
    original = env_module.default_registry
    env_module.default_registry = lambda: registry
    try:
        env = SimEnv(objects=(name,), width=640, height=480, seed=7)
    finally:
        env_module.default_registry = original
    try:
        rgb = env.render_rgbd('front', depth=False, segmentation=False)['rgb']
        assert rgb.shape == (480, 640, 3) and rgb.std() > 0
        k, t = env.camera_K('front'), env.T_world_cam('front')
        # MOCK INPUT ONLY: project the eight GT bounds corners to create bbox.
        spec = env.registry[name]
        corners = np.array(list(itertools.product(*zip(spec.bounds[0], spec.bounds[1]))))
        world = (env.T_world_obj(name) @ np.c_[corners, np.ones(8)].T).T[:, :3]
        cam = (np.linalg.inv(t) @ np.c_[world, np.ones(8)].T).T[:, :3]
        uv = (k @ cam.T).T; uv = uv[:, :2] / uv[:, 2:3]
        mock_bbox = [*uv.min(0), *uv.max(0)]
        # Values are pixel edges: Localizer subtracts 0.5 for pixel centers.
        mock_bbox = [float(x + .5) for x in mock_bbox]
        out = localize_from_bbox(mock_bbox, name, k, t, 640, 480)
        camera = CameraModel('mock', tuple(map(tuple,k)), (), tuple(map(tuple,t)),
                             (0,0,1,-.30), (640,480), (0,0,640,480), (), 'simulation')
        frame = FrameMeta('mock-GT-projection-input',0,'simulation',None,1.,False,'mock',640,480,False)
        baseline = Localizer(camera).localize(Detection('mock','mock',name,1.,mock_bbox,frame))
        assert not baseline.error
        assert np.allclose(out['xyz'], baseline.xyz_m, atol=1e-12)
        # W2 bbox approximation, no mask or depth: at most 3 cm planar error.
        gt_contact = world.mean(0); gt_contact[2] = .30
        error = float(np.linalg.norm(np.asarray(out['xyz']) - gt_contact))
        print(f'mock {name}: bbox_plane_error_m={error:.6f}')
        assert error < .03
        assert not any(n == 'sam2' or n.startswith('sam2.') or 'foundationpose' in n.lower()
                       for n in sys.modules)
    finally:
        env.close()

@pytest.mark.parametrize('label', ['mustard', 'Mustard bottle .', '머스타드'])
def test_exact_label_aliases(label):
    k, t = camera_fixture()
    assert localize_from_bbox([300,220,340,260], label, k, t, 640,480)['label'] == 'mustard'

@pytest.mark.parametrize('kind', ['behind', 'parallel', 'far'])
def test_ray_gates(kind):
    k, t = camera_fixture(); t = np.array(t)
    if kind == 'behind':
        t[:3,:3] = np.eye(3)
    elif kind == 'parallel':
        t[:3,:3] = [[0,0,1],[0,1,0],[-1,0,0]]
    else:
        t[2,3] = 10.
    with pytest.raises(APIError, match='INVALID_INPUT'):
        localize_from_bbox([300.5,220.5,340.5,260.5], 'mug', k, t, 640,480)
