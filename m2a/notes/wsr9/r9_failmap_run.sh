#!/usr/bin/env bash
cd $HOME/work/rp_m2a_r9
source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=$HOME/miniforge3/envs/robot_percept/bin/python
echo "### $(date +%T) start batch"
flock -w 900 /tmp/rp_measure.lock nice -n 5 $P -m m2a.run.batch --workers 4 --skill-label "R7 동결" --start 10000 --end 10199 --configs B1 --perception O0 --run-id r9-failmap-b1-o0 > runs_r9_failmap.log 2>&1
echo "### $(date +%T) end batch rc=$?"
$P m2a/notes/wsr9/failmap.py runs/r9-failmap-b1-o0 m2a/notes/wsr9/failmap_b1_o0.json
echo "### FAILMAP DONE"
