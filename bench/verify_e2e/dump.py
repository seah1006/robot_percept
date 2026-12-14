"""V-E2E: final-state dump for place_failure seeds (determinism/diagnosis, not eval)."""
import sys, json
from pathlib import Path
import numpy as np
import sim.cell_scene_eval as ce
from sim.cell_scene import ZONES, catalog
slot = np.asarray(ZONES['left_box']['slots'][0])
print('slot', slot)
for k, v in catalog().items():
    b = np.asarray(v['bounds_m']); print('CAT', k, np.round(b, 3).tolist())
orig = ce.EvaluationScene.close
def close(self):
    try:
        for g in self.ground_truth():
            lo, hi = np.asarray(g['aabb_m']); c = (lo + hi) / 2
            print('FINAL', g['class_id'], g['instance_id'], 'ctr_xy-slot(mm)', np.round((c[:2] - slot) * 1000, 0).tolist(), 'size_mm', np.round((hi - lo) * 1000, 0).tolist(), 'zlo', round(float(lo[2]), 3))
    except Exception as e: print('dumperr', e)
    return orig(self)
ce.EvaluationScene.close = close
from tools.e2e_cell_r5 import trial
from perception.grounding import Detector
out = Path('bench/verify_e2e/rerun'); det = Detector()
for s in [int(x) for x in sys.argv[1:]]:
    print('SEED', s); r = trial(s, det, out)
    print('ROW', s, r['success'], r['state'], r['failure'])
