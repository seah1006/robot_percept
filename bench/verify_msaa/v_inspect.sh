cd /home/user/work/robot_percept
source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept
git show b80d817:sim/env.py > bench/verify_msaa/env_b80d817.py
head -8 bench/verify_msaa/env_b80d817.py
grep -n 'click' eval/run_benchmark.py | head
grep -n 'def select_at' -A15 web/app.py | head -30
python - <<'EOF'
import numpy as np
z=np.load('bench/eval/fp_smoke_v1/box_0_replay.npz');print({k:(z[k].shape,z[k].dtype) for k in z.files})
EOF
wc -l bench/eval/*/trials.jsonl | tail -20; ls bench/eval/*/*_replay.npz | wc -l