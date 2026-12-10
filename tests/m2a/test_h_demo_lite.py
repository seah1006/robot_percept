"""H3-lite API, presentation defaults, and persisted video inputs."""
import json
from queue import SimpleQueue

import numpy as np

from m2a.demo import app, worker
from m2a.demo.presentation import REASON_KO
from m2a.run.episode import FAIL_CODES


def test_presentation_defaults(tmp_path):
    class Manager:
        start = staticmethod(lambda payload: captured.update(payload) or 'job')

    captured = {}
    client = app.create_app(manager=Manager(), job_root=tmp_path).test_client()
    page = client.get('/').get_data(as_text=True)
    for text in ('value="10013"', '>1단계만</textarea>', '<option selected>R9</option>',
                 '<option selected>B1</option>', '<option selected>O0</option>',
                 '선별된 dev 사례(사전 실행으로 성공 확인)', '>왼쪽 트레이 쓰지 마</textarea>'):
        assert text in page
    assert client.post('/api/jobs', json={}).status_code == 202
    assert captured == dict(seed=10013, split='dev', final_test=False, level=captured['level'],
                            situation=captured['situation'], config='B1', perception='O0',
                            skill_version='R9', instruction='1단계만', perturb=None)
    assert client.post('/api/parse', json={}).get_json()['trays'][0]['tray'] == 'T1'
    assert client.post('/api/jobs', json={'instruction': ''}).status_code == 202
    assert captured['instruction'] is None


def test_health_reports_boot_context_and_active_job(tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'git_commit', lambda: 'abc123')
    monkeypatch.setenv('MUJOCO_GL', 'egl')
    web = app.create_app(job_root=tmp_path)
    client = web.test_client()
    idle = dict(ok=True, git_commit='abc123', default_skill='R9', mujoco_gl='egl', active_job=None)
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json() == idle
    manager = web.extensions['m2a_jobs']
    manager.active = 'active-id'
    manager.jobs['active-id'] = {'state': 'running'}
    assert client.get('/health').get_json() == {**idle, 'active_job':'active-id'}
    manager.jobs['active-id']['state'] = 'complete'
    assert client.get('/health').get_json() == idle


def test_compare_uses_shared_gt_state_and_independent_verifier(tmp_path, monkeypatch):
    original_gt, original_verify = app.symbolic_from_gt, app.verifier.verify
    seen = []

    def gt(objects, layout, parts):
        state = original_gt(objects, layout, parts)
        seen.append(state)
        assert all('xyz' in obj and 'yaw' in obj for obj in objects.values())
        return state

    def verify(state, goal, plan, layout, **options):
        assert state is seen[0] and options == {'strict': True}
        seen.append(goal['source_text'])
        return original_verify(state, goal, plan, layout, **options)

    monkeypatch.setattr(app, 'symbolic_from_gt', gt)
    monkeypatch.setattr(app.verifier, 'verify', verify)
    client = app.create_app(job_root=tmp_path).test_client()
    response = client.post('/api/compare', json={})
    assert response.status_code == 200
    data = response.get_json()
    assert (data['seed'], data['config'], data['perception']) == (10013, 'B1', 'O0')
    assert data['elapsed_s'] >= 0
    a, b = data['results']
    assert seen[1:] == ['1단계만', '왼쪽 트레이 쓰지 마']
    assert a['goal']['raw']['trays'] != b['goal']['raw']['trays']
    assert a['plan']['actions'] != b['plan']['actions']
    assert b['goal']['unusable_trays']
    for item in (a, b):
        assert item['goal']['ok'] and item['plan']['ok'] and item['verification']['ok']
        assert len(item['action_text']) == len(item['plan']['actions']) > 0


def test_compare_keeps_valid_side_when_other_parse_fails(tmp_path):
    client = app.create_app(job_root=tmp_path).test_client()
    response = client.post('/api/compare', json={'seed':10013, 'instructions':['?', '1단계만']})
    assert response.status_code == 200
    bad, good = response.get_json()['results']
    assert bad['goal']['fail_code'] == 'LANG_MISPARSE'
    assert bad['plan'] is None and bad['verification'] is None
    assert good['verification']['ok']
    for seed in (9999, 10013.5, 90000):
        assert client.post('/api/compare', json={'seed':seed}).status_code == 400
    for invalid in ([], {'instructions':['1단계만']}, {'instructions':['1단계만', 1]}):
        assert client.post('/api/compare', json=invalid).status_code == 400


def test_failure_descriptions_share_one_source(tmp_path):
    client = app.create_app(job_root=tmp_path).test_client()
    page = client.get('/').get_data(as_text=True)
    assert FAIL_CODES | {'COLLISION', 'LIFT_SHORT', 'HANDOVER_UNSUPPORTED', 'WORKER_EXIT', 'WORKER_CRASH'} <= REASON_KO.keys()
    assert REASON_KO['GRASP_SLIP'] == '파지 중 미끄러짐'
    assert REASON_KO['IK_FAIL'] == '역기구학 해 없음'
    assert REASON_KO['PLAN_VIOLATION'] == '지시 제약으로 계획 불가'
    assert all(label in page for key,label in REASON_KO.items() if key != 'OK')
    script = client.get('/static/app.js').get_data(as_text=True)
    assert 'reason(e.reason_code)' in script
    assert 'counts(v.expected)' in script and 'counts(v.actual)' in script


def test_frame_sequence_keeps_both_cameras_and_latest_paths(tmp_path):
    images = {cam: np.full((4,5,3), v, dtype=np.uint8) for cam,v in [('front', 70), ('head', 120)]}
    recorder = worker.FrameRecorder(tmp_path)
    render = lambda camera: (images[camera], None)
    assert recorder.write(render) == ['front', 'head']
    first = (tmp_path/'frames/seq/front_00001.jpg').read_bytes()
    images['front'][:] = 180
    assert recorder.write(render) == ['front', 'head']
    assert recorder.seq == 2
    assert (tmp_path/'frames/seq/front_00001.jpg').read_bytes() == first
    for camera in images:
        latest = (tmp_path/f'frames/{camera}.jpg').read_bytes()
        assert latest.startswith(b'\xff\xd8')
        assert latest == (tmp_path/f'frames/seq/{camera}_00002.jpg').read_bytes()
    assert len(list((tmp_path/'frames/seq').glob('*.jpg'))) == 4


def test_worker_journals_events_and_error(tmp_path, monkeypatch):
    def fake_run(payload, q, folder, started):
        assert folder == tmp_path
        worker._emit(q, 'frame', seq=1)
        raise RuntimeError('렌더 실패')

    monkeypatch.delenv('M2A_SKILL_VARIANT', raising=False)
    monkeypatch.setattr(worker, '_run', fake_run)
    q = SimpleQueue()
    worker.worker_entry({'seed':10013}, q, tmp_path)
    journal = [json.loads(line) for line in (tmp_path/'events.jsonl').read_text().splitlines()]
    assert journal == [q.get_nowait(), q.get_nowait()]
    assert journal[-1]['code'] == 'WORKER_CRASH'
    assert journal[-1]['message'] == '렌더 실패'
