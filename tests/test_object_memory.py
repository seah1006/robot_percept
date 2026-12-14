"""Offline memory tests: tmp databases only, never real detector/camera/DDS."""
import os
from pathlib import Path
import sqlite3
import threading
import time
from types import SimpleNamespace

import pytest
from perception.object_memory import ObjectMemory, MemoryScanner, region_description, relative_time


@pytest.fixture
def memory(tmp_path):
    return ObjectMemory(tmp_path/'memory.sqlite3', thumbs_dir=tmp_path/'thumbs', thumbnails=False)


def detection(label='안경', box=(0, 70, 20, 90), **kw):
    return dict(label=label, bbox=box, score=.81, **kw)


def test_record_query_and_privacy(memory):
    memory.record([detection(world_xyz=[1, 2, 3])], 'simulation', (100, 100, 3), 'grounding-dino-tiny', ts=1000)
    result = memory.last_seen('안경 어디 있어?', now=1180)
    assert result['last_seen']['world_xyz'] == [1, 2, 3]
    assert result['last_seen']['region_desc'] == '왼쪽 아래'
    assert '3분 전' in result['answer'] and '점수 0.81' in result['answer']
    assert 'grounding-dino-tiny' in result['answer']
    assert result['last_seen']['thumb_path'] is None
    assert not memory.thumbs_dir.exists()
    assert os.stat(memory.db_path).st_mode & 0o777 == 0o600
    assert memory.last_seen('keyboard')['last_seen'] is None


@pytest.mark.parametrize('stored,query', [('모니터', 'monitor'), ('monitor', '모니터'), ('핸드폰', '휴대폰'), ('휴대폰', 'cell phone')])
def test_synonyms(memory, stored, query):
    memory.record([detection(stored)], 'webcam', (100, 100), 'GroundingDino-1.5-Pro')
    assert memory.last_seen(query)['last_seen']['model'] == 'GroundingDino-1.5-Pro'


def test_history_source_forget_and_prune(memory):
    for ts in (10, 20, 30):
        memory.record([detection('monitor')], 'webcam', (100, 100), 'X', ts=ts)
    memory.record([detection('monitor')], 'simulation', (100, 100), 'Y', ts=40)
    assert len(memory.last_seen('모니터', 'webcam', history_limit=2)['history']) == 2
    assert memory.last_seen('monitor')['last_seen']['ts'] == 40
    assert memory.prune(15, now=40) == 2
    assert memory.forget('모니터') == 2
    memory.record([detection()], 'webcam', (100, 100), 'X')
    assert memory.forget('all') == 1


def test_regions_and_relative_time():
    expected = ['왼쪽 위', '가운데 위', '오른쪽 위', '왼쪽 가운데', '가운데', '오른쪽 가운데', '왼쪽 아래', '가운데 아래', '오른쪽 아래']
    assert [region_description((x, y, x+10, y+10), 90, 90) for y in (0, 30, 60) for x in (0, 30, 60)] == expected
    assert relative_time(100, 100) == '방금 전'
    assert relative_time(0, 3700) == '1시간 전'
    assert relative_time(0, 86400) == '1일 전'


def test_dedup_update_and_movement(memory):
    args = ('webcam', (100, 100), 'X')
    first = memory.record([detection()], *args, ts=100, deduplicate=True)
    assert memory.record([detection()], *args, ts=120, deduplicate=True) == first
    memory.record([detection(box=(70, 70, 90, 90))], *args, ts=125, deduplicate=True)
    memory.record([detection()], *args, ts=155, deduplicate=True)
    assert len(memory.last_seen('안경')['history']) == 3


def test_thumbnails_crop_expire_forget(tmp_path):
    from PIL import Image
    m = ObjectMemory(tmp_path/'m.db', thumbnails=True, thumbs_dir=tmp_path/'thumbs', thumb_retention_s=60)
    m.record([detection()], 'webcam', (100, 100), 'X', frame=Image.new('RGB', (100, 100)))
    file = Path(m.last_seen('안경')['last_seen']['thumb_path'])
    assert Image.open(file).size == (20, 20)
    assert file.stat().st_mode & 0o777 == 0o600
    os.utime(file, (1, 1))
    m.last_seen('안경')
    assert not file.exists()
    assert m.last_seen('안경')['last_seen']['thumb_path'] is None
    m.record([detection()], 'webcam', (100, 100), 'X', frame=Image.new('RGB', (100, 100)))
    m.forget('all')
    assert not list(m.thumbs_dir.glob('*.jpg'))


