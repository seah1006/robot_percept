"""Diag (read-only): train (video-decoded cache) vs eval (raw render NPZ) image gap. Same frames, same mask/state.

Usage: python diag_codec.py <policy_dir> <out.json>
"""
import json, sys
from pathlib import Path
import numpy as np
from m2a.data.act_executor import PolicyBridge
from m2a.data.recorder import MASK, STATE, WRIST

policy, out = Path(sys.argv[1]), Path(sys.argv[2])
ROOT = Path.home() / 'm2a_data/f3/absolute'
idx = np.load(ROOT / 'cache/index.npy'); cw = np.load(ROOT / 'cache/wrist.u8.npy', mmap_mode='r')
arms = json.loads((ROOT / 'lerobot/meta/m2a_arms.json').read_text())
ep_of = {r['source_npz']: i for i, r in enumerate(arms)}
first = {}
for row, (ep, _, _) in enumerate(idx):
    first.setdefault(int(ep), row)
r = {'err_raw': [], 'err_cache': [], 'd_raw_vs_cache': [], 'pix_absdiff': []}
with PolicyBridge(str(Path.home() / 'm2a_tmp/lerobot_py.sh'), policy, 'cpu', 'act') as pol:
    for path in sorted((ROOT / 'spool').glob('*.npz'))[:24]:
        with np.load(path, allow_pickle=False) as z:
            n = len(z['action'])
            for t in (0, n // 4, n // 2):
                row = first[ep_of[path.name]] + t
                gt = z['action'][t:t + 5, :3]
                a = pol({WRIST: z[WRIST][t], MASK: z[MASK][t], STATE: z[STATE][t]})[:len(gt), :3]
                b = pol({WRIST: np.ascontiguousarray(cw[row]), MASK: z[MASK][t], STATE: z[STATE][t]})[:len(gt), :3]
                mm = lambda x, y: float(np.linalg.norm(x - y, axis=1).mean() * 1000)
                r['err_raw'].append(mm(a, gt)); r['err_cache'].append(mm(b, gt)); r['d_raw_vs_cache'].append(mm(a, b))
                r['pix_absdiff'].append(float(np.abs(z[WRIST][t].astype(int) - cw[row].astype(int)).mean()))
s = {k: round(float(np.mean(v)), 2) for k, v in r.items()}; s['frames'] = len(r['err_raw']); s['policy'] = str(policy)
out.write_text(json.dumps(s, indent=1)); print(json.dumps(s))
