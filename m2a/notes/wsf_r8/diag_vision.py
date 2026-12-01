"""Diag (read-only): does the trained ACT use vision? Prediction change when wrist RGB / mask are blanked or swapped.

Usage: python diag_vision.py <policy_dir> <out.json>
"""
import json, sys
from pathlib import Path
import numpy as np
from m2a.data.act_executor import PolicyBridge
from m2a.data.recorder import MASK, STATE, WRIST, PART_IDS

policy, out = Path(sys.argv[1]), Path(sys.argv[2])
ROOT = Path.home() / 'm2a_data/f3/absolute'
files = sorted((ROOT / 'spool').glob('*.npz'))[:24]
frames = []
for path in files:
    with np.load(path, allow_pickle=False) as z:
        n = len(z['action'])
        for t in (0, n // 4, n // 2):
            frames.append({WRIST: z[WRIST][t], MASK: z[MASK][t], STATE: z[STATE][t], 'gt': z['action'][t:t + 5], 'file': path.name, 't': t})
rng = np.random.default_rng(0)
perm = rng.permutation(len(frames))
res = {k: [] for k in ('err_real', 'err_noimg', 'err_nomask', 'err_swapvis', 'd_noimg', 'd_nomask', 'd_swapvis', 'd_state_jitter')}
with PolicyBridge(str(Path.home() / 'm2a_tmp/lerobot_py.sh'), policy, 'cpu', 'act') as pol:
    for i, f in enumerate(frames):
        other = frames[perm[i]] if perm[i] != i else frames[(i + 1) % len(frames)]
        base = pol({WRIST: f[WRIST], MASK: f[MASK], STATE: f[STATE]})[:5, :3]
        noimg = pol({WRIST: np.zeros_like(f[WRIST]), MASK: f[MASK], STATE: f[STATE]})[:5, :3]
        nomask = pol({WRIST: f[WRIST], MASK: np.zeros_like(f[MASK]), STATE: f[STATE]})[:5, :3]
        swap = pol({WRIST: other[WRIST], MASK: other[MASK], STATE: f[STATE]})[:5, :3]
        st = f[STATE].copy(); st[:3] += np.array([.01, 0, 0], np.float32)  # +10 mm x jitter of current EE
        jit = pol({WRIST: f[WRIST], MASK: f[MASK], STATE: st})[:5, :3]
        gt = f['gt'][:, :3]; n = len(gt)
        mm = lambda a, b: float(np.linalg.norm(a[:n] - b[:n], axis=1).mean() * 1000)
        res['err_real'].append(mm(base, gt)); res['err_noimg'].append(mm(noimg, gt))
        res['err_nomask'].append(mm(nomask, gt)); res['err_swapvis'].append(mm(swap, gt))
        res['d_noimg'].append(mm(noimg, base)); res['d_nomask'].append(mm(nomask, base))
        res['d_swapvis'].append(mm(swap, base)); res['d_state_jitter'].append(mm(jit, base))
summary = {k: round(float(np.mean(v)), 2) for k, v in res.items()}
summary['frames'] = len(frames); summary['policy'] = str(policy)
out.write_text(json.dumps(summary, indent=1))
print(json.dumps(summary))
