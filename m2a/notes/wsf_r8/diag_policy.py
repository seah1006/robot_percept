"""Diag (read-only): trained ACT through the real eval bridge.

1) offline: recorded training frames -> PolicyBridge (same worker as dev eval) -> chunk vs recorded actions
2) closed loop: eval_f3.rollout on train seeds (in-distribution scenes) and a few dev scenes
Usage: python diag_policy.py <policy_dir> <out.json> [--episodes-per-part 3] [--dev-per-part 2]
"""
import argparse, json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from m2a.sim.g1_manip_env import G1ManipEnv
from m2a.data.act_executor import PolicyBridge
from m2a.data.recorder import MASK, STATE, WRIST, PART_IDS
from m2a.data.round3 import case_for, dev_cases, TASKS
from m2a.data.eval_f3 import rollout

p = argparse.ArgumentParser()
p.add_argument('policy', type=Path); p.add_argument('out', type=Path)
p.add_argument('--python', default=str(Path.home() / 'm2a_tmp/lerobot_py.sh'))
p.add_argument('--episodes-per-part', type=int, default=3); p.add_argument('--dev-per-part', type=int, default=2)
p.add_argument('--device', default='cuda')
a = p.parse_args()
ROOT = Path.home() / 'm2a_data/f3/absolute'

eps = {k: [] for k in TASKS}
for path in sorted((ROOT / 'spool').glob('*.npz')):
    with np.load(path, allow_pickle=False) as z:
        meta = json.loads(z['metadata'].item())
    part = next(k for k, v in PART_IDS.items() if v == meta['target_part'])
    if len(eps[part]) < a.episodes_per_part:
        eps[part].append((path, meta))
    if all(len(v) >= a.episodes_per_part for v in eps.values()):
        break

report = dict(policy=str(a.policy), offline=[], closed_train=[], closed_dev=[])
with PolicyBridge(a.python, a.policy, a.device, 'act') as pol:
    # 1) offline
    for part, lst in eps.items():
        for path, meta in lst:
            with np.load(path, allow_pickle=False) as z:
                rec = {k: z[k] for k in (WRIST, MASK, STATE, 'action')}
            T = len(rec['action'])
            for t in range(0, T, 10):
                chunk = pol({WRIST: rec[WRIST][t], MASK: rec[MASK][t], STATE: rec[STATE][t]})
                n = min(len(chunk), T - t)
                gt = rec['action'][t:t + n]; pr = chunk[:n]
                pos = np.linalg.norm(pr[:, :3] - gt[:, :3], axis=1) * 1000
                rot = np.degrees((Rotation.from_rotvec(pr[:, 3:6]) * Rotation.from_rotvec(gt[:, 3:6]).inv()).magnitude())
                hold = np.linalg.norm(rec[STATE][t][:3] - gt[:, :3], axis=1) * 1000  # baseline: stay at current EE
                report['offline'].append(dict(part=part, file=path.name, t=t, T=T,
                    pos_mm_first5=float(pos[:5].mean()), pos_mm_all=float(pos.mean()),
                    hold_baseline_mm_first5=float(hold[:5].mean()),
                    rot_deg_first5=float(rot[:5].mean()),
                    grip_abs_first5=float(np.abs(pr[:5, 6] - gt[:5, 6]).mean()),
                    gt_grip_first5=float(gt[:5, 6].mean())))
    off = report['offline']
    report['offline_summary'] = {k: float(np.mean([r[k] for r in off])) for k in
        ('pos_mm_first5', 'pos_mm_all', 'hold_baseline_mm_first5', 'rot_deg_first5', 'grip_abs_first5')}
    print('offline', json.dumps(report['offline_summary']), flush=True)
    # 2) closed loop
    env = G1ManipEnv()
    try:
        for part, lst in eps.items():
            for path, meta in lst:
                case = case_for(meta['scene_seed'], 'train', meta['arm'])
                r = rollout(env, case, pol, case[1], case[1], grasp_mode='P-gate')
                report['closed_train'].append(dict(part=part, seed=meta['scene_seed'],
                    **{k: r[k] for k in ('ok', 'reason_code', 'ticks', 'ik_errors', 'max_rise_m', 'first_held')}))
                print('train', part, meta['scene_seed'], r['ok'], r['reason_code'], round(r['max_rise_m'] * 1000, 1), flush=True)
            for i, case in enumerate(dev_cases(part)):
                if i >= a.dev_per_part: break
                r = rollout(env, case, pol, case[1], case[1], grasp_mode='P-gate')
                report['closed_dev'].append(dict(part=part, seed=case[0]['seed'],
                    **{k: r[k] for k in ('ok', 'reason_code', 'ticks', 'ik_errors', 'max_rise_m', 'first_held')}))
                print('dev', part, case[0]['seed'], r['ok'], r['reason_code'], round(r['max_rise_m'] * 1000, 1), flush=True)
    finally:
        env.close()
for k in ('closed_train', 'closed_dev'):
    rows = report[k]; report[k + '_success'] = f"{sum(r['ok'] for r in rows)}/{len(rows)}"
a.out.write_text(json.dumps(report, indent=1))
print(json.dumps({k: report[k] for k in ('offline_summary', 'closed_train_success', 'closed_dev_success')}))
