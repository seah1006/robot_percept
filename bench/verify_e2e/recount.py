"""V-E2E independent recount (read-only on bench/e2e_r5)."""
import json, glob, os, hashlib, math, collections, re
import numpy as np
D = 'bench/e2e_r5'
fz = json.load(open(f'{D}/freeze.json'))
files = sorted(glob.glob(f'{D}/trial_*.json'))
ev = {}
for f in files:
    m = re.match(r'trial_(\d+)(_gt)?\.json', os.path.basename(f))
    s = int(m.group(1))
    if s >= 100000 and not m.group(2):
        ev[s] = (f, json.load(open(f)))
print('eval files', len(ev), 'missing', [s for s in range(100000, 100100) if s not in ev], 'extra', [s for s in ev if s >= 100100])
rows = [r for _, r in ev.values()]
print('seed match name', all(r['seed'] == s for s, (_, r) in ev.items()))
print('gt_assist any', any(r['gt_assist'] for r in rows), 'sources', collections.Counter(r['source'] for r in rows))
print('dup seeds', len(rows) - len({r['seed'] for r in rows}))
print('instructions', collections.Counter(r['instruction'] for r in rows))
# seal
fm = min(r['started_at'] for r in rows)
print('freeze', fz['time'], 'min started', fm, 'gap s', fm - fz['time'], 'all started>freeze', all(r['started_at'] > fz['time'] for r in rows))
mt = [os.path.getmtime(f) for f, _ in ev.values()]
print('min mtime - freeze', min(mt) - fz['time'], 'file mtimes ok', min(mt) > fz['time'])
print('completed>started', all(r['completed_at'] > r['started_at'] for r in rows))
for p in fz['files']:
    print(p, 'mtime-freeze %.0f' % (os.path.getmtime(p) - fz['time']))
h = hashlib.sha256(b''.join(open(p, 'rb').read() for p in fz['files'])).hexdigest()
print('current hash', h, h == fz['hash'])
for t in ['1000', '1001', '1002', '1003', '1001_gt']:
    if os.path.exists(f'{D}/trial_{t}.json'):
        r = json.load(open(f'{D}/trial_{t}.json'))
        print('tune', t, r['success'], r['state'], r['started_at'] < fz['time'] if 'started_at' in r else '?')
def wil(k, n):
    z = 1.959963984540054
    d = 1 + z * z / n; c = (k / n + z * z / (2 * n)) / d
    hh = z * math.sqrt(k / n * (1 - k / n) / n + z * z / (4 * n * n)) / d
    return c - hh, c + hh
def pct(v, q):
    return float(np.percentile(v, q))
for label, g in [('all100', rows), ('excl10', [r for r in rows if r['seed'] >= 100010])]:
    n = len(g); k = sum(bool(r['success']) for r in g)
    print(label, n, k, k / n, wil(k, n))
    print(' fail', collections.Counter(r['failure'] for r in g if not r['success']))
    print(' consistency success<->failure None', all((r['failure'] is None) == bool(r['success']) for r in g))
    print(' wrong', sum(bool(r['wrong_without_confirmation']) for r in g), [r['seed'] for r in g if r['wrong_without_confirmation']])
    for key in ['instruction_to_select', 'instruction_to_pick_start', 'instruction_to_complete']:
        v = [r['times_ms'][key] for r in g if r['times_ms'].get(key) is not None]
        print(' ', key, len(v), round(pct(v, 50)), round(pct(v, 95)))
print('state x failure', collections.Counter((r['state'], r['failure']) for r in rows))
print('reason', collections.Counter((r['failure'], r['reason'], r['phase']) for r in rows if not r['success']))
le = [r['localization_error_mm'] for r in rows if 'localization_error_mm' in r]
print('loc err n', len(le), 'median', np.median(le), 'success loc med', np.median([r['localization_error_mm'] for r in rows if r['success'] and 'localization_error_mm' in r]))
print('wrong-lift rows', [(r['seed'], r['success'], r['state'], r['failure']) for r in rows if r['wrong_without_confirmation']])
print('instructions by class unique', len({r['instruction'] for r in rows}))
