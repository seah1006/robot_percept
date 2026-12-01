"""R9 W1: skill failure map from a DEV batch run (never test runs).

  python m2a/notes/wsr9/failmap.py runs/<dev_run_id> OUT.json
Joins skill rows (episodes.jsonl) with regenerated dev scene specs (oid -> part, xyz, yaw, region, stacked).
Per pick attempt: reach_pregrasp -> grasp_lift outcome. Aggregates by part, part x region, part x arm, yaw bucket.
"""
import json, math, sys
from collections import Counter, defaultdict
from pathlib import Path
from m2a.common import load_layout
from m2a.scene.generator import generate

run, out = Path(sys.argv[1]), Path(sys.argv[2])
cfg = json.loads((run / 'config.json').read_text())
assert cfg['split'] == 'dev', 'failure map must use dev runs only'
layout = load_layout()
specs = {}
rows = [json.loads(l) for l in (run / 'episodes.jsonl').read_text().splitlines() if l.strip()]
attempts = []
cur = {}
for r in rows:
    key = (r['seed'], r['level'], r['situation'])
    if key not in specs:
        specs[key] = generate(r['seed'], r['level'], r['situation'], 'dev', layout=layout)
    act = r.get('action') or []
    if not act or act[0] not in ('pick', 'pick-from-tray', 'pick-from-top'):
        continue
    obj = next((o for o in specs[key]['objects'] if o['oid'] == r['oid']), None)
    if obj is None:
        continue
    ak = (key, r['plan_no'], tuple(act))
    a = cur.setdefault(ak, dict(seed=r['seed'], level=r['level'], situation=r['situation'], action=act[0], arm=r['arm'],
                                oid=r['oid'], part=obj['part_id'], region=obj.get('region') or ('tray' if obj.get('in_tray') else 'stacked' if obj.get('on') else None),
                                stacked_on=obj.get('on'), yaw_deg=round(math.degrees(obj.get('yaw', 0)) % 180), n_objects=len(specs[key]['objects']),
                                stages={}))
    a['stages'][r['skill']] = r['reason_code'] or 'OK'
for a in cur.values():
    st = a['stages']
    if 'grasp_lift' in st:
        a['outcome'] = 'OK' if st['grasp_lift'] == 'OK' else f"grasp_lift/{st['grasp_lift']}"
    else:
        a['outcome'] = f"reach_pregrasp/{st.get('reach_pregrasp', '?')}"
    a['yaw_bucket'] = f"{(a['yaw_deg'] // 30) * 30:03d}-{(a['yaw_deg'] // 30) * 30 + 30:03d}"
    attempts.append(a)


def table(keyf):
    t = defaultdict(Counter)
    for a in attempts:
        t[keyf(a)][a['outcome']] += 1
    res = {}
    for k, c in sorted(t.items(), key=lambda kv: str(kv[0])):
        n = sum(c.values()); ok = c['OK']
        res[str(k)] = dict(n=n, ok=ok, rate=round(ok / n, 3), fails=dict((x, y) for x, y in c.most_common() if x != 'OK'))
    return res


summary = dict(run=str(run), attempts=len(attempts), pick_success=round(sum(a['outcome'] == 'OK' for a in attempts) / max(1, len(attempts)), 3),
               outcomes=dict(Counter(a['outcome'] for a in attempts).most_common()),
               by_part=table(lambda a: a['part']), by_part_region=table(lambda a: (a['part'], a['region'])),
               by_part_arm=table(lambda a: (a['part'], a['arm'])), by_part_yaw=table(lambda a: (a['part'], a['yaw_bucket'])),
               by_action=table(lambda a: a['action']), by_n_objects=table(lambda a: a['n_objects']))
out.write_text(json.dumps(dict(summary=summary, attempts=attempts), ensure_ascii=False, indent=1))
print('attempts', summary['attempts'], 'pick_success', summary['pick_success'], summary['outcomes'])
for name in ('by_part', 'by_part_region', 'by_action'):
    print('==', name)
    for k, v in summary[name].items():
        print(f"  {k:<28} {v['ok']:>3}/{v['n']:<3} {v['rate']:.2f}  {v['fails']}")
