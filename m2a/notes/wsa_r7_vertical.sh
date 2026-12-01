#!/usr/bin/env bash
set -euo pipefail
cd /home/user/work/rp_m2a_a7
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
P="$HOME/anaconda3/envs/robot_percept/bin/python"
mkdir -p runs
exec >runs/a7_vertical.log 2>&1
for variant in vertical_exit vertical_upright; do
  for c in 0 3; do
    tag="r7_screen_${variant}_${c}"
    [[ -s "m2a/notes/wsa_gate_raw/bench_${tag}_summary.json" ]] && continue
    flock -w 900 /tmp/rp_measure.lock timeout 290 "$P" -m m2a.sim.skill_bench --workers 3 --reps 2 \
      --clutter "$c" --variant "$variant" --replay-seeds "m2a/notes/wsa_r7_vertical_seeds_$c.txt" --tag "$tag"
  done
done
