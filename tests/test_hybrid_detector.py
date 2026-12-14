from dataclasses import replace
from unittest.mock import Mock
import pytest
from perception.interfaces import Frame, FrameMeta, Detection
from perception.hybrid_detector import HybridDetector
from perception.dds_usage import DDSUsage
from perception.grounding import MODEL_ID
from perception.gdino15_api import MODEL

@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('DDS_API_TOKEN', 'mock-only-secret')
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD', '1')
    monkeypatch.delenv('RP_DDS_DAILY_CAP', raising=False)
    frame = Frame(FrameMeta('frame', 0, 'simulation', None, 0., False, None, 16, 16, False), bytes(16*16*3))
    local, cloud = Mock(), Mock()
    cloud.detect.return_value = dict(ok=True, objects=[dict(bbox=[1, 1, 3, 3], label='pink bottle', score=.9)], model=MODEL)
    usage = DDSUsage(tmp_path/'usage.jsonl')
    detector = HybridDetector(local, cloud, usage, allow_cloud=True)
    return detector, frame, local, cloud, usage

def rows(frame, *scores):
    return [Detection(str(i), '0', 'pink bottle', score, (1, 1, 3, 3), frame.meta) for i, score in enumerate(scores)]

def test_high_confidence_local(setup):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = rows(frame, .91, .5)
    result = detector.detect(frame, '병 찾아줘', 'simulation')
    cloud.detect.assert_not_called()
    assert result['decided_by'] == 'local' and result['model'] == MODEL_ID
    assert result['objects'][0]['model'] == MODEL_ID
    assert result['local_scores'] == [.91, .5] and not result['cloud_called']
    assert result['policy_status'] == '미튜닝'
    assert local.detect.call_args.args[1][0]['phrase'] == 'pink bottle'
    assert usage.summary()['total_calls'] == 0

@pytest.mark.parametrize('scores', [(), (.4,), (.91, .89)])
def test_uncertain_calls_cloud_once(setup, scores):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = rows(frame, *scores)
    result = detector.detect(frame, '병 찾아줘')
    cloud.detect.assert_called_once()
    assert cloud.detect.call_args.args[1] == 'pink bottle .'
    assert result['decided_by'] == 'cloud' and result['model'] == MODEL
    assert result['objects'][0]['model'] == MODEL
    assert result['cloud_called'] and usage.summary()['today_calls'] == 1
    assert set(result['latency_ms']) == {'local', 'encoding', 'cloud', 'total'}

def test_cap_blocks_cloud(setup, monkeypatch):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = rows(frame, .4)
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '0')
    result = detector.detect(frame, 'bottle')
    cloud.detect.assert_not_called()
    assert result['reason'] == 'DAILY_CAP_EXCEEDED' and not result['cloud_called']
    assert result['decided_by'] == 'local' and result['model'] == MODEL_ID

@pytest.mark.parametrize('guard', ['disabled', 'token', 'upload'])
def test_cloud_guards(setup, monkeypatch, guard):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = []
    if guard == 'disabled': detector.allow_cloud = False
    elif guard == 'token':
        monkeypatch.setenv('DDS_API_TOKEN', '')
        monkeypatch.setenv('DDS_API_TOKEN_FILE', '/nonexistent/hybrid-test-token')
    else: monkeypatch.delenv('RP_GDINO15_ALLOW_UPLOAD')
    result = detector.detect(frame, 'bottle')
    cloud.detect.assert_not_called()
    assert not result['cloud_called'] and result['decided_by'] == 'local'

def test_cloud_failure_safe_fallback_and_ledger(setup):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = rows(frame, .4)
    cloud.detect.side_effect = RuntimeError('mock-only-secret')
    result = detector.detect(frame, 'bottle')
    assert result['cloud_called'] and result['reason'] == 'CLOUD_FAILED'
    assert result['model'] == MODEL_ID and result['decided_by'] == 'local'
    assert usage.summary()['failed_calls'] == 1
    assert 'mock-only-secret' not in str(result)+usage.path.read_text()

def test_source_prompt_and_webcam_guard(setup, monkeypatch):
    detector, frame, local, cloud, usage = setup
    monkeypatch.delenv('RP_GDINO15_ALLOW_REAL', raising=False)
    local.detect.return_value = []
    result = detector.detect(frame, '병', source='webcam')
    assert result['prompt'] == 'bottle .'
    assert result['reason'] == 'REAL_FRAME_BLOCKED'
    cloud.detect.assert_not_called()

@pytest.mark.parametrize('threshold,margin', [(float('nan'), .1), (True, .1), (.7, -1)])
def test_invalid_thresholds(threshold, margin):
    with pytest.raises(ValueError): HybridDetector(accept_threshold=threshold, margin=margin)

def test_same_label_distinct_instances_stay_local(setup):
    detector, frame, local, cloud, usage = setup
    detections = rows(frame, .95, .92)
    detections[1] = replace(detections[1], box_xyxy=(10, 10, 14, 14))
    local.detect.return_value = detections
    result = detector.detect(frame, 'bottle')
    assert result['local_accepted'] and not result['cloud_called']
    assert len(result['objects']) == 2
    cloud.detect.assert_not_called()
    assert usage.summary()['total_calls'] == 0


def test_different_labels_close_scores_remain_ambiguous(setup):
    detector, frame, local, cloud, usage = setup
    detections = rows(frame, .95, .92)
    detections[1] = replace(detections[1], canonical_class='cup')
    detections[1] = replace(detections[1], box_xyxy=(10, 10, 14, 14))
    local.detect.return_value = detections
    assert detector.detect(frame, 'bottle')['cloud_called']
    cloud.detect.assert_called_once()


def test_third_competing_label_not_hidden_by_instances(setup):
    detector, frame, local, cloud, usage = setup
    detections = rows(frame, .95, .94, .92)
    detections[1] = replace(detections[1], box_xyxy=(10, 10, 14, 14))
    detections[2] = replace(detections[2], canonical_class='cup')
    local.detect.return_value = detections
    assert detector.detect(frame, 'bottle')['cloud_called']


def test_same_label_overlap_stays_conservative(setup):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = rows(frame, .95, .94)
    result = detector.detect(frame, 'bottle')
    assert not result['local_accepted']
    cloud.detect.assert_called_once()


def test_default_cap_blocks_hybrid_after_fifty_reservations(setup):
    detector, frame, local, cloud, usage = setup
    local.detect.return_value = []
    for _ in range(50):
        usage.reserve()
    result = detector.detect(frame, 'bottle')
    assert result['reason'] == 'DAILY_CAP_EXCEEDED'
    assert not result['cloud_called']
    cloud.detect.assert_not_called()
    assert '기본 상한' in usage.summary()['daily_cap_status']
