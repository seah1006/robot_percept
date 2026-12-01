"""Paired IK expert on the same dev scenes as diag_policy (first N dev_cases per part), plus paired summary vs ACT rows.

Usage: python diag_ik_pair.py <dev40_act.json> <out.json> [per_part=10]
"""
import json, sys
from pathlib import Path
import numpy as np
from m2a.sim.g1_manip_env import G1ManipEnv
from m2a.data.round3 import dev_cases, scripted, TASKS
from m2a.data.act_executor import wilson

act = json.loads(Path(sys.argv[1]).read_text()); out = Path(sys.argv[2]); per = int(sys.argv[3]) if len(sys.argv) > 3 else 10
act_by = {(r['part'], r['seed']): r['ok'] for r in act['closed_dev']}
rows = []
env = G1ManipEnv()
try:
    for part in TASKS:
        for i, case in enumerate(dev_cases(part)):
            if i >= per: break
            _, ik = scripted(env, case, minimum_rise=.055, grasp_mode='P-gate')
            seed = case[0]['seed']
            rows.append(dict(part=part, seed=seed, ik_ok=bool(ik['ok']), ik_reason=ik.get('reason_code'), act_ok=bool(act_by[(part, seed)])))
            print(part, seed, rows[-1]['ik_ok'], rows[-1]['act_ok'], flush=True)
finally:
    env.close()
ik = np.array([r['ik_ok'] for r in rows], float); ac = np.array([r['act_ok'] for r in rows], float); d = ac - ik
boot = np.random.default_rng(41).integers(len(d), size=(10000, len(d)))
lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
s = dict(n=len(rows), ik=f"{int(ik.sum())}/{len(rows)}", ik_wilson95=wilson(int(ik.sum()), len(rows)),
         act=f"{int(ac.sum())}/{len(rows)}", act_wilson95=wilson(int(ac.sum()), len(rows)),
         diff_act_minus_ik=float(d.mean()), bootstrap95=[float(lo), float(hi)],
         only_ik=int(((ik == 1) & (ac == 0)).sum()), only_act=int(((ac == 1) & (ik == 0)).sum()),
         by_part={p: dict(ik=int(sum(r['ik_ok'] for r in rows if r['part'] == p)), act=int(sum(r['act_ok'] for r in rows if r['part'] == p)),
                          n=sum(1 for r in rows if r['part'] == p)) for p in TASKS})
out.write_text(json.dumps(dict(summary=s, rows=rows), indent=1)); print(json.dumps(s))
