"""Separate hybrid and local-only memory services. No camera ownership."""
import base64
import threading
import time
import uuid
import cv2
import numpy as np
from flask import Blueprint, jsonify, request
from perception.interfaces import Frame, FrameMeta
from perception.gdino15_api import APIError, normalize_prompt
from perception.object_memory import ObjectMemory, MemoryScanner

TINY = 'IDEA-Research/grounding-dino-tiny'

class LocalTiny:
    model_name = TINY
    is_cloud = False
    def __init__(self):
        self.lock = threading.Lock()
        self.detector = None
        self.state = 'not_loaded'
        self.error = None
    def detect(self, frame, queries):
        with self.lock:
            try:
                self.state = 'loading' if self.detector is None else 'detecting'
                import torch
                if not torch.cuda.is_available():
                    raise RuntimeError('LOCAL_GPU_REQUIRED')
                if self.detector is None:
                    from perception.grounding import Detector
                    self.detector = Detector()
                result = self.detector.detect(frame, queries)
                self.state = 'ready'
                self.error = None
                return result
            except Exception as exc:
                self.state = 'failed'
                self.error = 'LOCAL_GPU_REQUIRED' if str(exc) == 'LOCAL_GPU_REQUIRED' else 'LOCAL_LOAD_OR_DETECT_FAILED'
                raise RuntimeError(self.error) from None


def create_blueprint(runtime, preview_provider=None, *, hybrid=None, local=None, memory=None, usage=None):
    bp = Blueprint('services', __name__)
    memory = memory if memory is not None else ObjectMemory(thumbnails=False)
    local = local if local is not None else LocalTiny()
    detector = hybrid
    detection_lock = threading.Lock()
    scan_lock = threading.Lock()
    scanner = None
    last_scan = None

    def frame_for(source):
        nonlocal last_scan
        if source not in ('simulation', 'webcam'):
            raise ValueError('INVALID_SOURCE')
        if source == 'webcam':
            pre = preview_provider() if preview_provider else None
            if not pre or not pre.get('jpeg') or not 0 <= time.monotonic()-pre.get('at', 0) <= 3:
                raise ValueError('NO_FRESH_WEBCAM_PREVIEW')
            bgr = cv2.imdecode(np.frombuffer(pre['jpeg'], np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                raise ValueError('INVALID_IMAGE')
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        else:
            if not runtime.status.get('ready'):
                raise ValueError('SIM_NOT_READY')
            rgb = runtime.frame(rgb_only=True)
        h, w = rgb.shape[:2]
        if max(h, w) > 1536:
            raise ValueError('IMAGE_TOO_LARGE')
        now = time.time()
        return Frame(FrameMeta(uuid.uuid4().hex, 0, source, now, now, False, None, w, h, False), rgb.tobytes())

    @bp.get('/services/status')
    def status():
        return jsonify(ok=True, local_state=getattr(local, 'state', 'ready'), local_error=getattr(local, 'error', None), scanner=scanner.status() if scanner else dict(running=False, records=0, cloud_calls=0), last_scan_at=last_scan)

    @bp.post('/services/hybrid/detect')
    def detect():
        nonlocal detector
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or set(data)-{'prompt','source','force'}:
            return jsonify(ok=False, error='INVALID_INPUT'), 400
        if type(data.get('force', False)) is not bool:
            return jsonify(ok=False, error='INVALID_INPUT'), 400
        source = data.get('source', 'simulation')
        if source not in ('simulation', 'webcam'):
            return jsonify(ok=False, error='INVALID_SOURCE'), 400
        if not detection_lock.acquire(False):
            return jsonify(ok=False, error='DETECTION_BUSY'), 409
        try:
            prompt = normalize_prompt(data.get('prompt'), source=source)
            frame = frame_for(source)
            if detector is None:
                from perception.hybrid_detector import HybridDetector
                detector = HybridDetector(local=local, usage=usage, allow_cloud=True)
            result = detector.detect(frame, prompt, source=source, **({'force': True} if data.get('force') else {}))
            for obj in result['objects']:
                obj['decision_badge'] = '결정: 클라우드 GroundingDino-1.5-Pro' if obj.get('decided_by', result['decided_by']) == 'cloud' else '결정: 로컬 grounding-dino-tiny'
            result['memory_recorded'] = True
            try:
                memory.record(result['objects'], source, (frame.meta.height, frame.meta.width), result['model'])
            except Exception:
                result['memory_recorded'] = False
            rgb = np.frombuffer(frame.rgb, np.uint8).reshape(frame.meta.height, frame.meta.width, 3)
            ok, jpeg = cv2.imencode('.jpg', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            if not ok:
                raise ValueError('IMAGE_ENCODING_FAILED')
            result.update(width=frame.meta.width, height=frame.meta.height, image='data:image/jpeg;base64,'+base64.b64encode(jpeg).decode('ascii'))
            return jsonify(result)
        except APIError as exc:
            return jsonify(ok=False, error=exc.code, unsupported_words=exc.unsupported_words), exc.status
        except ValueError as exc:
            return jsonify(ok=False, error=str(exc) if str(exc) in ('NO_FRESH_WEBCAM_PREVIEW','SIM_NOT_READY','IMAGE_TOO_LARGE','INVALID_IMAGE') else 'INVALID_INPUT'), 409
        except Exception:
            return jsonify(ok=False, error=getattr(local, 'error', None) or 'HYBRID_DETECTION_FAILED'), 503
        finally:
            detection_lock.release()

    @bp.post('/services/memory/query')
    def query():
        data = request.get_json(silent=True) or {}
        try:
            return jsonify(ok=True, **memory.last_seen(data.get('query', ''), source=data.get('source')))
        except (ValueError, APIError):
            return jsonify(ok=False, error='INVALID_QUERY'), 400

    @bp.post('/services/memory/forget')
    def forget():
        data = request.get_json(silent=True) or {}
        try:
            return jsonify(ok=True, deleted=memory.forget(data.get('label', 'all')))
        except (ValueError, APIError):
            return jsonify(ok=False, error='INVALID_LABEL'), 400

    @bp.post('/services/memory/start')
    def start():
        nonlocal scanner, last_scan
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(ok=False, error='INVALID_INPUT'), 400
        with scan_lock:
            if scanner and scanner.status()['running']:
                return jsonify(ok=False, error='SCANNER_RUNNING'), 409
            try:
                source = data.get('source', 'simulation')
                words = data.get('watchlist', '')
                if not isinstance(words, str) or len(words) > 1000:
                    raise ValueError()
                interval = float(data.get('interval_s', 10))
                if not 1 <= interval <= 86400:
                    raise ValueError()
                def provider():
                    nonlocal last_scan
                    frame = frame_for(source)
                    last_scan = time.time()
                    return frame
                scanner = MemoryScanner(detector=local, frame_provider=provider, watchlist=[w.strip() for w in words.split(',') if w.strip()], interval_s=interval, memory=memory, source=source, model=TINY, allow_cloud=False)
                return jsonify(ok=True, **scanner.start())
            except (ValueError, TypeError, APIError):
                return jsonify(ok=False, error='INVALID_SCANNER_INPUT'), 400

    @bp.post('/services/memory/stop')
    def stop():
        with scan_lock:
            try:
                return jsonify(ok=True, **(scanner.stop() if scanner else dict(running=False, cloud_calls=0)))
            except TimeoutError:
                return jsonify(ok=False, error='SCANNER_STOP_PENDING'), 409
    bp.object_memory = memory
    return bp
