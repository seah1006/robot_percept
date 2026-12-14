import requests, json, time, os, subprocess
B = 'http://127.0.0.1:5097'
def mock(): return requests.get(B + '/__mock').json()
def usage(): return requests.get(B + '/gdino15/usage').json()
def det(**kw):
    d = dict(prompt='병', source='simulation', model='pro'); d.update(kw)
    r = requests.post(B + '/gdino15/detect', json=d)
    j = r.json(); j.pop('image', None); return r.status_code, j
def show(n, r):
    s, j = r
    keep = {k: v for k, v in j.items() if k in ('ok','error','cache','cached','cache_hit','from_cache','cost','cost_note','objects','warning','model','tracking','message') or 'cache' in k or 'cost' in k or 'warn' in k}
    if 'tracking' in keep: keep['tracking'] = {k: keep['tracking'].get(k) for k in ('active','lost','message')}
    print(n, s, json.dumps(keep, ensure_ascii=False)[:500])
for _ in range(60):
    try: requests.get(B + '/__mock'); break
    except Exception: time.sleep(2)
requests.post(B + '/gdino15/mode', json=dict(enabled=True))
p0 = mock()['posts']; print('posts0', p0, 'usage', usage().get('total_calls'))
r1 = det(); show('call1', r1); p1 = mock()['posts']
r2 = det(); show('call2 same frame', r2); p2 = mock()['posts']
print('POSTS', p0, p1, p2, 'ledger total', usage().get('total_calls'), 'today', usage().get('today_calls'))
r3 = det(force=True); show('call3 force', r3); p3 = mock()['posts']
print('after force POSTS', p3, 'ledger', usage().get('total_calls'))
r4 = det(prompt='병'); show('call4 again', r4); print('POSTS', mock()['posts'])
r5 = det(prompt='머스타드 병을 찾아줘'); show('call5 different prompt', r5); print('POSTS', mock()['posts'], 'ledger', usage().get('total_calls'))
r6 = det(model='edge'); show('call6 other model', r6); print('POSTS', mock()['posts'], 'ledger', usage().get('total_calls'))
r7 = det(force='yes'); show('call7 force non-bool', r7)
print('usage', json.dumps(usage(), ensure_ascii=False)[:700])
# real state
print(subprocess.run('stat -c "%y %s %n" /home/user/.local/state/robot_percept/* | diff - /tmp/vui_real_before.txt && echo REAL_STATE_UNCHANGED', shell=True, capture_output=True, text=True).stdout)
print(subprocess.run('find /tmp/vui_home2 -type f; grep -c . /tmp/vui_home2/.local/state/robot_percept/dds_usage.jsonl; grep -c FAKE_TOKEN /tmp/vui_home2/.local/state/robot_percept/dds_usage.jsonl', shell=True, capture_output=True, text=True).stdout)
