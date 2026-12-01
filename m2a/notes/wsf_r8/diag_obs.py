"""Diag (read-only): live eval observation vs recorded training frame, and oracle replay through eval_f3.rollout.

Run from ~/work/rp_m2a_f5 with robot_percept python. Writes nothing into the repo.
"""
import json, sys
from pathlib import Path
import numpy as np
from m2a.sim.g1_manip_env import G1ManipEnv
from m2a.data.auto_demo import prepare
from m2a.data.recorder import MASK, STATE, WRIST, observation, PART_IDS
from m2a.data.round3 import case_for, TASKS
from m2a.data.eval_f3 import rollout
from m2a.data.replay_f3 import replay

ROOT = Path.home() / 'm2a_data/f3/absolute'
cache = {k: np.load(ROOT / f'cache/{k}.npy', mmap_mode='r') for k in ('index', 'state', 'action')}
cmask = np.load(ROOT / 'cache/mask.u8.npy', mmap_mode='r')
cwrist = np.load(ROOT / 'cache/wrist.u8.npy', mmap_mode='r')
arms = json.loads((ROOT / 'lerobot/meta/m2a_arms.json').read_text())
ep_of_src = {r['source_npz']: i for i, r in enumerate(arms)}
first_row = {}
for row, (ep, _task, _end) in enumerate(np.asarray(cache['index'])):
    first_row.setdefault(int(ep), row)


class Oracle:
    """Return the recorded absolute action chunk, advancing 5 ticks per call (eval executes 5)."""
    def __init__(self, actions, chunk=20):
        self.a, self.t, self.chunk = actions, 0, chunk
    def __call__(self, obs):
        idx = np.minimum(np.arange(self.t, self.t + self.chunk), len(self.a) - 1)
        self.t += 5
        return self.a[idx]


env = G1ManipEnv()
done_parts = set(); out = []
try:
    for path in sorted((ROOT / 'spool').glob('*.npz')):
        with np.load(path, allow_pickle=False) as z:
            meta = json.loads(z['metadata'].item())
            part = next(k for k, v in PART_IDS.items() if v == meta['target_part'])
            if part in done_parts:
                continue
            rec = {k: z[k] for k in (WRIST, MASK, STATE, 'action')}
        done_parts.add(part)
        case = case_for(meta['scene_seed'], 'train', meta['arm'])
        spec, oid, arm, digest, _ = case
        prepare(env, spec, arm); env.set_gate_mode('P-gate'); env.set_grasp_target(arm, None)
        live, lost = observation(env, arm, oid, 0.)
        ep = ep_of_src[path.name]; r0 = first_row[ep]
        res = dict(part=part, seed=meta['scene_seed'], file=path.name, frames=len(rec['action']),
                   npz_mask_values=np.unique(rec[MASK][0]).tolist(),
                   live_mask_values=np.unique(live[MASK]).tolist(), live_mask_dtype=str(live[MASK].dtype),
                   live_mask_shape=list(live[MASK].shape), npz_mask_shape=list(rec[MASK][0].shape),
                   cache_mask_values=np.unique(cmask[r0]).tolist(),
                   mask_frac_live=float((live[MASK] > 0).mean()), mask_frac_npz=float((rec[MASK][0] > 0).mean()),
                   wrist_absdiff_live_vs_npz=float(np.abs(live[WRIST].astype(int) - rec[WRIST][0].astype(int)).mean()),
                   wrist_absdiff_npz_vs_cache=float(np.abs(rec[WRIST][0].astype(int) - cwrist[r0].astype(int)).mean()),
                   state_maxdiff_live_vs_npz=float(np.abs(live[STATE] - rec[STATE][0]).max()),
                   state_maxdiff_npz_vs_cache=float(np.abs(rec[STATE][0] - cache['state'][r0]).max()),
                   action_maxdiff_npz_vs_cache=float(np.abs(rec['action'][0] - cache['action'][r0]).max()),
                   live_state=np.round(live[STATE], 4).tolist(), npz_state=np.round(rec[STATE][0], 4).tolist())
        res['replay'] = {k: v for k, v in replay(env, case, rec['action'], 'P-gate').items() if k != 'held_oids'}
        ro = rollout(env, case, Oracle(rec['action']), oid, oid, grasp_mode='P-gate')
        res['oracle_rollout'] = {k: ro[k] for k in ('ok', 'reason_code', 'ticks', 'ik_errors', 'max_rise_m', 'first_held')}
        out.append(res)
        print(json.dumps(res), flush=True)
        if len(done_parts) == 4:
            break
finally:
    env.close()
