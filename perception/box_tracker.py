"""CPU-only box tracking. No detectors, model files, or automatic redetection."""
import time
import cv2
import numpy as np


class BoxTracker:
    """Sparse LK (default) or MIL. lost is sticky until explicit init().

    bbox uses pixel xyxy coordinates; confidence combines feature survival and motion quality, not a
    detector probability. MIL only exposes a binary success/confidence value.
    Age limits count from init, not from the last successful update.
    """
    def __init__(self, frame_bgr=None, bbox_xyxy=None, label=None, *, method='lk',
                 max_age_frames=120, max_age_seconds=5., min_confidence=.35,
                 max_points=100, min_points=4, fb_threshold=1.5):
        if method not in ('lk', 'mil'):
            raise ValueError('method must be lk or mil')
        for limit in (max_age_frames, max_age_seconds):
            if limit is not None and (not np.isfinite(limit) or limit < 0):
                raise ValueError('age limits must be finite nonnegative or None')
        if not 0 <= min_confidence <= 1 or not 2 <= min_points <= max_points or not np.isfinite(fb_threshold) or fb_threshold <= 0:
            raise ValueError('invalid feature/confidence parameters')
        self.method = method
        self.max_age_frames, self.max_age_seconds = max_age_frames, max_age_seconds
        self.min_confidence, self.max_points = min_confidence, int(max_points)
        self.min_points, self.fb_threshold = int(min_points), fb_threshold
        self._initialized = False
        if frame_bgr is not None:
            self.init(frame_bgr, bbox_xyxy, label)
        elif bbox_xyxy is not None:
            raise ValueError('bbox requires frame')

    @staticmethod
    def _gray(frame):
        if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3 or min(frame.shape[:2]) < 2:
            raise ValueError('frame must be uint8 HxWx3 BGR')
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    def _features(self, gray):
        h, w = gray.shape
        a, b = np.clip(np.floor(self._bbox[:2]), [0, 0], [w, h]).astype(int)
        c, d = np.clip(np.ceil(self._bbox[2:]), [0, 0], [w, h]).astype(int)
        mask = np.zeros_like(gray)
        mask[b:d, a:c] = 255
        return cv2.goodFeaturesToTrack(gray, self.max_points, .01, 4, mask=mask, blockSize=5)

    def _patch(self, gray, box):
        h, w = gray.shape
        a, b = np.maximum(0, np.floor(box[:2])).astype(int)
        c, d = np.minimum([w, h], np.ceil(box[2:])).astype(int)
        if c-a < 2 or d-b < 2:
            return None
        return gray[b:d, a:c]

    def _appearance_matches(self, gray, box):
        patch = self._patch(gray, box)
        if patch is None:
            return False
        small = cv2.resize(patch, (64, 64), interpolation=cv2.INTER_AREA)
        target = self._template_small[12:52, 12:52]
        for angle in (0, -5, 5, -10, 10, -15, 15, -20, 20, -25, 25, -30, 30):
            candidate = small if angle == 0 else cv2.warpAffine(
                small, cv2.getRotationMatrix2D((31.5, 31.5), angle, 1.), (64, 64))
            score = cv2.matchTemplate(candidate[12:52, 12:52], target,
                                      cv2.TM_CCOEFF_NORMED)[0, 0]
            if np.isfinite(score) and score >= .30:
                return True
        return False

    def _recover_template(self, gray, box):
        # Bounded local CPU search, never a detector/model call.
        h, w = gray.shape
        bw, bh = np.maximum(2, np.round(box[2:]-box[:2])).astype(int)
        if bw > w or bh > h:
            return False
        margin = max(12, int(max(bw, bh)*.55))
        a, b = np.maximum(0, np.floor(box[:2])-margin).astype(int)
        c, d = np.minimum([w, h], np.ceil(box[2:])+margin).astype(int)
        if c-a < bw or d-b < bh:
            return False
        template = cv2.resize(self._template, (bw, bh))
        response = cv2.matchTemplate(gray[b:d, a:c], template, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(response)
        if score < .65:
            return False
        x, y = a+loc[0], b+loc[1]
        self._bbox = np.array([x, y, x+bw, y+bh], dtype=float)
        fresh = self._features(gray)
        if fresh is None or len(fresh) < self.min_points:
            return False
        self._points, self.confidence = fresh, float(score)
        return True

    def init(self, frame_bgr, bbox_xyxy, label=None):
        gray = self._gray(frame_bgr)
        try:
            box = np.asarray(bbox_xyxy, dtype=float)
        except (ValueError, TypeError) as exc:
            raise ValueError('bbox must be finite xyxy') from exc
        h, w = gray.shape
        if box.shape != (4,) or not np.isfinite(box).all():
            raise ValueError('bbox must be four finite xyxy coordinates')
        x, y, x2, y2 = box
        if x < 0 or y < 0 or x2 > w or y2 > h or x2-x < 2 or y2-y < 2:
            raise ValueError('bbox must be ordered, nonempty and inside frame')
        self._initialized = False
        self._bbox, self.label = box.copy(), label
        self._template = self._patch(gray, box).copy()
        self._template_small = cv2.resize(self._template, (64, 64), interpolation=cv2.INTER_AREA)
        self._shape, self._prev = gray.shape, gray
        self.age_frames, self._started = 0, time.monotonic()
        self.lost, self.confidence = False, 1.
        if self.method == 'mil':
            factory = getattr(cv2, 'TrackerMIL_create', None)
            if factory is None:
                raise RuntimeError('OpenCV MIL unavailable')
            self._mil = factory()
            a, b = np.floor(box[:2]).astype(int)
            c, d = np.ceil(box[2:]).astype(int)
            if self._mil.init(frame_bgr, (int(a), int(b), int(c-a), int(d-b))) is False:
                raise RuntimeError('MIL init failed')
        else:
            self._points = self._features(gray)
            if self._points is None or len(self._points) < self.min_points:
                self.lost, self.confidence = True, 0.
        self._initialized = True
        return self._result()

    def _result(self):
        elapsed = max(0., time.monotonic()-self._started)
        due = ((self.max_age_frames is not None and self.age_frames >= self.max_age_frames)
               or (self.max_age_seconds is not None and elapsed >= self.max_age_seconds))
        return dict(bbox=self._bbox.tolist(), label=self.label, score=float(self.confidence),
                    confidence=float(self.confidence), lost=bool(self.lost),
                    age_frames=self.age_frames, age_seconds=elapsed, method=self.method,
                    needs_redetect=bool(self.lost or due))

    def update(self, frame_bgr):
        if not self._initialized:
            raise RuntimeError('call init before update')
        gray = self._gray(frame_bgr)
        if gray.shape != self._shape:
            raise ValueError('frame dimensions changed; reinitialize')
        self.age_frames += 1
        if not self.lost:
            if self.method == 'mil':
                ok, box = self._mil.update(frame_bgr)
                self.confidence, self.lost = float(bool(ok)), not ok
                if ok:
                    x, y, w, h = box
                    self._bbox = np.array([x, y, x+w, y+h], dtype=float)
            else:
                self._update_lk(gray)
            h, w = self._shape
            a, b, c, d = self._bbox
            visible = max(0., min(w,c)-max(0.,a))*max(0.,min(h,d)-max(0.,b))
            if visible / max(1., (c-a)*(d-b)) < .60:
                self.lost, self.confidence = True, 0.
        self._prev = gray
        return self._result()

    def _update_lk(self, gray):
        old = self._points
        previous_box = self._bbox.copy()
        fb_errors = np.full(len(old), np.inf)
        opts = dict(winSize=(21,21), maxLevel=3,
                    criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,30,.01))
        new, status, err = cv2.calcOpticalFlowPyrLK(self._prev, gray, old, None, **opts)
        if new is None or status is None:
            self.lost, self.confidence = True, 0.
            return
        xy = new.reshape(-1,2)
        candidates = status.ravel().astype(bool) & np.isfinite(xy).all(axis=1)
        if err is not None:
            candidates &= err.ravel() < 40.
        ids = np.flatnonzero(candidates)
        valid = np.zeros(len(old), dtype=bool)
        if len(ids):
            back, bs, _ = cv2.calcOpticalFlowPyrLK(gray, self._prev, new[ids], None, **opts)
            if back is not None and bs is not None:
                fb = np.linalg.norm(back.reshape(-1,2)-old[ids].reshape(-1,2), axis=1)
                fb_errors[ids] = fb
                valid[ids] = bs.ravel().astype(bool) & np.isfinite(fb) & (fb <= self.fb_threshold)
        h, w = self._shape
        valid &= (xy[:,0]>=0) & (xy[:,0]<w) & (xy[:,1]>=0) & (xy[:,1]<h)
        p, q = old.reshape(-1,2)[valid], xy[valid]
        if len(p):
            delta = q-p
            residual = np.linalg.norm(delta-np.median(delta,axis=0),axis=1)
            keep = residual <= max(3.,float(np.median(residual))*3.)
            p, q = p[keep], q[keep]
        median_fb = float(np.median(fb_errors[valid])) if valid.any() else np.inf
        dispersion = float(np.median(residual)) if len(p) else np.inf
        quality = max(0., 1.-median_fb/self.fb_threshold) / (1.+dispersion/8.)
        self.confidence = float(len(p)/len(old)*quality)
        if len(p) < self.min_points or self.confidence < self.min_confidence:
            if not self._recover_template(gray, previous_box):
                self.lost, self.confidence = True, 0.
            return
        # Median pairwise-distance ratios estimate isotropic scale robustly.
        i,j = np.triu_indices(len(p),1)
        d0 = np.linalg.norm(p[i]-p[j],axis=1)
        d1 = np.linalg.norm(q[i]-q[j],axis=1)
        use = d0 > 5.
        scale = float(np.clip(np.median(d1[use]/d0[use]),.8,1.25)) if use.any() else 1.
        shift = np.median(q-scale*p,axis=0)
        proposed = self._bbox*scale+np.tile(shift,2)
        displacement = np.linalg.norm((proposed[:2]+proposed[2:]-previous_box[:2]-previous_box[2:])/2.)
        suspicious = (len(q) < self.max_points*.6 or median_fb > .5
                      or dispersion > 2. or displacement > .10*min(previous_box[2:]-previous_box[:2]))
        if suspicious and not self._appearance_matches(gray, proposed):
            if not self._recover_template(gray, previous_box):
                self.lost, self.confidence = True, 0.
            return
        self._bbox = proposed
        self._points = q.astype(np.float32).reshape(-1,1,2)
        if len(q) < self.max_points*.6:
            if not self._appearance_matches(gray, self._bbox):
                self.lost, self.confidence = True, 0.
                return
            fresh = self._features(gray)
            if fresh is not None and len(fresh) >= self.min_points:
                self._points = fresh


