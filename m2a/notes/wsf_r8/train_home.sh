#!/usr/bin/env bash
# Home ACT run (b4/chunk20, fp32) on home F4 absolute data. Budgeted resume loop.
set -uo pipefail
STEPS=${STEPS:-3500}; OUT=${OUT:-$HOME/m2a_data/f6_home/act_3500}
cd $HOME/work/robot_percept
source $HOME/miniforge3/etc/profile.d/conda.sh; conda activate m2a_lerobot
export HSA_ENABLE_DXG_DETECTION=1 LD_LIBRARY_PATH="$CONDA_PREFIX/lib" M2A_TORCHVISION_PYTHON_ONLY=1 PYTHONPATH=$PWD OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
D=$HOME/m2a_data/f3/absolute; L=$HOME/m2a_data/f6_home/logs/$(basename $OUT)
mkdir -p "$(dirname $OUT)" $HOME/m2a_data/f6_home/logs
# steps completed = 'steps' of the last summary line in the training log (main-branch m2a_run.json has no steps)
done_steps() { grep '"event": "summary"' $L.jsonl 2>/dev/null | tail -1 | python -c "import sys,json;l=sys.stdin.read().strip();print(json.loads(l)['steps'] if l else 0)"; }
for i in $(seq 1 80); do
  s=$(done_steps); [ "$s" -ge "$STEPS" ] && { echo "### DONE steps=$s"; exit 0; }
  R=""; [ -f "$OUT/training_state.pt" ] && R="--resume"
  flock -w 900 /tmp/rp_gpu.lock timeout 285 python -m m2a.data.train_act $D/lerobot $OUT --policy act --batch 4 --chunk 20 --steps $STEPS --budget 240 --require-absolute --cache $D/cache $R >> $L.jsonl 2>> $L.err
  rc=$?; echo "run $i rc=$rc steps=$(done_steps)"; [ $rc -ne 0 ] && [ $rc -ne 75 ] && { echo "### FAIL rc=$rc"; exit $rc; }
done