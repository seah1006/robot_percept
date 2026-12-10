import time
from pathlib import Path

from m2a.demo.app import create_app


def fake_worker(payload, q, job_dir):
    q.put({'type': 'started', 'seed': payload['seed'], 'at': time.time()})
    q.put({'type': 'plan', 'plan_no': 1, 'ok': True, 'actions': ['왼팔: 부품 집기'], 'at': time.time()})
    q.put({'type': 'skill_start', 'skill_no': 1, 'skill': 'reach_pregrasp', 'at': time.time()})
    q.put({'type': 'skill_result', 'skill_no': 1, 'skill': 'reach_pregrasp', 'ok': True,
           'reason_code': 'OK', 'at': time.time()})
    q.put({'type': 'complete', 'at': time.time(), 'result': {
        'success': True, 'strict': True, 'avg_progress': 1.0, 'per_tray': {},
        'fail_code': None, 'termination': 'completed', 'elapsed_s': .01,
        'episode_ms': 10, 'replans': 0, 'num_skills': 1, 'perturbation': None,
        'result_path': str(Path(job_dir) / 'result.json'),
    }})


def slow_worker(payload, q, job_dir):
    q.put({'type': 'started', 'seed': payload['seed'], 'at': time.time()})
    time.sleep(30)


def client(tmp_path, target=fake_worker):
    app = create_app(job_root=tmp_path, worker_target=target, timeout_s=5)
    app.config['TESTING'] = True
    return app.test_client(), app


def wait_state(c, jid, wanted, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        data = c.get(f'/api/jobs/{jid}').get_json()
        if data['state'] in wanted:
            return data
        time.sleep(.03)
    raise AssertionError(data)


def test_page_loads_in_korean(tmp_path):
    c, _ = client(tmp_path)
    r = c.get('/')
    assert r.status_code == 200
    assert 'M2A 로봇 작업 데모'.encode() in r.data
    assert 'O0=GT 인식'.encode() in r.data
    assert '지시 없음(기본 목표)'.encode() in r.data


def test_parse_valid_and_invalid_korean(tmp_path):
    c, _ = client(tmp_path)
    good = c.post('/api/parse', json={'seed': 10000, 'instruction': '1단계만'} )
    assert good.status_code == 200
    assert good.get_json()['trays'][0]['tray'] == 'T1'
    bad = c.post('/api/parse', json={'seed': 10000, 'instruction': '로봇아 마음대로 해'} )
    assert bad.status_code == 422
    assert bad.get_json()['fail_code'] == 'LANG_MISPARSE'


def test_default_goal_and_test_seed_refusal(tmp_path):
    c, _ = client(tmp_path)
    assert c.post('/api/parse', json={'seed': 10000, 'instruction': ''}).status_code == 200
    r = c.post('/api/jobs', json={'seed': 90000})
    assert r.status_code == 400
    assert 'test seed' in r.get_json()['error']


def test_job_lifecycle_with_fast_runner(tmp_path):
    c, _ = client(tmp_path)
    r = c.post('/api/jobs', json={'seed': 10000, 'config': 'B1', 'perception': 'O0',
                                  'skill_version': 'R7', 'instruction': '1단계만'})
    assert r.status_code == 202
    data = wait_state(c, r.get_json()['job_id'], {'complete'})
    assert data['result']['success'] is True
    assert any(e['type'] == 'plan' for e in data['events'])
    assert any(e['type'] == 'skill_result' for e in data['events'])
    assert data['payload']['split'] == 'dev'
    assert data['payload']['final_test'] is False


def test_only_one_job_and_cancel(tmp_path):
    c, _ = client(tmp_path, slow_worker)
    first = c.post('/api/jobs', json={'seed': 10000}).get_json()['job_id']
    second = c.post('/api/jobs', json={'seed': 10001})
    assert second.status_code == 409
    cancelled = c.post(f'/api/jobs/{first}/cancel').get_json()
    assert cancelled['cancelled'] is True
    assert c.get(f'/api/jobs/{first}').get_json()['state'] == 'cancelled'