class MockDetector:
    model_name = 'test-local-model'
    is_cloud = False
    def __init__(self):
        self.calls = 0
        self.called = threading.Event()
    def detect(self, frame, queries):
        self.calls += 1
        self.called.set()
        if self.calls == 1:
            raise RuntimeError('temporary failure')
        return [detection('monitor')]


def wait_for(predicate, timeout=3):
    deadline = time.monotonic()+timeout
    while not predicate() and time.monotonic() < deadline:
        time.sleep(.01)
    assert predicate()


def test_scanner_local_recovery_stop(memory):
    detector = MockDetector()
    scanner = MemoryScanner(detector, lambda: SimpleNamespace(shape=(100, 100, 3)), ['모니터'], .02, memory=memory)
    try:
        scanner.start()
        scanner.start()
        wait_for(lambda: scanner.status()['records'] >= 3)
    finally:
        scanner.stop()
    calls = detector.calls
    time.sleep(.07)
    assert detector.calls == calls
    assert not scanner.status()['running']
    assert scanner.status()['errors'] == 1
    assert scanner.status()['cloud_calls'] == 0
    assert len(memory.last_seen('monitor')['history']) == 1
    assert not memory.thumbs_dir.exists()


def test_cloud_block_and_hourly_cap(memory):
    detector = MockDetector()
    detector.is_cloud = True
    for kwargs in ({}, {'allow_cloud': True}, {'allow_cloud': True, 'max_calls_per_hour': 0}):
        with pytest.raises(ValueError):
            MemoryScanner(detector, lambda: None, ['모니터'], .01, memory=memory, **kwargs)
    assert detector.calls == 0
    scanner = MemoryScanner(detector, lambda: SimpleNamespace(shape=(100, 100)), ['모니터'], .01, memory=memory, allow_cloud=True, max_calls_per_hour=2)
    try:
        scanner.start()
        wait_for(lambda: scanner.status()['rate_limited'] >= 2)
    finally:
        scanner.stop()
    assert detector.calls == 2
    assert scanner.status()['cloud_calls'] == 2


def test_known_cloud_class_blocked(memory):
    from perception.gdino15_api import GroundingDino15
    with pytest.raises(ValueError):
        MemoryScanner(GroundingDino15(), lambda: None, ['monitor'], memory=memory)


def test_env_and_invalid_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv('RP_OBJECT_MEMORY_DB', str(tmp_path/'env.db'))
    monkeypatch.delenv('RP_OBJECT_MEMORY_THUMBNAILS', raising=False)
    m = ObjectMemory()
    assert m.db_path == tmp_path/'env.db'
    assert not m.thumbnails
    for det in [detection(box=(-1, 0, 2, 3)), detection(score_override=True, box=(0, 0, 0, 1))]:
        with pytest.raises(ValueError):
            m.record([det], 'webcam', (100, 100), 'X')
    with pytest.raises(ValueError):
        m.record([detection()], 'other', (100, 100), 'X')
    with pytest.raises(ValueError):
        m.record([detection()], 'webcam', (100, 100), '')
    from perception.object_memory import _REPO
    with pytest.raises(ValueError):
        ObjectMemory(_REPO/'bad.sqlite3')


def test_stop_during_detector_does_not_record(memory):
    entered, release = threading.Event(), threading.Event()
    class SlowDetector:
        model_name = 'slow-local'
        def detect(self, frame, queries):
            entered.set()
            release.wait(3)
            return [detection('monitor')]
    scanner = MemoryScanner(SlowDetector(), lambda: SimpleNamespace(shape=(100, 100)), ['monitor'], .01, memory=memory)
    try:
        scanner.start()
        assert entered.wait(2)
        with pytest.raises(TimeoutError):
            scanner.stop(timeout=.01)
    finally:
        release.set()
        scanner.stop()
    assert memory.last_seen('monitor')['last_seen'] is None


