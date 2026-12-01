#!/usr/bin/env bash
set -euo pipefail
cd /home/user/work/rp_m2a_f5
export PATH=/usr/lib/wsl/lib:$PATH
export LD_LIBRARY_PATH=/usr/lib/wsl/lib:${LD_LIBRARY_PATH:-}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec flock -w 900 /tmp/rp_measure.lock flock -w 900 /tmp/rp_gpu.lock timeout 285 /home/user/miniforge3/envs/robot_percept_rocm/bin/python -u m2a/notes/wsf_gallery_smoke.py