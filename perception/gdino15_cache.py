"""Bounded process-local DDS cache. Never writes images to disk."""
import copy
import threading
import time
import cv2
import numpy as np


class DetectionCache:
    def __init__(self, *, clock=None, wall_clock=None, threshold=2., simulation_ttl=300., webcam_ttl=20., max_entries=16):
        self.clock = clock or time.monotonic
        self.wall_clock = wall_clock or time.time
        self.threshold = threshold
        self.ttls = dict(simulation=simulation_ttl, webcam=webcam_ttl)
        self.max_entries = max_entries
        self.entries = []
        self.lock = threading.RLock()

    @staticmethod
    def phrases(prompt):
        return frozenset(' '.join(p.lower().split()) for p in prompt.split('.') if p.strip())

    @staticmethod
    def thumbnail(rgb):
        return cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (64, 48), interpolation=cv2.INTER_AREA).astype(np.float32)

    def get(self, rgb, prompt, model, source, *, force=False):
        if force:
            return None
        now = self.clock()
        phrases = self.phrases(prompt)
        thumb = self.thumbnail(rgb)
        with self.lock:
            self.entries[:] = [e for e in self.entries if 0 <= now-e['at'] <= self.ttls[e['source']]]
            for e in reversed(self.entries):
                if e['model'] != model or e['source'] != source or e['shape'] != rgb.shape or not phrases <= e['phrases']:
                    continue
                if float(np.mean(np.abs(thumb-e['thumb']))) > self.threshold:
                    continue
                result = copy.deepcopy(e['result'])
                if phrases != e['phrases']:
                    result['objects'] = [o for o in result['objects'] if ' '.join(o['label'].lower().split()).strip(' .') in phrases]
                result.update(cache_hit=True, cached_from=e['wall'], cache_badge='캐시 재사용(0원)')
                return result
        return None

    def put(self, rgb, prompt, model, source, result):
        if result.get('ok') is not True:
            return
        entry = dict(at=self.clock(), wall=self.wall_clock(), phrases=self.phrases(prompt), model=model, source=source, shape=rgb.shape, thumb=self.thumbnail(rgb), result=copy.deepcopy(result))
        with self.lock:
            self.entries.append(entry)
            self.entries[:] = self.entries[-self.max_entries:]