class MultiBoxTracker:
    """Independent tracks; no detector, association or re-ID.

    init accepts [{'bbox': xyxy, 'label': str, 'id': optional_hashable}].
    update returns a list of track results including id.
    """
    def __init__(self, **tracker_options):
        self.options, self.trackers, self._next_id = tracker_options, {}, 0

    def add(self, frame_bgr, bbox_xyxy, label=None, track_id=None):
        if track_id is None:
            while self._next_id in self.trackers:
                self._next_id += 1
            track_id = self._next_id
            self._next_id += 1
        if track_id in self.trackers:
            raise ValueError('duplicate track id')
        self.trackers[track_id] = BoxTracker(frame_bgr,bbox_xyxy,label,**self.options)
        return track_id

    def init(self, frame_bgr, detections):
        new = MultiBoxTracker(**self.options)
        for det in detections:
            new.add(frame_bgr,det['bbox'],det.get('label'),det.get('id'))
        self.trackers, self._next_id = new.trackers, new._next_id
        return self

    def update(self, frame_bgr):
        return [dict(t.update(frame_bgr),id=key) for key,t in self.trackers.items()]

    @property
    def needs_redetect(self):
        return any(t._result()['needs_redetect'] for t in self.trackers.values())

    def remove(self, track_id):
        del self.trackers[track_id]

    def clear(self):
        self.trackers.clear()
