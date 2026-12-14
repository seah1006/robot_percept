import requests, json
B = 'http://127.0.0.1:5097'
def mock(): return requests.get(B + '/__mock').json()
def usage(): return requests.get(B + '/gdino15/usage').json()
def det(**kw):
    d = dict(prompt='병', source='simulation', model='pro'); d.update(kw)
    r = requests.post(B + '/gdino15/detect', json=d); j = r.json(); j.pop('image', None); return r.status_code, j
def s(n, r): print(n, r[0], {k: v for k, v in r[1].items() if k in ('error','cache_hit','cache_badge','message','prompt')})
print('start posts', mock()['posts'], 'ledger', usage()['total_calls'])
s('multi prompt', det(prompt='bottle . cup .')); print('posts', mock()['posts'])
s('subset bottle', det(prompt='bottle .')); print('posts', mock()['posts'], '(subset reuse expects unchanged)')
s('superset bottle cup box', det(prompt='bottle . cup . box .')); print('posts', mock()['posts'], '(superset expects +1)')
# push toward cap with force
n = 0
while True:
    u = usage(); w = u.get('cap_warning')
    print('ledger', u['total_calls'], 'warn:', w, '| hint:', u.get('cost_hint'))
    if w or u['total_calls'] >= 10: break
    det(force=True)
r = det(force=True) if usage()['total_calls'] < 10 else None
while usage()['total_calls'] < 10: det(force=True)
print('at cap: forced', det(force=True)[:2])
x = det(prompt='bottle . cup .'); print('cache hit at cap ->', x[0], x[1].get('cache_hit'), x[1].get('error'), 'posts', mock()['posts'], 'ledger', usage()['total_calls'])
x = det(prompt='something new'); print('new miss at cap ->', x[0], x[1].get('error'))
# hybrid cache
requests.post(B + '/__mock?score=0.3') if False else requests.get(B + '/__mock?score=0.3')
h = lambda **k: requests.post(B + '/services/hybrid/detect', json=dict(prompt='병', source='simulation', **k))
r = h(); j = r.json(); print('hybrid1', r.status_code, j.get('error') or (j.get('decided_by'), j.get('reason'), j.get('cache_hit')))
r = h(); j = r.json(); print('hybrid2', r.status_code, j.get('error') or (j.get('decided_by'), j.get('reason'), j.get('cache_hit')), 'posts', mock()['posts'])
