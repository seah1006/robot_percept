"""RGB-only cell perception injection. No simulator identity/pose capability."""
import json
import time
import uuid
from pathlib import Path
import numpy as np
from perception.interfaces import Frame, FrameMeta
from perception.grounding import Detector
from perception.localize import Localizer
ROOT = Path(__file__).resolve().parents[1]

class CellAdapter:
    badge = '[시뮬인식]'
    gt_assist = False
    def __init__(self, capture, camera, detector=None):
        self.capture = capture
        self.camera = camera
        self.detector = detector if detector is not None else Detector(max_area_ratio=.04)
        self.localizer = Localizer(camera)
        self.vocab = json.loads((ROOT/'config/vocab_ko_en.yaml').read_text())
        self.objects = json.loads((ROOT/'config/objects.yaml').read_text())['objects']
        self.last = {}
    def parse(self, text):
        # Longest exact dictionary alias, removing destination before parsing.
        zone = 'left_box' if '왼쪽' in text else 'right_box' if '오른쪽' in text else None
        if zone is None: raise ValueError('INVALID_INPUT:destination')
        target = text.split('왼쪽')[0].split('오른쪽')[0].strip()
        matches = [(a,c) for a,c in self.vocab['aliases'].items() if a in target]
        if not matches: raise ValueError('NO_DETECTION:unmapped_instruction')
        alias, cls = max(matches, key=lambda x:len(x[0]))
        # Nested aliases such as 작은 박스/박스 are one phrase, not ambiguity.
        if any(a not in alias and c != cls for a,c in matches): raise ValueError('AMBIGUOUS')
        return cls, zone
    def __call__(self, task):
        self.last = {'started':time.monotonic()}
        cls, zone = self.parse(task.get('instruction',task.get('target','')))
        rgb = self.capture()
        if isinstance(rgb,dict): rgb = rgb['rgb']
        h,w = rgb.shape[:2]
        frame = Frame(FrameMeta(uuid.uuid4().hex,0,'sim_perception',None,time.time(),False,self.camera.calibration_id,w,h,False),rgb.tobytes())
        queries = [{'query_id':c,'canonical_class':c,'phrase':p} for c,p in self.vocab['phrases'].items()]
        ds = self.detector.detect(frame,queries,box_threshold=.35,text_threshold=.25,mapping='span_min')
        choices = [d for d in ds if d.canonical_class == cls]
        self.last.update(frame=frame, detections=ds, canonical_class=cls)
        if not choices: raise ValueError('NO_DETECTION')
        detection = max(choices,key=lambda d:d.score)
        loc = self.localizer.localize(detection)
        if loc.error: raise ValueError(loc.error)
        # Mesh origin offset is a fixed catalog prior, not an observed GT pose.
        bounds = np.asarray(self.objects[cls]['bounds_m'])
        T = np.eye(4)
        T[:3,3] = np.asarray(loc.xyz_m)-np.r_[bounds[:,:2].mean(0),bounds[0,2]]
        self.last.update(selected=time.monotonic(), detection=detection, localization=loc)
        return {'canonical_class':cls,'T_world_obj':T.tolist(),'bounds':bounds.tolist(),'destination':zone,'localization':loc.to_dict(),'gt_assist':False}
