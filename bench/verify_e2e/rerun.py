"""V-E2E determinism check on <=4 eval seeds (NOT a new eval; output to bench/verify_e2e/rerun)."""
import json, sys
from pathlib import Path
from tools.e2e_cell_r5 import trial
from perception.grounding import Detector
out = Path('bench/verify_e2e/rerun'); out.mkdir(parents=True, exist_ok=True)
det = Detector()
for s in [int(x) for x in sys.argv[1:]]:
    r = trial(s, det, out)
    old = json.load(open(f'bench/e2e_r5/trial_{s}.json'))
    keys = ['success', 'state', 'reason', 'phase', 'failure', 'wrong_without_confirmation', 'localization_error_mm']
    print(s, 'NEW', {k: r.get(k) for k in keys})
    print(s, 'OLD', {k: old.get(k) for k in keys}, flush=True)
    (out / f'rerun_{s}.json').write_text(json.dumps(r, indent=2))
