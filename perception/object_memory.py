"""Private, local-first object sightings. No camera, web, or DDS access here.

ObjectMemory.record accepts Detection DTOs, dicts, or an API result's objects.
frame_shape is (height, width[, channels]); timestamps are Unix seconds.
Scanner detector contract: detect(frame, queries) -> detections or
{'objects': [...], 'model': actual_model}. Queries use the local Detector schema.
Injected detectors are trusted code: declare is_cloud=True for any network-backed
adapter. Cloud adapters additionally require allow_cloud and max_calls_per_hour.
No cloud client is constructed by this module.
"""
from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from datetime import datetime
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import threading
import time
import uuid

from perception.gdino15_api import normalize_prompt, APIError
from perception.state_paths import guard_test_path

_REPO = Path(__file__).resolve().parents[1]
_STATE = Path.home() / '.local/state/robot_percept'
_SOURCES = ('simulation', 'webcam')


def _outside_repo(value):
    value = Path(value).expanduser().resolve()
    if value == _REPO or _REPO in value.parents:
        raise ValueError('memory data must be outside the repository')
    return value


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('finite number required')
    return float(value)


def _label(text, source):
    phrase = normalize_prompt(text, source).strip(' .').lower()
    if ' . ' in phrase:
        raise ValueError('one object label required')
    return phrase


def _query_text(text):
    if not isinstance(text, str) or len(text) > 1000:
        raise ValueError('invalid query')
    text = text.strip().lower().rstrip("?! .")
    text = re.sub(r"^where\s+(?:is|are)\s+", '', text)
    text = re.sub(r"^(?:(?:my|our|the)\s+|(?:내|제|우리|나의|저의)\s*)+", '', text)
    text = re.sub(r"\s*(?:어디\s*(?:있어|있나요|있니|있습니까|있어요)?|어딨어)[?! .]*$", '', text).strip()
    if not text:
        raise ValueError('empty query')
    return text


# Memory-only semantic equivalence, not a change to detection/pick vocabulary.
# The general dictionary already maps 머그컵 to mug; group cup/mug on lookup.
def _memory_label(label):
    return re.sub(r"(?:^|(?<= ))(?:coffee mug|mug cup|mug)$", "cup", label)


def _query_label(text):
    return _memory_label(_label(_query_text(text), 'webcam'))


def _head_label(label):
    # Strip color modifiers only, retaining compound nouns (cell phone, etc.).
    colors = {'red', 'blue', 'yellow', 'green', 'pink', 'purple', 'orange',
              'black', 'white', 'gray', 'grey', 'brown', 'cyan', 'transparent'}
    return _memory_label(' '.join(w for w in label.split() if w not in colors))


def _iou(a, b):
    area = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])-area
    return area / union if union else 0


def region_description(box, width, height):
    """3x3 screen region, based on box center, not a guessed physical surface."""
    col = min(2, int((box[0]+box[2])/2 / width * 3))
    row = min(2, int((box[1]+box[3])/2 / height * 3))
    return (('왼쪽 위', '가운데 위', '오른쪽 위'),
            ('왼쪽 가운데', '가운데', '오른쪽 가운데'),
            ('왼쪽 아래', '가운데 아래', '오른쪽 아래'))[row][col]


def relative_time(ts, now=None):
    age = max(0, int((time.time() if now is None else now)-ts))
    if age < 60:
        return '방금 전' if age < 5 else f'{age}초 전'
    if age < 3600:
        return f'{age//60}분 전'
    if age < 86400:
        return f'{age//3600}시간 전'
    return f'{age//86400}일 전'


