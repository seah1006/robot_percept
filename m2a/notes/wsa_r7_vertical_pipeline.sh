#!/usr/bin/env bash
set -euo pipefail
cd /home/user/work/rp_m2a_a7
mkdir -p runs
exec >runs/a7_vertical_pipeline.log 2>&1
wait_unit=${1:-m2a-a7-vertical-retry2}
raw=m2a/notes/wsa_gate_raw
for variant in vertical_exit vertical_upright; do
  for clutter in 0 3; do
    file="$raw/bench_r7_screen_${variant}_${clutter}_summary.json"
    while [[ ! -s "$file" ]]; do
      if ! systemctl --user is-active --quiet "$wait_unit"; then
        echo "Missing $file; restart screening before the pipeline." >&2
        exit 2
      fi
      sleep 5
    done
  done
done
bash m2a/notes/wsa_r7_run.sh full vertical_upright
P="$HOME/anaconda3/envs/robot_percept/bin/python"
if "$P" -m m2a.sim.r7_tuning_gate vertical_upright; then
  bash m2a/notes/wsa_r7_run.sh holdout vertical_upright
else
  echo 'Tuning not qualified. Holdout left sealed.'
fi
