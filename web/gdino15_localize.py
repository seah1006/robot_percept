"""Grounding DINO 1.5 bbox-only W2 localization. No model or GT imports."""
import json
import time
from pathlib import Path
import numpy as np
from perception.interfaces import CameraModel, Detection, FrameMeta
from perception.localize import Localizer
from perception.gdino15_api import APIError
from sim.scene_builder import TABLE_TOP

CONFIG = Path(__file__).resolve().parents[1] / 'config'

def localize_from_bbox(bbox, label, K, T_world_cam, width, height):
    """Original unmirrored pixel-edge bbox to W2 table-contact xyz, NOT body pose.

    Intersect center ray with table + height/2, then subtract height/2.
    """
    objects = json.loads((CONFIG / 'objects.yaml').read_text())['objects']
    vocab = json.loads((CONFIG / 'vocab_ko_en.yaml').read_text())
    if not isinstance(label, str) or not label.strip():
        raise APIError('INVALID_LABEL', 400)
    key = label.strip().lower().rstrip('.').strip()
    labels = {name.lower(): name for name in objects}
    labels.update({alias.lower(): name for alias, name in vocab['aliases'].items()})
    labels.update({phrase.lower(): name for name, phrase in vocab['phrases'].items()})
    canonical = labels.get(key)
    if canonical not in objects or 'height_m' not in objects[canonical]:
        raise APIError('UNKNOWN_HEIGHT_PRIOR', 422)
    prior = objects[canonical]['height_m']
    if type(prior) not in (int, float) or not np.isfinite(prior) or prior <= 0:
        raise APIError('UNKNOWN_HEIGHT_PRIOR', 422)
    try:
        k, t = np.asarray(K, dtype=float), np.asarray(T_world_cam, dtype=float)
        if (k.shape != (3, 3) or t.shape != (4, 4)
                or not np.isfinite(k).all() or not np.isfinite(t).all()
                or abs(np.linalg.det(k)) < 1e-12
                or not np.allclose(k[2], [0, 0, 1])
                or k[0, 0] <= 0 or k[1, 1] <= 0
                or not np.allclose(t[3], [0, 0, 0, 1])
                or not np.allclose(t[:3, :3].T @ t[:3, :3], np.eye(3), atol=1e-5)
                or not np.isclose(np.linalg.det(t[:3, :3]), 1., atol=1e-5)):
            raise ValueError('camera')
        camera = CameraModel('gdino15-simulation', tuple(map(tuple, k)), (),
                             tuple(map(tuple, t)), (0, 0, 1, -TABLE_TOP),
                             (width, height), (0, 0, width, height), (), 'simulation')
    except (TypeError, ValueError, np.linalg.LinAlgError):
        raise APIError('CALIBRATION_MISMATCH', 409) from None
    try:
        frame = FrameMeta('gdino15-bbox', 0, 'simulation', None,
                          time.monotonic(), False, camera.calibration_id,
                          width, height, False)
        detection = Detection('selected-bbox', 'gdino15', canonical, 1., bbox, frame)
    except (TypeError, ValueError):
        raise APIError('INVALID_BBOX', 400) from None
    result = Localizer(camera, heights={canonical: prior}).localize(detection)
    if result.error:
        raise APIError(result.error, 422)
    return dict(ok=True, xyz=list(result.xyz_m), coordinate_frame='world', unit='m',
                position_reference='table_contact', label=canonical,
                height_m=result.height_m, method='bbox_plane',
                localizer_method=result.method, quality_flags=list(result.quality_flags),
                source='시뮬인식', source_badge='[시뮬인식]', sam_used=False,
                message='SAM 미사용', gt_assist=False, yaw_rad=None)


def estimate_pick_pose(bbox, label, K, T_world_cam, width, height, object_names):
    """B-2 upright/yaw-zero estimate. object_names must contain keys ONLY, no GT."""
    out = localize_from_bbox(bbox, label, K, T_world_cam, width, height)
    canonical = out['label']
    # Instance suffixes are ambiguous, not a license to choose by GT distance.
    candidates = [n for n in object_names if n == canonical or
                  n.startswith(canonical + '_') or n.startswith(canonical + '-')]
    if len(candidates) > 1:
        raise APIError('AMBIGUOUS', 422)
    if candidates != [canonical]:
        raise APIError('TARGET_NOT_FOUND', 422)
    objects = json.loads((CONFIG / 'objects.yaml').read_text())['objects']
    bounds = np.asarray(objects[canonical]['bounds_m'], dtype=float)
    center = bounds.mean(axis=0)
    origin = np.asarray(out['xyz']) - [center[0], center[1], bounds[0, 2]]
    world = np.eye(4); world[:3, 3] = origin
    cam = np.linalg.inv(np.asarray(T_world_cam, dtype=float)) @ world
    return dict(target=canonical, T_cam_obj=cam.tolist(), T_world_obj_est=world.tolist(),
                method='bbox_plane', sam_used=False, gt_assist=False,
                source_badge='[시뮬인식]', source='시뮬인식', yaw_rad=0.,
                yaw_observed=False, assumption='yaw 미관측, upright 가정',
                message='[시뮬인식] SAM 미사용 · yaw 미관측, upright 가정')
