#!/usr/bin/env bash
cd $HOME/work/rp_m2a_r9
source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=$HOME/miniforge3/envs/robot_percept/bin/python
for m in exec-lang exec-arm; do
  echo "### $(date +%T) start $m"
  flock -w 900 /tmp/rp_measure.lock nice -n 5 $P m2a/notes/wsr9/lang_arm.py $m m2a/notes/wsr9/${m}.json
  echo "### $(date +%T) end $m rc=$?"
done
echo "### R9 EXEC DONE"