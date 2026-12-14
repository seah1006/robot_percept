"""Separate hybrid mode. Never relabel Tiny output as Grounding DINO 1.5.

Defaults are UNTUNED (미튜닝), not selected against evaluation data.
Frames use perception.interfaces.Frame; only cloud fallback encodes a JPEG.
"""
from __future__ import annotations

from io import BytesIO
import numpy as np
from perception.gdino15_cache import DetectionCache
import math
import time

from perception.grounding import Detector, MODEL_ID, REVISION
from perception.gdino15_api import GroundingDino15, availability, normalize_prompt, resolve_model
from perception.dds_usage import DDSUsage, DailyCapExceeded


class HybridDetector:
    # Below this IoU, high-score same-label boxes represent separate instances.
    INSTANCE_IOU_THRESHOLD = .3

    def __init__(self, local=None, cloud=None, usage=None, *, accept_threshold=.7,
                 margin=.15, allow_cloud=False, model='pro', require_gpu=True):
        for value in (accept_threshold, margin):
            if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError('threshold/margin')
        self.local = local if local is not None else Detector()
        self.cloud = cloud if cloud is not None else GroundingDino15()
        self.usage = usage if usage is not None else DDSUsage()
        self.accept_threshold, self.margin = accept_threshold, margin
        self.allow_cloud, self.model = allow_cloud, model
        self.require_gpu = require_gpu
        self.cache = DetectionCache()
        self._real_local = local is None
        resolve_model(model)

    @staticmethod
    def _jpeg(frame):
        from PIL import Image
        stream = BytesIO()
        Image.frombytes('RGB', (frame.meta.width, frame.meta.height), frame.rgb).save(stream, format='JPEG')
        return stream.getvalue()

    def detect(self, frame, prompt, source='simulation', *, force=False):
        start = time.perf_counter()
        normalized = normalize_prompt(prompt, source=source)
        phrases = [p.strip() for p in normalized.split(' .') if p.strip()]
        queries = [dict(query_id=str(i), canonical_class=p, phrase=p) for i, p in enumerate(phrases)]
        if self._real_local and self.require_gpu:
            import torch
            if not torch.cuda.is_available():
                raise RuntimeError('LOCAL_GPU_REQUIRED')
        local_start = time.perf_counter()
        detections = self.local.detect(frame, queries)
        local_ms = (time.perf_counter() - local_start) * 1000
        scores = sorted((float(d.score) for d in detections), reverse=True)
        ranked = sorted(detections, key=lambda d: float(d.score), reverse=True)
        # Ignore separate, high-confidence instances of the winning class.
        # Overlapping duplicates remain conservative: they are not evidence of
        # separate instances. Always compare against every competing label.
        competitors = []
        if ranked:
            top = ranked[0]
            for other in ranked[1:]:
                a, b = top.box_xyxy, other.box_xyxy
                intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
                union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])-intersection
                iou = intersection / union if union > 0 else 1.
                if (str(top.canonical_class).strip().lower() == str(other.canonical_class).strip().lower()
                        and float(other.score) >= self.accept_threshold and iou < self.INSTANCE_IOU_THRESHOLD):
                    continue
                competitors.append(float(other.score))
        confident = bool(scores) and scores[0] >= self.accept_threshold and scores[0] - max(competitors, default=0.) >= self.margin
        objects = [dict(bbox=list(d.box_xyxy), label=d.canonical_class, score=d.score,
                        model=MODEL_ID, decided_by='local') for d in detections]
        result = dict(ok=True, mode='hybrid', objects=objects, decided_by='local',
                      model=MODEL_ID, local_model=MODEL_ID, local_revision=REVISION,
                      local_scores=scores, cloud_called=False, cache_hit=False, cached_from=None, cache_badge='', prompt=normalized,
                      source=source, sam_used=False, policy_status='미튜닝',
                      accept_threshold=self.accept_threshold, margin=self.margin)
        encode_ms = cloud_ms = 0.
        reason = 'LOCAL_ACCEPTED' if confident else 'LOCAL_UNCERTAIN'
        if not confident:
            state = availability(source, self.model) if self.allow_cloud else {'ready': False, 'error': 'CLOUD_DISABLED'}
            reason = state.get('error') or reason
            if state['ready']:
                actual_model = resolve_model(self.model)
                encode_start = time.perf_counter()
                jpeg = self._jpeg(frame)
                encode_ms = (time.perf_counter()-encode_start)*1000
                def call():
                    result['cloud_called'] = True
                    return self.cloud.detect(jpeg, normalized, source=source, model=self.model)
                cloud_start = time.perf_counter()
                try:
                    rgb = np.frombuffer(frame.rgb, np.uint8).reshape(frame.meta.height, frame.meta.width, 3)
                    cloud_result = self.cache.get(rgb, normalized, actual_model, source, force=force)
                    if cloud_result is None:
                        cloud_result = self.usage.execute(actual_model, call)
                        self.cache.put(rgb, normalized, actual_model, source, cloud_result)
                    result.update(cache_hit=cloud_result.get('cache_hit', False), cached_from=cloud_result.get('cached_from'), cache_badge=cloud_result.get('cache_badge', ''))
                    if cloud_result.get('ok') is not True:
                        raise RuntimeError('CLOUD_FAILED')
                    result.update(objects=[dict(obj, model=actual_model, decided_by='cloud') for obj in cloud_result['objects']],
                                  model=actual_model, decided_by='cloud')
                    reason = 'CLOUD_FALLBACK'
                except DailyCapExceeded:
                    reason = 'DAILY_CAP_EXCEEDED'
                except Exception:
                    # Never expose arbitrary exception messages (could contain tokens).
                    reason = 'CLOUD_FAILED' if result['cloud_called'] else 'USAGE_UNAVAILABLE'
                cloud_ms = (time.perf_counter()-cloud_start)*1000
        result.update(reason=reason, local_accepted=confident,
                      latency_ms=dict(local=round(local_ms, 3), encoding=round(encode_ms, 3),
                                      cloud=round(cloud_ms, 3), total=round((time.perf_counter()-start)*1000, 3)))
        return result