class ObjectMemory:
    def __init__(self, db_path=None, *, history_limit=10, thumbnails=None,
                 thumbs_dir=None, thumb_retention_s=None):
        state = Path.home() / '.local/state/robot_percept'
        self.db_path = guard_test_path(_outside_repo(db_path or os.getenv('RP_OBJECT_MEMORY_DB') or state/'object_memory.sqlite3'))
        self.thumbs_dir = guard_test_path(_outside_repo(thumbs_dir or state/'thumbs'))
        self.thumbnails = os.getenv('RP_OBJECT_MEMORY_THUMBNAILS', '0') == '1' if thumbnails is None else bool(thumbnails)
        self.thumb_retention_s = _number(float(os.getenv('RP_OBJECT_MEMORY_THUMB_RETENTION_S', '86400')) if thumb_retention_s is None else thumb_retention_s)
        if self.thumb_retention_s < 0 or not isinstance(history_limit, int) or history_limit < 1:
            raise ValueError('invalid retention/history limit')
        self.history_limit = history_limit
        self._lock = threading.RLock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Pre-create private before SQLite opens it; never chmod process umask.
        fd = os.open(self.db_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
        with self._connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS sightings (
                id INTEGER PRIMARY KEY, ts REAL NOT NULL, source TEXT NOT NULL
                CHECK(source IN ('simulation','webcam')), label_en TEXT NOT NULL,
                prompt TEXT NOT NULL, bbox_xyxy TEXT NOT NULL, frame_w INTEGER NOT NULL,
                frame_h INTEGER NOT NULL, score REAL NOT NULL, model TEXT NOT NULL,
                world_xyz TEXT, region_desc TEXT NOT NULL, thumb_path TEXT)''')
            db.execute('CREATE INDEX IF NOT EXISTS sightings_label_ts ON sightings(label_en,ts DESC)')
        self._prune_thumbs()

    @contextmanager
    def _connect(self):
        guard_test_path(self.db_path)
        db = sqlite3.connect(str(self.db_path), timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _prune_thumbs(self, now=None):
        cutoff = (time.time() if now is None else now)-self.thumb_retention_s
        with self._lock:
            if self.thumbs_dir.exists():
                for file in self.thumbs_dir.glob('*.jpg'):
                    if file.is_file() and not file.is_symlink() and file.stat().st_mtime < cutoff:
                        file.unlink(missing_ok=True)
            with self._connect() as db:
                for row in db.execute('SELECT id,thumb_path FROM sightings WHERE thumb_path IS NOT NULL').fetchall():
                    if not Path(row['thumb_path']).exists():
                        db.execute('UPDATE sightings SET thumb_path=NULL WHERE id=?', (row['id'],))

    def _thumbnail(self, frame, box):
        if not self.thumbnails or frame is None:
            return None
        from PIL import Image
        if hasattr(frame, 'rgb') and hasattr(frame, 'meta'):
            image = Image.frombytes('RGB', (frame.meta.width, frame.meta.height), frame.rgb)
        elif isinstance(frame, Image.Image):
            image = frame
        else:
            image = Image.fromarray(frame)
        crop = image.crop(tuple(map(int, box))).convert('RGB')
        crop.thumbnail((160, 160))
        self.thumbs_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        dest = self.thumbs_dir / (uuid.uuid4().hex+'.jpg')
        with dest.open('xb') as output:
            os.fchmod(output.fileno(), 0o600)
            crop.save(output, format='JPEG', quality=75)
        return str(dest)

    def record(self, detections, source, frame_shape, model, ts=None, *, frame=None, deduplicate=False):
        """Return inserted/updated IDs. Raw frame is used only for opt-in crops."""
        if source not in _SOURCES:
            raise ValueError('invalid source')
        if not isinstance(model, str) or not model.strip():
            raise ValueError('actual detection model is required')
        height, width = frame_shape[:2]
        if any(isinstance(v, bool) or int(v) != v or v <= 0 for v in (height, width)):
            raise ValueError('invalid frame shape')
        height, width = int(height), int(width)
        ts = time.time() if ts is None else _number(ts)
        if isinstance(detections, dict):
            detections = detections.get('objects', detections.get('detections', []))
        prepared = []
        for det in detections:
            d = det if isinstance(det, dict) else vars(det)
            label = d.get('label_en') or d.get('label') or d.get('canonical_class')
            prompt = d.get('prompt') or label
            label = _label(label, source)
            box = list(map(_number, d.get('bbox_xyxy', d.get('box_xyxy', d.get('bbox', [])))))
            score = _number(d['score'])
            if len(box) != 4 or not (0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height) or not 0 <= score <= 1:
                raise ValueError('invalid bbox/score')
            xyz = d.get('world_xyz') if source == 'simulation' else None
            if xyz is not None:
                xyz = list(map(_number, xyz))
                if len(xyz) != 3:
                    raise ValueError('invalid world_xyz')
            prepared.append((label, prompt, box, score, xyz))
        ids = []
        with self._lock, self._connect() as db:
            for label, prompt, box, score, xyz in prepared:
                thumb = self._thumbnail(frame, box)
                values = (ts, source, label, prompt, json.dumps(box), width, height, score, model,
                          json.dumps(xyz) if xyz is not None else None,
                          region_description(box, width, height), thumb)
                old = None
                if deduplicate:
                    candidates = db.execute('SELECT * FROM sightings WHERE label_en=? AND source=? AND model=? AND ts BETWEEN ? AND ? ORDER BY ts DESC', (label, source, model, ts-30, ts)).fetchall()
                    old = next((r for r in candidates if r['frame_w'] == width and r['frame_h'] == height and _iou(box, json.loads(r['bbox_xyxy'])) >= .8), None)
                if old:
                    db.execute('UPDATE sightings SET ts=?,source=?,label_en=?,prompt=?,bbox_xyxy=?,frame_w=?,frame_h=?,score=?,model=?,world_xyz=?,region_desc=?,thumb_path=? WHERE id=?', values+(old['id'],))
                    self._delete_thumb(old['thumb_path'])
                    ids.append(old['id'])
                else:
                    cursor = db.execute('INSERT INTO sightings(ts,source,label_en,prompt,bbox_xyxy,frame_w,frame_h,score,model,world_xyz,region_desc,thumb_path) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)', values)
                    ids.append(cursor.lastrowid)
        self._prune_thumbs()
        return ids

    @staticmethod
    def _decode(row):
        result = dict(row)
        for key in ('bbox_xyxy', 'world_xyz'):
            result[key] = json.loads(result[key]) if result[key] is not None else None
        return result

    def last_seen(self, query, source=None, *, history_limit=None, now=None):
        if source is not None and source not in _SOURCES:
            raise ValueError('invalid source')
        try:
            label = _query_label(query)
        except (APIError, ValueError, TypeError):
            return {'last_seen': None, 'history': [],
                    'answer': '물건 이름을 이해하지 못했어요. 컵, 머그컵처럼 물건 이름으로 다시 물어봐 주세요.'}
        # General noun queries also match colored simulation instances. An
        # explicit color stays restrictive; preserve each row's source/label.
        generic = _head_label(label) == label
        limit = self.history_limit if history_limit is None else history_limit
        if type(limit) is not int or limit < 1:
            raise ValueError('invalid history limit')
        self._prune_thumbs()
        with self._lock, self._connect() as db:
            # A deterministic SQLite scalar allows head-noun matching before
            # LIMIT without loading the complete history into Python.
            db.create_function('memory_label', 1, _head_label if generic else _memory_label)
            clauses = 'memory_label(label_en)=?'
            args = [label]
            if source:
                clauses += ' AND source=?'
                args.append(source)
            history = [self._decode(r) for r in db.execute(f'SELECT * FROM sightings WHERE {clauses} ORDER BY ts DESC,id DESC LIMIT ?', args+[limit])]
        latest = history[0] if history else None
        if latest:
            stamp = datetime.fromtimestamp(latest['ts']).strftime('%H:%M')
            origin = '웹캠' if latest['source'] == 'webcam' else '시뮬레이션'
            answer = (f"{stamp}({relative_time(latest['ts'], now)})에 {origin} 화면 {latest['region_desc']}에서 "
                      f"마지막으로 봤어요(점수 {latest['score']:.2f}, 모델 {latest['model']}).")
        else:
            answer = '아직 이 물건을 본 기록이 없어요.'
        return {'last_seen': latest, 'history': history, 'answer': answer}

    def _delete_thumb(self, name):
        if name:
            file = Path(name)
            if file.parent.resolve() == self.thumbs_dir and not file.is_symlink():
                file.unlink(missing_ok=True)

    def forget(self, label='all'):
        with self._lock, self._connect() as db:
            if label == 'all':
                rows = db.execute('SELECT id,thumb_path FROM sightings').fetchall()
            else:
                labels = [(s, _label(label, s)) for s in _SOURCES]
                rows = db.execute('SELECT id,thumb_path FROM sightings WHERE (source=? AND label_en=?) OR (source=? AND label_en=?)', (*labels[0], *labels[1])).fetchall()
            for row in rows:
                db.execute('DELETE FROM sightings WHERE id=?', (row['id'],))
                self._delete_thumb(row['thumb_path'])
        return len(rows)

    def prune(self, retention, *, now=None):
        """Delete sightings older than retention seconds, plus expired crops."""
        retention = _number(retention)
        if retention < 0:
            raise ValueError('invalid retention')
        now = time.time() if now is None else _number(now)
        with self._lock, self._connect() as db:
            rows = db.execute('SELECT id,thumb_path FROM sightings WHERE ts<?', (now-retention,)).fetchall()
            for row in rows:
                db.execute('DELETE FROM sightings WHERE id=?', (row['id'],))
                self._delete_thumb(row['thumb_path'])
        self._prune_thumbs(now)
        return len(rows)


class MemoryScanner:
    """Cooperative scanner. stop() raises TimeoutError if detector is stuck.

    frame_provider returns a Frame DTO or an array with .shape. No camera is opened.
    A cloud adapter must expose detect(frame, queries), is_cloud=True, and model.
    Failed cloud attempts count against the rolling hourly cap too.
    """
    def __init__(self, detector=None, frame_provider=None, watchlist=(), interval_s=30,
                 *, memory=None, source='webcam', model=None, allow_cloud=False,
                 max_calls_per_hour=None):
        if source not in _SOURCES or not callable(frame_provider):
            raise ValueError('source/frame_provider')
        self.retention_s = _number(float(os.getenv('RP_OBJECT_MEMORY_RETENTION_S', '604800')))
        if self.retention_s < 0:
            raise ValueError('invalid memory retention')
        self.interval_s = _number(interval_s)
        if self.interval_s <= 0:
            raise ValueError('interval_s must be positive')
        if detector is None:
            from perception.grounding import Detector, MODEL_ID
            detector = Detector()
            model = MODEL_ID
        self.detector = detector
        self.model = model or getattr(detector, 'model_name', None)
        if not self.model and isinstance(getattr(detector, 'model', None), str):
            self.model = detector.model
        identity = f'{type(detector).__module__}.{type(detector).__name__} {self.model or ""}'.lower()
        self.is_cloud = bool(getattr(detector, 'is_cloud', False) or getattr(detector, 'cloud', False) or 'gdino15' in identity or 'groundingdino-1.5' in identity)
        if self.is_cloud and (not allow_cloud or type(max_calls_per_hour) is not int or max_calls_per_hour < 1):
            raise ValueError('cloud requires allow_cloud=True and positive max_calls_per_hour')
        self.max_calls_per_hour = max_calls_per_hour
        self.memory = memory if memory is not None else ObjectMemory()
        self.frame_provider, self.source = frame_provider, source
        self.queries = []
        for word in watchlist:
            phrase = _label(word, source)
            if phrase not in [q['phrase'] for q in self.queries]:
                self.queries.append({'query_id': str(len(self.queries)), 'canonical_class': phrase, 'phrase': phrase})
        if not self.queries:
            raise ValueError('watchlist is empty')
        self._stop = threading.Event()
        self._thread = None
        self._guard = threading.RLock()
        self._calls = deque()
        self._stats = {'cycles': 0, 'records': 0, 'errors': 0, 'last_error': None, 'cloud_calls': 0, 'rate_limited': 0}

    def start(self):
        with self._guard:
            if self._thread and self._thread.is_alive():
                return self.status()
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, name='object-memory', daemon=True)
            self._thread.start()
        return self.status()

    def _run(self):
        while not self._stop.is_set():
            try:
                self.memory.prune(self.retention_s)
                now = time.monotonic()
                while self._calls and self._calls[0] <= now-3600:
                    self._calls.popleft()
                if self.is_cloud and len(self._calls) >= self.max_calls_per_hour:
                    with self._guard:
                        self._stats['rate_limited'] += 1
                else:
                    frame = self.frame_provider()
                    if frame is not None and not self._stop.is_set():
                        if self.is_cloud:
                            self._calls.append(now)
                            with self._guard:
                                self._stats['cloud_calls'] += 1
                        result = self.detector.detect(frame, self.queries)
                        actual = result.get('model', self.model) if isinstance(result, dict) else self.model
                        shape = (frame.meta.height, frame.meta.width) if hasattr(frame, 'meta') else frame.shape
                        if not self._stop.is_set():
                            ids = self.memory.record(result, self.source, shape, actual, frame=frame, deduplicate=True)
                            with self._guard:
                                self._stats['records'] += len(ids)
                with self._guard:
                    self._stats['cycles'] += 1
            except Exception as exc:
                with self._guard:
                    self._stats['errors'] += 1
                    self._stats['last_error'] = type(exc).__name__
            self._stop.wait(self.interval_s)

    def stop(self, timeout=5):
        self._stop.set()
        with self._guard:
            thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout)
            if thread.is_alive():
                raise TimeoutError('detector still running; stop requested, no further records will be written')
        return self.status()

    def status(self):
        with self._guard:
            return {**self._stats, 'running': bool(self._thread and self._thread.is_alive()),
                    'stop_requested': self._stop.is_set(), 'is_cloud': self.is_cloud}


# Lazy convenience API; importing this module creates no files or worker threads.
def record(detections, source, frame_shape, model, ts=None, **kwargs):
    return ObjectMemory().record(detections, source, frame_shape, model, ts, **kwargs)


def last_seen(query, source=None, **kwargs):
    return ObjectMemory().last_seen(query, source, **kwargs)


def forget(label='all'):
    return ObjectMemory().forget(label)


def prune(retention, **kwargs):
    return ObjectMemory().prune(retention, **kwargs)
