import json, numpy as np
R = {s: json.load(open(f'bench/e2e_r5/trial_{s}.json')) for s in range(100000, 100100)}
first = [r for s, r in R.items() if s % 10 == 0]; rest = [r for s, r in R.items() if s % 10]
def st(rs, k):
    v = [r['times_ms'][k] for r in rs if r['times_ms'].get(k) is not None]
    return len(v), round(np.percentile(v, 50)), round(np.percentile(v, 95)), round(max(v))
for k in ['instruction_to_select', 'instruction_to_complete']:
    print(k, 'first-of-batch', st(first, k), 'rest', st(rest, k))
print('select>5s seeds', sorted((s, round(r['times_ms']['instruction_to_select'])) for s, r in R.items() if (r['times_ms'].get('instruction_to_select') or 0) > 5000))
print('complete>10s seeds', sorted(s for s, r in R.items() if r['times_ms']['instruction_to_complete'] > 10000))
print('succ first-of-batch', sum(r['success'] for r in first), len(first))
pf = [r for r in R.values() if r['failure'] == 'place_failure']
print('place_failure n', len(pf))
for r in sorted(pf, key=lambda r: r['seed']):
    print(r['seed'], r['instruction'].split(' ')[0], round(r['localization_error_mm'], 1), r['wrong_without_confirmation'])
print('loc>30 among place_failure', sum(r['localization_error_mm'] > 30 for r in pf))
print('loc>30 among success', sum(r['localization_error_mm'] > 30 for r in R.values() if r['success']))
