#!/usr/bin/env bash
# Watch act_60k: snapshot at 45k, stop at >=60000, then 40-scene paired dev eval + vision diag on the final policy.
O=$HOME/m2a_data/f6_home/act_60k; L=$HOME/m2a_data/f6_home/logs/act_60k.jsonl
last_steps() { grep '"event": "summary"' $L 2>/dev/null | tail -1 | python3 -c "import sys,json;l=sys.stdin.read().strip();print(json.loads(l)['steps'] if l else 0)"; }
d45=0
while true; do
  s=$(last_steps)
  if [ "$s" -ge 45000 ] && [ $d45 = 0 ]; then cp -r $O/policy $O/policy_$s; echo "snapshot $s"; d45=1; fi
  if [ "$s" -ge 60000 ]; then
    systemctl --user stop m2a-f6-home-act60k; cp -r $O/policy $O/policy_$s; echo "### TRAIN STOPPED at $s"
    cd $HOME/work/robot_percept; source sim_test/gl_env.sh; export PYTHONPATH=$PWD OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
    PY=$HOME/miniforge3/envs/robot_percept/bin/python
    $PY m2a/notes/wsf_r8/diag_policy.py $O/policy_$s $HOME/m2a_data/f6_home/dev40_act60k.json --device cpu --episodes-per-part 3 --dev-per-part 10 --python $HOME/m2a_tmp/lerobot_py.sh
    $PY m2a/notes/wsf_r8/diag_ik_pair.py $HOME/m2a_data/f6_home/dev40_act60k.json $HOME/m2a_data/f6_home/pair40_ik_act60k.json 10
    $PY m2a/notes/wsf_r8/diag_vision.py $O/policy_$s $HOME/m2a_data/f6_home/vision_act60k.json
    echo "### WATCH60 DONE"; exit 0
  fi
  sleep 30
done