def test_module_api_uses_env_only(tmp_path, monkeypatch):
    from perception import object_memory as api
    monkeypatch.setenv('RP_OBJECT_MEMORY_DB', str(tmp_path/'module.db'))
    monkeypatch.setenv('RP_OBJECT_MEMORY_THUMBNAILS', '0')
    api.record([detection('monitor')], 'webcam', (100, 100), 'actual-local', ts=100)
    assert api.last_seen('모니터')['last_seen']['model'] == 'actual-local'
    assert api.prune(20, now=150) == 1
    assert api.forget() == 0

@pytest.mark.parametrize('query', ['내 컵', 'where is my cup', '머그컵 어디 있어', 'mug', '컵이 어디 있어?'])
def test_possessive_questions_and_mug_alias(memory, query):
    memory.record([detection('mug')], 'webcam', (100, 100), 'mock')
    assert memory.last_seen(query)['last_seen']['source'] == 'webcam'


@pytest.mark.parametrize('query', ['알수없는물체 어디 있어?', '', None, '내 어디 있어?'])
def test_invalid_query_returns_korean_guidance(memory, query):
    result = memory.last_seen(query)
    assert result['last_seen'] is None and not result['history']
    assert '물건 이름' in result['answer']


def test_simulation_color_head_noun_and_source(memory):
    memory.record([detection('blue cup')], 'simulation', (100, 100), 'mock-sim', ts=100)
    memory.record([detection('red cup')], 'simulation', (100, 100), 'mock-sim', ts=200)
    result = memory.last_seen('where is my cup')
    assert len(result['history']) == 2
    assert result['last_seen']['source'] == 'simulation'
    assert '시뮬레이션' in result['answer']
    assert memory.last_seen('blue cup')['last_seen']['ts'] == 100
    assert memory.last_seen('cup', source='webcam')['last_seen'] is None


def test_scanner_prunes_even_when_detection_fails(memory, monkeypatch):
    monkeypatch.setenv('RP_OBJECT_MEMORY_RETENTION_S', '10')
    memory.record([detection('cup')], 'webcam', (100, 100), 'mock', ts=time.time()-100)
    detector = MockDetector()
    scanner = MemoryScanner(detector, lambda: SimpleNamespace(shape=(100, 100, 3)), ['monitor'], .02, memory=memory)
    assert scanner.retention_s == 10
    scanner.start()
    try:
        wait_for(lambda: scanner.status()['cycles'] >= 2)
        assert memory.last_seen('cup')['last_seen'] is None
    finally:
        scanner.stop()


def test_scanner_default_retention(memory, monkeypatch):
    monkeypatch.delenv('RP_OBJECT_MEMORY_RETENTION_S', raising=False)
    scanner = MemoryScanner(MockDetector(), lambda: None, ['cup'], memory=memory)
    assert scanner.retention_s == 7*86400

@pytest.mark.parametrize('query', ['나의 컵은 어디 있어요?', '저의 머그컵 어디 있나요?', 'WHERE IS MY CUP?', 'my mug?'])
def test_additional_question_forms(memory, query):
    memory.record([detection('mug')], 'webcam', (100, 100), 'mock')
    assert memory.last_seen(query)['last_seen']['label_en'] == 'mug'


def test_explicit_colored_mug_alias_preserves_color(memory):
    memory.record([detection('blue mug')], 'simulation', (100, 100), 'mock', ts=100)
    memory.record([detection('red cup')], 'simulation', (100, 100), 'mock', ts=200)
    result = memory.last_seen('blue cup')
    assert len(result['history']) == 1
    assert result['last_seen']['label_en'] == 'blue mug'
    assert result['last_seen']['source'] == 'simulation'


@pytest.mark.parametrize('value', ['-1', 'nan', 'inf'])
def test_invalid_scanner_retention(memory, monkeypatch, value):
    monkeypatch.setenv('RP_OBJECT_MEMORY_RETENTION_S', value)
    with pytest.raises(ValueError):
        MemoryScanner(MockDetector(), lambda: None, ['cup'], memory=memory)
