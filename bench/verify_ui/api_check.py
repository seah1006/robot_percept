import requests, json, time, sys
B = 'http://127.0.0.1:5097'
def j(r):
    try: return r.status_code, r.json()
    except Exception: return r.status_code, r.text[:200]
def short(d):
    if isinstance(d, tuple) and isinstance(d[1], dict):
        d = (d[0], {k: (v if k not in ('image',) else '<img>') for k, v in d[1].items()})
    return d
def p(name, v): print(name, json.dumps(short(v), ensure_ascii=False, default=str)[:700])
for _ in range(60):
    try:
        st = requests.get(B + '/status').json() if False else None
        break
    except Exception: time.sleep(1)
p('mods0', j(requests.get(B + '/__mods')))
p('mock0', j(requests.get(B + '/__mock')))
# 1.5 tab
p('mode_on', j(requests.post(B + '/gdino15/mode', json=dict(enabled=True))))
p('gd status', j(requests.get(B + '/gdino15/status')))
for i in range(5):
    r = j(requests.post(B + '/gdino15/detect', json=dict(prompt='병', source='simulation', model='pro')))
    p('detect%d' % i, r)
    if i == 0:
        did = r[1].get('detection_id') if isinstance(r[1], dict) else None
        det0 = r
    p('usage%d' % i, j(requests.get(B + '/gdino15/usage')))
    p('mock', j(requests.get(B + '/__mock')))
p('mods_after_1.5', j(requests.get(B + '/__mods')))
p('mem query', j(requests.post(B + '/services/memory/query', json=dict(query='bottle'))))
print(open('/tmp/vui_home/.local/state/robot_percept/dds_usage.jsonl').read()[:1500])
print('token in ledger?', 'FAKE_TOKEN' in open('/tmp/vui_home/.local/state/robot_percept/dds_usage.jsonl').read())
