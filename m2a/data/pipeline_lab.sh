#!/usr/bin/env bash
set -euo pipefail
cd /home/user/work/rp_m2a_f5
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export PATH=/usr/lib/wsl/lib:$PATH
export LD_LIBRARY_PATH=/usr/lib/wsl/lib:${LD_LIBRARY_PATH:-}
source sim_test/gl_env.sh
exec /home/user/miniforge3/envs/robot_percept/bin/python -u -m m2a.data.pipeline_lab "${1:-cpu}"